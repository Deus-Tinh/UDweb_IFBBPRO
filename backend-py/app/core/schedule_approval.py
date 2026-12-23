"""Keep drafts out of live schedules, attendance, holiday impacts and teacher/student views."""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.core.calendar import schedule_exclusions
from app.core.facilities import lock_available_room, positive_int, validate_text
from app.core.schedule_conflicts import schedule_mutex, validate_sessions
from app.core.schedule_helpers import insert_class_session, last_closed_version, parse_time_slot_bounds
from app.db import execute_stmt, query_all, query_one, query_scalar, serialize_rows, transaction
from app.responses import ApiError


def lock_schedule_class(conn: Connection, class_id: int) -> dict[str, Any]:
    cls = query_one(
        conn,
        """SELECT c.id, c.class_code, c.room_id, c.campus, c.room, c.max_students, c.status,
                  c.teacher_id, t.full_name AS teacher_name, t.is_active AS teacher_active
           FROM classes c LEFT JOIN teachers t ON t.id = c.teacher_id
           WHERE c.id = %s FOR UPDATE""",
        (class_id,),
    )
    if not cls:
        raise ApiError("CLASS_NOT_FOUND", "Không tìm thấy lớp học.", 404)
    return cls


def require_ready_class(conn: Connection, cls: dict[str, Any], *, whole_course: bool) -> None:
    if cls["status"] not in ("open", "ongoing") or not cls["teacher_active"]:
        raise ApiError("CLASS_NOT_READY", "Lớp cần đang mở hoặc đang học và có giáo viên hoạt động.", 409)
    if not whole_course:
        return
    if not cls["room_id"]:
        raise ApiError("CLASS_NOT_READY", "Chọn lớp đã gắn phòng để tạo lịch cả khóa.", 409)
    if query_scalar(
        conn,
        """SELECT id FROM schedules WHERE class_id = %s AND schedule_type = 'class_session'
           AND (session_status NOT IN ('cancelled','rescheduled') OR is_locked = 1)
           LIMIT 1 LOCK IN SHARE MODE""",
        (cls["id"],),
    ):
        raise ApiError("CLASS_HAS_SESSIONS", "Lớp đã có buổi học. Không thể tạo lại lịch tự động.", 409)


def list_reviews(conn: Connection) -> list[dict[str, Any]]:
    return serialize_rows(query_all(
        conn,
        """SELECT v.class_id AS classId, c.class_code AS classCode, v.version_no AS version,
                  v.status, v.created_at AS createdAt
           FROM schedule_versions v JOIN classes c ON c.id = v.class_id
           JOIN (SELECT class_id, MAX(version_no) AS latest FROM schedule_versions GROUP BY class_id) m
             ON m.class_id = v.class_id AND m.latest = v.version_no
           ORDER BY v.status IN ('draft','approved') DESC, v.id DESC""",
    ))


def get_versions(conn: Connection, class_id: int) -> list[dict[str, Any]]:
    rows = serialize_rows(query_all(
        conn,
        """SELECT version_no AS version, status, actor_user_id AS actorId, actor_name AS actorName,
                  reason, created_at AS createdAt, snapshot
           FROM schedule_versions WHERE class_id = %s ORDER BY version_no DESC""",
        (class_id,),
    ))
    for row in rows:
        row["snapshot"] = json.loads(row["snapshot"])
    return rows


def _append_version(
    conn: Connection, user: dict[str, Any], class_id: int, version: int,
    status: str, snapshot: dict[str, Any], reason: str,
) -> dict[str, Any]:
    row_id, _ = execute_stmt(
        conn,
        """INSERT INTO schedule_versions
           (class_id, version_no, status, snapshot, actor_user_id, actor_name, reason)
           VALUES (%s, %s, %s, %s, %s, %s, %s)""",
        (class_id, version, status, json.dumps(snapshot, ensure_ascii=False),
         user["id"], user["fullName"], reason),
    )
    record_audit_log_strict(
        conn, user, f"SCHEDULE_{status.upper()}", "schedule_versions", row_id,
        f"Lớp #{class_id}, phiên bản {version}, {len(snapshot['sessions'])} buổi. {reason}",
    )
    return {"id": row_id, "classId": class_id, "version": version, "status": status}


def save_draft(
    conn: Connection, user: dict[str, Any], cls: dict[str, Any], snapshot: dict[str, Any], reason: str,
) -> dict[str, Any]:
    version = last_closed_version(conn, cls["id"]) + 1
    snapshot.update({
        "roomId": cls["room_id"], "teacherId": cls["teacher_id"], "teacherName": cls["teacher_name"],
    })
    return _append_version(conn, user, cls["id"], version, "draft", snapshot, reason)


def _parse_lesson(raw: dict[str, Any]) -> dict[str, Any]:
    title = validate_text(raw.get("title"), "Nội dung buổi học", 180)
    day = validate_text(raw.get("eventDate"), "Ngày học", 10)
    slot = validate_text(raw.get("timeSlot"), "Ca học", 64)
    bounds = parse_time_slot_bounds(day, slot)
    if not bounds or not day.isascii() or day < "1000-01-01" or not slot.isascii():
        raise ApiError("VALIDATION_ERROR", "Ngày học hoặc khung giờ HH:MM - HH:MM không hợp lệ.")
    return {"title": title, "eventDate": day, "timeSlot": bounds["normalizedSlot"]}


def _validate_plan(
    conn: Connection, cls: dict[str, Any], snapshot: dict[str, Any],
) -> list[dict[str, str]]:
    require_ready_class(conn, cls, whole_course=snapshot["wholeCourse"])
    if cls["room_id"] != snapshot["roomId"] or cls["teacher_id"] != snapshot["teacherId"]:
        raise ApiError("CLASS_CHANGED", "Phòng hoặc giáo viên đã đổi. Hãy bỏ bản nháp và lập lại.", 409)

    campus = None
    location = f"{cls['room']} - {cls['campus']}"
    slots = {}
    if cls["room_id"]:
        campus, room = lock_available_room(conn, cls["room_id"], cls["max_students"])
        location = f"{room} - {campus['name']}"
        slots = {
            row["id"]: (str(row["start_time"]).zfill(8), str(row["end_time"]).zfill(8))
            for row in query_all(
                conn, """SELECT id, start_time, end_time FROM time_slots
                         WHERE campus_id = %s AND is_active = 1 ORDER BY id LOCK IN SHARE MODE""",
                (campus["id"],),
            )
        }
    if snapshot.get("location", location) != location:
        raise ApiError("CLASS_CHANGED", "Địa điểm đã thay đổi. Hãy bỏ bản nháp và lập lại.", 409)
    snapshot["location"] = validate_text(location, "Địa điểm", 160)

    intervals, parsed = [], []
    sessions = snapshot["sessions"]
    sessions.sort(key=lambda s: (s["eventDate"], s["timeSlot"]))
    for lesson in sessions:
        day = lesson["eventDate"]
        bounds = parse_time_slot_bounds(day, lesson["timeSlot"])
        if not bounds or (snapshot["wholeCourse"] and day < snapshot["startDate"]):
            raise ApiError("VALIDATION_ERROR", "Kiểm tra lại giờ học và ngày khai giảng.")
        hours = (bounds["startAt"][-8:], bounds["endAt"][-8:])
        # Generated lessons can be shorter than the configured slot. Preserve its identity.
        if lesson.get("timeSlotId") is not None:
            slot = slots.get(lesson["timeSlotId"])
            if not slot or slot[0] != hours[0] or slot[1] < hours[1]:
                raise ApiError("TIME_SLOT_UNAVAILABLE", f"Ca học ngày {day} đã thay đổi. Hãy sửa lịch.", 409)
        elif "timeSlotId" not in lesson:
            lesson["timeSlotId"] = next((key for key, value in slots.items() if value == hours), None)
        intervals.append((datetime.fromisoformat(bounds["startAt"]), datetime.fromisoformat(bounds["endAt"])))
        parsed.append(bounds)
    holidays, closures = schedule_exclusions(
        conn, campus["id"] if campus else None, cls["room_id"], intervals[0][0], max(end for _, end in intervals),
    )
    index = 0
    for start, end in intervals:
        if start.date() in holidays:
            raise ApiError("HOLIDAY", f"{start:%d/%m/%Y} là ngày nghỉ: {holidays[start.date()]}.", 409)
        if campus and not campus["study_days"] & (1 << start.weekday()):
            raise ApiError("NON_STUDY_DAY", f"Cơ sở không tổ chức lớp ngày {start:%d/%m/%Y}.", 409)
        while index < len(closures) and closures[index]["end_at"] <= start:
            index += 1
        if index < len(closures) and closures[index]["start_at"] < end:
            raise ApiError("ROOM_CLOSED", f"Phòng ngừng sử dụng ngày {start:%d/%m/%Y}.", 409)
    validate_sessions(conn, cls["id"], intervals)
    return parsed


def create_single_draft(
    conn: Connection, user: dict[str, Any], body: dict[str, Any],
) -> dict[str, Any]:
    class_id = positive_int(body.get("classId"), "ID lớp")
    lesson = _parse_lesson(body)
    with schedule_mutex(conn), transaction(conn):
        cls = lock_schedule_class(conn, class_id)
        snapshot = {
            "wholeCourse": False, "roomId": cls["room_id"], "teacherId": cls["teacher_id"],
            "sessions": [lesson],
        }
        _validate_plan(conn, cls, snapshot)
        return save_draft(conn, user, cls, snapshot, "Lập lịch một buổi.")


def _publish(
    conn: Connection, user: dict[str, Any], class_id: int, snapshot: dict[str, Any],
    parsed: list[dict[str, str]],
) -> None:
    sessions = snapshot["sessions"]
    for lesson, bounds in zip(sessions, parsed, strict=True):
        lesson["scheduleId"], lesson["scheduleCode"] = insert_class_session(
            conn, class_id, snapshot["roomId"], lesson["timeSlotId"], lesson["title"],
            lesson["eventDate"], bounds, snapshot["location"], "Lịch học đã được Giáo vụ duyệt.",
        )
    if snapshot["wholeCourse"]:
        execute_stmt(
            conn, "UPDATE classes SET start_date = %s, end_date = %s WHERE id = %s",
            (snapshot["startDate"], sessions[-1]["eventDate"], class_id),
        )
        record_audit_log_strict(
            conn, user, "GENERATE_SCHEDULE", "classes", class_id,
            f"Công bố {len(sessions)} buổi từ {snapshot['startDate']} đến {sessions[-1]['eventDate']}.",
        )
    else:
        execute_stmt(
            conn,
            """UPDATE classes SET end_date = GREATEST(COALESCE(end_date, start_date), %s)
               WHERE id = %s""",
            (sessions[-1]["eventDate"], class_id),
        )


def review_schedule(
    conn: Connection, user: dict[str, Any], class_id: int, body: dict[str, Any],
) -> dict[str, Any]:
    action = body.get("action")
    statuses = {"edit": "draft", "approve": "approved", "publish": "published", "discard": "discarded"}
    if not isinstance(action, str) or action not in statuses:
        raise ApiError("VALIDATION_ERROR", "Thao tác duyệt lịch không hợp lệ.")
    expected = positive_int(body.get("expectedVersion"), "Phiên bản")
    reason = validate_text(body.get("reason"), "Lý do", 255)
    with schedule_mutex(conn), transaction(conn):
        cls = lock_schedule_class(conn, class_id)
        latest = query_one(
            conn,
            """SELECT version_no, status, snapshot FROM schedule_versions
               WHERE class_id = %s ORDER BY version_no DESC LIMIT 1 FOR UPDATE""",
            (class_id,),
        )
        if not latest:
            raise ApiError("VERSION_NOT_FOUND", "Lớp chưa có bản nháp.", 404)
        if latest["version_no"] != expected:
            raise ApiError("VERSION_CHANGED", "Lịch đã thay đổi. Hãy tải lại phiên bản mới nhất.", 409)
        state = latest["status"]
        if (state not in ("draft", "approved") or (action == "approve" and state != "draft")
                or (action == "publish" and state != "approved")):
            raise ApiError("INVALID_REVIEW_STATE", "Không thể thực hiện thao tác ở trạng thái này.", 409)

        snapshot = json.loads(latest["snapshot"])
        if action == "edit":
            sessions = snapshot["sessions"]
            index = positive_int(body.get("lessonNumber"), "Số thứ tự buổi", len(sessions)) - 1
            lesson = _parse_lesson(body)
            if lesson["timeSlot"] == sessions[index]["timeSlot"]:
                lesson["timeSlotId"] = sessions[index]["timeSlotId"]
            sessions[index] = lesson
        if action != "discard":
            parsed = _validate_plan(conn, cls, snapshot)
            if action == "publish":
                _publish(conn, user, class_id, snapshot, parsed)
        return _append_version(conn, user, class_id, expected + 1, statuses[action], snapshot, reason)
