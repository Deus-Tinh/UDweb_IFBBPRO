"""LH12: Xác nhận giờ thực dạy — ghi giờ vào/ra, đối chiếu sổ đầu bài & duyệt công.

Business rules enforced (LH12, Rule 04, Rule 14):
  - Only the effective teacher (primary or active substitute) of a session can submit check-in/out.
  - Cancelled / rescheduled sessions ALWAYS equal 0 minutes and can NEVER be submitted or approved.
  - Approval cross-checks check-in, check-out, active effective teacher, and presence of a KQ02 session_log.
  - Approval is strictly one-time: re-approving returns 409 TIMESHEET_ALREADY_APPROVED (no double counting).
  - Teaching hours are completely decoupled from student attendance records and paid/unpaid leave requests.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.core.auth import (
    assert_can_write_teacher_session,
    is_valid_ymd_date,
    require_auth,
    require_roles,
)
from app.db import (
    execute_stmt,
    get_db,
    query_all,
    query_one,
    serialize_row,
    serialize_rows,
    transaction,
)
from app.responses import ApiError, get_json_body, parse_strict_int, success_response

router = APIRouter(tags=["teacher-timesheets"])

_ALLOWED_TIMESHEET_STATUSES = frozenset({"draft", "submitted", "approved", "rejected", "all"})
_MIN_SESSION_MINUTES = 15
_MAX_SESSION_MINUTES = 480


def _parse_dt(raw: Any, label: str) -> datetime:
    if not isinstance(raw, str) or not raw.strip():
        raise ApiError("VALIDATION_ERROR", f"Vui lòng nhập {label} hợp lệ.", 400)
    text = raw.strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(text[:19], fmt)
        except ValueError:
            continue
    raise ApiError(
        "VALIDATION_ERROR",
        f"{label} phải theo định dạng YYYY-MM-DD HH:MM.",
        400,
    )


def _compute_scheduled_minutes(sch: dict[str, Any]) -> int:
    start_at = sch.get("start_at")
    end_at = sch.get("end_at")
    if isinstance(start_at, datetime) and isinstance(end_at, datetime) and end_at > start_at:
        return max(0, int(round((end_at - start_at).total_seconds() / 60.0)))
    return 0


_TIMESHEET_SELECT_SQL = """
SELECT
  tt.id,
  tt.schedule_id AS scheduleId,
  s.schedule_code AS scheduleCode,
  s.class_id AS classId,
  c.class_code AS classCode,
  co.title AS courseTitle,
  s.title AS sessionTitle,
  s.event_date AS eventDate,
  s.time_slot AS timeSlot,
  s.session_status AS sessionStatus,
  tt.teacher_id AS teacherId,
  t.teacher_code AS teacherCode,
  t.full_name AS teacherName,
  tt.assignment_role AS assignmentRole,
  tt.check_in_at AS checkInAt,
  tt.check_out_at AS checkOutAt,
  tt.scheduled_minutes AS scheduledMinutes,
  CASE
    WHEN s.session_status IN ('cancelled', 'rescheduled') THEN 0
    ELSE tt.taught_minutes
  END AS taughtMinutes,
  tt.status,
  tt.teacher_note AS teacherNote,
  tt.reviewed_by_user_id AS reviewedByUserId,
  u.full_name AS reviewedByName,
  tt.reviewed_at AS reviewedAt,
  tt.review_note AS reviewNote,
  (sl.id IS NOT NULL) AS hasSessionLog,
  sl.lesson_topic AS sessionLogTopic,
  (SELECT COUNT(*) FROM attendance a WHERE a.schedule_id = s.id) AS studentAttendanceCount,
  tt.created_at AS createdAt,
  tt.updated_at AS updatedAt
FROM teacher_timesheets tt
JOIN schedules s ON s.id = tt.schedule_id
JOIN classes c ON c.id = s.class_id
JOIN courses co ON co.id = c.course_id
JOIN teachers t ON t.id = tt.teacher_id
LEFT JOIN session_logs sl ON sl.schedule_id = s.id
LEFT JOIN users u ON u.id = tt.reviewed_by_user_id
"""


def _format_timesheet(row: dict[str, Any]) -> dict[str, Any]:
    item = serialize_row(row) or {}
    item["hasSessionLog"] = bool(item.get("hasSessionLog"))
    item["scheduledMinutes"] = int(item.get("scheduledMinutes") or 0)
    item["taughtMinutes"] = int(item.get("taughtMinutes") or 0)
    item["studentAttendanceCount"] = int(item.get("studentAttendanceCount") or 0)
    return item


@router.get("/teacher-timesheets")
def list_teacher_timesheets(
    request: Request,
    status: str = Query(default="all"),
    teacherId: int | None = Query(default=None),
    classId: int | None = Query(default=None),
    fromDate: str = Query(default=""),
    toDate: str = Query(default=""),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff", "teacher"))

    status_clean = status.strip().lower()
    if status_clean not in _ALLOWED_TIMESHEET_STATUSES:
        raise ApiError(
            "VALIDATION_ERROR",
            "Trạng thái lọc chỉ chấp nhận draft, submitted, approved, rejected hoặc all.",
            400,
        )

    where_parts: list[str] = []
    params: list[Any] = []

    if user["role"] == "teacher":
        if user.get("teacherId") is None:
            raise ApiError("FORBIDDEN", "Tài khoản chưa liên kết hồ sơ giảng viên.", 403)
        where_parts.append("tt.teacher_id = %s")
        params.append(int(user["teacherId"]))
    elif teacherId is not None and teacherId > 0:
        where_parts.append("tt.teacher_id = %s")
        params.append(teacherId)

    if status_clean != "all":
        where_parts.append("tt.status = %s")
        params.append(status_clean)

    if classId is not None and classId > 0:
        where_parts.append("s.class_id = %s")
        params.append(classId)

    if fromDate.strip():
        if not is_valid_ymd_date(fromDate.strip()):
            raise ApiError("VALIDATION_ERROR", "fromDate phải theo định dạng YYYY-MM-DD.", 400)
        where_parts.append("s.event_date >= %s")
        params.append(fromDate.strip())

    if toDate.strip():
        if not is_valid_ymd_date(toDate.strip()):
            raise ApiError("VALIDATION_ERROR", "toDate phải theo định dạng YYYY-MM-DD.", 400)
        where_parts.append("s.event_date <= %s")
        params.append(toDate.strip())

    where_sql = f"WHERE {' AND '.join(where_parts)}" if where_parts else ""
    rows = query_all(
        conn,
        _TIMESHEET_SELECT_SQL
        + f" {where_sql} ORDER BY FIELD(tt.status, 'submitted', 'draft', 'rejected', 'approved'), s.event_date DESC, tt.id DESC",
        params or None,
    )
    items = [_format_timesheet(r) for r in rows]

    return success_response(
        {
            "items": items,
            "summary": {
                "total": len(items),
                "submittedCount": sum(1 for it in items if it["status"] == "submitted"),
                "approvedCount": sum(1 for it in items if it["status"] == "approved"),
                "rejectedCount": sum(1 for it in items if it["status"] == "rejected"),
                "totalApprovedMinutes": sum(
                    it["taughtMinutes"]
                    for it in items
                    if it["status"] == "approved"
                    and it["sessionStatus"] not in {"cancelled", "rescheduled"}
                ),
            },
        }
    )


@router.get("/teacher-timesheets/summary")
def get_teacher_timesheets_summary(
    request: Request,
    teacherId: int | None = Query(default=None),
    fromDate: str = Query(default=""),
    toDate: str = Query(default=""),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    """Aggregate approved actual teaching hours per teacher (decoupled from student attendance & leaves)."""
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff", "teacher"))

    teacher_where: list[str] = []
    teacher_params: list[Any] = []
    if user["role"] == "teacher":
        if user.get("teacherId") is None:
            raise ApiError("FORBIDDEN", "Tài khoản chưa liên kết hồ sơ giảng viên.", 403)
        teacher_where.append("t.id = %s")
        teacher_params.append(int(user["teacherId"]))
    elif teacherId is not None and teacherId > 0:
        teacher_where.append("t.id = %s")
        teacher_params.append(teacherId)

    date_where: list[str] = []
    date_params: list[Any] = []
    if fromDate.strip():
        if not is_valid_ymd_date(fromDate.strip()):
            raise ApiError("VALIDATION_ERROR", "fromDate phải theo định dạng YYYY-MM-DD.", 400)
        date_where.append("s.event_date >= %s")
        date_params.append(fromDate.strip())
    if toDate.strip():
        if not is_valid_ymd_date(toDate.strip()):
            raise ApiError("VALIDATION_ERROR", "toDate phải theo định dạng YYYY-MM-DD.", 400)
        date_where.append("s.event_date <= %s")
        date_params.append(toDate.strip())

    join_date_sql = f" AND {' AND '.join(date_where)}" if date_where else ""
    where_t_sql = f"WHERE {' AND '.join(teacher_where)}" if teacher_where else ""

    rows = serialize_rows(
        query_all(
            conn,
            f"""SELECT
                  t.id AS teacherId,
                  t.teacher_code AS teacherCode,
                  t.full_name AS teacherName,
                  COALESCE(SUM(CASE
                    WHEN tt.status = 'approved' AND s.session_status NOT IN ('cancelled', 'rescheduled')
                    THEN 1 ELSE 0 END), 0) AS approvedSessionsCount,
                  COALESCE(SUM(CASE
                    WHEN tt.status = 'submitted' AND s.session_status NOT IN ('cancelled', 'rescheduled')
                    THEN 1 ELSE 0 END), 0) AS pendingSessionsCount,
                  COALESCE(SUM(CASE
                    WHEN tt.status = 'approved' AND s.session_status NOT IN ('cancelled', 'rescheduled')
                         AND tt.assignment_role = 'primary'
                    THEN tt.taught_minutes ELSE 0 END), 0) AS primaryMinutes,
                  COALESCE(SUM(CASE
                    WHEN tt.status = 'approved' AND s.session_status NOT IN ('cancelled', 'rescheduled')
                         AND tt.assignment_role = 'substitute'
                    THEN tt.taught_minutes ELSE 0 END), 0) AS substituteMinutes,
                  COALESCE(SUM(CASE
                    WHEN tt.status = 'approved' AND s.session_status NOT IN ('cancelled', 'rescheduled')
                    THEN tt.taught_minutes ELSE 0 END), 0) AS totalApprovedMinutes
                FROM teachers t
                LEFT JOIN teacher_timesheets tt ON tt.teacher_id = t.id
                LEFT JOIN schedules s ON s.id = tt.schedule_id {join_date_sql}
                {where_t_sql}
                GROUP BY t.id, t.teacher_code, t.full_name
                ORDER BY totalApprovedMinutes DESC, t.id ASC""",
            (*date_params, *teacher_params) if (date_params or teacher_params) else None,
        )
    )

    for row in rows:
        row["approvedSessionsCount"] = int(row.get("approvedSessionsCount") or 0)
        row["pendingSessionsCount"] = int(row.get("pendingSessionsCount") or 0)
        row["primaryMinutes"] = int(row.get("primaryMinutes") or 0)
        row["substituteMinutes"] = int(row.get("substituteMinutes") or 0)
        total_min = int(row.get("totalApprovedMinutes") or 0)
        row["totalApprovedMinutes"] = total_min
        row["totalApprovedHours"] = round(total_min / 60.0, 2)

    return success_response(
        {
            "items": rows,
            "totalApprovedMinutes": sum(r["totalApprovedMinutes"] for r in rows),
            "totalApprovedHours": round(sum(r["totalApprovedMinutes"] for r in rows) / 60.0, 2),
        }
    )


@router.put("/schedules/{schedule_id}/timesheet")
async def submit_schedule_timesheet(
    schedule_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "teacher"))

    # Enforces that ONLY the effective teacher (primary or active substitute) or admin can submit!
    assert_can_write_teacher_session(conn, user, schedule_id)

    check_in_dt = _parse_dt(body.get("checkInAt"), "Giờ vào lớp (checkInAt)")
    check_out_dt = _parse_dt(body.get("checkOutAt"), "Giờ ra lớp (checkOutAt)")
    if check_out_dt <= check_in_dt:
        raise ApiError(
            "VALIDATION_ERROR",
            "Giờ ra lớp phải sau giờ vào lớp.",
            400,
        )
    taught_minutes = int(round((check_out_dt - check_in_dt).total_seconds() / 60.0))
    if taught_minutes < _MIN_SESSION_MINUTES or taught_minutes > _MAX_SESSION_MINUTES:
        raise ApiError(
            "VALIDATION_ERROR",
            f"Thời lượng thực dạy phải từ {_MIN_SESSION_MINUTES} đến {_MAX_SESSION_MINUTES} phút.",
            400,
        )

    teacher_note = str(body.get("teacherNote") or "").strip()[:255]
    created = False

    with transaction(conn):
        sch = query_one(
            conn,
            """SELECT s.id, s.class_id, s.schedule_code, s.start_at, s.end_at, s.session_status,
                      COALESCE(sa.teacher_id, c.teacher_id) AS effective_teacher_id,
                      COALESCE(sa.assignment_role, 'primary') AS assignment_role
               FROM schedules s
               JOIN classes c ON c.id = s.class_id
               LEFT JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
               WHERE s.id = %s AND s.schedule_type = 'class_session'
               FOR UPDATE""",
            (schedule_id,),
        )
        if sch is None:
            raise ApiError("NOT_FOUND", "Không tìm thấy buổi học.", 404)

        if str(sch.get("session_status") or "") in {"cancelled", "rescheduled"}:
            raise ApiError(
                "SESSION_NOT_ACTIVE",
                "Buổi học đã hủy hoặc đã dời lịch có giờ thực dạy bằng 0, không thể chấm công.",
                400,
            )

        effective_teacher_id = sch.get("effective_teacher_id")
        if effective_teacher_id is None:
            raise ApiError(
                "TEACHER_NOT_ASSIGNED",
                "Buổi học chưa có giáo viên phụ trách.",
                409,
            )
        effective_teacher_id = int(effective_teacher_id)
        assignment_role = (
            "substitute" if str(sch.get("assignment_role")) == "substitute" else "primary"
        )
        scheduled_minutes = _compute_scheduled_minutes(sch)

        existing = query_one(
            conn,
            """SELECT id, status FROM teacher_timesheets
               WHERE schedule_id = %s AND teacher_id = %s
               FOR UPDATE""",
            (schedule_id, effective_teacher_id),
        )
        if existing is not None:
            if str(existing["status"]) == "approved":
                raise ApiError(
                    "TIMESHEET_ALREADY_APPROVED",
                    "Bản chấm công buổi học này đã được Giáo vụ duyệt, không thể chỉnh sửa lại.",
                    409,
                )
            ts_id = int(existing["id"])
            execute_stmt(
                conn,
                """UPDATE teacher_timesheets
                   SET assignment_role = %s,
                       check_in_at = %s,
                       check_out_at = %s,
                       scheduled_minutes = %s,
                       taught_minutes = %s,
                       status = 'submitted',
                       teacher_note = %s,
                       reviewed_by_user_id = NULL,
                       reviewed_at = NULL,
                       review_note = NULL
                   WHERE id = %s""",
                (
                    assignment_role,
                    check_in_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    check_out_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    scheduled_minutes,
                    taught_minutes,
                    teacher_note or None,
                    ts_id,
                ),
            )
        else:
            created = True
            ts_id, _ = execute_stmt(
                conn,
                """INSERT INTO teacher_timesheets
                   (schedule_id, teacher_id, assignment_role, check_in_at, check_out_at,
                    scheduled_minutes, taught_minutes, status, teacher_note)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, 'submitted', %s)""",
                (
                    schedule_id,
                    effective_teacher_id,
                    assignment_role,
                    check_in_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    check_out_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    scheduled_minutes,
                    taught_minutes,
                    teacher_note or None,
                ),
            )

        record_audit_log_strict(
            conn,
            user,
            "SUBMIT_TEACHER_TIMESHEET",
            "teacher_timesheets",
            ts_id,
            f"Ghi giờ thực dạy buổi {sch['schedule_code']} (GV #{effective_teacher_id}, {assignment_role}): {taught_minutes} phút.",
        )

    fresh = query_one(conn, _TIMESHEET_SELECT_SQL + " WHERE tt.id = %s LIMIT 1", (ts_id,))
    assert fresh is not None
    formatted = _format_timesheet(fresh)
    return success_response(
        {"id": ts_id, "timesheet": formatted},
        "Đã ghi nhận giờ vào/ra và gửi Giáo vụ đối chiếu duyệt công.",
        201 if created else 200,
    )


@router.post("/teacher-timesheets/{timesheet_id}/decision")
async def decide_teacher_timesheet(
    timesheet_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = require_auth(conn, request)
    require_roles(actor, ("admin", "staff"))

    decision = str(body.get("decision") or "").strip().lower()
    if decision not in {"approved", "rejected"}:
        raise ApiError(
            "VALIDATION_ERROR",
            "Quyết định duyệt công chỉ chấp nhận 'approved' hoặc 'rejected'.",
            400,
        )

    review_note = str(body.get("reviewNote") or body.get("note") or "").strip()[:255]
    if decision == "rejected" and len(review_note) < 5:
        raise ApiError(
            "VALIDATION_ERROR",
            "Khi từ chối bản chấm công, vui lòng nhập lý do (tối thiểu 5 ký tự).",
            400,
        )

    override_minutes: int | None = None
    if body.get("approvedMinutes") is not None:
        parsed_min = parse_strict_int(body.get("approvedMinutes"))
        if parsed_min is None or parsed_min < _MIN_SESSION_MINUTES or parsed_min > _MAX_SESSION_MINUTES:
            raise ApiError(
                "VALIDATION_ERROR",
                f"Số phút duyệt phải là số nguyên từ {_MIN_SESSION_MINUTES} đến {_MAX_SESSION_MINUTES} phút.",
                400,
            )
        override_minutes = parsed_min

    with transaction(conn):
        ts = query_one(
            conn,
            "SELECT * FROM teacher_timesheets WHERE id = %s FOR UPDATE",
            (timesheet_id,),
        )
        if ts is None:
            raise ApiError("TIMESHEET_NOT_FOUND", "Không tìm thấy bản chấm công.", 404)

        current_status = str(ts["status"])
        if current_status == "approved":
            raise ApiError(
                "TIMESHEET_ALREADY_APPROVED",
                "Bản chấm công này đã được duyệt trước đó (không duyệt lại hoặc cộng trùng giờ dạy).",
                409,
            )
        if current_status != "submitted":
            raise ApiError(
                "TIMESHEET_NOT_SUBMITTED",
                f"Bản chấm công hiện ở trạng thái '{current_status}', không thể duyệt.",
                409,
            )

        sch = query_one(
            conn,
            """SELECT s.id, s.schedule_code, s.session_status,
                      COALESCE(sa.teacher_id, c.teacher_id) AS effective_teacher_id
               FROM schedules s
               JOIN classes c ON c.id = s.class_id
               LEFT JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
               WHERE s.id = %s FOR UPDATE""",
            (int(ts["schedule_id"]),),
        )
        if sch is None:
            raise ApiError("NOT_FOUND", "Không tìm thấy buổi học tương ứng.", 404)

        if decision == "approved":
            # Rule 14: Cancelled/rescheduled session ALWAYS equals 0 minutes & cannot be approved
            if str(sch.get("session_status") or "") in {"cancelled", "rescheduled"}:
                raise ApiError(
                    "SESSION_CANCELLED_ZERO_MINUTES",
                    "Buổi học đã hủy hoặc đã dời lịch nên giờ thực dạy bằng 0, không thể duyệt công.",
                    409,
                )
            # Rule 04 & Rule 14: Only effective teacher receives teaching hours
            if sch.get("effective_teacher_id") is None or int(sch["effective_teacher_id"]) != int(ts["teacher_id"]):
                raise ApiError(
                    "TEACHER_NOT_EFFECTIVE_FOR_SESSION",
                    "Giảng viên trên bản chấm công không phải là người thực dạy buổi học này.",
                    409,
                )
            # Rule 14: Must have KQ02 session_logs cross-checked before approval
            log_row = query_one(
                conn,
                "SELECT id FROM session_logs WHERE schedule_id = %s LIMIT 1",
                (int(ts["schedule_id"]),),
            )
            if log_row is None:
                raise ApiError(
                    "SESSION_LOG_REQUIRED",
                    "Chưa có sổ đầu bài (KQ02) cho buổi học này. Vui lòng yêu cầu giáo viên ghi nội dung buổi học trước khi duyệt công.",
                    409,
                )
            # Ensure no other approved timesheet already exists for the same schedule
            other_approved = query_one(
                conn,
                """SELECT id FROM teacher_timesheets
                   WHERE schedule_id = %s AND id <> %s AND status = 'approved'
                   LIMIT 1 FOR UPDATE""",
                (int(ts["schedule_id"]), timesheet_id),
            )
            if other_approved is not None:
                raise ApiError(
                    "SESSION_ALREADY_APPROVED_FOR_ANOTHER_TEACHER",
                    "Buổi học này đã được duyệt công trước đó, không thể duyệt trùng.",
                    409,
                )

            final_minutes = override_minutes if override_minutes is not None else int(ts["taught_minutes"])
            execute_stmt(
                conn,
                """UPDATE teacher_timesheets
                   SET status = 'approved',
                       taught_minutes = %s,
                       reviewed_by_user_id = %s,
                       reviewed_at = NOW(),
                       review_note = %s
                   WHERE id = %s""",
                (
                    final_minutes,
                    int(actor["id"]),
                    review_note or "Giáo vụ đã đối chiếu giờ vào/ra, sổ đầu bài và duyệt công.",
                    timesheet_id,
                ),
            )
            record_audit_log_strict(
                conn,
                actor,
                "APPROVE_TEACHER_TIMESHEET",
                "teacher_timesheets",
                timesheet_id,
                f"Duyệt công buổi {sch['schedule_code']} cho GV #{ts['teacher_id']} ({ts['assignment_role']}): {final_minutes} phút.",
            )
        else:
            execute_stmt(
                conn,
                """UPDATE teacher_timesheets
                   SET status = 'rejected',
                       reviewed_by_user_id = %s,
                       reviewed_at = NOW(),
                       review_note = %s
                   WHERE id = %s""",
                (int(actor["id"]), review_note, timesheet_id),
            )
            record_audit_log_strict(
                conn,
                actor,
                "REJECT_TEACHER_TIMESHEET",
                "teacher_timesheets",
                timesheet_id,
                f"Từ chối bản chấm công #{timesheet_id} buổi {sch['schedule_code']}: {review_note}",
            )

    fresh = query_one(conn, _TIMESHEET_SELECT_SQL + " WHERE tt.id = %s LIMIT 1", (timesheet_id,))
    assert fresh is not None
    formatted = _format_timesheet(fresh)
    return success_response(
        {"timesheet": formatted},
        "Đã duyệt giờ thực dạy thành công." if decision == "approved" else "Đã từ chối bản chấm công.",
    )
