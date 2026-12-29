from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any

from pymysql.connections import Connection

from app.db import query_all, query_one, query_scalar
from app.responses import ApiError


@contextmanager
def schedule_mutex(conn: Connection) -> Iterator[None]:
    """Serialize competing resource checks before taking a REPEATABLE READ snapshot.

    The database-scoped advisory lock also covers different API processes. Acquire
    before BEGIN and release after commit/rollback, never while a client reviews a plan.
    """
    if query_scalar(conn, "SELECT GET_LOCK(CONCAT('lh04:', LEFT(DATABASE(), 59)), 10)") != 1:
        raise ApiError("SCHEDULE_BUSY", "Lịch đang được cập nhật. Vui lòng thử lại.", 409)
    try:
        yield
    finally:
        query_scalar(conn, "SELECT RELEASE_LOCK(CONCAT('lh04:', LEFT(DATABASE(), 59)))")


@dataclass(frozen=True)
class _Session:
    start: datetime
    end: datetime
    info: dict[str, Any]
    unresolved: bool = False

    def require_time(self) -> None:
        if self.unresolved:
            raise ApiError(
                "SCHEDULE_TIME_UNRESOLVED",
                f"Chưa xác định được giờ của buổi học ngày {self.start:%d/%m/%Y}. "
                "Cần kiểm tra lịch cũ trước khi tiếp tục.",
                409,
            )

    def reject(self, code: str, reason: str, other: _Session | None = None) -> None:
        # A user may not be allowed to see the conflicting class or its participants.
        self.require_time()
        if other:
            other.require_time()
        raise ApiError(code, f"{self.start:%d/%m/%Y %H:%M} – {self.end:%H:%M}: {reason}", 409)


_UNSET = object()

_ACTIVE_SESSIONS = """
    SELECT s.id, s.start_at, s.end_at, s.event_date, s.time_slot, s.class_id,
           COALESCE(sa.teacher_id, c.teacher_id) AS teacher_id,
           r.id AS room_id, r.campus_id, cp.travel_minutes,
           COALESCE(cp.name, c.campus) AS campus, COALESCE(r.room_code, c.room) AS room
    FROM schedules s JOIN classes c ON c.id = s.class_id
    LEFT JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
    LEFT JOIN rooms r ON r.id = COALESCE(s.room_id, c.room_id)
    LEFT JOIN campuses cp ON cp.id = r.campus_id
    WHERE s.schedule_type = 'class_session' AND s.session_status IN ('scheduled','ongoing')
"""


def _sessions(rows: list[dict[str, Any]]) -> Iterator[_Session]:
    for row in rows:
        start, end = row["start_at"], row["end_at"]
        if not start or not end or end <= start:
            # Pre-migration rows can have only an event_date and a text time_slot.
            try:
                start, end = (
                    datetime.combine(row["event_date"], time.fromisoformat(value.strip()))
                    for value in row["time_slot"].split("-")
                )
            except ValueError:
                start = end = None
        if start and end and not start.tzinfo and not end.tzinfo and end > start:
            yield _Session(start, end, row)
        else:
            # Use the date only to find potential conflicts. Never charge a full day of teaching.
            day = row["event_date"]
            yield _Session(datetime.combine(day, time.min), datetime.combine(day, time.max), row, unresolved=True)


def resolve_session_interval(row: dict[str, Any]) -> tuple[datetime, datetime]:
    """Return concrete [start, end) bounds for a session or fail with SCHEDULE_TIME_UNRESOLVED."""
    session = next(_sessions([row]))
    session.require_time()
    return session.start, session.end


def _same(a: dict[str, Any], b: dict[str, Any], key: str) -> bool:
    if a[key + "_id"] is not None and b[key + "_id"] is not None:
        return a[key + "_id"] == b[key + "_id"]
    return a[key].strip().casefold() == b[key].strip().casefold()


def _check_pair(
    new: _Session,
    old: _Session,
    *,
    student: bool,
    enrollment: bool = False,
    check_room_and_class: bool = True,
) -> None:
    a, b = new.info, old.info
    teacher = not enrollment and a["teacher_id"] is not None and a["teacher_id"] == b["teacher_id"]
    if new.start < old.end and old.start < new.end:
        if not enrollment:
            if check_room_and_class:
                if a["class_id"] == b["class_id"]:
                    new.reject("CLASS_CONFLICT", "Lớp đã có buổi học trùng giờ.", old)
                if _same(a, b, "campus") and _same(a, b, "room"):
                    new.reject("ROOM_CONFLICT", "Phòng đã được sử dụng trong khung giờ này.", old)
            if teacher:
                new.reject("TEACHER_CONFLICT", "Giáo viên đã có lịch dạy trùng giờ.", old)
        if student:
            new.reject("STUDENT_CONFLICT", "Học viên đã có lịch học trùng giờ.", old)
    elif (teacher or student) and not _same(a, b, "campus"):
        required = max(a["travel_minutes"] or 0, b["travel_minutes"] or 0)
        if max(new.start - old.end, old.start - new.end) < timedelta(minutes=required):
            code = "TEACHER_TRAVEL_TIME" if teacher else "STUDENT_TRAVEL_TIME"
            person = "Giáo viên" if teacher else "Học viên"
            new.reject(code, f"{person} cần ít nhất {required} phút di chuyển giữa hai cơ sở.", old)


def _nearby(index: dict[int, list[_Session]], start: datetime) -> Iterator[_Session]:
    # Sessions start/end on the same day. Travel buffers can extend up to 24 hours.
    day = start.toordinal()
    for key in (day, day - 1, day + 1):
        yield from index.get(key, ())


def validate_enrollment(conn: Connection, class_id: int, student_id: int) -> None:
    rows = query_all(
        conn,
        _ACTIVE_SESSIONS + """
          AND (s.class_id = %s OR s.class_id IN
              (SELECT class_id FROM enrollments WHERE student_id = %s AND status = 'confirmed'))
          ORDER BY s.event_date, s.start_at""",
        (class_id, student_id),
    )
    proposed = []
    index: dict[int, list[_Session]] = defaultdict(list)
    for session in _sessions(rows):
        if session.info["class_id"] == class_id:
            proposed.append(session)
        else:
            index[session.start.toordinal()].append(session)
    for new in proposed:
        for old in _nearby(index, new.start):
            _check_pair(new, old, student=True, enrollment=True)


def _equipment(raw: str | None) -> set[str]:
    return {item.strip().casefold() for item in (raw or "").split(",") if item.strip()}


def _check_availability(new: _Session, windows: list[dict[str, Any]]) -> None:
    if not windows:
        return
    midnight = datetime.combine(new.start.date(), time.min)
    start, end = new.start - midnight, new.end - midnight
    available_until = start
    restricted = False
    for window in windows:
        available = window["availability_type"] == "available"
        restricted = restricted or available
        if window["day_of_week"] != new.start.isoweekday():
            continue
        left, right = window["start_time"], window["end_time"]
        if not available and left < end and right > start:
            new.reject("TEACHER_UNAVAILABLE", "Giáo viên đã báo bận trong khung giờ này.")
        if available and left <= available_until < right:
            available_until = right
    if restricted and available_until < end:
        new.reject("TEACHER_UNAVAILABLE", "Buổi học nằm ngoài giờ rảnh của giáo viên.")


def validate_sessions(
    conn: Connection,
    class_id: int,
    intervals: list[tuple[datetime, datetime]],
    *,
    room_id: int | None | object = _UNSET,
    teacher_id: int | None | object = _UNSET,
    exclude_schedule_id: int | None = None,
    planned_moves: dict[int, tuple[datetime, datetime]] | None = None,
    check_equipment: bool = True,
    check_room_and_class: bool = True,
    check_students: bool = True,
) -> None:
    """Check a manual session, adjustment, or chronological series before inserting any rows."""
    info = query_one(
        conn,
        """SELECT c.id AS class_id, c.teacher_id, c.course_id, c.room_id, c.campus AS class_campus,
                  c.room AS class_room, co.required_equipment
           FROM classes c JOIN courses co ON co.id = c.course_id
           WHERE c.id = %s""",
        (class_id,),
    )
    if not info:
        raise ApiError("CLASS_NOT_FOUND", "Không tìm thấy lớp học.", 404)

    effective_room_id = info["room_id"] if room_id is _UNSET else room_id
    effective_teacher_id = info["teacher_id"] if teacher_id is _UNSET else teacher_id
    info["room_id"] = effective_room_id
    info["teacher_id"] = effective_teacher_id
    info["campus_id"] = None
    info["travel_minutes"] = 0
    info["campus"] = info["class_campus"]
    info["room"] = info["class_room"]
    info["equipment"] = ""
    if effective_room_id is not None:
        room_row = query_one(
            conn,
            """SELECT r.id AS room_id, r.campus_id, cp.travel_minutes,
                      cp.name AS campus, r.room_code AS room, r.equipment
               FROM rooms r JOIN campuses cp ON cp.id = r.campus_id
               WHERE r.id = %s""",
            (effective_room_id,),
        )
        if room_row:
            info.update(room_row)

    info["is_active"] = 0
    info["max_daily_minutes"] = None
    info["max_weekly_minutes"] = None
    if effective_teacher_id is not None:
        teacher_row = query_one(
            conn,
            "SELECT is_active, max_daily_minutes, max_weekly_minutes FROM teachers WHERE id = %s",
            (effective_teacher_id,),
        )
        if teacher_row:
            info.update(teacher_row)

    first = _Session(*intervals[0], info)
    if check_equipment and (_equipment(info["required_equipment"]) - _equipment(info["equipment"])):
        first.reject("EQUIPMENT_MISSING", "Phòng thiếu thiết bị bắt buộc của khóa học.")
    teacher = info["teacher_id"]
    if info["room_id"] and not info["is_active"]:
        first.reject("CLASS_NOT_READY", "Lớp cần có giáo viên đang hoạt động.")
    qualifications = (
        query_all(conn, "SELECT course_id FROM teacher_qualifications WHERE teacher_id = %s", (teacher,))
        if teacher is not None else []
    )
    if qualifications and not any(q["course_id"] == info["course_id"] for q in qualifications):
        first.reject("TEACHER_UNQUALIFIED", "Giáo viên chưa đủ chuyên môn cho khóa học này.")
    windows = (
        query_all(
            conn,
            """SELECT day_of_week, start_time, end_time, availability_type
               FROM teacher_availability WHERE teacher_id = %s ORDER BY start_time""",
            (teacher,),
        )
        if teacher is not None else []
    )
    approved_leaves = (
        query_all(
            conn,
            """SELECT id, start_at, end_at
               FROM teacher_leave_requests
               WHERE teacher_id = %s AND status = 'approved'
                 AND start_at < %s AND end_at > %s""",
            (teacher, intervals[-1][1], first.start),
        )
        if teacher is not None else []
    )
    peers: set[int] = set()
    if check_students:
        peers = {
            row["class_id"] for row in query_all(
                conn,
                """SELECT DISTINCT other.class_id FROM enrollments mine
                   JOIN enrollments other ON other.student_id = mine.student_id
                   WHERE mine.class_id = %s AND mine.status = 'confirmed'
                     AND other.class_id <> mine.class_id AND other.status = 'confirmed'""",
                (class_id,),
            )
        }
    # One bounded read covers every affected ISO week and both travel boundaries.
    last = intervals[-1][1]
    lower = date.fromordinal(max(1, first.start.toordinal() - first.start.isoweekday()))
    upper = date.fromordinal(min(date.max.toordinal(), last.toordinal() + 8 - last.isoweekday()))
    sql = _ACTIVE_SESSIONS + " AND (s.event_date BETWEEN %s AND %s"
    params: list[Any] = [lower, upper]
    # A preview never writes placeholder rows. Include earlier proposals that enter this
    # week, even when their original dates lie outside the load calculation window.
    if planned_moves:
        incoming = [key for key, (start, _) in planned_moves.items() if lower <= start.date() <= upper]
        if incoming:
            sql += " OR s.id IN (" + ",".join(["%s"] * len(incoming)) + ")"
            params.extend(incoming)
    sql += ")"
    if exclude_schedule_id is not None:
        sql += " AND s.id <> %s"
        params.append(exclude_schedule_id)
    rows = query_all(conn, sql, tuple(params))
    if planned_moves:
        for row in rows:
            if row["id"] in planned_moves:
                row["start_at"], row["end_at"] = planned_moves[row["id"]]
                row["event_date"] = row["start_at"].date()
    index: dict[int, list[_Session]] = defaultdict(list)
    daily: dict[date, timedelta] = defaultdict(timedelta)
    weekly: dict[tuple[int, int], timedelta] = defaultdict(timedelta)
    for old in _sessions(rows):
        index[old.start.toordinal()].append(old)
        if teacher and old.info["teacher_id"] == teacher:
            if old.unresolved:
                # Same-day checks are handled by _check_pair. The weekly cap spans other days.
                if info["max_weekly_minutes"] and any(
                    start.isocalendar()[:2] == old.start.isocalendar()[:2] for start, _ in intervals
                ):
                    old.require_time()
                continue
            daily[old.start.date()] += old.end - old.start
            weekly[old.start.isocalendar()[:2]] += old.end - old.start

    for start, end in intervals:
        new = _Session(start, end, info)
        for leave in approved_leaves:
            if leave["start_at"] < end and start < leave["end_at"]:
                new.reject(
                    "TEACHER_ON_APPROVED_LEAVE",
                    "Giáo viên đang trong thời gian nghỉ dạy đã được duyệt.",
                )
        _check_availability(new, windows)
        for old in _nearby(index, start):
            _check_pair(
                new, old,
                student=old.info["class_id"] in peers,
                check_room_and_class=check_room_and_class,
            )
        day, week = start.date(), start.isocalendar()[:2]
        daily[day] += end - start
        weekly[week] += end - start
        if info["max_daily_minutes"] and daily[day] > timedelta(minutes=info["max_daily_minutes"]):
            new.reject("TEACHER_DAILY_LIMIT", "Giáo viên vượt giới hạn giờ dạy trong ngày.")
        if info["max_weekly_minutes"] and weekly[week] > timedelta(minutes=info["max_weekly_minutes"]):
            new.reject("TEACHER_WEEKLY_LIMIT", "Giáo viên vượt giới hạn giờ dạy trong tuần.")
        index[start.toordinal()].append(new)
