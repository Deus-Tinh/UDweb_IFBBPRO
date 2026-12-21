from __future__ import annotations

import re
import secrets
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from pymysql.connections import Connection

from app.config import load_app_config
from app.core.audit import record_audit_log_strict
from app.core.calendar import resolve_session_slot
from app.core.facilities import lock_available_room
from app.core.schedule_conflicts import schedule_mutex, validate_sessions
from app.db import execute_stmt, query_one, serialize_row, transaction
from app.responses import ApiError

_TIME_SLOT_RE = re.compile(
    r"^([01]\d|2[0-3]):([0-5]\d)\s*-\s*([01]\d|2[0-3]):([0-5]\d)$"
)
_YMD_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _is_valid_ymd(value: str) -> bool:
    if not _YMD_RE.fullmatch(value):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def get_app_timezone() -> ZoneInfo:
    tz_name = str(
        load_app_config().get("attendance", {}).get("timezone") or "Asia/Ho_Chi_Minh"
    )
    if not tz_name:
        tz_name = "Asia/Ho_Chi_Minh"
    return ZoneInfo(tz_name)


def get_attendance_policy() -> dict[str, Any]:
    cfg = load_app_config().get("attendance", {})
    return {
        "timezone": str(cfg.get("timezone") or "Asia/Ho_Chi_Minh"),
        "checkin_early_minutes": max(0, int(cfg.get("checkin_early_minutes", 15))),
        "checkin_grace_after_end_minutes": max(
            0, int(cfg.get("checkin_grace_after_end_minutes", 0))
        ),
        "teacher_mark_early_minutes": max(
            0, int(cfg.get("teacher_mark_early_minutes", 30))
        ),
        "teacher_toggle_open_early_minutes": max(
            0, int(cfg.get("teacher_toggle_open_early_minutes", 30))
        ),
    }


def parse_time_slot_bounds(event_date: str, time_slot: str) -> dict[str, str] | None:
    if not _is_valid_ymd(event_date):
        return None

    m = _TIME_SLOT_RE.fullmatch(time_slot.strip())
    if not m:
        return None

    start_hm = f"{m.group(1)}:{m.group(2)}"
    end_hm = f"{m.group(3)}:{m.group(4)}"
    start_at = f"{event_date} {start_hm}:00"
    end_at = f"{event_date} {end_hm}:00"

    tz = get_app_timezone()
    try:
        start_dt = datetime.strptime(start_at, "%Y-%m-%d %H:%M:%S").replace(tzinfo=tz)
        end_dt = datetime.strptime(end_at, "%Y-%m-%d %H:%M:%S").replace(tzinfo=tz)
    except ValueError:
        return None

    if end_dt <= start_dt:
        return None

    return {
        "startAt": start_at,
        "endAt": end_at,
        "normalizedSlot": f"{start_hm} - {end_hm}",
    }


def insert_class_session(
    conn: Connection,
    class_id: int,
    room_id: int | None,
    slot_id: int | None,
    title: str,
    event_date: str,
    bounds: dict[str, str],
    location: str,
    summary: str,
    checkin_open: int = 0,
) -> tuple[int, str]:
    """Write a validated session inside the caller's transaction."""
    code = "SCH-" + secrets.token_hex(10).upper()
    session_id, _ = execute_stmt(
        conn,
        """INSERT INTO schedules
           (class_id, room_id, schedule_type, schedule_code, title, event_date, time_slot, time_slot_id,
            start_at, end_at, location, registration_status, session_status, checkin_open,
            is_locked, summary)
           VALUES (%s, %s, 'class_session', %s, %s, %s, %s, %s, %s, %s, %s,
                   'open', 'scheduled', %s, 0, %s)""",
        (class_id, room_id, code, title, event_date, bounds["normalizedSlot"], slot_id,
         bounds["startAt"], bounds["endAt"], location, checkin_open, summary),
    )
    return session_id, code


def last_closed_version(conn: Connection, class_id: int) -> int:
    """The caller holds the class lock and schedule_mutex. Never bypass a pending review."""
    latest = query_one(
        conn,
        """SELECT version_no, status FROM schedule_versions
           WHERE class_id = %s ORDER BY version_no DESC LIMIT 1 FOR UPDATE""",
        (class_id,),
    )
    if latest and latest["status"] in ("draft", "approved"):
        raise ApiError(
            "REVIEW_PENDING", "Lớp có lịch chờ xử lý. Hãy công bố hoặc bỏ bản nháp trước.", 409
        )
    return latest["version_no"] if latest else 0


def create_class_session(
    conn: Connection,
    user: dict[str, Any],
    class_id: int,
    title: str,
    event_date: str,
    bounds: dict[str, str],
    location: str,
    *,
    from_teacher: bool = False,
    checkin_open: int = 0,
) -> tuple[int, str]:
    """Staff and teacher flows must enforce the same room rules at write time."""
    with schedule_mutex(conn), transaction(conn):
        cls = query_one(
            conn,
            "SELECT room_id, max_students FROM classes WHERE id = %s FOR UPDATE",
            (class_id,),
        )
        if not cls:
            raise ApiError("CLASS_NOT_FOUND", "Không tìm thấy lớp học.", 404)
        last_closed_version(conn, class_id)
        room_id = cls["room_id"]
        campus = None
        if room_id is not None:
            campus, room = lock_available_room(conn, room_id, cls["max_students"], bounds)
            location = f"{room} - {campus['name']}"
        slot_id = resolve_session_slot(conn, campus, event_date, bounds)
        validate_sessions(
            conn, class_id, [(datetime.fromisoformat(bounds["startAt"]), datetime.fromisoformat(bounds["endAt"]))]
        )

        summary = (
            "Buổi học được cập nhật từ khu vực giảng dạy."
            if from_teacher else "Buổi học do phòng Giáo vụ xếp lịch."
        )
        session_id, code = insert_class_session(
            conn, class_id, room_id, slot_id, title, event_date, bounds, location, summary, checkin_open
        )
        record_audit_log_strict(
            conn, user, "ADD_CLASS_SCHEDULE" if from_teacher else "CREATE_SCHEDULE",
            "schedules", session_id,
            f"{'Thêm' if from_teacher else 'Xếp'} lịch lớp #{class_id}: {title} ({event_date})",
        )
    return session_id, code


def _coerce_dt_str(val: Any) -> str | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(val, str) and val != "":
        return val
    return None


def resolve_schedule_bounds(schedule: dict[str, Any]) -> dict[str, str | None]:
    raw_start = _coerce_dt_str(schedule.get("start_at") or schedule.get("startAt"))
    raw_end = _coerce_dt_str(schedule.get("end_at") or schedule.get("endAt"))

    if raw_start and raw_end:
        return {"startAt": raw_start, "endAt": raw_end}

    event_date_val = schedule.get("event_date") or schedule.get("eventDate") or ""
    if hasattr(event_date_val, "strftime"):
        event_date = event_date_val.strftime("%Y-%m-%d")
    else:
        event_date = str(event_date_val)
    time_slot = str(schedule.get("time_slot") or schedule.get("timeSlot") or "")
    parsed = parse_time_slot_bounds(event_date, time_slot)
    if parsed is not None:
        return {"startAt": parsed["startAt"], "endAt": parsed["endAt"]}

    return {"startAt": None, "endAt": None}


def _parse_dt(dt_str: str | None, tz: ZoneInfo) -> datetime | None:
    if dt_str is None:
        return None
    try:
        return datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=tz)
    except ValueError:
        return None


def evaluate_schedule_checkin_state(
    schedule: dict[str, Any], now: datetime | None = None
) -> dict[str, Any]:
    tz = get_app_timezone()
    current = (now if now is not None else datetime.now(tz)).astimezone(tz)
    policy = get_attendance_policy()

    session_status = str(
        schedule.get("session_status") or schedule.get("sessionStatus") or "scheduled"
    )
    raw_locked = (
        schedule["is_locked"]
        if "is_locked" in schedule
        else schedule.get("isLocked", False)
    )
    is_locked = bool(raw_locked)
    raw_checkin = (
        schedule["checkin_open"]
        if "checkin_open" in schedule
        else schedule.get("checkinOpen", False)
    )
    checkin_flag = bool(raw_checkin)

    bounds = resolve_schedule_bounds(schedule)
    start_at = bounds["startAt"]
    end_at = bounds["endAt"]

    start_dt = _parse_dt(start_at, tz)
    end_dt = _parse_dt(end_at, tz)
    has_valid_bounds = start_dt is not None and end_dt is not None and end_dt > start_dt

    is_inactive_status = session_status in {"cancelled", "rescheduled"}
    is_completed = session_status == "completed"

    can_teacher_mark = False
    can_teacher_open_checkin = False
    effective_checkin_open = False
    closed_reason: str | None = None

    if has_valid_bounds and not is_inactive_status and not is_locked:
        assert start_dt is not None
        teacher_mark_from = start_dt - timedelta(
            minutes=policy["teacher_mark_early_minutes"]
        )
        can_teacher_mark = current >= teacher_mark_from

    if (
        has_valid_bounds
        and not is_inactive_status
        and not is_completed
        and not is_locked
    ):
        assert start_dt is not None and end_dt is not None
        teacher_open_from = start_dt - timedelta(
            minutes=policy["teacher_toggle_open_early_minutes"]
        )
        checkin_until = end_dt + timedelta(
            minutes=policy["checkin_grace_after_end_minutes"]
        )
        can_teacher_open_checkin = (
            teacher_open_from <= current <= checkin_until
        )

    if session_status == "cancelled":
        closed_reason = "SESSION_CANCELLED"
    elif session_status == "rescheduled":
        closed_reason = "SESSION_RESCHEDULED"
    elif is_completed:
        closed_reason = "SESSION_COMPLETED"
    elif is_locked:
        closed_reason = "SESSION_LOCKED"
    elif not has_valid_bounds:
        closed_reason = "SESSION_TIME_UNSET"
    else:
        assert start_dt is not None and end_dt is not None
        checkin_from = start_dt - timedelta(minutes=policy["checkin_early_minutes"])
        checkin_until = end_dt + timedelta(
            minutes=policy["checkin_grace_after_end_minutes"]
        )
        if current < checkin_from:
            closed_reason = "CHECKIN_TOO_EARLY"
        elif current > checkin_until:
            closed_reason = "CHECKIN_EXPIRED"
        elif not checkin_flag:
            closed_reason = "CHECKIN_NOT_OPENED"
        else:
            effective_checkin_open = True
            closed_reason = None

    return {
        "startAt": start_at,
        "endAt": end_at,
        "sessionStatus": session_status,
        "isLocked": is_locked,
        "effectiveCheckinOpen": effective_checkin_open,
        "canTeacherMarkAttendance": can_teacher_mark,
        "canTeacherOpenCheckin": can_teacher_open_checkin,
        "checkinClosedReason": closed_reason,
    }


_CLOSED_MESSAGES = {
    "SESSION_CANCELLED": "Buổi học đã bị hủy, không thể điểm danh.",
    "SESSION_RESCHEDULED": "Buổi học đã được dời lịch, vui lòng điểm danh ở buổi mới.",
    "SESSION_COMPLETED": "Buổi học đã hoàn tất và đóng điểm danh.",
    "SESSION_LOCKED": "Buổi học đã bị khóa, không thể tự điểm danh.",
    "SESSION_TIME_UNSET": "Buổi học chưa có khung giờ hợp lệ để mở check-in.",
    "CHECKIN_TOO_EARLY": "Chưa đến khung giờ cho phép tự điểm danh của buổi học.",
    "CHECKIN_EXPIRED": "Buổi học đã kết thúc hoặc quá thời hạn tự điểm danh.",
}


def format_checkin_closed_message(reason: str | None) -> str:
    if reason is None:
        return "Buổi học này hiện chưa mở hoặc đã đóng cổng tự điểm danh."
    return _CLOSED_MESSAGES.get(
        reason, "Buổi học này hiện chưa mở hoặc đã đóng cổng tự điểm danh."
    )


def enrich_schedule_row(
    row: dict[str, Any], now: datetime | None = None
) -> dict[str, Any]:
    serialized = serialize_row(row) or {}
    eval_state = evaluate_schedule_checkin_state(serialized, now)
    return {
        **serialized,
        "startAt": eval_state["startAt"],
        "endAt": eval_state["endAt"],
        "sessionStatus": eval_state["sessionStatus"],
        "isLocked": eval_state["isLocked"],
        "effectiveCheckinOpen": eval_state["effectiveCheckinOpen"],
        "canTeacherMarkAttendance": eval_state["canTeacherMarkAttendance"],
        "canTeacherOpenCheckin": eval_state["canTeacherOpenCheckin"],
        "checkinClosedReason": eval_state["checkinClosedReason"],
    }
