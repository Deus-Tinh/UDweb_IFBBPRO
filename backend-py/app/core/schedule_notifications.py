"""Personal schedule changes. Recipients are fixed at approval, access is checked again on read."""
from typing import Any

from pymysql.connections import Connection

from app.db import execute_stmt, query_all, serialize_rows
from app.responses import ApiError


def notify_change(conn: Connection, schedule_id: int, class_id: int, teacher_id: int) -> int:
    execute_stmt(
        conn, "INSERT INTO schedule_notifications (schedule_id, teacher_id) VALUES (%s,%s)",
        (schedule_id, teacher_id),
    )
    _, students = execute_stmt(
        conn, """INSERT INTO schedule_notifications (schedule_id, student_id)
                 SELECT %s, student_id FROM enrollments WHERE class_id=%s AND status='confirmed'""",
        (schedule_id, class_id),
    )
    return 1 + students


def _recipient(user: dict[str, Any]) -> tuple[str, int]:
    if user["role"] == "student" and user.get("studentId"):
        return """n.student_id=%s AND EXISTS (
            SELECT 1 FROM enrollments e WHERE e.student_id=n.student_id
            AND e.class_id=s.class_id AND e.status='confirmed')""", user["studentId"]
    if user["role"] == "teacher" and user.get("teacherId"):
        return """n.teacher_id=%s AND n.teacher_id=COALESCE(
            (SELECT teacher_id FROM session_assignments WHERE schedule_id=s.id AND status='active'),
            c.teacher_id)""", user["teacherId"]
    raise ApiError("FORBIDDEN", "Không có hồ sơ nhận thông báo lịch học.", 403)


def unread_changes(conn: Connection, user: dict[str, Any]) -> list[dict[str, Any]]:
    where, profile_id = _recipient(user)
    return serialize_rows(query_all(
        conn, f"""SELECT n.id, n.created_at AS createdAt, s.id AS scheduleId, s.title,
                         c.class_code AS classCode, old.event_date AS oldDate, old.time_slot AS oldTimeSlot,
                         s.event_date AS eventDate, s.time_slot AS timeSlot, s.location
                  FROM schedule_notifications n
                  JOIN schedules s ON s.id=n.schedule_id
                  JOIN schedules old ON old.id=s.makeup_for_schedule_id
                  JOIN classes c ON c.id=s.class_id
                  WHERE {where} AND n.read_at IS NULL AND s.session_status IN ('scheduled','ongoing')
                  ORDER BY n.id DESC""", (profile_id,),
    ))


def mark_read(conn: Connection, user: dict[str, Any], notification_id: int) -> None:
    where, profile_id = _recipient(user)
    _, changed = execute_stmt(
        conn, f"""UPDATE schedule_notifications n JOIN schedules s ON s.id=n.schedule_id
                  JOIN classes c ON c.id=s.class_id SET n.read_at=NOW()
                  WHERE n.id=%s AND {where} AND n.read_at IS NULL""", (notification_id, profile_id),
    )
    if not changed:
        raise ApiError("NOTICE_NOT_FOUND", "Không còn thông báo này trong danh sách chưa đọc.", 404)
