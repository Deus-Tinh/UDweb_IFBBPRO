"""Plan without writes. Rebuild the same proposal under lock before committing an entire batch."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.core.calendar import holiday_sessions, resolve_session_slot
from app.core.facilities import lock_available_room, positive_int, validate_text
from app.core.schedule_adjustments import load_class_session_for_update, reschedule_in_transaction
from app.core.schedule_conflicts import resolve_session_interval, schedule_mutex, validate_sessions
from app.core.schedule_helpers import get_app_timezone, parse_time_slot_bounds
from app.core.schedule_notifications import notify_change
from app.db import query_all, query_one, query_scalar, transaction
from app.responses import ApiError

_RETRY_ON_NEXT_DATE = {
    "HOLIDAY", "NON_STUDY_DAY", "ROOM_CLOSED", "TEACHER_UNAVAILABLE",
    "TEACHER_ON_APPROVED_LEAVE",
    "TEACHER_DAILY_LIMIT", "TEACHER_WEEKLY_LIMIT", "CLASS_CONFLICT",
    "ROOM_CONFLICT", "TEACHER_CONFLICT", "STUDENT_CONFLICT",
    "TEACHER_TRAVEL_TIME", "STUDENT_TRAVEL_TIME", "SCHEDULE_TIME_UNRESOLVED",
}


def _sources(conn: Connection, body: dict[str, Any]) -> tuple[list[int], dict[str, Any] | None]:
    if ("holidayId" in body) == ("scheduleIds" in body):
        raise ApiError("VALIDATION_ERROR", "Chọn một ngày nghỉ hoặc danh sách buổi bị ảnh hưởng.")
    if "holidayId" in body:
        key = positive_int(body["holidayId"], "ID ngày nghỉ")
        holiday = query_one(
            conn, """SELECT id, title, campus_id AS campusId, holiday_date AS holidayDate
                     FROM holidays WHERE id=%s LOCK IN SHARE MODE""", (key,),
        )
        if not holiday:
            raise ApiError("HOLIDAY_NOT_FOUND", "Ngày nghỉ không còn tồn tại. Hãy tải lại.", 404)
        holiday["holidayDate"] = holiday["holidayDate"].isoformat()
        return [row["id"] for row in holiday_sessions(conn, key)], holiday

    raw = body["scheduleIds"]
    if not isinstance(raw, list) or not 1 <= len(raw) <= 100:
        raise ApiError("VALIDATION_ERROR", "Chọn từ 1 đến 100 buổi học cho mỗi lần xếp lại.")
    ids = [positive_int(value, "ID buổi học") for value in raw]
    if len(set(ids)) != len(ids):
        raise ApiError("VALIDATION_ERROR", "Danh sách buổi học bị lặp.")
    placeholders = ",".join(["%s"] * len(ids))
    rows = query_all(
        conn, f"""SELECT id FROM schedules WHERE id IN ({placeholders})
                  AND schedule_type='class_session' AND class_id IS NOT NULL
                  AND session_status IN ('scheduled','ongoing')
                  ORDER BY event_date, start_at, id FOR UPDATE""", ids,
    )
    if len(rows) != len(ids):
        raise ApiError("SOURCE_CHANGED", "Có buổi không còn trong lịch đang áp dụng. Hãy tải lại.", 409)
    return [row["id"] for row in rows], None


def _suggest(
    conn: Connection, session: dict[str, Any], cls: dict[str, Any], item: dict[str, Any],
    planned: dict[int, tuple[datetime, datetime]], last_day: date,
) -> dict[str, str]:
    # Preserve the established days of the class and the actual teacher, room and hours.
    start, end = resolve_session_interval(session)
    if start.date() != end.date() or start.date() != session["event_date"] or any(
        t.second or t.microsecond for t in (start, end)
    ):
        raise ApiError("SCHEDULE_TIME_UNRESOLVED", "Cần kiểm tra giờ của buổi gốc.", 409)
    slot = f"{start:%H:%M} - {end:%H:%M}"
    days = {row["weekday"] for row in query_all(
        conn, """SELECT DISTINCT WEEKDAY(event_date) AS weekday FROM schedules
                 WHERE class_id=%s AND schedule_type='class_session'
                 AND session_status IN ('scheduled','ongoing','completed')""", (cls["id"],),
    )}
    room_id = item["roomId"]
    candidate = max(last_day, datetime.now(get_app_timezone()).date())
    message = "Không còn ngày hợp lệ."
    for _ in range(84):
        if candidate == date.max:
            break
        candidate += timedelta(days=1)
        if candidate.weekday() not in days:
            continue
        target = candidate.isoformat()
        bounds = parse_time_slot_bounds(target, slot)
        if not bounds:
            raise ApiError("SCHEDULE_TIME_UNRESOLVED", "Cần kiểm tra lại khung giờ.", 409)
        interval = (datetime.fromisoformat(bounds["startAt"]), datetime.fromisoformat(bounds["endAt"]))
        campus, location = None, session["location"]
        try:
            if room_id:
                campus, room = lock_available_room(conn, room_id, cls["max_students"], bounds)
                location = f"{room} - {campus['name']}"
            resolve_session_slot(conn, campus, target, bounds)
            validate_sessions(
                conn, cls["id"], [interval], room_id=room_id, teacher_id=item["teacherId"],
                exclude_schedule_id=session["id"], planned_moves=planned,
            )
        except ApiError as exc:
            if exc.code not in _RETRY_ON_NEXT_DATE:
                raise
            message = exc.message
            continue
        planned[session["id"]] = interval
        return {"eventDate": target, "timeSlot": slot, "location": location}
    raise ApiError("NO_SLOT", f"Không tìm được buổi thay thế trong 12 tuần. {message}", 409)


def _plan(conn: Connection, body: dict[str, Any]) -> dict[str, Any]:
    ids, holiday = _sources(conn, body)
    changes = []
    planned: dict[int, tuple[datetime, datetime]] = {}
    last_days: dict[int, date] = {}
    for key in ids:
        session, cls, assignment = load_class_session_for_update(conn, key)
        class_id = cls["id"]
        teacher_id = assignment["teacher_id"] if assignment else cls["teacher_id"]
        teacher = query_one(
            conn, "SELECT full_name, is_active FROM teachers WHERE id=%s LOCK IN SHARE MODE", (teacher_id,),
        )
        if class_id not in last_days:
            last_days[class_id] = query_scalar(
                conn, """SELECT MAX(event_date) FROM schedules WHERE class_id=%s
                         AND schedule_type='class_session'
                         AND session_status IN ('scheduled','ongoing','completed')""", (class_id,),
            )
        item: dict[str, Any] = {
            "id": key, "title": session["title"], "classCode": cls["class_code"], "classId": class_id,
            "teacherId": teacher_id, "teacherName": teacher["full_name"] if teacher else None,
            "roomId": session["room_id"] or cls["room_id"],
            "original": {"eventDate": session["event_date"].isoformat(), "timeSlot": session["time_slot"],
                         "location": session["location"]},
            "proposed": None, "code": None, "message": None,
        }
        changes.append(item)
        if session["is_locked"]:
            item.update(code="SESSION_LOCKED", message="Đã khóa. Chỉ Admin có quyền mở khóa.")
        elif session["session_status"] != "scheduled" or session["checkin_open"]:
            item.update(code="IN_PROGRESS", message="Buổi đang học hoặc đã mở check-in.")
        elif cls["status"] not in ("open", "ongoing"):
            item.update(code="CLASS_NOT_READY", message="Lớp đã kết thúc hoặc bị hủy.")
        elif query_scalar(conn, "SELECT 1 FROM attendance WHERE schedule_id=%s LIMIT 1 FOR UPDATE", (key,)):
            item.update(code="SESSION_HAS_ATTENDANCE", message="Buổi đã có điểm danh.")
        elif not teacher or not teacher["is_active"]:
            item.update(code="TEACHER_INACTIVE", message="Cần phân công giáo viên đang hoạt động.")
        else:
            try:
                item["proposed"] = _suggest(conn, session, cls, item, planned, last_days[class_id])
                last_days[class_id] = planned[key][0].date()
            except ApiError as exc:
                if exc.status_code != 409:
                    raise
                item.update(code=exc.code, message=exc.message)
    return {"holiday": holiday, "changes": changes}


def preview_changes(conn: Connection, body: dict[str, Any]) -> dict[str, Any]:
    with schedule_mutex(conn), transaction(conn):
        return _plan(conn, body)


def approve_changes(conn: Connection, user: dict[str, Any], body: dict[str, Any]) -> dict[str, Any]:
    reason = validate_text(body.get("reason"), "Lý do xếp lại lịch", 180)
    if not isinstance(body.get("expected"), dict):
        raise ApiError("VALIDATION_ERROR", "Cần xem trước lịch trước khi duyệt.")
    with schedule_mutex(conn), transaction(conn):
        plan = _plan(conn, body)
        if body["expected"] != plan:
            raise ApiError("PREVIEW_CHANGED", "Lịch đã thay đổi. Hãy xem lại đề xuất trước khi duyệt.", 409)
        moved, notices = [], 0
        for item in plan["changes"]:
            if not item["proposed"]:
                continue
            result = reschedule_in_transaction(
                conn, user, item["id"], {**item["proposed"], "reason": reason}, private_reason=True,
            )
            notices += notify_change(conn, result["id"], item["classId"], result["teacherId"])
            moved.append(result["id"])
            record_audit_log_strict(
                conn, user, "APPROVE_SCHEDULE_CHANGE", "schedules", result["id"],
                f"Buổi gốc #{item['id']}, ngày nghỉ #{(plan['holiday'] or {}).get('id') or '—'}. {reason}",
            )
        if not moved:
            raise ApiError("NO_MOVABLE_SESSIONS", "Không có buổi nào có thể dời.", 409)
        return {"scheduleIds": moved, "notificationCount": notices}
