from __future__ import annotations

import math
import sys
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.audit import record_audit_log, record_audit_log_strict
from app.core.auth import (
    assert_can_write_teacher_class,
    assert_can_write_teacher_session,
    is_valid_ymd_date,
    require_auth,
    require_roles,
    resolve_teacher_class_access,
)
from app.core.schedule_helpers import (
    create_class_session,
    enrich_schedule_row,
    evaluate_schedule_checkin_state,
    format_checkin_closed_message,
    get_app_timezone,
    parse_time_slot_bounds,
)
from app.db import (
    begin_tx,
    commit_tx,
    execute_stmt,
    get_db,
    in_transaction,
    query_all,
    query_one,
    rollback_tx,
    serialize_row,
    serialize_rows,
)
from app.responses import (
    ApiError,
    get_json_body,
    parse_strict_bool,
    parse_strict_int,
    success_response,
)

router = APIRouter(prefix="/teacher", tags=["teacher"])


def _require_teacher_view(
    request: Request, conn: Connection = Depends(get_db)
) -> dict[str, Any]:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff", "teacher"))
    return user


def _today_ymd() -> str:
    return datetime.now(get_app_timezone()).strftime("%Y-%m-%d")


def _parse_score(raw: Any, field_label: str) -> float | None:
    if raw is None or raw == "":
        return None
    if isinstance(raw, bool):
        raise ApiError(
            "VALIDATION_ERROR",
            f"{field_label} phải là số trong khoảng từ 0 đến 10.",
            400,
        )
    try:
        val = float(raw)
    except (TypeError, ValueError) as exc:
        raise ApiError(
            "VALIDATION_ERROR",
            f"{field_label} phải là số trong khoảng từ 0 đến 10.",
            400,
        ) from exc
    if not math.isfinite(val) or val < 0 or val > 10:
        raise ApiError(
            "VALIDATION_ERROR",
            f"{field_label} phải là số trong khoảng từ 0 đến 10.",
            400,
        )
    return round(val, 2)


@router.get("/classes")
def teacher_list_classes(
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = _require_teacher_view(request, conn)

    if user["role"] in {"admin", "staff"}:
        classes = serialize_rows(
            query_all(
                conn,
                """SELECT c.id, c.class_code AS classCode, co.title AS courseTitle, t.full_name AS teacherName,
                          c.campus, c.room, c.start_date AS startDate, c.end_date AS endDate, c.status,
                          %s AS accessScope,
                          (SELECT COUNT(*) FROM enrollments e WHERE e.class_id = c.id AND e.status IN ('confirmed', 'pending')) AS studentCount,
                          (SELECT COUNT(*) FROM enrollments e WHERE e.class_id = c.id AND e.status = 'confirmed') AS confirmedStudentCount
                   FROM classes c
                   JOIN courses co ON co.id = c.course_id
                   LEFT JOIN teachers t ON t.id = c.teacher_id
                   ORDER BY c.id ASC""",
                ("primary" if user["role"] == "admin" else "readonly",),
            )
        )
        return success_response(
            {"classes": classes, "canWrite": user["role"] == "admin"}
        )

    if user["teacherId"] is None:
        raise ApiError(
            "FORBIDDEN", "Tài khoản chưa liên kết hồ sơ giảng viên.", 403
        )

    classes = serialize_rows(
        query_all(
            conn,
            """SELECT c.id, c.class_code AS classCode, co.title AS courseTitle, t.full_name AS teacherName,
                      c.campus, c.room, c.start_date AS startDate, c.end_date AS endDate, c.status,
                      CASE WHEN c.teacher_id = %s THEN 'primary' ELSE 'substitute' END AS accessScope,
                      (SELECT COUNT(*) FROM enrollments e WHERE e.class_id = c.id AND e.status IN ('confirmed', 'pending')) AS studentCount,
                      (SELECT COUNT(*) FROM enrollments e WHERE e.class_id = c.id AND e.status = 'confirmed') AS confirmedStudentCount
               FROM classes c
               JOIN courses co ON co.id = c.course_id
               LEFT JOIN teachers t ON t.id = c.teacher_id
               WHERE c.teacher_id = %s
                  OR EXISTS (
                      SELECT 1 FROM schedules s
                      JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
                      WHERE s.class_id = c.id AND s.schedule_type = 'class_session' AND sa.teacher_id = %s
                  )
               ORDER BY c.id ASC""",
            (user["teacherId"], user["teacherId"], user["teacherId"]),
        )
    )
    return success_response({"classes": classes, "canWrite": True})


@router.get("/classes/{class_id}")
def teacher_class_detail(
    class_id: int,
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = _require_teacher_view(request, conn)
    raw_scope = resolve_teacher_class_access(conn, user, class_id)
    is_substitute_scope = raw_scope == "substitute"
    can_manage_grades = raw_scope in {"admin", "primary"}
    can_add_schedules = raw_scope in {"admin", "primary"}
    access_scope = "readonly" if raw_scope == "staff" else ("primary" if raw_scope == "admin" else raw_scope)

    class_info = serialize_row(
        query_one(
            conn,
            """SELECT c.id, c.class_code AS classCode, co.title AS courseTitle, t.full_name AS teacherName,
                      c.campus, c.room, c.start_date AS startDate, c.status
               FROM classes c
               JOIN courses co ON co.id = c.course_id
               LEFT JOIN teachers t ON t.id = c.teacher_id
               WHERE c.id = %s LIMIT 1""",
            (class_id,),
        )
    )

    sch_sql = """SELECT s.id, s.class_id AS classId, s.schedule_code AS scheduleCode, s.title,
                        s.event_date AS eventDate, s.time_slot AS timeSlot,
                        s.start_at AS startAt, s.end_at AS endAt, s.location,
                        s.session_status AS sessionStatus, s.checkin_open AS checkinOpen,
                        s.is_locked AS isLocked, s.summary,
                        c.teacher_id AS primaryTeacherId, pt.full_name AS primaryTeacherName,
                        COALESCE(sa.teacher_id, c.teacher_id) AS teacherId,
                        COALESCE(st.full_name, pt.full_name) AS teacherName,
                        sa.assignment_role AS assignmentRole,
                        (sa.assignment_role = 'substitute') AS isSubstitute,
                        s.makeup_for_schedule_id AS makeupForScheduleId,
                        prev.schedule_code AS makeupForScheduleCode,
                        nxt.id AS replacedByScheduleId,
                        nxt.schedule_code AS replacedByScheduleCode
                 FROM schedules s
                 JOIN classes c ON c.id = s.class_id
                 LEFT JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
                 LEFT JOIN teachers pt ON pt.id = c.teacher_id
                 LEFT JOIN teachers st ON st.id = sa.teacher_id
                 LEFT JOIN schedules prev ON prev.id = s.makeup_for_schedule_id
                 LEFT JOIN schedules nxt ON nxt.makeup_for_schedule_id = s.id
                 WHERE s.class_id = %s AND s.schedule_type = 'class_session'"""
    sch_params: list[Any] = [class_id]
    if is_substitute_scope:
        sch_sql += " AND sa.teacher_id = %s"
        sch_params.append(user["teacherId"])
    sch_sql += " ORDER BY COALESCE(s.start_at, CONCAT(s.event_date, ' 00:00:00')) ASC, s.id ASC"
    raw_schedules = query_all(conn, sch_sql, tuple(sch_params))

    schedules = []
    for r in raw_schedules:
        enriched = enrich_schedule_row(r)
        enriched["isSubstitute"] = bool(r.get("isSubstitute"))
        enriched["canManageSession"] = raw_scope == "admin" or (
            user["role"] == "teacher" and r.get("teacherId") == user["teacherId"]
        )
        schedules.append(enriched)

    if is_substitute_scope:
        students = serialize_rows(
            query_all(
                conn,
                """SELECT e.id AS enrollmentId, s.id AS studentId, s.student_code AS studentCode,
                          s.full_name AS fullName, s.phone, s.email,
                          NULL AS midtermScore, NULL AS finalScore,
                          NULL AS overallScore, NULL AS resultLabel
                   FROM enrollments e
                   JOIN students s ON s.id = e.student_id
                   WHERE e.class_id = %s AND e.status = 'confirmed'
                   ORDER BY s.student_code ASC""",
                (class_id,),
            )
        )
        allowed_ids = [int(s["id"]) for s in schedules]
        if allowed_ids:
            attendance = serialize_rows(
                query_all(
                    conn,
                    """SELECT a.id, a.schedule_id AS scheduleId, sch.title AS scheduleTitle, sch.time_slot AS timeSlot,
                              a.student_id AS studentId, s.student_code AS studentCode,
                              s.full_name AS fullName, a.session_date AS sessionDate, a.status,
                              a.marked_by_role AS markedByRole, a.checked_in_at AS checkedInAt, a.note
                       FROM attendance a
                       JOIN students s ON s.id = a.student_id
                       LEFT JOIN schedules sch ON sch.id = a.schedule_id
                       WHERE a.class_id = %s AND a.schedule_id IN %s
                       ORDER BY a.session_date DESC, a.id DESC""",
                    (class_id, tuple(allowed_ids)),
                )
            )
        else:
            attendance = []
    else:
        students = serialize_rows(
            query_all(
                conn,
                """SELECT e.id AS enrollmentId, s.id AS studentId, s.student_code AS studentCode,
                          s.full_name AS fullName, s.phone, s.email,
                          g.midterm_score AS midtermScore, g.final_score AS finalScore,
                          g.overall_score AS overallScore, g.result_label AS resultLabel
                   FROM enrollments e
                   JOIN students s ON s.id = e.student_id
                   LEFT JOIN grades g ON g.enrollment_id = e.id
                   WHERE e.class_id = %s AND e.status = 'confirmed'
                   ORDER BY s.student_code ASC""",
                (class_id,),
            )
        )
        attendance = serialize_rows(
            query_all(
                conn,
                """SELECT a.id, a.schedule_id AS scheduleId, sch.title AS scheduleTitle, sch.time_slot AS timeSlot,
                          a.student_id AS studentId, s.student_code AS studentCode,
                          s.full_name AS fullName, a.session_date AS sessionDate, a.status,
                          a.marked_by_role AS markedByRole, a.checked_in_at AS checkedInAt, a.note
                   FROM attendance a
                   JOIN students s ON s.id = a.student_id
                   LEFT JOIN schedules sch ON sch.id = a.schedule_id
                   WHERE a.class_id = %s
                   ORDER BY a.session_date DESC, a.id DESC""",
                (class_id,),
            )
        )

    return success_response(
        {
            "classInfo": class_info,
            "schedules": schedules,
            "students": students,
            "attendance": attendance,
            "canWrite": user["role"] != "staff",
            "accessScope": access_scope,
            "canManageGrades": can_manage_grades,
            "canAddSchedules": can_add_schedules,
        }
    )


@router.post("/classes/{class_id}/schedules")
def teacher_create_schedule(
    class_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = _require_teacher_view(request, conn)
    require_roles(user, ("admin", "teacher"))
    assert_can_write_teacher_class(conn, user, class_id)

    title = str(body.get("title") or "").strip()
    event_date = str(body.get("eventDate") or _today_ymd()).strip()
    time_slot = str(body.get("timeSlot") or "18:30 - 20:30").strip()
    location = str(body.get("location") or "Phòng học lớp").strip()
    checkin = parse_strict_bool(body.get("checkinOpen", False))
    if checkin is None:
        raise ApiError(
            "VALIDATION_ERROR", "Trạng thái mở cổng điểm danh không hợp lệ.", 400
        )
    checkin_open = int(checkin)

    if title == "":
        raise ApiError("VALIDATION_ERROR", "Vui lòng nhập nội dung buổi học.", 400)
    if not is_valid_ymd_date(event_date):
        raise ApiError(
            "VALIDATION_ERROR", "Ngày học phải theo định dạng YYYY-MM-DD.", 400
        )

    bounds = parse_time_slot_bounds(event_date, time_slot)
    if bounds is None:
        raise ApiError(
            "VALIDATION_ERROR",
            "Ca học phải đúng định dạng HH:MM - HH:MM (giờ kết thúc sau giờ bắt đầu).",
            400,
        )

    if checkin_open == 1:
        eval_state = evaluate_schedule_checkin_state(
            {
                "start_at": bounds["startAt"],
                "end_at": bounds["endAt"],
                "session_status": "scheduled",
                "is_locked": 0,
                "checkin_open": 1,
            }
        )
        if not eval_state["canTeacherOpenCheckin"]:
            raise ApiError(
                "CHECKIN_OUTSIDE_WINDOW",
                "Không thể mở cổng tự điểm danh ngay cho buổi học chưa tới giờ hoặc đã kết thúc.",
                400,
            )

    new_id, code = create_class_session(
        conn, user, class_id, title, event_date, bounds, location,
        from_teacher=True, checkin_open=checkin_open,
    )

    return success_response(
        {"id": new_id, "scheduleCode": code}, "Đã thêm lịch học cho lớp.", 201
    )


@router.patch("/schedules/{schedule_id}/checkin-toggle")
def teacher_toggle_checkin(
    schedule_id: int,
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = _require_teacher_view(request, conn)
    require_roles(user, ("admin", "teacher"))

    begin_tx(conn)
    try:
        sch = query_one(
            conn,
            """SELECT id, class_id, schedule_type, title, event_date, time_slot, start_at, end_at,
                      session_status, is_locked, checkin_open
               FROM schedules WHERE id = %s LIMIT 1 FOR UPDATE""",
            (schedule_id,),
        )
        if (
            sch is None
            or sch["class_id"] is None
            or sch["schedule_type"] != "class_session"
        ):
            rollback_tx(conn)
            raise ApiError("NOT_FOUND", "Không tìm thấy buổi học.", 404)

        assert_can_write_teacher_session(conn, user, schedule_id)

        next_open = 0 if bool(sch["checkin_open"]) else 1
        if next_open == 1:
            eval_state = evaluate_schedule_checkin_state(sch)
            if eval_state["sessionStatus"] in {"cancelled", "rescheduled", "completed"}:
                rollback_tx(conn)
                raise ApiError(
                    "SESSION_NOT_ACTIVE",
                    format_checkin_closed_message(eval_state["checkinClosedReason"]),
                    400,
                )
            if eval_state["isLocked"]:
                rollback_tx(conn)
                raise ApiError(
                    "SESSION_LOCKED",
                    "Buổi học đã bị khóa, không thể mở cổng tự điểm danh.",
                    403,
                )
            if not eval_state["canTeacherOpenCheckin"]:
                rollback_tx(conn)
                raise ApiError(
                    "CHECKIN_OUTSIDE_WINDOW",
                    "Chỉ được mở cổng tự điểm danh trong khung giờ diễn ra buổi học (không mở cho buổi quá hạn hoặc quá xa trong tương lai).",
                    400,
                )

        execute_stmt(
            conn,
            "UPDATE schedules SET checkin_open = %s WHERE id = %s",
            (next_open, schedule_id),
        )

        sch["checkin_open"] = next_open
        updated_eval = evaluate_schedule_checkin_state(sch)

        record_audit_log_strict(
            conn,
            user,
            "TOGGLE_CHECKIN",
            "schedules",
            schedule_id,
            f"{'Mở' if next_open == 1 else 'Đóng'} cổng điểm danh buổi \"{sch['title']}\"",
        )

        commit_tx(conn)
    except ApiError:
        if in_transaction(conn):
            rollback_tx(conn)
        raise
    except Exception as exc:
        if in_transaction(conn):
            rollback_tx(conn)
        print(f"[IFBBPRO toggle_checkin] {exc}", file=sys.stderr)
        raise ApiError("SERVER_ERROR", "Không thể cập nhật cổng điểm danh.", 500) from exc

    return success_response(
        {
            "scheduleId": schedule_id,
            "checkinOpen": bool(next_open),
            "effectiveCheckinOpen": updated_eval["effectiveCheckinOpen"],
            "checkinClosedReason": updated_eval["checkinClosedReason"],
        },
        (
            "Đã mở cổng tự điểm danh cho học viên."
            if next_open == 1
            else "Đã đóng cổng tự điểm danh."
        ),
    )


@router.post("/classes/{class_id}/attendance")
def teacher_mark_attendance(
    class_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = _require_teacher_view(request, conn)
    require_roles(user, ("admin", "teacher"))
    resolve_teacher_class_access(conn, user, class_id)

    student_id = parse_strict_int(body.get("studentId")) or 0
    schedule_id = parse_strict_int(body.get("scheduleId")) or 0
    requested_date = str(body.get("sessionDate") or "").strip()
    status = str(body.get("status") or "present")
    note = str(body.get("note") or "").strip()
    override_reason = str(body.get("overrideReason") or "").strip()

    if (
        schedule_id <= 0
        or student_id <= 0
        or status not in {"present", "late", "absent_excused", "absent_unexcused"}
    ):
        raise ApiError(
            "VALIDATION_ERROR",
            "Vui lòng chọn buổi học, học viên và trạng thái điểm danh hợp lệ.",
            400,
        )
    if requested_date != "" and not is_valid_ymd_date(requested_date):
        raise ApiError(
            "VALIDATION_ERROR", "Ngày điểm danh phải theo định dạng YYYY-MM-DD.", 400
        )

    begin_tx(conn)
    try:
        # Monotonic lock order: schedules -> enrollments -> attendance -> audit_logs
        sch = query_one(
            conn,
            """SELECT id, class_id, title, event_date, time_slot, start_at, end_at,
                      session_status, is_locked, checkin_open
               FROM schedules
               WHERE id = %s AND class_id = %s AND schedule_type = 'class_session'
               LIMIT 1
               FOR UPDATE""",
            (schedule_id, class_id),
        )
        if sch is None:
            rollback_tx(conn)
            raise ApiError(
                "SESSION_NOT_IN_CLASS", "Buổi học không thuộc lớp đang thao tác.", 403
            )

        assert_can_write_teacher_session(conn, user, schedule_id, expected_class_id=class_id)

        raw_event_date = sch["event_date"]
        actual_date = (
            raw_event_date.strftime("%Y-%m-%d")
            if hasattr(raw_event_date, "strftime")
            else str(raw_event_date)
        )
        if requested_date != "" and requested_date != actual_date:
            rollback_tx(conn)
            raise ApiError(
                "SESSION_DATE_MISMATCH",
                f"Ngày điểm danh ({requested_date}) không khớp với ngày thực tế của buổi học ({actual_date}).",
                400,
            )

        eval_state = evaluate_schedule_checkin_state(sch)
        if eval_state["sessionStatus"] in {"cancelled", "rescheduled"}:
            rollback_tx(conn)
            raise ApiError(
                "SESSION_NOT_ACTIVE",
                format_checkin_closed_message(eval_state["checkinClosedReason"]),
                400,
            )

        needs_override = eval_state["isLocked"] or not eval_state["canTeacherMarkAttendance"]
        if needs_override:
            if user["role"] != "admin":
                rollback_tx(conn)
                if eval_state["isLocked"]:
                    raise ApiError(
                        "SESSION_LOCKED",
                        "Buổi học đã bị khóa, giáo viên không thể chỉnh sửa điểm danh.",
                        403,
                    )
                raise ApiError(
                    "ATTENDANCE_TOO_EARLY",
                    "Chưa đến thời gian cho phép điểm danh cho buổi học này.",
                    400,
                )
            if override_reason == "":
                rollback_tx(conn)
                raise ApiError(
                    "OVERRIDE_REASON_REQUIRED",
                    "Admin thao tác điểm danh ngoại lệ (buổi đã khóa hoặc chưa tới giờ) bắt buộc nhập lý do.",
                    400,
                )

        enr = query_one(
            conn,
            "SELECT id FROM enrollments WHERE class_id = %s AND student_id = %s AND status = 'confirmed' LIMIT 1",
            (class_id, student_id),
        )
        if enr is None:
            rollback_tx(conn)
            raise ApiError("FORBIDDEN", "Học viên này không thuộc lớp đang thao tác.", 403)

        actor_role = "admin" if user["role"] == "admin" else "teacher"
        final_note = (
            note
            if note != ""
            else (f"Ngoại lệ Admin: {override_reason}" if needs_override else None)
        )

        execute_stmt(
            conn,
            """INSERT INTO attendance
               (class_id, schedule_id, student_id, session_date, status, marked_by_role, checked_in_at, note)
               VALUES (%s, %s, %s, %s, %s, %s, NOW(), %s)
               ON DUPLICATE KEY UPDATE
                 class_id = VALUES(class_id),
                 session_date = VALUES(session_date),
                 status = VALUES(status),
                 marked_by_role = VALUES(marked_by_role),
                 checked_in_at = NOW(),
                 note = VALUES(note)""",
            (class_id, schedule_id, student_id, actual_date, status, actor_role, final_note),
        )

        record_audit_log_strict(
            conn,
            user,
            "ADMIN_ATTENDANCE_OVERRIDE" if needs_override else "MARK_ATTENDANCE",
            "attendance",
            student_id,
            (
                f"Ngoại lệ Admin điểm danh HV #{student_id} buổi #{schedule_id} ({actual_date}) -> {status}. Lý do: {override_reason}"
                if needs_override
                else f"Chấm điểm danh HV #{student_id} lớp #{class_id} buổi #{schedule_id} ({actual_date}) -> {status}"
            ),
        )

        commit_tx(conn)
    except ApiError:
        if in_transaction(conn):
            rollback_tx(conn)
        raise
    except Exception as exc:
        if in_transaction(conn):
            rollback_tx(conn)
        print(f"[IFBBPRO teacher_attendance] {exc}", file=sys.stderr)
        raise ApiError("SERVER_ERROR", "Không thể lưu điểm danh.", 500) from exc

    return success_response(
        {
            "classId": class_id,
            "scheduleId": schedule_id,
            "studentId": student_id,
            "sessionDate": actual_date,
            "status": status,
        },
        "Đã cập nhật điểm danh.",
    )


@router.post("/classes/{class_id}/grades")
def teacher_save_grade(
    class_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = _require_teacher_view(request, conn)
    require_roles(user, ("admin", "teacher"))
    assert_can_write_teacher_class(conn, user, class_id)

    enrollment_id = parse_strict_int(body.get("enrollmentId")) or 0
    midterm = _parse_score(body.get("midtermScore", ""), "Điểm giữa kỳ")
    final = _parse_score(body.get("finalScore", ""), "Điểm cuối kỳ")
    result_label = str(body.get("resultLabel") or "Đang học").strip()
    if len(result_label) > 32:
        raise ApiError("VALIDATION_ERROR", "Kết quả học tập tối đa 32 ký tự.", 400)

    enr = query_one(
        conn,
        "SELECT id FROM enrollments WHERE id = %s AND class_id = %s AND status = 'confirmed' LIMIT 1",
        (enrollment_id, class_id),
    )
    if enr is None:
        raise ApiError(
            "FORBIDDEN", "Bản ghi ghi danh không thuộc lớp đang thao tác.", 403
        )

    overall: float | None = None
    if midterm is not None and final is not None:
        overall = round(midterm * 0.4 + final * 0.6, 2)
    elif midterm is not None:
        overall = midterm
    elif final is not None:
        overall = final

    execute_stmt(
        conn,
        """INSERT INTO grades (enrollment_id, midterm_score, final_score, overall_score, result_label)
           VALUES (%s, %s, %s, %s, %s)
           ON DUPLICATE KEY UPDATE
             midterm_score = VALUES(midterm_score),
             final_score = VALUES(final_score),
             overall_score = VALUES(overall_score),
             result_label = VALUES(result_label)""",
        (enrollment_id, midterm, final, overall, result_label),
    )

    record_audit_log(
        conn,
        user,
        "SAVE_GRADE",
        "grades",
        enrollment_id,
        f"Cập nhật điểm ghi danh #{enrollment_id} lớp #{class_id} (tổng kết: {overall if overall is not None else 'chưa có'})",
    )

    return success_response(
        {"enrollmentId": enrollment_id, "overallScore": overall},
        "Đã lưu điểm số học viên.",
    )
