from __future__ import annotations

import calendar as py_calendar
from datetime import date, datetime, timedelta
from typing import Any

from pymysql.connections import Connection

from app.core.auth import is_valid_ymd_date
from app.core.facilities import positive_int
from app.core.schedule_helpers import get_app_timezone
from app.db import query_all, serialize_rows
from app.responses import ApiError, parse_strict_int

_VALID_VIEWS = ("day", "week", "month", "term")
_VALID_STATUSES = (
    "all",
    "active",
    "scheduled",
    "ongoing",
    "completed",
    "cancelled",
    "rescheduled",
)


def _parse_ymd(raw: str | None, label: str) -> date:
    if not raw or not raw.isascii() or raw < "1000-01-01" or not is_valid_ymd_date(raw):
        raise ApiError("VALIDATION_ERROR", f"{label} phải đúng định dạng YYYY-MM-DD.")
    return date.fromisoformat(raw)


def _parse_optional_positive_int(raw: str | None, label: str) -> int | None:
    if raw is None or raw.strip() == "":
        return None
    val = parse_strict_int(raw)
    if val is None or val <= 0:
        raise ApiError("VALIDATION_ERROR", f"{label} không hợp lệ.")
    return positive_int(val, label)


def compute_period_bounds(view: str, anchor: date) -> tuple[date, date, str]:
    if view == "day":
        return anchor, anchor, f"Ngày {anchor:%d/%m/%Y}"
    if view == "week":
        start = anchor - timedelta(days=anchor.weekday())
        end = start + timedelta(days=6)
        return start, end, f"Tuần {start:%d/%m/%Y} – {end:%d/%m/%Y}"
    if view == "month":
        last_day = py_calendar.monthrange(anchor.year, anchor.month)[1]
        start = date(anchor.year, anchor.month, 1)
        end = date(anchor.year, anchor.month, last_day)
        return start, end, f"Tháng {anchor.month:02d}/{anchor.year}"
    if view == "term":
        quarter = (anchor.month - 1) // 3 + 1
        start_month = (quarter - 1) * 3 + 1
        end_month = start_month + 2
        last_day = py_calendar.monthrange(anchor.year, end_month)[1]
        start = date(anchor.year, start_month, 1)
        end = date(anchor.year, end_month, last_day)
        return start, end, f"Kỳ Q{quarter}/{anchor.year} ({start:%d/%m} – {end:%d/%m})"
    raise ApiError("VALIDATION_ERROR", "Chế độ xem thời khóa biểu không hợp lệ.")


def _build_options(
    conn: Connection, scope: str, user: dict[str, Any]
) -> dict[str, list[dict[str, Any]]]:
    if scope == "all":
        campuses = serialize_rows(
            query_all(
                conn,
                "SELECT id, campus_code AS campusCode, name FROM campuses ORDER BY campus_code",
            )
        )
        rooms = serialize_rows(
            query_all(
                conn,
                """SELECT r.id, r.campus_id AS campusId, r.room_code AS roomCode, cp.name AS campusName
                   FROM rooms r JOIN campuses cp ON cp.id = r.campus_id
                   ORDER BY cp.campus_code, r.room_code""",
            )
        )
        classes = serialize_rows(
            query_all(
                conn,
                """SELECT c.id, c.class_code AS classCode, co.title AS courseTitle, r.campus_id AS campusId
                   FROM classes c
                   JOIN courses co ON co.id = c.course_id
                   LEFT JOIN rooms r ON r.id = c.room_id
                   ORDER BY c.class_code""",
            )
        )
        teachers = serialize_rows(
            query_all(
                conn,
                """SELECT id, teacher_code AS teacherCode, full_name AS fullName
                   FROM teachers WHERE is_active = 1 ORDER BY teacher_code""",
            )
        )
        return {
            "campuses": campuses,
            "rooms": rooms,
            "classes": classes,
            "teachers": teachers,
        }

    if scope == "teacher":
        tid = int(user["teacherId"])
        classes = serialize_rows(
            query_all(
                conn,
                """SELECT DISTINCT c.id, c.class_code AS classCode, co.title AS courseTitle, r.campus_id AS campusId
                   FROM classes c
                   JOIN courses co ON co.id = c.course_id
                   LEFT JOIN rooms r ON r.id = c.room_id
                   WHERE c.teacher_id = %s
                      OR EXISTS (
                          SELECT 1 FROM schedules s
                          JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
                          WHERE s.class_id = c.id AND s.schedule_type = 'class_session' AND sa.teacher_id = %s
                      )
                   ORDER BY c.class_code""",
                (tid, tid),
            )
        )
        teachers = serialize_rows(
            query_all(
                conn,
                """SELECT id, teacher_code AS teacherCode, full_name AS fullName
                   FROM teachers WHERE id = %s""",
                (tid,),
            )
        )
    else:
        sid = int(user["studentId"])
        classes = serialize_rows(
            query_all(
                conn,
                """SELECT DISTINCT c.id, c.class_code AS classCode, co.title AS courseTitle, r.campus_id AS campusId
                   FROM enrollments e
                   JOIN classes c ON c.id = e.class_id
                   JOIN courses co ON co.id = c.course_id
                   LEFT JOIN rooms r ON r.id = c.room_id
                   WHERE e.student_id = %s AND e.status = 'confirmed'
                   ORDER BY c.class_code""",
                (sid,),
            )
        )
        teachers = []

    class_ids = tuple(int(c["id"]) for c in classes)
    if class_ids:
        rooms = serialize_rows(
            query_all(
                conn,
                """SELECT DISTINCT r.id, r.campus_id AS campusId, r.room_code AS roomCode, cp.name AS campusName
                   FROM classes c
                   LEFT JOIN schedules s ON s.class_id = c.id AND s.schedule_type = 'class_session'
                   JOIN rooms r ON r.id = COALESCE(s.room_id, c.room_id)
                   JOIN campuses cp ON cp.id = r.campus_id
                   WHERE c.id IN %s
                   ORDER BY cp.campus_code, r.room_code""",
                (class_ids,),
            )
        )
        campus_ids = sorted({int(r["campusId"]) for r in rooms})
        campuses = (
            serialize_rows(
                query_all(
                    conn,
                    """SELECT id, campus_code AS campusCode, name
                       FROM campuses WHERE id IN %s ORDER BY campus_code""",
                    (tuple(campus_ids),),
                )
            )
            if campus_ids
            else []
        )
    else:
        rooms = []
        campuses = []

    return {
        "campuses": campuses,
        "rooms": rooms,
        "classes": classes,
        "teachers": teachers,
    }


def query_timetable(
    conn: Connection, user: dict[str, Any], params: dict[str, str]
) -> dict[str, Any]:
    view = (params.get("view") or "week").strip()
    if view not in _VALID_VIEWS:
        raise ApiError("VALIDATION_ERROR", "Chế độ xem phải là day, week, month hoặc term.")

    status_filter = (params.get("status") or "all").strip()
    if status_filter not in _VALID_STATUSES:
        raise ApiError("VALIDATION_ERROR", "Bộ lọc trạng thái buổi học không hợp lệ.")

    today_str = datetime.now(get_app_timezone()).strftime("%Y-%m-%d")
    anchor = _parse_ymd(params.get("date") or today_str, "Ngày tra cứu")

    raw_from = (params.get("fromDate") or "").strip()
    raw_to = (params.get("toDate") or "").strip()
    if (raw_from != "") != (raw_to != ""):
        raise ApiError("VALIDATION_ERROR", "Cần truyền đủ cả fromDate và toDate.")
    if raw_from and raw_to:
        from_date = _parse_ymd(raw_from, "Từ ngày")
        to_date = _parse_ymd(raw_to, "Đến ngày")
        if from_date > to_date:
            raise ApiError("VALIDATION_ERROR", "fromDate phải nhỏ hơn hoặc bằng toDate.")
        if (to_date - from_date).days > 366:
            raise ApiError("VALIDATION_ERROR", "Khoảng ngày tra cứu tối đa 366 ngày.")
        period_label = f"{from_date:%d/%m/%Y} – {to_date:%d/%m/%Y}"
    else:
        from_date, to_date, period_label = compute_period_bounds(view, anchor)

    campus_id = _parse_optional_positive_int(params.get("campusId"), "ID cơ sở")
    room_id = _parse_optional_positive_int(params.get("roomId"), "ID phòng")
    class_id = _parse_optional_positive_int(params.get("classId"), "ID lớp")
    teacher_id = _parse_optional_positive_int(params.get("teacherId"), "ID giáo viên")

    role = user["role"]
    if role in {"admin", "staff"}:
        scope = "all"
    elif role == "teacher":
        scope = "teacher"
        if user.get("teacherId") is None:
            raise ApiError("FORBIDDEN", "Tài khoản chưa liên kết hồ sơ giảng viên.", 403)
        if teacher_id is not None and teacher_id != int(user["teacherId"]):
            raise ApiError(
                "FORBIDDEN", "Giáo viên chỉ được tra cứu thời khóa biểu của chính mình.", 403
            )
    elif role == "student":
        scope = "student"
        if user.get("studentId") is None:
            raise ApiError(
                "PROFILE_NOT_LINKED",
                "Tài khoản học viên chưa liên kết hồ sơ học viên hợp lệ.",
                403,
            )
    else:
        raise ApiError("FORBIDDEN", "Vai trò không hợp lệ.", 403)

    select_attendance = ", a.status AS myAttendanceStatus" if scope == "student" else ""
    join_attendance = (
        "LEFT JOIN attendance a ON a.schedule_id = s.id AND a.student_id = %s"
        if scope == "student"
        else ""
    )
    sql = f"""
        SELECT s.id, s.schedule_code AS scheduleCode, s.class_id AS classId,
               c.class_code AS classCode, co.title AS courseTitle, s.title,
               s.event_date AS eventDate, s.time_slot AS timeSlot,
               s.start_at AS startAt, s.end_at AS endAt, s.location,
               r.campus_id AS campusId, COALESCE(cp.name, c.campus) AS campusName,
               r.id AS roomId, COALESCE(r.room_code, c.room) AS roomCode,
               s.session_status AS sessionStatus, s.is_locked AS isLocked,
               c.teacher_id AS primaryTeacherId, pt.full_name AS primaryTeacherName,
               COALESCE(sa.teacher_id, c.teacher_id) AS teacherId,
               COALESCE(st.full_name, pt.full_name) AS teacherName,
               sa.assignment_role AS assignmentRole,
               (sa.assignment_role = 'substitute') AS isSubstitute,
               s.makeup_for_schedule_id AS makeupForScheduleId,
               prev.schedule_code AS makeupForScheduleCode,
               nxt.id AS replacedByScheduleId,
               nxt.schedule_code AS replacedByScheduleCode
               {select_attendance}
        FROM schedules s
        JOIN classes c ON c.id = s.class_id
        JOIN courses co ON co.id = c.course_id
        LEFT JOIN rooms r ON r.id = COALESCE(s.room_id, c.room_id)
        LEFT JOIN campuses cp ON cp.id = r.campus_id
        LEFT JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
        LEFT JOIN teachers pt ON pt.id = c.teacher_id
        LEFT JOIN teachers st ON st.id = sa.teacher_id
        LEFT JOIN schedules prev ON prev.id = s.makeup_for_schedule_id
        LEFT JOIN schedules nxt ON nxt.makeup_for_schedule_id = s.id
        {join_attendance}
        WHERE s.schedule_type = 'class_session'
          AND s.event_date BETWEEN %s AND %s
    """
    sql_params: list[Any] = []
    if scope == "student":
        sql_params.append(int(user["studentId"]))
    sql_params.extend([from_date, to_date])

    if scope == "teacher":
        sql += " AND COALESCE(sa.teacher_id, c.teacher_id) = %s"
        sql_params.append(int(user["teacherId"]))
    elif scope == "student":
        sql += """ AND EXISTS (
                       SELECT 1 FROM enrollments e
                       WHERE e.class_id = s.class_id AND e.student_id = %s AND e.status = 'confirmed'
                   )"""
        sql_params.append(int(user["studentId"]))

    if campus_id is not None:
        sql += " AND r.campus_id = %s"
        sql_params.append(campus_id)
    if room_id is not None:
        sql += " AND r.id = %s"
        sql_params.append(room_id)
    if class_id is not None:
        sql += " AND s.class_id = %s"
        sql_params.append(class_id)
    if scope == "all" and teacher_id is not None:
        sql += " AND COALESCE(sa.teacher_id, c.teacher_id) = %s"
        sql_params.append(teacher_id)

    if status_filter == "active":
        sql += " AND s.session_status IN ('scheduled', 'ongoing')"
    elif status_filter != "all":
        sql += " AND s.session_status = %s"
        sql_params.append(status_filter)

    sql += " ORDER BY s.event_date ASC, COALESCE(s.start_at, CONCAT(s.event_date, ' 00:00:00')) ASC, s.id ASC"
    sessions = []
    for row in serialize_rows(query_all(conn, sql, tuple(sql_params))):
        row["isLocked"] = bool(row["isLocked"])
        row["isSubstitute"] = bool(row["isSubstitute"])
        sessions.append(row)

    holiday_sql = """
        SELECT id, campus_id AS campusId, holiday_date AS holidayDate, title
        FROM holidays
        WHERE holiday_date BETWEEN %s AND %s
    """
    holiday_params: list[Any] = [from_date, to_date]
    if campus_id is not None:
        holiday_sql += " AND campus_scope IN (0, %s)"
        holiday_params.append(campus_id)
    holiday_sql += " ORDER BY holiday_date ASC, campus_scope ASC"
    holidays = serialize_rows(query_all(conn, holiday_sql, tuple(holiday_params)))

    summary = {
        "totalSessions": len(sessions),
        "activeSessions": sum(1 for s in sessions if s["sessionStatus"] in ("scheduled", "ongoing")),
        "substituteSessions": sum(1 for s in sessions if s["isSubstitute"]),
        "makeupSessions": sum(1 for s in sessions if s["makeupForScheduleId"] is not None),
        "cancelledOrRescheduled": sum(
            1 for s in sessions if s["sessionStatus"] in ("cancelled", "rescheduled")
        ),
    }

    return {
        "view": view,
        "anchorDate": anchor.isoformat(),
        "fromDate": from_date.isoformat(),
        "toDate": to_date.isoformat(),
        "periodLabel": period_label,
        "scope": scope,
        "summary": summary,
        "sessions": sessions,
        "holidays": holidays,
        "options": _build_options(conn, scope, user),
    }
