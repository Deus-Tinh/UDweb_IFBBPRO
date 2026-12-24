from __future__ import annotations

from datetime import datetime
from typing import Any

from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.core.auth import assert_can_write_teacher_session
from app.core.schedule_helpers import evaluate_schedule_checkin_state, get_app_timezone, resolve_schedule_bounds
from app.db import execute_stmt, query_all, query_one, serialize_rows, transaction
from app.responses import ApiError, parse_strict_int

_VALID_ATTENDANCE_STATUSES = frozenset({"present", "late", "absent"})
_VALID_TIMESHEET_STATUSES = frozenset({"submitted", "confirmed", "approved", "rejected"})


def _scheduled_minutes(row: dict[str, Any]) -> int:
    bounds = resolve_schedule_bounds(row)
    start_raw, end_raw = bounds.get("startAt"), bounds.get("endAt")
    if not start_raw or not end_raw:
        return 0
    tz = get_app_timezone()
    try:
        start_dt = datetime.strptime(start_raw, "%Y-%m-%d %H:%M:%S").replace(tzinfo=tz)
        end_dt = datetime.strptime(end_raw, "%Y-%m-%d %H:%M:%S").replace(tzinfo=tz)
    except ValueError:
        return 0
    if end_dt <= start_dt:
        return 0
    return min(1440, max(0, round((end_dt - start_dt).total_seconds() / 60)))


def _fetch_session_with_effective_teacher(
    conn: Connection, schedule_id: int, *, for_update: bool = False
) -> dict[str, Any] | None:
    lock_sql = " FOR UPDATE" if for_update else ""
    return query_one(
        conn,
        f"""SELECT s.id, s.schedule_code, s.class_id, c.class_code, s.title,
                   s.event_date, s.time_slot, s.start_at, s.end_at,
                   s.session_status, s.is_locked, s.checkin_open,
                   c.teacher_id AS primary_teacher_id,
                   COALESCE(sa.teacher_id, c.teacher_id) AS effective_teacher_id,
                   (sa.assignment_role = 'substitute') AS is_substitute
            FROM schedules s
            JOIN classes c ON c.id = s.class_id
            LEFT JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
            WHERE s.id = %s AND s.schedule_type = 'class_session'
            LIMIT 1{lock_sql}""",
        (schedule_id,),
    )


def _fetch_timesheet_by_id(
    conn: Connection, timesheet_id: int, *, for_update: bool = False
) -> dict[str, Any] | None:
    lock_sql = " FOR UPDATE" if for_update else ""
    return query_one(
        conn,
        f"""SELECT tt.id, tt.schedule_id, tt.teacher_id, tt.attendance_status,
                   tt.taught_minutes, tt.status, tt.note,
                   tt.submitted_by_user_id, tt.submitted_at,
                   tt.confirmed_by_user_id, tt.confirmed_at,
                   tt.approved_by_user_id, tt.approved_at, tt.decision_reason,
                   s.schedule_code, c.class_code, t.teacher_code, t.full_name AS teacher_name
            FROM teacher_timesheets tt
            JOIN schedules s ON s.id = tt.schedule_id
            JOIN classes c ON c.id = s.class_id
            JOIN teachers t ON t.id = tt.teacher_id
            WHERE tt.id = %s
            LIMIT 1{lock_sql}""",
        (timesheet_id,),
    )


def _build_filters(
    *,
    status: str | None = None,
    teacher_id: int | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    table_alias: str = "tt",
    schedule_alias: str = "s",
    teacher_col: str | None = None,
) -> tuple[list[str], list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if status and status in _VALID_TIMESHEET_STATUSES:
        clauses.append(f"{table_alias}.status = %s")
        params.append(status)
    if teacher_id is not None and teacher_id > 0:
        col = teacher_col if teacher_col is not None else f"{table_alias}.teacher_id"
        clauses.append(f"{col} = %s")
        params.append(teacher_id)
    if from_date:
        clauses.append(f"{schedule_alias}.event_date >= %s")
        params.append(from_date)
    if to_date:
        clauses.append(f"{schedule_alias}.event_date <= %s")
        params.append(to_date)
    return clauses, params


def teacher_checkin_timesheet(
    conn: Connection,
    user: dict[str, Any],
    schedule_id: int,
    note_raw: Any,
) -> tuple[dict[str, Any], bool]:
    note = str(note_raw or "").strip()[:255]
    if schedule_id <= 0:
        raise ApiError("VALIDATION_ERROR", "Thiếu mã buổi học.", 400)
    if user["role"] != "teacher" or user.get("teacherId") is None:
        raise ApiError("FORBIDDEN", "Chỉ giáo viên có hồ sơ hợp lệ mới được tự check-in giảng dạy.", 403)

    teacher_id = int(user["teacherId"])
    with transaction(conn):
        assert_can_write_teacher_session(conn, user, schedule_id)
        sch = _fetch_session_with_effective_teacher(conn, schedule_id, for_update=True)
        if sch is None:
            raise ApiError("NOT_FOUND", "Không tìm thấy buổi học.", 404)

        eval_state = evaluate_schedule_checkin_state(sch)
        if eval_state["sessionStatus"] in {"cancelled", "rescheduled"}:
            raise ApiError("SESSION_NOT_ACTIVE", "Buổi học đã hủy hoặc dời, không thể check-in giảng dạy.", 400)
        if eval_state["isLocked"]:
            raise ApiError("SESSION_LOCKED", "Buổi học đã khóa, không thể check-in giảng dạy.", 403)
        if not eval_state["canTeacherMarkAttendance"]:
            raise ApiError(
                "TIMESHEET_TOO_EARLY",
                "Chưa đến khung giờ cho phép check-in giảng dạy (trước giờ học tối đa 30 phút).",
                400,
            )

        existing = query_one(
            conn,
            """SELECT id, status, taught_minutes, attendance_status, note
               FROM teacher_timesheets
               WHERE schedule_id = %s AND teacher_id = %s
               LIMIT 1 FOR UPDATE""",
            (schedule_id, teacher_id),
        )
        default_minutes = _scheduled_minutes(sch)
        if existing is not None:
            cur_status = str(existing["status"])
            if cur_status in {"confirmed", "approved"}:
                raise ApiError(
                    "TIMESHEET_ALREADY_PROCESSED",
                    "Buổi dạy này đã được Giáo vụ xác nhận hoặc Admin duyệt, không thể ghi đè.",
                    409,
                )
            if cur_status == "submitted":
                return {
                    "id": int(existing["id"]),
                    "scheduleId": schedule_id,
                    "teacherId": teacher_id,
                    "attendanceStatus": str(existing["attendance_status"]),
                    "taughtMinutes": int(existing["taught_minutes"]),
                    "status": "submitted",
                    "idempotent": True,
                }, True
            timesheet_id = int(existing["id"])
            execute_stmt(
                conn,
                """UPDATE teacher_timesheets
                   SET attendance_status = 'present', taught_minutes = %s,
                       status = 'submitted', note = %s,
                       submitted_by_user_id = %s, submitted_at = NOW(),
                       decision_reason = NULL
                   WHERE id = %s""",
                (default_minutes, note if note else None, user["id"], timesheet_id),
            )
        else:
            timesheet_id, _ = execute_stmt(
                conn,
                """INSERT INTO teacher_timesheets
                   (schedule_id, teacher_id, attendance_status, taught_minutes, status, note,
                    submitted_by_user_id, submitted_at)
                   VALUES (%s, %s, 'present', %s, 'submitted', %s, %s, NOW())""",
                (schedule_id, teacher_id, default_minutes, note if note else None, user["id"]),
            )

        record_audit_log_strict(
            conn,
            user,
            "TEACHER_TIMESHEET_CHECKIN",
            "teacher_timesheets",
            timesheet_id,
            f"GV #{teacher_id} check-in buổi {sch['schedule_code']} ({sch['class_code']}, {default_minutes} phút)",
        )

    return {
        "id": timesheet_id,
        "scheduleId": schedule_id,
        "teacherId": teacher_id,
        "attendanceStatus": "present",
        "taughtMinutes": default_minutes,
        "status": "submitted",
        "idempotent": False,
    }, False


def list_teacher_timesheets(conn: Connection, user: dict[str, Any]) -> dict[str, Any]:
    if user.get("teacherId") is None:
        raise ApiError("FORBIDDEN", "Tài khoản chưa liên kết hồ sơ giảng viên.", 403)
    teacher_id = int(user["teacherId"])

    sessions = serialize_rows(
        query_all(
            conn,
            """SELECT s.id AS scheduleId, s.schedule_code AS scheduleCode, s.class_id AS classId,
                      c.class_code AS classCode, s.title, s.event_date AS eventDate,
                      s.time_slot AS timeSlot, s.start_at AS startAt, s.end_at AS endAt,
                      s.location, s.session_status AS sessionStatus, s.is_locked AS isLocked,
                      (sa.assignment_role = 'substitute') AS isSubstitute,
                      tt.id AS timesheetId, tt.attendance_status AS attendanceStatus,
                      tt.taught_minutes AS taughtMinutes, tt.status AS timesheetStatus,
                      tt.note, tt.decision_reason AS decisionReason,
                      tt.submitted_at AS submittedAt, tt.confirmed_at AS confirmedAt,
                      tt.approved_at AS approvedAt
               FROM schedules s
               JOIN classes c ON c.id = s.class_id
               LEFT JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
               LEFT JOIN teacher_timesheets tt ON tt.schedule_id = s.id AND tt.teacher_id = %s
               WHERE s.schedule_type = 'class_session'
                 AND COALESCE(sa.teacher_id, c.teacher_id) = %s
               ORDER BY COALESCE(s.start_at, CONCAT(s.event_date, ' 00:00:00')) DESC, s.id DESC
               LIMIT 100""",
            (teacher_id, teacher_id),
        )
    )
    enriched_sessions: list[dict[str, Any]] = []
    submitted_min = 0
    confirmed_min = 0
    approved_min = 0
    count_approved = 0
    count_pending = 0
    for row in sessions:
        eval_state = evaluate_schedule_checkin_state(row)
        scheduled_min = _scheduled_minutes(row)
        ts_status = row.get("timesheetStatus")
        t_min = int(row.get("taughtMinutes") or 0)
        if ts_status == "submitted":
            submitted_min += t_min
            count_pending += 1
        elif ts_status == "confirmed":
            confirmed_min += t_min
            count_pending += 1
        elif ts_status == "approved":
            approved_min += t_min
            count_approved += 1
        row["isSubstitute"] = bool(row.get("isSubstitute"))
        row["scheduledMinutes"] = scheduled_min
        row["canCheckInTeaching"] = (
            eval_state["sessionStatus"] not in {"cancelled", "rescheduled"}
            and not eval_state["isLocked"]
            and bool(eval_state["canTeacherMarkAttendance"])
            and ts_status not in {"submitted", "confirmed", "approved"}
        )
        enriched_sessions.append(row)

    return {
        "sessions": enriched_sessions,
        "summary": {
            "totalSubmittedMinutes": submitted_min,
            "totalConfirmedMinutes": confirmed_min,
            "totalApprovedMinutes": approved_min,
            "countApproved": count_approved,
            "countPending": count_pending,
        },
    }


def list_staff_timesheets(
    conn: Connection,
    *,
    status: str | None = None,
    teacher_id: int | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict[str, Any]:
    clauses = ["s.schedule_type = 'class_session'"]
    params: list[Any] = []
    f_clauses, f_params = _build_filters(
        status=status,
        teacher_id=teacher_id,
        from_date=from_date,
        to_date=to_date,
        table_alias="tt",
        schedule_alias="s",
        teacher_col="COALESCE(sa.teacher_id, c.teacher_id)",
    )
    clauses.extend(f_clauses)
    params.extend(f_params)
    where_sql = " AND ".join(clauses)

    rows = serialize_rows(
        query_all(
            conn,
            f"""SELECT s.id AS scheduleId, s.schedule_code AS scheduleCode, s.class_id AS classId,
                       c.class_code AS classCode, s.title, s.event_date AS eventDate,
                       s.time_slot AS timeSlot, s.start_at AS startAt, s.end_at AS endAt,
                       s.location, s.session_status AS sessionStatus, s.is_locked AS isLocked,
                       c.teacher_id AS primaryTeacherId, pt.full_name AS primaryTeacherName,
                       COALESCE(sa.teacher_id, c.teacher_id) AS teacherId,
                       COALESCE(st.teacher_code, pt.teacher_code) AS teacherCode,
                       COALESCE(st.full_name, pt.full_name) AS teacherName,
                       (sa.assignment_role = 'substitute') AS isSubstitute,
                       tt.id AS timesheetId, tt.attendance_status AS attendanceStatus,
                       tt.taught_minutes AS taughtMinutes, tt.status AS timesheetStatus,
                       tt.note, tt.decision_reason AS decisionReason,
                       tt.submitted_at AS submittedAt, tt.confirmed_at AS confirmedAt,
                       tt.approved_at AS approvedAt,
                       cu.full_name AS confirmedByName, au.full_name AS approvedByName
                FROM schedules s
                JOIN classes c ON c.id = s.class_id
                LEFT JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
                LEFT JOIN teachers pt ON pt.id = c.teacher_id
                LEFT JOIN teachers st ON st.id = sa.teacher_id
                LEFT JOIN teacher_timesheets tt
                  ON tt.schedule_id = s.id AND tt.teacher_id = COALESCE(sa.teacher_id, c.teacher_id)
                LEFT JOIN users cu ON cu.id = tt.confirmed_by_user_id
                LEFT JOIN users au ON au.id = tt.approved_by_user_id
                WHERE {where_sql}
                ORDER BY COALESCE(s.start_at, CONCAT(s.event_date, ' 00:00:00')) DESC, s.id DESC
                LIMIT 150""",
            tuple(params),
        )
    )
    summary = {"unrecorded": 0, "submitted": 0, "confirmed": 0, "approved": 0, "rejected": 0}
    for row in rows:
        row["isSubstitute"] = bool(row.get("isSubstitute"))
        row["scheduledMinutes"] = _scheduled_minutes(row)
        st = row.get("timesheetStatus")
        if st in summary:
            summary[str(st)] += 1
        else:
            summary["unrecorded"] += 1

    teachers = serialize_rows(
        query_all(
            conn,
            "SELECT id, teacher_code AS teacherCode, full_name AS fullName FROM teachers ORDER BY teacher_code ASC",
        )
    )
    return {"rows": rows, "teachers": teachers, "summary": summary}


def staff_confirm_timesheet(
    conn: Connection, user: dict[str, Any], body: dict[str, Any]
) -> dict[str, Any]:
    schedule_id = parse_strict_int(body.get("scheduleId")) or 0
    if schedule_id <= 0:
        raise ApiError("VALIDATION_ERROR", "Thiếu mã buổi học cần chấm công giáo viên.", 400)

    attendance_status = str(body.get("attendanceStatus") or "").strip().lower()
    if attendance_status not in _VALID_ATTENDANCE_STATUSES:
        raise ApiError(
            "VALIDATION_ERROR",
            "Trạng thái chấm công phải là 'present', 'late' hoặc 'absent'.",
            400,
        )

    note = str(body.get("note") or "").strip()[:255]
    raw_teacher_id = body.get("teacherId")
    req_teacher_id = parse_strict_int(raw_teacher_id) if raw_teacher_id is not None else None
    raw_minutes = body.get("taughtMinutes")

    with transaction(conn):
        sch = _fetch_session_with_effective_teacher(conn, schedule_id, for_update=True)
        if sch is None:
            raise ApiError("NOT_FOUND", "Không tìm thấy buổi học.", 404)

        effective_teacher_id = sch.get("effective_teacher_id")
        if effective_teacher_id is None:
            raise ApiError(
                "CLASS_HAS_NO_TEACHER",
                "Lớp học chưa có giáo viên phụ trách cho buổi này.",
                400,
            )
        effective_teacher_id = int(effective_teacher_id)

        target_teacher_id = req_teacher_id if req_teacher_id is not None else effective_teacher_id
        if target_teacher_id != effective_teacher_id:
            raise ApiError(
                "NOT_EFFECTIVE_TEACHER",
                "Chỉ được chấm công cho giáo viên thực dạy hiệu lực của buổi học (hoặc người dạy thay đã phân công).",
                409,
            )

        session_status = str(sch.get("session_status") or "scheduled")
        default_minutes = _scheduled_minutes(sch)

        if raw_minutes is None or raw_minutes == "":
            taught_minutes = 0 if (attendance_status == "absent" or session_status in {"cancelled", "rescheduled"}) else default_minutes
        else:
            parsed = parse_strict_int(raw_minutes)
            if parsed is None or parsed < 0 or parsed > 1440:
                raise ApiError("VALIDATION_ERROR", "Số phút thực dạy phải nằm trong khoảng 0 đến 1440.", 400)
            taught_minutes = parsed

        if session_status in {"cancelled", "rescheduled"} and (
            attendance_status != "absent" or taught_minutes > 0
        ):
            raise ApiError(
                "SESSION_NOT_MODIFIABLE",
                "Buổi đã hủy hoặc dời chỉ được ghi nhận 0 phút (absent).",
                409,
            )
        if attendance_status == "absent":
            taught_minutes = 0
        elif taught_minutes <= 0:
            raise ApiError(
                "VALIDATION_ERROR",
                "Số phút thực dạy phải lớn hơn 0 khi giáo viên có mặt hoặc đi trễ.",
                400,
            )

        existing = query_one(
            conn,
            """SELECT id, status FROM teacher_timesheets
               WHERE schedule_id = %s AND teacher_id = %s
               LIMIT 1 FOR UPDATE""",
            (schedule_id, effective_teacher_id),
        )
        if existing is not None:
            if str(existing["status"]) == "approved":
                raise ApiError(
                    "TIMESHEET_ALREADY_APPROVED",
                    "Bảng công buổi dạy này đã được Admin duyệt chốt, không thể chỉnh sửa.",
                    409,
                )
            timesheet_id = int(existing["id"])
            execute_stmt(
                conn,
                """UPDATE teacher_timesheets
                   SET attendance_status = %s, taught_minutes = %s,
                       status = 'confirmed', note = %s,
                       confirmed_by_user_id = %s, confirmed_at = NOW(),
                       approved_by_user_id = NULL, approved_at = NULL, decision_reason = NULL
                   WHERE id = %s""",
                (attendance_status, taught_minutes, note if note else None, user["id"], timesheet_id),
            )
        else:
            timesheet_id, _ = execute_stmt(
                conn,
                """INSERT INTO teacher_timesheets
                   (schedule_id, teacher_id, attendance_status, taught_minutes, status, note,
                    confirmed_by_user_id, confirmed_at)
                   VALUES (%s, %s, %s, %s, 'confirmed', %s, %s, NOW())""",
                (schedule_id, effective_teacher_id, attendance_status, taught_minutes, note if note else None, user["id"]),
            )

        record_audit_log_strict(
            conn,
            user,
            "STAFF_CONFIRM_TIMESHEET",
            "teacher_timesheets",
            timesheet_id,
            f"Xác nhận công GV #{effective_teacher_id} buổi {sch['schedule_code']}: {attendance_status}, {taught_minutes} phút",
        )

    return {
        "id": timesheet_id,
        "scheduleId": schedule_id,
        "teacherId": effective_teacher_id,
        "attendanceStatus": attendance_status,
        "taughtMinutes": taught_minutes,
        "status": "confirmed",
    }


def list_admin_timesheets(
    conn: Connection,
    *,
    status: str | None = None,
    teacher_id: int | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict[str, Any]:
    clauses = ["1 = 1"]
    params: list[Any] = []
    f_clauses, f_params = _build_filters(
        status=status,
        teacher_id=teacher_id,
        from_date=from_date,
        to_date=to_date,
        table_alias="tt",
        schedule_alias="s",
    )
    clauses.extend(f_clauses)
    params.extend(f_params)
    where_sql = " AND ".join(clauses)

    rows = serialize_rows(
        query_all(
            conn,
            f"""SELECT tt.id, tt.schedule_id AS scheduleId, s.schedule_code AS scheduleCode,
                       c.class_code AS classCode, s.title, s.event_date AS eventDate,
                       s.time_slot AS timeSlot, s.session_status AS sessionStatus,
                       tt.teacher_id AS teacherId, t.teacher_code AS teacherCode,
                       t.full_name AS teacherName,
                       tt.attendance_status AS attendanceStatus,
                       tt.taught_minutes AS taughtMinutes,
                       tt.status, tt.note, tt.decision_reason AS decisionReason,
                       tt.submitted_at AS submittedAt, tt.confirmed_at AS confirmedAt,
                       tt.approved_at AS approvedAt,
                       cu.full_name AS confirmedByName, au.full_name AS approvedByName
                FROM teacher_timesheets tt
                JOIN schedules s ON s.id = tt.schedule_id
                JOIN classes c ON c.id = s.class_id
                JOIN teachers t ON t.id = tt.teacher_id
                LEFT JOIN users cu ON cu.id = tt.confirmed_by_user_id
                LEFT JOIN users au ON au.id = tt.approved_by_user_id
                WHERE {where_sql}
                ORDER BY FIELD(tt.status, 'confirmed', 'submitted', 'rejected', 'approved'),
                         s.event_date DESC, tt.id DESC
                LIMIT 200""",
            tuple(params),
        )
    )

    totals_by_teacher: dict[int, dict[str, Any]] = {}
    summary = {"submitted": 0, "confirmed": 0, "approved": 0, "rejected": 0, "approvedMinutes": 0}
    for row in rows:
        tid = int(row["teacherId"])
        bucket = totals_by_teacher.setdefault(
            tid,
            {
                "teacherId": tid,
                "teacherCode": row["teacherCode"],
                "teacherName": row["teacherName"],
                "approvedMinutes": 0,
                "confirmedMinutes": 0,
                "submittedMinutes": 0,
                "presentCount": 0,
                "lateCount": 0,
                "absentCount": 0,
            },
        )
        st = str(row["status"])
        att = str(row["attendanceStatus"])
        mins = int(row["taughtMinutes"] or 0)
        if st in summary:
            summary[st] += 1
        if st == "approved":
            bucket["approvedMinutes"] += mins
            summary["approvedMinutes"] += mins
        elif st == "confirmed":
            bucket["confirmedMinutes"] += mins
        elif st == "submitted":
            bucket["submittedMinutes"] += mins
        if att == "present":
            bucket["presentCount"] += 1
        elif att == "late":
            bucket["lateCount"] += 1
        elif att == "absent":
            bucket["absentCount"] += 1

    return {
        "rows": rows,
        "teacherTotals": sorted(totals_by_teacher.values(), key=lambda x: str(x["teacherCode"])),
        "summary": summary,
    }


def admin_decide_timesheet(
    conn: Connection, user: dict[str, Any], timesheet_id: int, body: dict[str, Any]
) -> dict[str, Any]:
    decision = str(body.get("decision") or "").strip().lower()
    if decision not in {"approved", "rejected"}:
        raise ApiError("VALIDATION_ERROR", "Quyết định duyệt công phải là 'approved' hoặc 'rejected'.", 400)
    reason = str(body.get("reason") or "").strip()[:255]
    if decision == "rejected" and reason == "":
        raise ApiError("VALIDATION_ERROR", "Từ chối bảng công bắt buộc nhập lý do.", 400)

    with transaction(conn):
        row = _fetch_timesheet_by_id(conn, timesheet_id, for_update=True)
        if row is None:
            raise ApiError("NOT_FOUND", "Không tìm thấy bản ghi chấm công giáo viên.", 404)

        current_status = str(row["status"])
        if current_status == decision:
            return {
                "id": timesheet_id,
                "status": current_status,
                "taughtMinutes": int(row["taught_minutes"]),
                "decisionReason": row.get("decision_reason"),
                "idempotent": True,
            }
        if current_status != "confirmed":
            raise ApiError(
                "TIMESHEET_INVALID_STATE",
                "Chỉ được duyệt hoặc từ chối bảng công đã được Giáo vụ xác nhận ('confirmed').",
                409,
            )
        if row.get("confirmed_by_user_id") is not None and int(row["confirmed_by_user_id"]) == int(user["id"]):
            raise ApiError(
                "SELF_APPROVAL_FORBIDDEN",
                "Không thể tự duyệt bản ghi chấm công do chính bạn xác nhận.",
                403,
            )

        execute_stmt(
            conn,
            """UPDATE teacher_timesheets
               SET status = %s, approved_by_user_id = %s, approved_at = NOW(), decision_reason = %s
               WHERE id = %s""",
            (decision, user["id"], reason if reason else None, timesheet_id),
        )
        action = "ADMIN_APPROVE_TIMESHEET" if decision == "approved" else "ADMIN_REJECT_TIMESHEET"
        detail = (
            f"{'Duyệt chốt' if decision == 'approved' else 'Từ chối'} công GV "
            f"{row['teacher_code']} buổi {row['schedule_code']} ({row['taught_minutes']} phút)"
            + (f". Lý do: {reason}" if reason else "")
        )
        record_audit_log_strict(conn, user, action, "teacher_timesheets", timesheet_id, detail)

    return {
        "id": timesheet_id,
        "status": decision,
        "taughtMinutes": int(row["taught_minutes"]),
        "decisionReason": reason if reason else None,
        "idempotent": False,
    }
