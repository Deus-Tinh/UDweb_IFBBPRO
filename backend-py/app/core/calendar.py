from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any

from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.core.auth import is_valid_ymd_date
from app.core.facilities import (
    lock_campus,
    positive_int,
    validate_active,
    validate_code,
    validate_text,
)
from app.db import execute_stmt, query_all, query_one, query_scalar, transaction
from app.responses import ApiError


def holiday_sessions(conn: Connection, holiday_id: int | None = None) -> list[dict[str, Any]]:
    sql = """SELECT h.id AS holidayId, s.id, COALESCE(c.class_code, '—') AS classCode,
                      s.title, s.time_slot AS timeSlot, s.location, s.is_locked AS isLocked
               FROM holidays h
               JOIN schedules s ON s.event_date = h.holiday_date
               LEFT JOIN rooms r ON r.id = s.room_id
               LEFT JOIN classes c ON c.id = s.class_id
               WHERE s.schedule_type = 'class_session' AND s.session_status IN ('scheduled','ongoing')
                 AND (h.campus_id IS NULL OR h.campus_id = r.campus_id)"""
    args: tuple[Any, ...] = ()
    if holiday_id is not None:
        sql += " AND h.id = %s"
        args = (holiday_id,)
    return query_all(conn, sql + " ORDER BY h.id, s.start_at, s.id", args)


def list_calendar(conn: Connection) -> dict[str, list[dict[str, Any]]]:
    with transaction(conn):
        campuses = query_all(
            conn,
            """SELECT id, campus_code AS campusCode, name, is_active AS active, study_days
               FROM campuses ORDER BY campus_code""",
        )
        slots = query_all(
            conn,
            """SELECT id, campus_id AS campusId, slot_code AS slotCode, is_active AS active,
                      TIME_FORMAT(start_time, '%H:%i') AS startTime,
                      TIME_FORMAT(end_time, '%H:%i') AS endTime
               FROM time_slots ORDER BY campus_id, start_time, end_time, id""",
        )
        holidays = query_all(
            conn,
            """SELECT id, campus_id AS campusId, holiday_date AS holidayDate, title
               FROM holidays ORDER BY holiday_date, campus_id""",
        )
        sessions = holiday_sessions(conn)

    for campus in campuses:
        campus["active"] = bool(campus["active"])
        mask = campus.pop("study_days")
        campus["studyDays"] = [i + 1 for i in range(7) if mask & (1 << i)]
    for slot in slots:
        slot["active"] = bool(slot["active"])
    affected: dict[int, list[dict[str, Any]]] = {}
    for session in sessions:
        session["isLocked"] = bool(session["isLocked"])
        affected.setdefault(session.pop("holidayId"), []).append(session)
    for holiday in holidays:
        holiday["holidayDate"] = holiday["holidayDate"].isoformat()
        holiday["affectedSessions"] = affected.get(holiday["id"], [])
    return {"campuses": campuses, "timeSlots": slots, "holidays": holidays}


def weekday_mask(days: Any) -> int:
    if (
        not isinstance(days, list) or not 1 <= len(days) <= 7
        or any(type(day) is not int or not 1 <= day <= 7 for day in days)
        or len(set(days)) != len(days)
    ):
        raise ApiError("VALIDATION_ERROR", "Chọn ít nhất một ngày học từ thứ Hai đến Chủ nhật, không lặp.")
    return sum(1 << (day - 1) for day in days)


def update_study_days(
    conn: Connection, user: dict[str, Any], campus_id: int, days: Any
) -> None:
    mask = weekday_mask(days)
    with transaction(conn):
        lock_campus(conn, campus_id)
        execute_stmt(conn, "UPDATE campuses SET study_days = %s WHERE id = %s", (mask, campus_id))
        record_audit_log_strict(
            conn, user, "UPDATE_STUDY_DAYS", "campuses", campus_id,
            f"Ngày học theo thứ tự ISO {sorted(days)}",
        )


def validate_clock(value: Any) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value):
        raise ApiError("VALIDATION_ERROR", "Giờ học phải đúng định dạng HH:mm.")
    return value


def save_time_slot(
    conn: Connection, user: dict[str, Any], body: dict[str, Any], slot_id: int | None = None
) -> int:
    campus_id = positive_int(body.get("campusId"), "ID cơ sở")
    code = validate_code(body.get("slotCode"), "Mã ca")
    start = validate_clock(body.get("startTime"))
    end = validate_clock(body.get("endTime"))
    active = validate_active(body.get("active"))
    if start >= end:
        raise ApiError("VALIDATION_ERROR", "Giờ kết thúc phải sau giờ bắt đầu.")
    with transaction(conn):
        lock_campus(conn, campus_id)
        if active and query_one(
            conn,
            """SELECT id FROM time_slots WHERE campus_id = %s AND start_time = %s
               AND end_time = %s AND is_active = 1 AND id <> %s LIMIT 1""",
            (campus_id, start, end, slot_id or 0),
        ):
            raise ApiError(
                "TIME_SLOT_CONFLICT", "Cơ sở đã có ca đang hoạt động với cùng khung giờ.", 409
            )
        if slot_id is None:
            action = "CREATE_TIME_SLOT"
            slot_id, _ = execute_stmt(
                conn,
                """INSERT INTO time_slots (campus_id, slot_code, start_time, end_time, is_active)
                   VALUES (%s, %s, %s, %s, %s)""",
                (campus_id, code, start, end, active),
            )
        else:
            action = "UPDATE_TIME_SLOT"
            slot = query_one(
                conn, "SELECT campus_id, slot_code FROM time_slots WHERE id = %s FOR UPDATE",
                (slot_id,),
            )
            if not slot:
                raise ApiError("TIME_SLOT_NOT_FOUND", "Không tìm thấy ca học.", 404)
            if slot["campus_id"] != campus_id or slot["slot_code"] != code:
                raise ApiError("VALIDATION_ERROR", "Không thể đổi cơ sở hay mã ca.")
            execute_stmt(
                conn,
                "UPDATE time_slots SET start_time = %s, end_time = %s, is_active = %s WHERE id = %s",
                (start, end, active, slot_id),
            )
        record_audit_log_strict(
            conn, user, action, "time_slots", slot_id,
            f"Ca {code} tại cơ sở #{campus_id}, {start} – {end}, hoạt động {int(active)}",
        )
    return slot_id


def _lock_holiday(conn: Connection, holiday_id: int) -> dict[str, Any]:
    holiday = query_one(conn, "SELECT * FROM holidays WHERE id = %s FOR UPDATE", (holiday_id,))
    if not holiday:
        raise ApiError("HOLIDAY_NOT_FOUND", "Không tìm thấy ngày nghỉ.", 404)
    return holiday


def save_holiday(
    conn: Connection, user: dict[str, Any], body: dict[str, Any], holiday_id: int | None = None
) -> int:
    if "campusId" not in body:
        raise ApiError("VALIDATION_ERROR", "Chọn phạm vi áp dụng ngày nghỉ.")
    campus_id = None if body["campusId"] is None else positive_int(body["campusId"], "ID cơ sở")
    holiday_date = body.get("holidayDate")
    if not isinstance(holiday_date, str) or not is_valid_ymd_date(holiday_date) or holiday_date < "1000-01-01":
        raise ApiError("VALIDATION_ERROR", "Ngày nghỉ phải hợp lệ theo định dạng YYYY-MM-DD.")
    title = validate_text(body.get("title"), "Tên ngày nghỉ", 180)
    with transaction(conn):
        if campus_id is not None:
            lock_campus(conn, campus_id)
        if holiday_id is None:
            action = "CREATE_HOLIDAY"
            holiday_id, _ = execute_stmt(
                conn,
                "INSERT INTO holidays (campus_id, holiday_date, title) VALUES (%s, %s, %s)",
                (campus_id, holiday_date, title),
            )
        else:
            action = "UPDATE_HOLIDAY"
            _lock_holiday(conn, holiday_id)
            execute_stmt(
                conn,
                "UPDATE holidays SET campus_id = %s, holiday_date = %s, title = %s WHERE id = %s",
                (campus_id, holiday_date, title, holiday_id),
            )
        scope = f"cơ sở #{campus_id}" if campus_id else "toàn trung tâm"
        record_audit_log_strict(
            conn, user, action, "holidays", holiday_id, f"Nghỉ {holiday_date} tại {scope} ({title})"
        )
    return holiday_id


def delete_holiday(conn: Connection, user: dict[str, Any], holiday_id: int) -> None:
    with transaction(conn):
        row = _lock_holiday(conn, holiday_id)
        execute_stmt(conn, "DELETE FROM holidays WHERE id = %s", (holiday_id,))
        record_audit_log_strict(
            conn, user, "DELETE_HOLIDAY", "holidays", holiday_id,
            f"Xóa ngày nghỉ {row['holiday_date']} ({row['title']})",
        )


def schedule_exclusions(
    conn: Connection, campus_id: int | None, room_id: int | None, first: datetime, last: datetime,
) -> tuple[dict[date, str], list[dict[str, Any]]]:
    """Read and lock a whole planning window before generating or reviewing a batch."""
    holidays = {
        row["holiday_date"]: row["title"]
        for row in query_all(
            conn,
            """SELECT holiday_date, title FROM holidays
               WHERE holiday_date BETWEEN %s AND %s AND campus_scope IN (0, %s)
               ORDER BY holiday_date, campus_scope LOCK IN SHARE MODE""",
            (first.date(), last.date(), campus_id or 0),
        )
    }
    closures = query_all(
        conn,
        """SELECT start_at, end_at, reason FROM room_closures
           WHERE room_id = %s AND start_at < %s AND end_at > %s
           ORDER BY start_at LOCK IN SHARE MODE""",
        (room_id, last, first),
    ) if room_id else []
    return holidays, closures


def resolve_session_slot(
    conn: Connection, campus: dict[str, Any] | None, event_date: str, bounds: dict[str, str]
) -> int | None:
    """Check the holiday index under lock, even for legacy classes without a campus."""
    holiday = query_one(
        conn,
        """SELECT title FROM holidays WHERE holiday_date = %s
           AND campus_scope IN (0, %s) LIMIT 1 LOCK IN SHARE MODE""",
        (event_date, campus["id"] if campus else 0),
    )
    if holiday:
        raise ApiError("HOLIDAY", f"Không thể xếp buổi học vào ngày nghỉ {holiday['title']}.", 409)
    if not campus:
        return None
    if not (campus["study_days"] & (1 << date.fromisoformat(event_date).weekday())):
        raise ApiError("NON_STUDY_DAY", "Cơ sở không tổ chức lớp vào thứ này.", 409)

    # The caller already holds the campus lock, shared with all slot/day edits.
    return query_scalar(
        conn,
        """SELECT id FROM time_slots
           WHERE campus_id = %s AND start_time = %s AND end_time = %s AND is_active = 1
           ORDER BY id LIMIT 1""",
        (campus["id"], bounds["startAt"][-8:], bounds["endAt"][-8:]),
    )
