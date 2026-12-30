from __future__ import annotations

from datetime import datetime
from typing import Any

from pymysql.connections import Connection

from app.core.schedule_notifications import notify_change
from app.core.audit import record_audit_log_strict
from app.core.auth import is_valid_ymd_date
from app.core.calendar import resolve_session_slot
from app.core.facilities import lock_available_room, positive_int, validate_text
from app.core.schedule_conflicts import (
    resolve_session_interval,
    schedule_mutex,
    validate_sessions,
)
from app.core.schedule_helpers import insert_class_session, parse_time_slot_bounds
from app.db import execute_stmt, query_all, query_one, query_scalar, serialize_rows, transaction
from app.responses import ApiError


def _validate_reason(raw: Any) -> str:
    if not isinstance(raw, str):
        raise ApiError("VALIDATION_ERROR", "Vui lòng nhập lý do thực hiện (tối đa 255 ký tự).")
    reason = raw.strip()
    if not reason or len(reason) > 255:
        raise ApiError("VALIDATION_ERROR", "Vui lòng nhập lý do thực hiện (tối đa 255 ký tự).")
    return reason


def _validate_optional_title(raw: Any, fallback: str) -> str:
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return fallback[:180]
    if not isinstance(raw, str):
        raise ApiError("VALIDATION_ERROR", "Tiêu đề buổi học không hợp lệ.")
    title = raw.strip()
    if len(title) > 180:
        raise ApiError("VALIDATION_ERROR", "Tiêu đề buổi học tối đa 180 ký tự.")
    return title


def _parse_target_slot(body: dict[str, Any]) -> tuple[str, dict[str, str]]:
    raw_date = body.get("eventDate")
    if (
        not isinstance(raw_date, str)
        or not raw_date.isascii()
        or raw_date < "1000-01-01"
        or not is_valid_ymd_date(raw_date)
    ):
        raise ApiError("VALIDATION_ERROR", "Ngày học phải hợp lệ theo định dạng YYYY-MM-DD.")
    raw_slot = body.get("timeSlot")
    if not isinstance(raw_slot, str) or not raw_slot.strip():
        raise ApiError("VALIDATION_ERROR", "Vui lòng chọn khung giờ học (HH:MM - HH:MM).")
    bounds = parse_time_slot_bounds(raw_date, raw_slot)
    if bounds is None:
        raise ApiError(
            "VALIDATION_ERROR",
            "Ca học phải đúng định dạng HH:MM - HH:MM (giờ kết thúc sau giờ bắt đầu).",
        )
    return raw_date, bounds


def _load_teacher(conn: Connection, teacher_id: int) -> dict[str, Any]:
    row = query_one(
        conn,
        "SELECT id, full_name, is_active FROM teachers WHERE id = %s LOCK IN SHARE MODE",
        (teacher_id,),
    )
    if not row:
        raise ApiError("TEACHER_NOT_FOUND", "Không tìm thấy giáo viên.", 404)
    if not bool(row["is_active"]):
        raise ApiError("TEACHER_INACTIVE", "Giáo viên đang ngừng hoạt động.", 409)
    return row


def _teacher_name(conn: Connection, teacher_id: int | None) -> str | None:
    if teacher_id is None:
        return None
    val = query_scalar(conn, "SELECT full_name FROM teachers WHERE id = %s", (teacher_id,))
    return str(val) if val is not None else None


def load_class_session_for_update(
    conn: Connection, schedule_id: int
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any] | None]:
    orig = query_one(
        conn,
        """SELECT id, class_id, room_id, schedule_type, schedule_code, title, event_date,
                  time_slot, time_slot_id, start_at, end_at, location, session_status,
                  is_locked, checkin_open, makeup_for_schedule_id, summary
           FROM schedules
           WHERE id = %s FOR UPDATE""",
        (schedule_id,),
    )
    if not orig or orig["schedule_type"] != "class_session" or orig["class_id"] is None:
        raise ApiError("SCHEDULE_NOT_FOUND", "Không tìm thấy buổi học.", 404)
    cls = query_one(
        conn,
        """SELECT id, class_code, teacher_id, room_id, campus, room, max_students, status
           FROM classes WHERE id = %s FOR UPDATE""",
        (orig["class_id"],),
    )
    if not cls:
        raise ApiError("CLASS_NOT_FOUND", "Không tìm thấy lớp học.", 404)
    active_sa = query_one(
        conn,
        """SELECT id, teacher_id, assignment_role, status
           FROM session_assignments
           WHERE schedule_id = %s AND status = 'active'
           FOR UPDATE""",
        (schedule_id,),
    )
    return orig, cls, active_sa


def _assert_no_attendance(conn: Connection, schedule_id: int) -> None:
    if query_scalar(conn, "SELECT 1 FROM attendance WHERE schedule_id = %s LIMIT 1", (schedule_id,)):
        raise ApiError(
            "SESSION_HAS_ATTENDANCE",
            "Buổi học đã có dữ liệu điểm danh, không thể dời hoặc hủy.",
            409,
        )


def _sync_class_end_date(conn: Connection, class_id: int) -> str | None:
    max_date = query_scalar(
        conn,
        """SELECT MAX(event_date) FROM schedules
           WHERE class_id = %s AND schedule_type = 'class_session'
             AND session_status IN ('scheduled', 'ongoing', 'completed')""",
        (class_id,),
    )
    if max_date is None:
        return None
    execute_stmt(conn, "UPDATE classes SET end_date = %s WHERE id = %s", (max_date, class_id))
    return max_date.isoformat() if hasattr(max_date, "isoformat") else str(max_date)


def _resolve_target_room_and_teacher(
    conn: Connection,
    body: dict[str, Any],
    orig: dict[str, Any],
    cls: dict[str, Any],
    default_teacher_id: int | None,
) -> tuple[int | None, int | None, dict[str, Any] | None]:
    raw_room = body.get("roomId")
    if raw_room is not None:
        target_room_id: int | None = positive_int(raw_room, "ID phòng")
    else:
        target_room_id = orig["room_id"] if orig["room_id"] is not None else cls["room_id"]

    raw_teacher = body.get("teacherId")
    teacher_row: dict[str, Any] | None = None
    if raw_teacher is not None:
        target_teacher_id: int | None = positive_int(raw_teacher, "ID giáo viên")
        teacher_row = _load_teacher(conn, target_teacher_id)
    else:
        target_teacher_id = default_teacher_id
    return target_room_id, target_teacher_id, teacher_row


def reschedule_session(
    conn: Connection, user: dict[str, Any], schedule_id: int, body: dict[str, Any]
) -> dict[str, Any]:
    with schedule_mutex(conn), transaction(conn):
        return reschedule_in_transaction(conn, user, schedule_id, body)


def reschedule_in_transaction(
    conn: Connection, user: dict[str, Any], schedule_id: int, body: dict[str, Any],
    *, private_reason: bool = False,
) -> dict[str, Any]:
    """Caller holds schedule_mutex and the transaction for one or more moves."""
    event_date, bounds = _parse_target_slot(body)
    reason = _validate_reason(body.get("reason"))
    start_dt = datetime.fromisoformat(bounds["startAt"])
    end_dt = datetime.fromisoformat(bounds["endAt"])

    orig, cls, active_sa = load_class_session_for_update(conn, schedule_id)
    if orig["session_status"] not in ("scheduled", "ongoing"):
        raise ApiError(
            "SESSION_NOT_MODIFIABLE",
            "Chỉ có thể dời các buổi học đang ở trạng thái đã xếp hoặc đang học.",
            409,
        )
    if bool(orig["is_locked"]):
        raise ApiError("SESSION_LOCKED", "Buổi học đã bị khóa, không thể dời lịch.", 403)
    _assert_no_attendance(conn, schedule_id)

    current_teacher_id = active_sa["teacher_id"] if active_sa else cls["teacher_id"]
    target_room_id, target_teacher_id, _ = _resolve_target_room_and_teacher(
        conn, body, orig, cls, current_teacher_id
    )
    location = str(orig["location"])
    campus = None
    if target_room_id is not None:
        campus, room_code = lock_available_room(conn, target_room_id, cls["max_students"], bounds)
        location = f"{room_code} - {campus['name']}"
    slot_id = resolve_session_slot(conn, campus, event_date, bounds)

    validate_sessions(
        conn,
        int(cls["id"]),
        [(start_dt, end_dt)],
        room_id=target_room_id,
        teacher_id=target_teacher_id,
        exclude_schedule_id=schedule_id,
    )

    execute_stmt(
        conn,
        "UPDATE schedules SET session_status = 'rescheduled', checkin_open = 0 WHERE id = %s",
        (schedule_id,),
    )
    if active_sa:
        execute_stmt(
            conn,
            "UPDATE session_assignments SET status = 'cancelled' WHERE id = %s",
            (active_sa["id"],),
        )

    title = _validate_optional_title(body.get("title"), str(orig["title"]))
    summary = f"Dời từ {orig['schedule_code']} ({orig['event_date']} {orig['time_slot']})."
    if not private_reason:
        summary += f" Lý do: {reason}"
    new_id, new_code = insert_class_session(
        conn,
        int(cls["id"]),
        target_room_id,
        slot_id,
        title,
        event_date,
        bounds,
        location,
        summary,
        checkin_open=0,
    )
    execute_stmt(
        conn,
        "UPDATE schedules SET makeup_for_schedule_id = %s WHERE id = %s",
        (schedule_id, new_id),
    )
    is_substitute = target_teacher_id is not None and target_teacher_id != cls["teacher_id"]
    if is_substitute:
        execute_stmt(
            conn,
            """INSERT INTO session_assignments
               (schedule_id, teacher_id, assignment_role, status, assigned_by_user_id, reason)
               VALUES (%s, %s, 'substitute', 'active', %s, %s)""",
            (new_id, target_teacher_id, user["id"], reason),
        )

    end_date = _sync_class_end_date(conn, int(cls["id"]))
    primary_teacher_id = cls["teacher_id"]
    teacher_name = _teacher_name(conn, target_teacher_id)
    primary_teacher_name = _teacher_name(conn, primary_teacher_id)

    record_audit_log_strict(
        conn,
        user,
        "RESCHEDULE_SESSION",
        "schedules",
        new_id,
        f"Dời buổi {orig['schedule_code']} -> {new_code} ({event_date} {bounds['normalizedSlot']}). Lý do: {reason}",
    )

    return {
        "id": new_id,
        "scheduleCode": new_code,
        "originalScheduleId": schedule_id,
        "notificationCount": notify_change(conn, new_id, cls["id"], target_teacher_id),
        "sessionStatus": "scheduled",
        "eventDate": event_date,
        "timeSlot": bounds["normalizedSlot"],
        "location": location,
        "teacherId": target_teacher_id,
        "teacherName": teacher_name,
        "primaryTeacherId": primary_teacher_id,
        "primaryTeacherName": primary_teacher_name,
        "isSubstitute": is_substitute,
        "endDate": end_date,
    }


def assign_substitute(
    conn: Connection, user: dict[str, Any], schedule_id: int, body: dict[str, Any]
) -> dict[str, Any]:
    teacher_id = positive_int(body.get("teacherId"), "ID giáo viên")
    reason = _validate_reason(body.get("reason"))

    with schedule_mutex(conn), transaction(conn):
        orig, cls, active_sa = load_class_session_for_update(conn, schedule_id)
        if orig["session_status"] not in ("scheduled", "ongoing"):
            raise ApiError(
                "SESSION_NOT_MODIFIABLE",
                "Chỉ có thể phân công dạy thay cho buổi đang ở trạng thái đã xếp hoặc đang học.",
                409,
            )
        if bool(orig["is_locked"]):
            raise ApiError(
                "SESSION_LOCKED",
                "Buổi học đã bị khóa, không thể thay đổi giáo viên.",
                403,
            )

        teacher_row = _load_teacher(conn, teacher_id)
        current_teacher_id = active_sa["teacher_id"] if active_sa else cls["teacher_id"]
        if current_teacher_id == teacher_id:
            raise ApiError(
                "SAME_TEACHER_ASSIGNED",
                "Giáo viên này hiện đã phụ trách buổi học.",
                409,
            )

        start_dt, end_dt = resolve_session_interval(orig)
        effective_room_id = orig["room_id"] if orig["room_id"] is not None else cls["room_id"]
        validate_sessions(
            conn,
            int(cls["id"]),
            [(start_dt, end_dt)],
            room_id=effective_room_id,
            teacher_id=teacher_id,
            exclude_schedule_id=schedule_id,
            check_equipment=False,
            check_room_and_class=False,
            check_students=False,
        )

        if active_sa:
            execute_stmt(
                conn,
                "UPDATE session_assignments SET status = 'replaced' WHERE id = %s",
                (active_sa["id"],),
            )

        assignment_role = "primary" if teacher_id == cls["teacher_id"] else "substitute"
        assignment_id, _ = execute_stmt(
            conn,
            """INSERT INTO session_assignments
               (schedule_id, teacher_id, assignment_role, status, assigned_by_user_id, reason)
               VALUES (%s, %s, %s, 'active', %s, %s)""",
            (schedule_id, teacher_id, assignment_role, user["id"], reason),
        )
        primary_teacher_id = cls["teacher_id"]
        primary_teacher_name = _teacher_name(conn, primary_teacher_id)

        record_audit_log_strict(
            conn,
            user,
            "ASSIGN_SUBSTITUTE",
            "schedules",
            schedule_id,
            f"Phân công GV #{teacher_id} ({assignment_role}) buổi {orig['schedule_code']}. Lý do: {reason}",
        )

    return {
        "scheduleId": schedule_id,
        "assignmentId": assignment_id,
        "teacherId": teacher_id,
        "teacherName": str(teacher_row["full_name"]),
        "primaryTeacherId": primary_teacher_id,
        "primaryTeacherName": primary_teacher_name,
        "assignmentRole": assignment_role,
        "isSubstitute": assignment_role == "substitute",
    }


def cancel_session(
    conn: Connection, user: dict[str, Any], schedule_id: int, body: dict[str, Any]
) -> dict[str, Any]:
    reason = _validate_reason(body.get("reason"))

    with schedule_mutex(conn), transaction(conn):
        orig, cls, active_sa = load_class_session_for_update(conn, schedule_id)
        if orig["session_status"] not in ("scheduled", "ongoing"):
            raise ApiError(
                "SESSION_NOT_MODIFIABLE",
                "Chỉ có thể hủy buổi học đang ở trạng thái đã xếp hoặc đang học.",
                409,
            )
        if bool(orig["is_locked"]):
            raise ApiError("SESSION_LOCKED", "Buổi học đã bị khóa, không thể hủy.", 403)
        _assert_no_attendance(conn, schedule_id)

        execute_stmt(
            conn,
            "UPDATE schedules SET session_status = 'cancelled', checkin_open = 0 WHERE id = %s",
            (schedule_id,),
        )
        if active_sa:
            execute_stmt(
                conn,
                "UPDATE session_assignments SET status = 'cancelled' WHERE id = %s",
                (active_sa["id"],),
            )
        end_date = _sync_class_end_date(conn, int(cls["id"]))

        record_audit_log_strict(
            conn,
            user,
            "CANCEL_SESSION",
            "schedules",
            schedule_id,
            f"Hủy buổi {orig['schedule_code']} ({orig['event_date']} {orig['time_slot']}). Lý do: {reason}",
        )

    return {
        "id": schedule_id,
        "sessionStatus": "cancelled",
        "endDate": end_date,
    }


def create_makeup_session(
    conn: Connection, user: dict[str, Any], schedule_id: int, body: dict[str, Any]
) -> dict[str, Any]:
    event_date, bounds = _parse_target_slot(body)
    reason = _validate_reason(body.get("reason"))
    start_dt = datetime.fromisoformat(bounds["startAt"])
    end_dt = datetime.fromisoformat(bounds["endAt"])

    with schedule_mutex(conn), transaction(conn):
        orig, cls, _ = load_class_session_for_update(conn, schedule_id)
        if orig["is_locked"]:
            raise ApiError("SESSION_LOCKED", "Buổi học đã bị khóa, không thể xếp bù.", 403)
        if orig["session_status"] != "cancelled":
            raise ApiError(
                "SESSION_NOT_MODIFIABLE",
                "Chỉ có thể xếp học bù cho buổi học đã hủy.",
                409,
            )
        if query_scalar(
            conn,
            "SELECT id FROM schedules WHERE makeup_for_schedule_id = %s LIMIT 1 FOR UPDATE",
            (schedule_id,),
        ):
            raise ApiError(
                "MAKEUP_ALREADY_EXISTS",
                "Buổi học gốc này đã có buổi học bù liên kết.",
                409,
            )

        target_room_id, target_teacher_id, _ = _resolve_target_room_and_teacher(
            conn, body, orig, cls, cls["teacher_id"]
        )
        location = str(orig["location"])
        campus = None
        if target_room_id is not None:
            campus, room_code = lock_available_room(conn, target_room_id, cls["max_students"], bounds)
            location = f"{room_code} - {campus['name']}"
        slot_id = resolve_session_slot(conn, campus, event_date, bounds)

        validate_sessions(
            conn,
            int(cls["id"]),
            [(start_dt, end_dt)],
            room_id=target_room_id,
            teacher_id=target_teacher_id,
        )

        orig_title = str(orig["title"])
        default_title = orig_title if orig_title.startswith("Học bù:") else f"Học bù: {orig_title}"
        title = _validate_optional_title(body.get("title"), default_title)
        summary = f"Học bù cho {orig['schedule_code']} ({orig['event_date']} {orig['time_slot']}). Lý do: {reason}"
        new_id, new_code = insert_class_session(
            conn,
            int(cls["id"]),
            target_room_id,
            slot_id,
            title,
            event_date,
            bounds,
            location,
            summary,
            checkin_open=0,
        )
        execute_stmt(
            conn,
            "UPDATE schedules SET makeup_for_schedule_id = %s WHERE id = %s",
            (schedule_id, new_id),
        )
        is_substitute = target_teacher_id is not None and target_teacher_id != cls["teacher_id"]
        if is_substitute:
            execute_stmt(
                conn,
                """INSERT INTO session_assignments
                   (schedule_id, teacher_id, assignment_role, status, assigned_by_user_id, reason)
                   VALUES (%s, %s, 'substitute', 'active', %s, %s)""",
                (new_id, target_teacher_id, user["id"], reason),
            )

        end_date = _sync_class_end_date(conn, int(cls["id"]))
        primary_teacher_id = cls["teacher_id"]
        teacher_name = _teacher_name(conn, target_teacher_id)
        primary_teacher_name = _teacher_name(conn, primary_teacher_id)

        record_audit_log_strict(
            conn,
            user,
            "CREATE_MAKEUP_SESSION",
            "schedules",
            new_id,
            f"Xếp học bù {new_code} cho {orig['schedule_code']} ({event_date} {bounds['normalizedSlot']}). Lý do: {reason}",
        )

    return {
        "id": new_id,
        "scheduleCode": new_code,
        "makeupForScheduleId": schedule_id,
        "sessionStatus": "scheduled",
        "eventDate": event_date,
        "timeSlot": bounds["normalizedSlot"],
        "location": location,
        "teacherId": target_teacher_id,
        "teacherName": teacher_name,
        "primaryTeacherId": primary_teacher_id,
        "primaryTeacherName": primary_teacher_name,
        "isSubstitute": is_substitute,
        "endDate": end_date,
    }


def set_session_lock(
    conn: Connection, user: dict[str, Any], schedule_id: int, body: dict[str, Any]
) -> dict[str, Any]:
    locked = body.get("locked")
    if not isinstance(locked, bool):
        raise ApiError("VALIDATION_ERROR", "Trạng thái khóa phải là true hoặc false.")
    if not locked and user["role"] != "admin":
        raise ApiError("FORBIDDEN", "Chỉ Quản trị viên được mở khóa buổi học.", 403)
    reason = validate_text(body.get("reason"), "Lý do", 220)
    with schedule_mutex(conn), transaction(conn):
        session, _, _ = load_class_session_for_update(conn, schedule_id)
        if bool(session["is_locked"]) == locked:
            raise ApiError("LOCK_STATE_CHANGED", "Trạng thái khóa đã thay đổi. Hãy tải lại lịch.", 409)
        if locked and session["session_status"] in ("cancelled", "rescheduled"):
            raise ApiError("SESSION_NOT_MODIFIABLE", "Không khóa buổi đã hủy hoặc dời.", 409)
        execute_stmt(
            conn, "UPDATE schedules SET is_locked = %s, checkin_open = 0 WHERE id = %s",
            (locked, schedule_id),
        )
        record_audit_log_strict(
            conn, user, "LOCK_SESSION" if locked else "UNLOCK_SESSION",
            "schedules", schedule_id, f"{'Khóa' if locked else 'Mở khóa'} buổi học. Lý do: {reason}",
        )
    return {"id": schedule_id, "isLocked": locked, "checkinOpen": False}


def _fetch_chain_node(conn: Connection, schedule_id: int) -> dict[str, Any] | None:
    return query_one(
        conn,
        """SELECT s.id, s.schedule_code AS scheduleCode, s.title, s.event_date AS eventDate,
                  s.time_slot AS timeSlot, s.location, s.session_status AS sessionStatus,
                  s.is_locked AS isLocked, s.makeup_for_schedule_id AS makeupForScheduleId,
                  COALESCE(sa.teacher_id, c.teacher_id) AS teacherId,
                  COALESCE(st.full_name, pt.full_name) AS teacherName,
                  sa.assignment_role AS assignmentRole,
                  (sa.assignment_role = 'substitute') AS isSubstitute
           FROM schedules s
           JOIN classes c ON c.id = s.class_id
           LEFT JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
           LEFT JOIN teachers st ON st.id = sa.teacher_id
           LEFT JOIN teachers pt ON pt.id = c.teacher_id
           WHERE s.id = %s AND s.schedule_type = 'class_session'""",
        (schedule_id,),
    )


def get_session_history(conn: Connection, schedule_id: int) -> dict[str, Any]:
    current = _fetch_chain_node(conn, schedule_id)
    if not current:
        raise ApiError("SCHEDULE_NOT_FOUND", "Không tìm thấy buổi học.", 404)

    # Walk backwards to root with cycle protection.
    seen: set[int] = {int(current["id"])}
    root = current
    while root["makeupForScheduleId"] is not None:
        parent_id = int(root["makeupForScheduleId"])
        if parent_id in seen:
            break
        parent = _fetch_chain_node(conn, parent_id)
        if not parent:
            break
        seen.add(parent_id)
        root = parent

    # Walk forwards from root to leaf.
    chain_raw: list[dict[str, Any]] = [root]
    visited: set[int] = {int(root["id"])}
    cursor_id = int(root["id"])
    while True:
        child_id = query_scalar(
            conn,
            """SELECT id FROM schedules
               WHERE makeup_for_schedule_id = %s AND schedule_type = 'class_session'
               LIMIT 1""",
            (cursor_id,),
        )
        if child_id is None or int(child_id) in visited:
            break
        child = _fetch_chain_node(conn, int(child_id))
        if not child:
            break
        visited.add(int(child_id))
        chain_raw.append(child)
        cursor_id = int(child_id)

    chain = []
    for node in serialize_rows(chain_raw):
        node["isLocked"] = bool(node["isLocked"])
        node["isSubstitute"] = bool(node["isSubstitute"])
        chain.append(node)

    chain_ids = tuple(int(node["id"]) for node in chain)
    assignments = serialize_rows(
        query_all(
            conn,
            """SELECT sa.id, sa.schedule_id AS scheduleId, s.schedule_code AS scheduleCode,
                      sa.teacher_id AS teacherId, t.full_name AS teacherName,
                      sa.assignment_role AS assignmentRole, sa.status,
                      u.full_name AS assignedByName, sa.reason,
                      sa.created_at AS createdAt, sa.updated_at AS updatedAt
               FROM session_assignments sa
               JOIN schedules s ON s.id = sa.schedule_id
               JOIN teachers t ON t.id = sa.teacher_id
               LEFT JOIN users u ON u.id = sa.assigned_by_user_id
               WHERE sa.schedule_id IN %s
               ORDER BY sa.id ASC""",
            (chain_ids,),
        )
    )
    audit_logs = serialize_rows(
        query_all(
            conn,
            """SELECT id, actor_name AS actorName, actor_role AS actorRole, action,
                      target_id AS targetId, detail, created_at AS createdAt
               FROM audit_logs
               WHERE target_table = 'schedules' AND target_id IN %s
               ORDER BY id ASC""",
            (chain_ids,),
        )
    )
    return {"chain": chain, "assignments": assignments, "auditLogs": audit_logs}
