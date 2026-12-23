from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

from pymysql.connections import Connection

from app.core.auth import is_valid_ymd_date
from app.core.calendar import schedule_exclusions, weekday_mask
from app.core.facilities import lock_available_room, positive_int
from app.core.schedule_approval import lock_schedule_class, require_ready_class, save_draft
from app.core.schedule_conflicts import schedule_mutex, validate_sessions
from app.db import query_one, transaction
from app.responses import ApiError

MAX_SESSIONS = 366
MAX_SEARCH_DAYS = 3660


def _session_hours(
    conn: Connection, campus_id: int, slot_id: int, duration: int
) -> tuple[time, time]:
    slot = query_one(
        conn,
        """SELECT campus_id, is_active, start_time, end_time
           FROM time_slots WHERE id = %s LOCK IN SHARE MODE""",
        (slot_id,),
    )
    if not slot:
        raise ApiError("TIME_SLOT_NOT_FOUND", "Không tìm thấy ca học.", 404)
    if slot["campus_id"] != campus_id or not slot["is_active"]:
        raise ApiError("TIME_SLOT_UNAVAILABLE", "Ca học không khả dụng tại cơ sở của lớp.", 409)
    # PyMySQL returns TIME as timedelta. The lesson can finish before the slot ends.
    start = slot["start_time"]
    end = start + timedelta(minutes=duration)
    if end > slot["end_time"]:
        raise ApiError("VALIDATION_ERROR", "Thời lượng buổi học vượt quá thời lượng ca.")
    return (datetime.min + start).time(), (datetime.min + end).time()


def _build_sessions(
    conn: Connection, cls: dict[str, Any], campus_id: int, start_date: date,
    days: int, count: int, start: time, end: time,
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    # Read two bounded ranges once, not one holiday/closure query per candidate.
    span = min(MAX_SEARCH_DAYS, (date.max - start_date).days + 1)
    last_date = start_date + timedelta(days=span - 1)
    holidays, closures = schedule_exclusions(
        conn, campus_id, cls["room_id"], datetime.combine(start_date, start), datetime.combine(last_date, end),
    )
    sessions, skipped = [], []
    index = 0
    for offset in range(span):
        day = start_date + timedelta(days=offset)
        if not days & (1 << day.weekday()):
            continue
        event_date = day.isoformat()
        if day in holidays:
            skipped.append({"eventDate": event_date, "reason": f"Ngày nghỉ: {holidays[day]}"})
            continue
        while index < len(closures) and closures[index]["end_at"] <= datetime.combine(day, start):
            index += 1
        if index < len(closures) and closures[index]["start_at"] < datetime.combine(day, end):
            skipped.append({
                "eventDate": event_date, "reason": f"Phòng ngừng sử dụng: {closures[index]['reason']}"
            })
            continue
        sessions.append({
            "eventDate": event_date, "title": f"Buổi {len(sessions) + 1:02d} – {cls['class_code']}"
        })
        if len(sessions) == count:
            return sessions, skipped
    raise ApiError(
        "SCHEDULE_LIMIT_REACHED",
        f"Chỉ xếp được {len(sessions)}/{count} buổi đến {last_date:%d/%m/%Y}. Hãy đổi ngày hoặc ca học.",
        409,
    )


def plan_class_schedule(
    conn: Connection, user: dict[str, Any], body: dict[str, Any], *, save: bool
) -> dict[str, Any]:
    class_id = positive_int(body.get("classId"), "ID lớp")
    slot_id = positive_int(body.get("timeSlotId"), "ID ca học")
    count = positive_int(body.get("sessionCount"), "Số buổi", MAX_SESSIONS)
    duration = positive_int(body.get("durationMinutes"), "Thời lượng (phút)", 1439)
    days = weekday_mask(body.get("weekdays"))
    raw_date = body.get("startDate")
    if (not isinstance(raw_date, str) or not raw_date.isascii()
            or raw_date < "1000-01-01" or not is_valid_ymd_date(raw_date)):
        raise ApiError("VALIDATION_ERROR", "Ngày khai giảng không hợp lệ.")
    start_date = date.fromisoformat(raw_date)
    if save and (not isinstance(body.get("expectedDates"), list)
                 or not isinstance(body.get("expectedTimeSlot"), str)):
        raise ApiError("VALIDATION_ERROR", "Vui lòng xem trước lịch trước khi lưu.")

    with schedule_mutex(conn), transaction(conn):
        cls = lock_schedule_class(conn, class_id)
        require_ready_class(conn, cls, whole_course=True)
        campus, room = lock_available_room(conn, cls["room_id"], cls["max_students"])
        if days & ~campus["study_days"]:
            raise ApiError("NON_STUDY_DAY", "Có thứ đã chọn nằm ngoài ngày học của cơ sở.", 409)
        start, end = _session_hours(conn, campus["id"], slot_id, duration)
        slot = f"{start:%H:%M} - {end:%H:%M}"
        location = f"{room} - {campus['name']}"
        sessions, skipped = _build_sessions(
            conn, cls, campus["id"], start_date, days, count, start, end
        )
        dates = [date.fromisoformat(session["eventDate"]) for session in sessions]
        validate_sessions(
            conn, class_id, [(datetime.combine(day, start), datetime.combine(day, end)) for day in dates]
        )
        end_date = sessions[-1]["eventDate"]
        result = {
            "classId": class_id, "startDate": raw_date, "endDate": end_date,
            "timeSlot": slot, "location": location, "sessions": sessions, "skipped": skipped,
        }
        if not save:
            return result
        if body["expectedTimeSlot"] != slot or body["expectedDates"] != [
            row["eventDate"] for row in sessions
        ]:
            raise ApiError("PREVIEW_CHANGED", "Lịch học đã thay đổi. Vui lòng xem trước lại.", 409)

        snapshot = {
            "wholeCourse": True, "startDate": raw_date, "location": location,
            "sessions": [{**s, "timeSlot": slot, "timeSlotId": slot_id} for s in sessions],
        }
        draft = save_draft(
            conn, user, cls, snapshot,
            f"Tạo lịch tự động theo ca #{slot_id}, thứ ISO {sorted(body['weekdays'])}, "
            f"bỏ qua {len(skipped)} ngày.",
        )
        return {**result, **draft}
