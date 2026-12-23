from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.db import execute_stmt, query_all, query_one, transaction
from app.responses import ApiError, parse_strict_int


def validate_text(value: Any, label: str, limit: int, *, required: bool = True) -> str:
    if not isinstance(value, str) or (required and not value.strip()) or len(value.strip()) > limit:
        raise ApiError("VALIDATION_ERROR", f"{label} không hợp lệ (tối đa {limit} ký tự).")
    return value.strip()


def validate_code(value: Any, label: str) -> str:
    code = validate_text(value, label, 32)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", code):
        raise ApiError(
            "VALIDATION_ERROR",
            f"{label} phải bắt đầu bằng chữ hoặc số, chỉ dùng A–Z, 0–9, dấu chấm, gạch dưới và gạch ngang.",
        )
    return code.upper()


def validate_active(value: Any) -> bool:
    if not isinstance(value, bool):
        raise ApiError("VALIDATION_ERROR", "Trạng thái hoạt động không hợp lệ.")
    return value


def positive_int(value: Any, label: str, limit: int = 4294967295) -> int:
    number = parse_strict_int(value)
    if number is None or not 1 <= number <= limit:
        raise ApiError("VALIDATION_ERROR", f"{label} phải là số nguyên từ 1 đến {limit}.")
    return number


def _local_time(value: Any) -> datetime:
    if isinstance(value, str) and re.fullmatch(r"[1-9]\d{3}-\d\d-\d\dT\d\d:\d\d(:00)?", value):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            pass
    raise ApiError("VALIDATION_ERROR", "Nhập ngày và giờ hợp lệ theo giờ Việt Nam.")


def list_facilities(conn: Connection) -> dict[str, list[dict[str, Any]]]:
    with transaction(conn):
        campuses = query_all(
            conn,
            """SELECT id, campus_code AS campusCode, name, is_active AS active
               FROM campuses ORDER BY campus_code""",
        )
        rooms = query_all(
            conn,
            """SELECT id, campus_id AS campusId, room_code AS roomCode, capacity, equipment,
                      is_active AS active FROM rooms ORDER BY campus_id, room_code""",
        )
        closures = query_all(
            conn,
            """SELECT id, room_id AS roomId, start_at AS startAt, end_at AS endAt, reason
               FROM room_closures ORDER BY start_at, id""",
        )
    for item in campuses + rooms:
        item["active"] = bool(item["active"])
    for closure in closures:
        for field in ("startAt", "endAt"):
            closure[field] = closure[field].isoformat(timespec="minutes")
    return {"campuses": campuses, "rooms": rooms, "closures": closures}


def lock_campus(conn: Connection, campus_id: int) -> dict[str, Any]:
    campus = query_one(
        conn, "SELECT * FROM campuses WHERE id = %s FOR UPDATE", (campus_id,)
    )
    if not campus:
        raise ApiError("CAMPUS_NOT_FOUND", "Không tìm thấy cơ sở.", 404)
    return campus


def _lock_room(conn: Connection, room_id: int) -> dict[str, Any]:
    room = query_one(conn, "SELECT * FROM rooms WHERE id = %s FOR UPDATE", (room_id,))
    if not room:
        raise ApiError("ROOM_NOT_FOUND", "Không tìm thấy phòng học.", 404)
    return room


def _lock_closure(conn: Connection, closure_id: int) -> dict[str, Any]:
    closure = query_one(
        conn, "SELECT * FROM room_closures WHERE id = %s FOR UPDATE", (closure_id,)
    )
    if not closure:
        raise ApiError("ROOM_CLOSURE_NOT_FOUND", "Không tìm thấy khoảng ngừng sử dụng.", 404)
    return closure


def save_campus(
    conn: Connection, user: dict[str, Any], body: dict[str, Any], campus_id: int | None = None
) -> int:
    code = validate_code(body.get("campusCode"), "Mã cơ sở")
    name = validate_text(body.get("name"), "Tên cơ sở", 120)
    active = validate_active(body.get("active"))
    with transaction(conn):
        if campus_id is None:
            action = "CREATE_CAMPUS"
            campus_id, _ = execute_stmt(
                conn, "INSERT INTO campuses (campus_code, name, is_active) VALUES (%s, %s, %s)",
                (code, name, active),
            )
        else:
            action = "UPDATE_CAMPUS"
            campus = lock_campus(conn, campus_id)
            if campus["campus_code"] != code:
                raise ApiError("VALIDATION_ERROR", "Không thể đổi mã cơ sở.")
            execute_stmt(
                conn, "UPDATE campuses SET name = %s, is_active = %s WHERE id = %s",
                (name, active, campus_id),
            )
        record_audit_log_strict(
            conn, user, action, "campuses", campus_id,
            f"Cơ sở {code}, tên {name}, hoạt động {int(active)}",
        )
    return campus_id


def save_room(
    conn: Connection, user: dict[str, Any], body: dict[str, Any], room_id: int | None = None
) -> int:
    campus_id = positive_int(body.get("campusId"), "ID cơ sở")
    code = validate_code(body.get("roomCode"), "Mã phòng")
    capacity = positive_int(body.get("capacity"), "Sức chứa", 65535)
    equipment = validate_text(body.get("equipment", ""), "Thiết bị", 500, required=False)
    active = validate_active(body.get("active"))
    with transaction(conn):
        if room_id is None:
            action = "CREATE_ROOM"
            lock_campus(conn, campus_id)
            room_id, _ = execute_stmt(
                conn,
                """INSERT INTO rooms (campus_id, room_code, capacity, equipment, is_active)
                   VALUES (%s, %s, %s, %s, %s)""",
                (campus_id, code, capacity, equipment, active),
            )
        else:
            action = "UPDATE_ROOM"
            room = _lock_room(conn, room_id)
            if room["campus_id"] != campus_id or room["room_code"] != code:
                raise ApiError("VALIDATION_ERROR", "Không thể đổi cơ sở hay mã phòng.")
            if capacity < room["capacity"] and query_one(
                conn,
                """SELECT id FROM classes WHERE room_id = %s AND status IN ('open', 'ongoing')
                   AND max_students > %s LIMIT 1""",
                (room_id, capacity),
            ):
                raise ApiError(
                    "ROOM_CAPACITY_EXCEEDED",
                    "Sức chứa mới thấp hơn sĩ số tối đa của lớp đang dùng phòng này.", 409,
                )
            execute_stmt(
                conn,
                "UPDATE rooms SET capacity = %s, equipment = %s, is_active = %s WHERE id = %s",
                (capacity, equipment, active, room_id),
            )
        record_audit_log_strict(
            conn, user, action, "rooms", room_id,
            f"Phòng {code} tại cơ sở #{campus_id}, sức chứa {capacity}, hoạt động {int(active)}",
        )
    return room_id


def _has_closure(
    conn: Connection, room_id: int, start: datetime | str, end: datetime | str,
    exclude_id: int | None = None,
) -> bool:
    # Treat intervals as [start, end) so back-to-back bookings stay valid.
    return query_one(
        conn,
        """SELECT id FROM room_closures
           WHERE room_id = %s AND start_at < %s AND end_at > %s AND id <> %s LIMIT 1""",
        (room_id, end, start, exclude_id or 0),
    ) is not None


def save_closure(
    conn: Connection, user: dict[str, Any], body: dict[str, Any], closure_id: int | None = None
) -> int:
    room_id = positive_int(body.get("roomId"), "ID phòng")
    start, end = _local_time(body.get("startAt")), _local_time(body.get("endAt"))
    reason = validate_text(body.get("reason"), "Lý do ngừng sử dụng", 255)
    if start >= end:
        raise ApiError("VALIDATION_ERROR", "Giờ kết thúc phải sau giờ bắt đầu.")
    with transaction(conn):
        # Both session creation and closures lock the room before checking availability.
        _lock_room(conn, room_id)
        if closure_id is not None and _lock_closure(conn, closure_id)["room_id"] != room_id:
            raise ApiError("VALIDATION_ERROR", "Không thể chuyển khoảng ngừng sang phòng khác.")
        if _has_closure(conn, room_id, start, end, closure_id):
            raise ApiError(
                "ROOM_CLOSURE_OVERLAP", "Thời gian trùng với khoảng ngừng sử dụng đã có.", 409
            )
        conflict = query_one(
            conn,
            """SELECT schedule_code FROM schedules
               WHERE room_id = %s AND start_at < %s AND end_at > %s
                 AND session_status IN ('scheduled', 'ongoing') LIMIT 1""",
            (room_id, end, start),
        )
        if conflict:
            raise ApiError(
                "ROOM_SCHEDULE_CONFLICT",
                f"Phòng đã có buổi học {conflict['schedule_code']} trong thời gian này.", 409,
            )
        if closure_id is None:
            action = "CREATE_ROOM_CLOSURE"
            closure_id, _ = execute_stmt(
                conn,
                """INSERT INTO room_closures (room_id, start_at, end_at, reason)
                   VALUES (%s, %s, %s, %s)""",
                (room_id, start, end, reason),
            )
        else:
            action = "UPDATE_ROOM_CLOSURE"
            execute_stmt(
                conn,
                "UPDATE room_closures SET start_at = %s, end_at = %s, reason = %s WHERE id = %s",
                (start, end, reason, closure_id),
            )
        record_audit_log_strict(
            conn, user, action, "room_closures", closure_id,
            f"Phòng #{room_id} ngừng sử dụng từ {start} đến {end}",
        )
    return closure_id


def delete_closure(conn: Connection, user: dict[str, Any], closure_id: int) -> None:
    with transaction(conn):
        row = _lock_closure(conn, closure_id)
        execute_stmt(conn, "DELETE FROM room_closures WHERE id = %s", (closure_id,))
        record_audit_log_strict(
            conn, user, "DELETE_ROOM_CLOSURE", "room_closures", closure_id,
            f"Xóa khoảng ngừng phòng #{row['room_id']} từ {row['start_at']} đến {row['end_at']}",
        )


def lock_available_room(
    conn: Connection, room_id: int, max_students: int, bounds: dict[str, str] | None = None
) -> tuple[dict[str, Any], str]:
    """Called inside the class/session transaction before writing its room snapshot."""
    room = _lock_room(conn, room_id)
    campus = lock_campus(conn, room["campus_id"])
    if not room["is_active"] or not campus["is_active"]:
        raise ApiError("ROOM_INACTIVE", "Phòng học hoặc cơ sở đã ngừng hoạt động.", 409)
    if max_students > room["capacity"]:
        raise ApiError(
            "ROOM_CAPACITY_EXCEEDED", f"Sĩ số tối đa vượt sức chứa {room['capacity']} của phòng.", 409
        )
    if bounds and _has_closure(conn, room_id, bounds["startAt"], bounds["endAt"]):
        raise ApiError("ROOM_CLOSED", "Phòng ngừng sử dụng trong thời gian này.", 409)
    return campus, room["room_code"]
