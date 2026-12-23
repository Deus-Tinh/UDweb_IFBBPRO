from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.core.auth import require_auth, require_roles
from app.core.calendar import validate_clock
from app.core.facilities import lock_campus, positive_int, validate_text
from app.core.schedule_conflicts import schedule_mutex
from app.db import execute_stmt, get_db, query_all, query_one, query_scalar, transaction
from app.responses import ApiError, get_json_body, parse_strict_int, success_response

router = APIRouter(tags=["schedule rules"])


def _admin(request: Request, conn: Connection = Depends(get_db)) -> dict[str, Any]:
    user = require_auth(conn, request)
    require_roles(user, ("admin",))
    return user


def _teacher(request: Request, conn: Connection = Depends(get_db)) -> dict[str, Any]:
    user = require_auth(conn, request)
    require_roles(user, ("teacher",))
    if not user.get("teacherId"):
        raise ApiError("FORBIDDEN", "Tài khoản chưa liên kết hồ sơ giảng viên.", 403)
    return user


def _availability(conn: Connection, teacher_id: int | None = None) -> list[dict[str, Any]]:
    return query_all(
        conn,
        """SELECT id, teacher_id AS teacherId, day_of_week AS weekday,
                  TIME_FORMAT(start_time, '%%H:%%i') AS startTime,
                  TIME_FORMAT(end_time, '%%H:%%i') AS endTime, availability_type AS kind
           FROM teacher_availability WHERE (%s IS NULL OR teacher_id = %s)
           ORDER BY teacher_id, day_of_week, start_time, id""",
        (teacher_id, teacher_id),
    )


@router.get("/staff/schedule-rules")
def schedule_rules(request: Request, conn: Connection = Depends(get_db)) -> JSONResponse:
    require_roles(require_auth(conn, request), ("admin", "staff"))
    with transaction(conn):
        teachers = query_all(
            conn,
            """SELECT id, teacher_code AS teacherCode, full_name AS fullName, specialization,
                      max_daily_minutes AS maxDailyMinutes, max_weekly_minutes AS maxWeeklyMinutes
               FROM teachers ORDER BY teacher_code""",
        )
        by_id = {row["id"]: {**row, "courseIds": [], "availability": []} for row in teachers}
        for row in query_all(conn, "SELECT teacher_id, course_id FROM teacher_qualifications ORDER BY course_id"):
            by_id[row["teacher_id"]]["courseIds"].append(row["course_id"])
        for row in _availability(conn):
            by_id[row["teacherId"]]["availability"].append(row)
        courses = query_all(
            conn,
            """SELECT id, course_code AS courseCode, title, required_equipment AS requiredEquipment
               FROM courses ORDER BY course_code""",
        )
        campuses = query_all(
            conn,
            """SELECT id, campus_code AS campusCode, name, travel_minutes AS travelMinutes
               FROM campuses ORDER BY campus_code""",
        )
    return success_response({"teachers": list(by_id.values()), "courses": courses, "campuses": campuses})


@router.patch("/admin/schedule-rules/teachers/{teacher_id}")
def set_teacher_rules(
    teacher_id: int,
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    ids = body.get("courseIds")
    if not isinstance(ids, list) or any(type(i) is not int or not 0 < i <= 4294967295 for i in ids):
        raise ApiError("VALIDATION_ERROR", "Danh sách khóa học không hợp lệ.")
    if len(set(ids)) != len(ids) or not {"maxDailyMinutes", "maxWeeklyMinutes"} <= body.keys():
        raise ApiError("VALIDATION_ERROR", "Kiểm tra khóa học bị lặp và giới hạn dạy theo ngày, tuần.")
    daily, weekly = body["maxDailyMinutes"], body["maxWeeklyMinutes"]
    if daily is not None:
        daily = positive_int(daily, "Số phút tối đa mỗi ngày", 1440)
    if weekly is not None:
        weekly = positive_int(weekly, "Số phút tối đa mỗi tuần", 10080)

    with schedule_mutex(conn), transaction(conn):
        if not query_one(conn, "SELECT id FROM teachers WHERE id=%s FOR UPDATE", (teacher_id,)):
            raise ApiError("TEACHER_NOT_FOUND", "Không tìm thấy giáo viên.", 404)
        if ids and query_scalar(
            conn, "SELECT COUNT(*) FROM courses WHERE id IN %s", (tuple(ids),)
        ) != len(ids):
            raise ApiError("COURSE_NOT_FOUND", "Có khóa học không tồn tại.", 404)
        execute_stmt(
            conn, "UPDATE teachers SET max_daily_minutes=%s, max_weekly_minutes=%s WHERE id=%s",
            (daily, weekly, teacher_id),
        )
        execute_stmt(conn, "DELETE FROM teacher_qualifications WHERE teacher_id=%s", (teacher_id,))
        if ids:
            with conn.cursor() as cur:
                cur.executemany(
                    "INSERT INTO teacher_qualifications (teacher_id,course_id) VALUES (%s,%s)",
                    [(teacher_id, course_id) for course_id in ids],
                )
        record_audit_log_strict(
            conn, user, "UPDATE_TEACHER_RULES", "teachers", teacher_id,
            f"Giới hạn phút/ngày {daily}, phút/tuần {weekly}, khóa học {sorted(ids)}",
        )
    return success_response({"id": teacher_id})


@router.patch("/admin/schedule-rules/courses/{course_id}")
def set_course_equipment(
    course_id: int,
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    equipment = validate_text(body.get("requiredEquipment"), "Thiết bị", 500, required=False)
    with schedule_mutex(conn), transaction(conn):
        if not query_one(conn, "SELECT id FROM courses WHERE id=%s FOR UPDATE", (course_id,)):
            raise ApiError("COURSE_NOT_FOUND", "Không tìm thấy khóa học.", 404)
        execute_stmt(conn, "UPDATE courses SET required_equipment=%s WHERE id=%s", (equipment, course_id))
        record_audit_log_strict(
            conn, user, "UPDATE_COURSE_EQUIPMENT", "courses", course_id, f"Thiết bị yêu cầu: {equipment}"
        )
    return success_response({"id": course_id})


@router.patch("/admin/schedule-rules/campuses/{campus_id}")
def set_campus_travel(
    campus_id: int,
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    minutes = parse_strict_int(body.get("travelMinutes"))
    if minutes is None or not 0 <= minutes <= 1440:
        raise ApiError("VALIDATION_ERROR", "Thời gian di chuyển phải từ 0 đến 1.440 phút.")
    with schedule_mutex(conn), transaction(conn):
        lock_campus(conn, campus_id)
        execute_stmt(conn, "UPDATE campuses SET travel_minutes=%s WHERE id=%s", (minutes, campus_id))
        record_audit_log_strict(
            conn, user, "UPDATE_CAMPUS_TRAVEL", "campuses", campus_id, f"Di chuyển {minutes} phút"
        )
    return success_response({"id": campus_id})


@router.get("/teacher/availability")
def teacher_availability(
    user: dict[str, Any] = Depends(_teacher), conn: Connection = Depends(get_db),
) -> JSONResponse:
    return success_response({"availability": _availability(conn, user["teacherId"])})


def _own_period(conn: Connection, teacher_id: int, period_id: int) -> None:
    row = query_one(
        conn, "SELECT id FROM teacher_availability WHERE id=%s AND teacher_id=%s FOR UPDATE",
        (period_id, teacher_id),
    )
    if not row:
        raise ApiError("PERIOD_NOT_FOUND", "Không tìm thấy khung giờ của bạn.", 404)


@router.post("/teacher/availability")
def create_period(
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_teacher),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    return _save_period(conn, user, body)


@router.patch("/teacher/availability/{period_id}")
def update_period(
    period_id: int,
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_teacher),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    return _save_period(conn, user, body, period_id)


def _save_period(
    conn: Connection, user: dict[str, Any], body: dict[str, Any], period_id: int | None = None
) -> JSONResponse:
    teacher_id = user["teacherId"]
    day = positive_int(body.get("weekday"), "Thứ trong tuần", 7)
    start, end = validate_clock(body.get("startTime")), validate_clock(body.get("endTime"))
    kind = body.get("kind")
    if kind not in ("available", "unavailable") or start >= end:
        raise ApiError("VALIDATION_ERROR", "Kiểm tra loại khung giờ và giờ kết thúc sau giờ bắt đầu.")
    created = period_id is None
    with schedule_mutex(conn), transaction(conn):
        if period_id is not None:
            _own_period(conn, teacher_id, period_id)
        if query_one(
            conn,
            """SELECT id FROM teacher_availability WHERE teacher_id=%s AND day_of_week=%s
               AND availability_type=%s AND start_time < %s AND end_time > %s AND id<>%s LIMIT 1""",
            (teacher_id, day, kind, end, start, period_id or 0),
        ):
            raise ApiError("PERIOD_OVERLAP", "Trùng khung giờ cùng loại đã khai báo.", 409)
        if created:
            period_id, _ = execute_stmt(
                conn,
                """INSERT INTO teacher_availability
                   (teacher_id, day_of_week, start_time, end_time, availability_type)
                   VALUES (%s,%s,%s,%s,%s)""", (teacher_id, day, start, end, kind),
            )
        else:
            execute_stmt(
                conn, """UPDATE teacher_availability SET day_of_week=%s, start_time=%s,
                         end_time=%s, availability_type=%s WHERE id=%s""",
                (day, start, end, kind, period_id),
            )
        record_audit_log_strict(
            conn, user, "CREATE_AVAILABILITY" if created else "UPDATE_AVAILABILITY",
            "teacher_availability", period_id, f"Thứ ISO {day}, {start}–{end}, {kind}",
        )
    return success_response({"id": period_id}, status_code=201 if created else 200)


@router.delete("/teacher/availability/{period_id}")
def delete_period(
    period_id: int,
    user: dict[str, Any] = Depends(_teacher),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    with schedule_mutex(conn), transaction(conn):
        _own_period(conn, user["teacherId"], period_id)
        execute_stmt(conn, "DELETE FROM teacher_availability WHERE id=%s", (period_id,))
        record_audit_log_strict(
            conn, user, "DELETE_AVAILABILITY", "teacher_availability", period_id, "Xóa giờ rảnh/bận"
        )
    return success_response({"id": period_id})
