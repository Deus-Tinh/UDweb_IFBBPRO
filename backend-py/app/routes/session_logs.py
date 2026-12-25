"""KQ02: Nội dung buổi học (sổ đầu bài) và giới hạn thời gian chỉnh sửa."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.core.auth import (
    assert_can_write_teacher_session,
    require_auth,
    require_roles,
    resolve_teacher_class_access,
)
from app.db import (
    execute_stmt,
    get_db,
    query_all,
    query_one,
    serialize_row,
    transaction,
)
from app.responses import ApiError, get_json_body, parse_strict_int, success_response

router = APIRouter(tags=["session-logs"])

MIN_EDIT_WINDOW_HOURS = 1
MAX_EDIT_WINDOW_HOURS = 720


def _assert_student_confirmed_in_class(
    conn: Connection, user: dict[str, Any], class_id: int
) -> None:
    student_id = user.get("studentId")
    if student_id is None:
        raise ApiError(
            "PROFILE_NOT_LINKED",
            "Tài khoản học viên chưa liên kết hồ sơ học tập.",
            403,
        )
    enr = query_one(
        conn,
        """SELECT id FROM enrollments
           WHERE student_id = %s AND class_id = %s AND status = 'confirmed'
           LIMIT 1""",
        (student_id, class_id),
    )
    if enr is None:
        raise ApiError(
            "CLASS_ACCESS_DENIED",
            "Học viên chỉ được xem nội dung buổi học của các lớp đã xác nhận ghi danh.",
            403,
        )


def _format_session_log_item(
    row: dict[str, Any],
    *,
    user: dict[str, Any],
    include_internal: bool,
) -> dict[str, Any]:
    data = serialize_row(row) or {}
    role = str(user["role"])
    session_status = str(data.get("sessionStatus") or "scheduled")
    is_locked = bool(data.get("isLocked"))
    is_edit_expired = bool(data.get("isEditExpired"))
    is_not_started = bool(data.get("isNotStarted"))
    effective_teacher_id = data.get("effectiveTeacherId")
    edit_window_hours = int(data.get("editWindowHours") or 48)

    can_edit = False
    edit_blocked_reason: str | None = None
    requires_override_reason = False

    if role == "student":
        can_edit = False
        edit_blocked_reason = "Học viên chỉ có quyền xem nội dung buổi học và bài tập."
    elif session_status in {"cancelled", "rescheduled"}:
        can_edit = False
        edit_blocked_reason = "Buổi học đã hủy hoặc đã dời lịch nên không thể ghi nội dung buổi học."
    elif role == "teacher":
        if user.get("teacherId") != effective_teacher_id:
            can_edit = False
            edit_blocked_reason = "Chỉ giáo viên trực tiếp đứng lớp buổi học này mới được cập nhật."
        elif is_locked:
            can_edit = False
            edit_blocked_reason = "Buổi học đã bị khóa; giáo viên không thể chỉnh sửa."
        elif is_not_started:
            can_edit = False
            edit_blocked_reason = "Chưa đến giờ bắt đầu buổi học."
        elif is_edit_expired:
            can_edit = False
            edit_blocked_reason = (
                f"Đã quá hạn chỉnh sửa ({edit_window_hours} giờ sau khi kết thúc buổi học)."
            )
        else:
            can_edit = True
    elif role == "staff":
        if is_locked:
            can_edit = False
            edit_blocked_reason = "Buổi học đã khóa; chỉ Quản trị viên có quyền mở hoặc sửa ngoại lệ."
        else:
            can_edit = True
            requires_override_reason = is_edit_expired
            if is_edit_expired:
                edit_blocked_reason = "Đã quá hạn sửa chuẩn; Giáo vụ cần nhập lý do ngoại lệ."
    elif role == "admin":
        can_edit = True
        requires_override_reason = is_locked or is_edit_expired
        if is_locked:
            edit_blocked_reason = "Buổi học đã khóa; Quản trị viên cần nhập lý do ngoại lệ."
        elif is_edit_expired:
            edit_blocked_reason = "Đã quá hạn sửa chuẩn; Quản trị viên cần nhập lý do ngoại lệ."

    log_payload: dict[str, Any] | None = None
    if data.get("logId") is not None:
        log_payload = {
            "id": int(data["logId"]),
            "scheduleId": int(data["scheduleId"]),
            "teacherId": data.get("logTeacherId"),
            "teacherName": data.get("logTeacherName"),
            "lessonTopic": data.get("lessonTopic") or "",
            "lessonSummary": data.get("lessonSummary") or "",
            "homework": data.get("homework") or "",
            "editDeadlineAt": data.get("storedEditDeadlineAt") or data.get("editDeadlineAt"),
            "submittedByName": data.get("submittedByName"),
            "updatedByName": data.get("updatedByName"),
            "createdAt": data.get("logCreatedAt"),
            "updatedAt": data.get("logUpdatedAt"),
        }
        if include_internal:
            log_payload["teacherNotes"] = data.get("teacherNotes") or ""
            log_payload["overrideReason"] = data.get("overrideReason") or None

    return {
        "scheduleId": int(data["scheduleId"]),
        "classId": int(data["classId"]),
        "scheduleCode": data.get("scheduleCode"),
        "title": data.get("title"),
        "eventDate": data.get("eventDate"),
        "timeSlot": data.get("timeSlot"),
        "startAt": data.get("startAt"),
        "endAt": data.get("endAt"),
        "location": data.get("location"),
        "sessionStatus": session_status,
        "isLocked": is_locked,
        "effectiveTeacherId": effective_teacher_id,
        "effectiveTeacherName": data.get("effectiveTeacherName"),
        "isSubstitute": bool(data.get("isSubstitute")),
        "editWindowHours": edit_window_hours,
        "editDeadlineAt": data.get("editDeadlineAt"),
        "isEditExpired": is_edit_expired,
        "isNotStarted": is_not_started,
        "canEdit": can_edit,
        "requiresOverrideReason": requires_override_reason,
        "editBlockedReason": edit_blocked_reason,
        "log": log_payload,
    }


_SESSION_LOG_SELECT_SQL = """
SELECT
  s.id AS scheduleId,
  s.class_id AS classId,
  s.schedule_code AS scheduleCode,
  s.title,
  s.event_date AS eventDate,
  s.time_slot AS timeSlot,
  s.start_at AS startAt,
  s.end_at AS endAt,
  s.location,
  s.session_status AS sessionStatus,
  s.is_locked AS isLocked,
  COALESCE(sa.teacher_id, c.teacher_id) AS effectiveTeacherId,
  COALESCE(st.full_name, pt.full_name) AS effectiveTeacherName,
  (sa.assignment_role = 'substitute') AS isSubstitute,
  co.session_log_edit_hours AS editWindowHours,
  DATE_ADD(
    COALESCE(s.end_at, TIMESTAMP(s.event_date, '23:59:59')),
    INTERVAL co.session_log_edit_hours HOUR
  ) AS editDeadlineAt,
  (
    NOW() > DATE_ADD(
      COALESCE(s.end_at, TIMESTAMP(s.event_date, '23:59:59')),
      INTERVAL co.session_log_edit_hours HOUR
    )
  ) AS isEditExpired,
  (
    COALESCE(s.start_at, TIMESTAMP(s.event_date, '00:00:00')) > NOW()
  ) AS isNotStarted,
  sl.id AS logId,
  sl.teacher_id AS logTeacherId,
  lt.full_name AS logTeacherName,
  sl.lesson_topic AS lessonTopic,
  sl.lesson_summary AS lessonSummary,
  sl.homework,
  sl.teacher_notes AS teacherNotes,
  sl.edit_deadline_at AS storedEditDeadlineAt,
  sl.override_reason AS overrideReason,
  sub_u.full_name AS submittedByName,
  upd_u.full_name AS updatedByName,
  sl.created_at AS logCreatedAt,
  sl.updated_at AS logUpdatedAt
FROM schedules s
JOIN classes c ON c.id = s.class_id
JOIN courses co ON co.id = c.course_id
LEFT JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
LEFT JOIN teachers pt ON pt.id = c.teacher_id
LEFT JOIN teachers st ON st.id = sa.teacher_id
LEFT JOIN session_logs sl ON sl.schedule_id = s.id
LEFT JOIN teachers lt ON lt.id = sl.teacher_id
LEFT JOIN users sub_u ON sub_u.id = sl.submitted_by_user_id
LEFT JOIN users upd_u ON upd_u.id = sl.updated_by_user_id
"""


@router.get("/classes/{class_id}/session-logs")
def list_class_session_logs(
    class_id: int,
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    role = str(user["role"])

    cls_row = query_one(
        conn,
        """SELECT c.id, c.class_code AS classCode, c.course_id AS courseId,
                  co.course_code AS courseCode, co.title AS courseTitle,
                  co.session_log_edit_hours AS sessionLogEditHours
           FROM classes c
           JOIN courses co ON co.id = c.course_id
           WHERE c.id = %s LIMIT 1""",
        (class_id,),
    )
    if cls_row is None:
        raise ApiError("NOT_FOUND", "Không tìm thấy lớp học.", 404)

    is_substitute_scope = False
    if role == "student":
        _assert_student_confirmed_in_class(conn, user, class_id)
    else:
        raw_scope = resolve_teacher_class_access(conn, user, class_id)
        is_substitute_scope = raw_scope == "substitute"

    sql = (
        _SESSION_LOG_SELECT_SQL
        + " WHERE s.class_id = %s AND s.schedule_type = 'class_session'"
    )
    params: list[Any] = [class_id]
    if is_substitute_scope:
        sql += " AND sa.teacher_id = %s"
        params.append(user["teacherId"])
    sql += " ORDER BY COALESCE(s.start_at, TIMESTAMP(s.event_date, '00:00:00')) ASC, s.id ASC"

    rows = query_all(conn, sql, tuple(params))
    include_internal = role in {"admin", "staff", "teacher"}
    items = [
        _format_session_log_item(row, user=user, include_internal=include_internal)
        for row in rows
    ]

    active_items = [
        item for item in items if item["sessionStatus"] not in {"cancelled", "rescheduled"}
    ]
    logged_count = sum(1 for item in active_items if item["log"] is not None)
    missing_count = sum(
        1
        for item in active_items
        if item["log"] is None and not item["isNotStarted"]
    )
    expired_count = sum(1 for item in active_items if item["isEditExpired"])

    return success_response(
        {
            "classInfo": serialize_row(cls_row),
            "items": items,
            "summary": {
                "totalSessions": len(items),
                "activeSessions": len(active_items),
                "loggedCount": logged_count,
                "missingCount": missing_count,
                "expiredCount": expired_count,
            },
            "canConfigurePolicy": role in {"admin", "staff"},
        }
    )


@router.get("/schedules/{schedule_id}/session-log")
def get_schedule_session_log(
    schedule_id: int,
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    role = str(user["role"])

    row = query_one(
        conn,
        _SESSION_LOG_SELECT_SQL
        + " WHERE s.id = %s AND s.schedule_type = 'class_session' LIMIT 1",
        (schedule_id,),
    )
    if row is None or row.get("classId") is None:
        raise ApiError("NOT_FOUND", "Không tìm thấy buổi học.", 404)

    class_id = int(row["classId"])
    if role == "student":
        _assert_student_confirmed_in_class(conn, user, class_id)
    elif role == "teacher":
        scope = resolve_teacher_class_access(conn, user, class_id)
        if scope == "substitute" and row.get("effectiveTeacherId") != user.get("teacherId"):
            raise ApiError(
                "SESSION_ACCESS_DENIED",
                "Giáo viên dạy thay chỉ được xem nội dung của buổi học được phân công.",
                403,
            )

    item = _format_session_log_item(
        row, user=user, include_internal=(role in {"admin", "staff", "teacher"})
    )
    return success_response({"session": item})


@router.put("/schedules/{schedule_id}/session-log")
async def upsert_schedule_session_log(
    schedule_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff", "teacher"))
    role = str(user["role"])

    lesson_topic = str(body.get("lessonTopic") or "").strip()
    lesson_summary = str(body.get("lessonSummary") or "").strip()
    homework = str(body.get("homework") or "").strip()
    teacher_notes = str(body.get("teacherNotes") or "").strip()
    override_reason = str(body.get("overrideReason") or "").strip()[:255]

    if len(lesson_topic) < 3 or len(lesson_topic) > 180:
        raise ApiError(
            "VALIDATION_ERROR",
            "Chủ đề bài dạy phải từ 3 đến 180 ký tự.",
            400,
        )
    if len(lesson_summary) < 5 or len(lesson_summary) > 4000:
        raise ApiError(
            "VALIDATION_ERROR",
            "Nội dung buổi học phải từ 5 đến 4.000 ký tự.",
            400,
        )
    if len(homework) > 2000:
        raise ApiError(
            "VALIDATION_ERROR",
            "Bài tập về nhà tối đa 2.000 ký tự.",
            400,
        )
    if len(teacher_notes) > 2000:
        raise ApiError(
            "VALIDATION_ERROR",
            "Ghi chú giáo viên tối đa 2.000 ký tự.",
            400,
        )

    if role == "teacher":
        assert_can_write_teacher_session(conn, user, schedule_id)

    created = False
    with transaction(conn):
        sch = query_one(
            conn,
            """SELECT s.id, s.class_id, s.schedule_code, s.event_date,
                      s.start_at, s.end_at, s.session_status, s.is_locked,
                      COALESCE(sa.teacher_id, c.teacher_id) AS effective_teacher_id,
                      co.session_log_edit_hours AS edit_window_hours,
                      DATE_ADD(
                        COALESCE(s.end_at, TIMESTAMP(s.event_date, '23:59:59')),
                        INTERVAL co.session_log_edit_hours HOUR
                      ) AS computed_deadline_at,
                      (
                        NOW() > DATE_ADD(
                          COALESCE(s.end_at, TIMESTAMP(s.event_date, '23:59:59')),
                          INTERVAL co.session_log_edit_hours HOUR
                        )
                      ) AS is_edit_expired,
                      (
                        COALESCE(s.start_at, TIMESTAMP(s.event_date, '00:00:00')) > NOW()
                      ) AS is_not_started
               FROM schedules s
               JOIN classes c ON c.id = s.class_id
               JOIN courses co ON co.id = c.course_id
               LEFT JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
               WHERE s.id = %s AND s.schedule_type = 'class_session'
               FOR UPDATE""",
            (schedule_id,),
        )
        if sch is None:
            raise ApiError("NOT_FOUND", "Không tìm thấy buổi học.", 404)

        session_status = str(sch.get("session_status") or "scheduled")
        if session_status in {"cancelled", "rescheduled"}:
            raise ApiError(
                "SESSION_NOT_ACTIVE",
                "Không thể ghi nội dung cho buổi học đã hủy hoặc đã dời lịch.",
                400,
            )

        is_locked = bool(sch.get("is_locked"))
        is_edit_expired = bool(sch.get("is_edit_expired"))
        is_not_started = bool(sch.get("is_not_started"))
        edit_window_hours = int(sch.get("edit_window_hours") or 48)
        is_override = False

        if is_locked:
            if role != "admin":
                raise ApiError(
                    "SESSION_LOCKED",
                    "Buổi học đã khóa; chỉ Quản trị viên mới được phép cập nhật ngoại lệ.",
                    403,
                )
            if len(override_reason) < 5:
                raise ApiError(
                    "OVERRIDE_REASON_REQUIRED",
                    "Buổi học đã khóa; Quản trị viên bắt buộc nhập lý do ngoại lệ (tối thiểu 5 ký tự).",
                    400,
                )
            is_override = True

        if role == "teacher" and is_not_started:
            raise ApiError(
                "SESSION_NOT_STARTED",
                "Chưa đến giờ bắt đầu buổi học, giáo viên chưa thể ghi nội dung buổi học.",
                400,
            )

        if is_edit_expired:
            if role == "teacher":
                raise ApiError(
                    "SESSION_LOG_EDIT_EXPIRED",
                    f"Đã quá hạn chỉnh sửa nội dung buổi học ({edit_window_hours} giờ sau khi kết thúc buổi học). Vui lòng liên hệ Giáo vụ hoặc Quản trị viên.",
                    409,
                )
            if len(override_reason) < 5:
                raise ApiError(
                    "OVERRIDE_REASON_REQUIRED",
                    f"Đã quá hạn chỉnh sửa ({edit_window_hours} giờ). Bắt buộc nhập lý do ngoại lệ (tối thiểu 5 ký tự).",
                    400,
                )
            is_override = True

        existing = query_one(
            conn,
            "SELECT id, submitted_by_user_id FROM session_logs WHERE schedule_id = %s FOR UPDATE",
            (schedule_id,),
        )
        effective_teacher_id = sch.get("effective_teacher_id")
        computed_deadline = sch["computed_deadline_at"]

        if existing is None:
            created = True
            log_id, _ = execute_stmt(
                conn,
                """INSERT INTO session_logs
                   (schedule_id, teacher_id, lesson_topic, lesson_summary, homework, teacher_notes,
                    edit_deadline_at, submitted_by_user_id, updated_by_user_id, override_reason)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (
                    schedule_id,
                    effective_teacher_id,
                    lesson_topic,
                    lesson_summary,
                    homework or None,
                    teacher_notes or None,
                    computed_deadline,
                    int(user["id"]),
                    int(user["id"]),
                    override_reason if is_override else None,
                ),
            )
            audit_action = "OVERRIDE_SESSION_LOG" if is_override else "CREATE_SESSION_LOG"
        else:
            log_id = int(existing["id"])
            execute_stmt(
                conn,
                """UPDATE session_logs
                   SET teacher_id = %s,
                       lesson_topic = %s,
                       lesson_summary = %s,
                       homework = %s,
                       teacher_notes = %s,
                       edit_deadline_at = %s,
                       updated_by_user_id = %s,
                       override_reason = %s
                   WHERE id = %s""",
                (
                    effective_teacher_id,
                    lesson_topic,
                    lesson_summary,
                    homework or None,
                    teacher_notes or None,
                    computed_deadline,
                    int(user["id"]),
                    override_reason if is_override else None,
                    log_id,
                ),
            )
            audit_action = "OVERRIDE_SESSION_LOG" if is_override else "UPDATE_SESSION_LOG"

        audit_detail = (
            f"{'Ngoại lệ ' if is_override else ''}Sổ buổi học {sch['schedule_code']}: {lesson_topic}"
            + (f" (Lý do: {override_reason})" if is_override else "")
        )
        record_audit_log_strict(
            conn,
            user,
            audit_action,
            "session_logs",
            log_id,
            audit_detail,
        )

    fresh_row = query_one(
        conn,
        _SESSION_LOG_SELECT_SQL + " WHERE s.id = %s LIMIT 1",
        (schedule_id,),
    )
    assert fresh_row is not None
    item = _format_session_log_item(fresh_row, user=user, include_internal=True)
    return success_response(
        {"session": item, "id": int(item["log"]["id"])},
        "Đã lưu nội dung buổi học." if created else "Đã cập nhật nội dung buổi học.",
        201 if created else 200,
    )


@router.patch("/staff/courses/{course_id}/session-log-policy")
async def update_course_session_log_policy(
    course_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = require_auth(conn, request)
    require_roles(actor, ("admin", "staff"))

    hours = parse_strict_int(body.get("sessionLogEditHours"))
    if hours is None or hours < MIN_EDIT_WINDOW_HOURS or hours > MAX_EDIT_WINDOW_HOURS:
        raise ApiError(
            "VALIDATION_ERROR",
            f"Hạn sửa sổ buổi học phải là số nguyên từ {MIN_EDIT_WINDOW_HOURS} đến {MAX_EDIT_WINDOW_HOURS} giờ.",
            400,
        )

    with transaction(conn):
        course = query_one(
            conn,
            "SELECT id, course_code, title, session_log_edit_hours FROM courses WHERE id = %s FOR UPDATE",
            (course_id,),
        )
        if course is None:
            raise ApiError("COURSE_NOT_FOUND", "Không tìm thấy khóa học.", 404)

        execute_stmt(
            conn,
            "UPDATE courses SET session_log_edit_hours = %s WHERE id = %s",
            (hours, course_id),
        )
        # Keep stored edit_deadline_at synchronized for existing session_logs of this course
        execute_stmt(
            conn,
            """UPDATE session_logs sl
               JOIN schedules s ON s.id = sl.schedule_id
               JOIN classes c ON c.id = s.class_id
               SET sl.edit_deadline_at = DATE_ADD(
                 COALESCE(s.end_at, TIMESTAMP(s.event_date, '23:59:59')),
                 INTERVAL %s HOUR
               )
               WHERE c.course_id = %s""",
            (hours, course_id),
        )
        record_audit_log_strict(
            conn,
            actor,
            "UPDATE_SESSION_LOG_POLICY",
            "courses",
            course_id,
            f"Cập nhật hạn sửa nội dung buổi học khóa {course['course_code']} thành {hours} giờ sau khi kết thúc buổi.",
        )

    return success_response(
        {
            "courseId": course_id,
            "courseCode": str(course["course_code"]),
            "sessionLogEditHours": hours,
        },
        f"Đã cập nhật hạn sửa nội dung buổi học thành {hours} giờ.",
    )
