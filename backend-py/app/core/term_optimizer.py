"""LH13: Term-wide constraint-satisfaction & soft-objective schedule optimizer (Rule 10).

Hard constraints (100% enforced BEFORE soft scoring):
  1. Room active, capacity >= class.max_students, and room equipment satisfies course.required_equipment.
  2. Teacher active and qualified for class.course_id (when teacher_qualifications exist).
  3. Weekday pattern allowed by campus.study_days; skips campus/global holidays & room_closures.
  4. Zero room overlap, zero teacher overlap, zero student overlap (against both existing live sessions
     and newly scheduled classes in the same optimization batch).
  5. Teacher availability (LH04: respects 'unavailable' blocks and 'available' windows).
  6. Approved teacher leave requests (LH09: zero overlap with approved leaves).
  7. Teacher daily & weekly minute limits (LH04: max_daily_minutes, max_weekly_minutes).
  8. Inter-campus travel time buffers for teachers and students (LH04: max(travel_a, travel_b)).

Soft objectives (ranked only among hard-feasible candidates):
  - Keep existing class room (minimize room swaps)
  - Keep existing class teacher
  - Honor teacher declared available windows / preferred shift
  - Balance total assigned teaching load across teachers
  - Tight room-capacity fit (avoid wasting large auditoriums on small classes)
"""
from __future__ import annotations

import time as time_mod
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any

from pymysql.connections import Connection

from app.db import query_all, serialize_rows

DEFAULT_WEEKDAY_PATTERNS: list[list[int]] = [
    [1, 3, 5],  # Mon-Wed-Fri
    [2, 4, 6],  # Tue-Thu-Sat
    [1, 4],     # Mon-Thu
    [2, 5],     # Tue-Fri
    [6, 7],     # Sat-Sun
]

_MAX_CALENDAR_SCAN_DAYS = 540


def _norm_equipment(raw: str | None) -> set[str]:
    return {item.strip().casefold() for item in (raw or "").split(",") if item.strip()}


def _to_timedelta(val: Any) -> timedelta:
    if isinstance(val, timedelta):
        return val
    if isinstance(val, time):
        return timedelta(hours=val.hour, minutes=val.minute, seconds=val.second)
    parts = [int(p) for p in str(val).strip().split(":")[:3]]
    while len(parts) < 3:
        parts.append(0)
    return timedelta(hours=parts[0], minutes=parts[1], seconds=parts[2])


def _td_to_time(td: timedelta) -> time:
    total = int(td.total_seconds())
    h = (total // 3600) % 24
    m = (total % 3600) // 60
    s = total % 60
    return time(h, m, s)


@dataclass(frozen=True)
class RoomSpec:
    room_id: int
    campus_id: int
    campus_name: str
    room_code: str
    capacity: int
    equipment: frozenset[str]
    travel_minutes: int
    study_days: int


@dataclass(frozen=True)
class SlotSpec:
    slot_id: int
    campus_id: int
    slot_code: str
    start_td: timedelta
    end_td: timedelta


@dataclass(frozen=True)
class TeacherSpec:
    teacher_id: int
    teacher_code: str
    full_name: str
    max_daily_minutes: int | None
    max_weekly_minutes: int | None
    qualified_course_ids: frozenset[int]
    availability: tuple[tuple[int, timedelta, timedelta, str], ...]  # (dow, start_td, end_td, type)
    approved_leaves: tuple[tuple[datetime, datetime], ...]


@dataclass(frozen=True)
class ClassDemand:
    class_id: int
    class_code: str
    course_id: int
    course_code: str
    course_title: str
    max_students: int
    sessions_count: int
    required_equipment: frozenset[str]
    current_room_id: int | None
    current_teacher_id: int | None
    start_date: date
    student_ids: frozenset[int] = field(default_factory=frozenset)


def _interval_overlaps(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    return a_start < b_end and b_start < a_end


def _teacher_allows_window(
    teacher: TeacherSpec, day_dow: int, s_td: timedelta, e_td: timedelta
) -> bool:
    if not teacher.availability:
        return True
    available_until = s_td
    restricted = False
    for dow, left, right, a_type in teacher.availability:
        is_avail = a_type == "available"
        if is_avail:
            restricted = True
        if dow != day_dow:
            continue
        if not is_avail and left < e_td and right > s_td:
            return False
        if is_avail and left <= available_until < right:
            available_until = right
    if restricted and available_until < e_td:
        return False
    return True


def _check_campus_conflict_or_travel(
    existing_on_day: list[tuple[datetime, datetime, int, int]],
    start: datetime,
    end: datetime,
    campus_id: int,
    travel_minutes: int,
) -> bool:
    """Return True if there is a time overlap OR inter-campus travel violation."""
    for ex_start, ex_end, ex_campus, ex_travel in existing_on_day:
        if _interval_overlaps(start, end, ex_start, ex_end):
            return True
        if ex_campus != campus_id:
            req = max(travel_minutes, ex_travel)
            if req > 0 and max(start - ex_end, ex_start - end) < timedelta(minutes=req):
                return True
    return False


def solve_term_schedule(
    *,
    demands: list[ClassDemand],
    rooms: list[RoomSpec],
    slots_by_campus: dict[int, list[SlotSpec]],
    teachers: list[TeacherSpec],
    holidays_global: set[date],
    holidays_by_campus: dict[int, set[date]],
    room_closures: dict[int, list[tuple[datetime, datetime]]],
    existing_room_busy: dict[tuple[int, int], list[tuple[datetime, datetime]]],
    existing_teacher_busy: dict[tuple[int, int], list[tuple[datetime, datetime, int, int]]],
    existing_student_busy: dict[tuple[int, int], list[tuple[datetime, datetime, int, int]]],
    existing_teacher_daily: dict[tuple[int, date], int],
    existing_teacher_weekly: dict[tuple[int, int, int], int],
    duration_minutes: int = 120,
    weekday_patterns: list[list[int]] | None = None,
) -> dict[str, Any]:
    """Run deterministic MRV constraint solver with soft-objective ranking."""
    t0 = time_mod.perf_counter()
    patterns = weekday_patterns or DEFAULT_WEEKDAY_PATTERNS
    dur_td = timedelta(minutes=duration_minutes)

    # Mutable state grids updated as classes are placed
    room_busy: dict[tuple[int, int], list[tuple[datetime, datetime]]] = defaultdict(
        list, {k: list(v) for k, v in existing_room_busy.items()}
    )
    teacher_busy: dict[tuple[int, int], list[tuple[datetime, datetime, int, int]]] = defaultdict(
        list, {k: list(v) for k, v in existing_teacher_busy.items()}
    )
    student_busy: dict[tuple[int, int], list[tuple[datetime, datetime, int, int]]] = defaultdict(
        list, {k: list(v) for k, v in existing_student_busy.items()}
    )
    t_daily: dict[tuple[int, date], int] = defaultdict(int, existing_teacher_daily)
    t_weekly: dict[tuple[int, int, int], int] = defaultdict(int, existing_teacher_weekly)
    teacher_total_assigned: dict[int, int] = defaultdict(int)

    # Pre-filter compatible rooms & teachers per class for MRV ordering
    compat_rooms_map: dict[int, list[RoomSpec]] = {}
    compat_teachers_map: dict[int, list[TeacherSpec]] = {}
    for d in demands:
        compat_rooms_map[d.class_id] = [
            r
            for r in rooms
            if r.capacity >= d.max_students and d.required_equipment.issubset(r.equipment)
        ]
        compat_teachers_map[d.class_id] = [
            t
            for t in teachers
            if (not t.qualified_course_ids or d.course_id in t.qualified_course_ids)
        ]

    # Most-constrained-first (MRV): fewest compatible rooms -> largest class -> most sessions
    ordered = sorted(
        demands,
        key=lambda d: (
            len(compat_rooms_map[d.class_id]),
            len(compat_teachers_map[d.class_id]),
            -d.max_students,
            -d.sessions_count,
            d.class_id,
        ),
    )

    scheduled_out: list[dict[str, Any]] = []
    unscheduled_out: list[dict[str, Any]] = []
    total_target_sessions = sum(d.sessions_count for d in demands)
    total_scheduled_sessions = 0

    # Cache generated session date series per (campus_id, room_id, start_date, pattern_tuple, slot_id)
    series_cache: dict[
        tuple[int, int, date, tuple[int, ...], int, int],
        list[tuple[date, datetime, datetime]] | None,
    ] = {}

    def _build_series(
        room: RoomSpec, start_dt: date, pattern: tuple[int, ...], slot: SlotSpec, count: int
    ) -> list[tuple[date, datetime, datetime]] | None:
        key = (room.campus_id, room.room_id, start_dt, pattern, slot.slot_id, count)
        if key in series_cache:
            return series_cache[key]

        s_time = _td_to_time(slot.start_td)
        e_time = _td_to_time(slot.start_td + dur_td)
        camp_holidays = holidays_by_campus.get(room.campus_id, set())
        closures = room_closures.get(room.room_id, [])
        pat_set = set(pattern)

        out: list[tuple[date, datetime, datetime]] = []
        for offset in range(_MAX_CALENDAR_SCAN_DAYS):
            cur = start_dt + timedelta(days=offset)
            if cur.isoweekday() not in pat_set:
                continue
            if cur in holidays_global or cur in camp_holidays:
                continue
            st = datetime.combine(cur, s_time)
            en = datetime.combine(cur, e_time)
            if closures and any(_interval_overlaps(st, en, c0, c1) for c0, c1 in closures):
                continue
            out.append((cur, st, en))
            if len(out) == count:
                series_cache[key] = out
                return out
        series_cache[key] = None
        return None

    for d in ordered:
        c_rooms = compat_rooms_map[d.class_id]
        c_teachers = compat_teachers_map[d.class_id]
        reasons: list[str] = []

        if not c_rooms:
            reasons.append(
                f"Không có phòng hoạt động đủ sức chứa >= {d.max_students}"
                + (
                    f" và đủ thiết bị ({', '.join(sorted(d.required_equipment))})"
                    if d.required_equipment
                    else ""
                )
                + "."
            )
        if not c_teachers:
            reasons.append(f"Không có giáo viên hoạt động đủ chuyên môn cho khóa {d.course_code}.")

        if reasons:
            unscheduled_out.append(
                {
                    "classId": d.class_id,
                    "classCode": d.class_code,
                    "courseCode": d.course_code,
                    "courseTitle": d.course_title,
                    "sessionsCount": d.sessions_count,
                    "reasons": reasons,
                }
            )
            continue

        # Track failure diagnostics across candidate attempts
        room_conflict_hits = 0
        teacher_conflict_hits = 0
        teacher_avail_or_leave_hits = 0
        teacher_limit_hits = 0
        student_conflict_hits = 0
        no_slot_hits = 0

        best_candidate: tuple[float, RoomSpec, TeacherSpec, SlotSpec, tuple[int, ...], list[tuple[date, datetime, datetime]]] | None = None

        # Prioritize keeping existing room & tight capacity fit first for speed
        sorted_rooms = sorted(
            c_rooms,
            key=lambda r: (0 if r.room_id == d.current_room_id else 1, r.capacity - d.max_students, r.room_id),
        )
        # Prioritize keeping existing teacher & least loaded teachers first
        sorted_teachers = sorted(
            c_teachers,
            key=lambda t: (
                0 if t.teacher_id == d.current_teacher_id else 1,
                teacher_total_assigned[t.teacher_id],
                t.teacher_id,
            ),
        )

        # Evaluate feasible (room, pattern, slot) first so we never re-check room/student per teacher
        for room in sorted_rooms:
            camp_slots = [
                sl
                for sl in slots_by_campus.get(room.campus_id, [])
                if sl.start_td + dur_td <= sl.end_td
            ]
            if not camp_slots:
                no_slot_hits += 1
                continue

            for pat in patterns:
                pat_tuple = tuple(sorted(set(pat)))
                pat_mask = 0
                for dow in pat_tuple:
                    pat_mask |= 1 << (dow - 1)
                if pat_mask & ~room.study_days:
                    continue

                for slot in camp_slots:
                    series = _build_series(room, d.start_date, pat_tuple, slot, d.sessions_count)
                    if series is None:
                        continue

                    # 1. Room conflict check across entire series
                    has_room_conflict = False
                    for cur, st, en in series:
                        ord_day = cur.toordinal()
                        for ex0, ex1 in room_busy.get((room.room_id, ord_day), ()):
                            if _interval_overlaps(st, en, ex0, ex1):
                                has_room_conflict = True
                                break
                        if has_room_conflict:
                            break
                    if has_room_conflict:
                        room_conflict_hits += 1
                        continue

                    # 2. Student conflict & travel check across enrolled students
                    has_student_conflict = False
                    if d.student_ids:
                        for cur, st, en in series:
                            ord_day = cur.toordinal()
                            for stu_id in d.student_ids:
                                busy_list = student_busy.get((stu_id, ord_day))
                                if busy_list and _check_campus_conflict_or_travel(
                                    busy_list, st, en, room.campus_id, room.travel_minutes
                                ):
                                    has_student_conflict = True
                                    break
                            if has_student_conflict:
                                break
                    if has_student_conflict:
                        student_conflict_hits += 1
                        continue

                    # 3. Find best valid teacher for this (room, pattern, slot)
                    s_td = slot.start_td
                    e_td = slot.start_td + dur_td
                    for teacher in sorted_teachers:
                        # Quick check: weekly availability covers every weekday in pattern
                        if teacher.availability and not all(
                            _teacher_allows_window(teacher, dow, s_td, e_td) for dow in pat_tuple
                        ):
                            teacher_avail_or_leave_hits += 1
                            continue

                        # Approved leaves check (LH09)
                        if teacher.approved_leaves:
                            hit_leave = False
                            for _, st, en in series:
                                if any(_interval_overlaps(st, en, l0, l1) for l0, l1 in teacher.approved_leaves):
                                    hit_leave = True
                                    break
                            if hit_leave:
                                teacher_avail_or_leave_hits += 1
                                continue

                        # Daily / weekly minute cap check (LH04)
                        if teacher.max_daily_minutes is not None or teacher.max_weekly_minutes is not None:
                            hit_limit = False
                            add_daily: dict[date, int] = defaultdict(int)
                            add_weekly: dict[tuple[int, int], int] = defaultdict(int)
                            for cur, _, _ in series:
                                add_daily[cur] += duration_minutes
                                iso_y, iso_w, _ = cur.isocalendar()
                                add_weekly[(iso_y, iso_w)] += duration_minutes
                                if (
                                    teacher.max_daily_minutes is not None
                                    and t_daily[(teacher.teacher_id, cur)] + add_daily[cur]
                                    > teacher.max_daily_minutes
                                ):
                                    hit_limit = True
                                    break
                                if (
                                    teacher.max_weekly_minutes is not None
                                    and t_weekly[(teacher.teacher_id, iso_y, iso_w)]
                                    + add_weekly[(iso_y, iso_w)]
                                    > teacher.max_weekly_minutes
                                ):
                                    hit_limit = True
                                    break
                            if hit_limit:
                                teacher_limit_hits += 1
                                continue

                        # Teacher conflict & campus travel check
                        hit_t_conflict = False
                        for cur, st, en in series:
                            ord_day = cur.toordinal()
                            t_list = teacher_busy.get((teacher.teacher_id, ord_day))
                            if t_list and _check_campus_conflict_or_travel(
                                t_list, st, en, room.campus_id, room.travel_minutes
                            ):
                                hit_t_conflict = True
                                break
                        if hit_t_conflict:
                            teacher_conflict_hits += 1
                            continue

                        # All HARD constraints satisfied! Compute SOFT score
                        soft = 100.0
                        if d.current_room_id is not None and room.room_id == d.current_room_id:
                            soft += 40.0
                        if d.current_teacher_id is not None and teacher.teacher_id == d.current_teacher_id:
                            soft += 30.0
                        if teacher.availability:
                            soft += 15.0
                        soft -= 0.02 * teacher_total_assigned[teacher.teacher_id]
                        soft -= 0.5 * max(0, room.capacity - d.max_students)

                        if best_candidate is None or soft > best_candidate[0]:
                            best_candidate = (soft, room, teacher, slot, pat_tuple, series)
                        # Because teachers are pre-sorted by keep-existing & lowest load, first valid teacher for this room/slot is optimal for this slot!
                        break

                # Fast exit if we found an ideal match keeping both room & teacher
                if best_candidate is not None and best_candidate[0] >= 165.0:
                    break
            if best_candidate is not None and best_candidate[0] >= 165.0:
                break

        if best_candidate is None:
            diag: list[str] = []
            if no_slot_hits > 0 and room_conflict_hits == 0 and teacher_conflict_hits == 0:
                diag.append(f"Cơ sở chưa có ca học hoạt động đủ thời lượng {duration_minutes} phút.")
            if room_conflict_hits > 0:
                diag.append("Thiếu phòng trống ở các ca học khả dụng (xung đột phòng).")
            if student_conflict_hits > 0:
                diag.append("Học viên đã ghi danh bị trùng lịch hoặc thiếu thời gian di chuyển cơ sở.")
            if teacher_avail_or_leave_hits > 0:
                diag.append("Giáo viên phù hợp đang bận hoặc trùng lịch nghỉ dạy đã duyệt (LH09).")
            if teacher_limit_hits > 0:
                diag.append("Giáo viên phù hợp vượt giới hạn giờ dạy ngày/tuần (LH04).")
            if teacher_conflict_hits > 0:
                diag.append("Giáo viên phù hợp bị trùng lịch dạy lớp khác hoặc thiếu thời gian di chuyển.")
            if not diag:
                diag.append("Không tìm được tổ hợp phòng, ca học và giáo viên thỏa mãn toàn bộ ràng buộc cứng.")
            unscheduled_out.append(
                {
                    "classId": d.class_id,
                    "classCode": d.class_code,
                    "courseCode": d.course_code,
                    "courseTitle": d.course_title,
                    "sessionsCount": d.sessions_count,
                    "reasons": diag,
                }
            )
            continue

        # Commit chosen candidate into mutable grids
        soft_score, chosen_room, chosen_teacher, chosen_slot, chosen_pat, chosen_series = best_candidate
        for cur, st, en in chosen_series:
            ord_day = cur.toordinal()
            room_busy[(chosen_room.room_id, ord_day)].append((st, en))
            teacher_busy[(chosen_teacher.teacher_id, ord_day)].append(
                (st, en, chosen_room.campus_id, chosen_room.travel_minutes)
            )
            for stu_id in d.student_ids:
                student_busy[(stu_id, ord_day)].append(
                    (st, en, chosen_room.campus_id, chosen_room.travel_minutes)
                )
            t_daily[(chosen_teacher.teacher_id, cur)] += duration_minutes
            iso_y, iso_w, _ = cur.isocalendar()
            t_weekly[(chosen_teacher.teacher_id, iso_y, iso_w)] += duration_minutes
            teacher_total_assigned[chosen_teacher.teacher_id] += duration_minutes

        s_time = _td_to_time(chosen_slot.start_td)
        e_time = _td_to_time(chosen_slot.start_td + dur_td)
        time_slot_str = f"{s_time:%H:%M} - {e_time:%H:%M}"
        total_scheduled_sessions += len(chosen_series)

        scheduled_out.append(
            {
                "classId": d.class_id,
                "classCode": d.class_code,
                "courseCode": d.course_code,
                "courseTitle": d.course_title,
                "campusId": chosen_room.campus_id,
                "campusName": chosen_room.campus_name,
                "roomId": chosen_room.room_id,
                "roomCode": chosen_room.room_code,
                "roomSwapped": d.current_room_id is not None and chosen_room.room_id != d.current_room_id,
                "teacherId": chosen_teacher.teacher_id,
                "teacherCode": chosen_teacher.teacher_code,
                "teacherName": chosen_teacher.full_name,
                "timeSlotId": chosen_slot.slot_id,
                "slotCode": chosen_slot.slot_code,
                "timeSlot": time_slot_str,
                "weekdays": list(chosen_pat),
                "sessionsCount": len(chosen_series),
                "startDate": chosen_series[0][0].isoformat(),
                "endDate": chosen_series[-1][0].isoformat(),
                "softScore": round(soft_score, 2),
                "sessions": [
                    {
                        "eventDate": cur.isoformat(),
                        "timeSlot": time_slot_str,
                        "timeSlotId": chosen_slot.slot_id,
                        "title": f"Buổi {idx:02d} – {d.class_code}",
                    }
                    for idx, (cur, _, _) in enumerate(chosen_series, start=1)
                ],
            }
        )

    duration_ms = int(round((time_mod.perf_counter() - t0) * 1000))
    teacher_load_summary = [
        {
            "teacherId": t.teacher_id,
            "teacherCode": t.teacher_code,
            "fullName": t.full_name,
            "assignedMinutes": teacher_total_assigned[t.teacher_id],
            "assignedHours": round(teacher_total_assigned[t.teacher_id] / 60.0, 2),
            "classesAssigned": sum(1 for s in scheduled_out if s["teacherId"] == t.teacher_id),
        }
        for t in teachers
        if teacher_total_assigned[t.teacher_id] > 0
    ]
    teacher_load_summary.sort(key=lambda x: (-int(x["assignedMinutes"]), int(x["teacherId"])))

    return {
        "totalClasses": len(demands),
        "scheduledClasses": len(scheduled_out),
        "unscheduledClasses": len(unscheduled_out),
        "totalTargetSessions": total_target_sessions,
        "scheduledSessions": total_scheduled_sessions,
        "durationMs": duration_ms,
        "scheduled": scheduled_out,
        "unscheduled": unscheduled_out,
        "teacherLoadSummary": teacher_load_summary,
    }


def run_db_term_optimization(
    conn: Connection,
    *,
    start_date: date,
    campus_id: int | None = None,
    class_ids: list[int] | None = None,
    duration_minutes: int = 120,
    weekday_patterns: list[list[int]] | None = None,
) -> dict[str, Any]:
    """Load live MariaDB snapshot in bulk queries and run the LH13 constraint optimizer."""
    # 1. Target classes (open/ongoing without active sessions yet)
    cls_clauses = [
        "c.status IN ('open', 'ongoing')",
        """NOT EXISTS (
            SELECT 1 FROM schedules s
            WHERE s.class_id = c.id
              AND s.schedule_type = 'class_session'
              AND (s.session_status NOT IN ('cancelled', 'rescheduled') OR s.is_locked = 1)
        )""",
    ]
    cls_params: list[Any] = []
    if class_ids:
        cls_clauses.append("c.id IN %s")
        cls_params.append(tuple(class_ids))
    if campus_id is not None:
        cls_clauses.append("(r.campus_id = %s OR c.room_id IS NULL)")
        cls_params.append(campus_id)

    raw_classes = serialize_rows(
        query_all(
            conn,
            f"""SELECT c.id, c.class_code, c.course_id, c.teacher_id, c.room_id,
                       c.max_students, c.start_date,
                       co.course_code, co.title AS course_title,
                       co.sessions_count, co.required_equipment
                FROM classes c
                JOIN courses co ON co.id = c.course_id
                LEFT JOIN rooms r ON r.id = c.room_id
                WHERE {' AND '.join(cls_clauses)}
                ORDER BY c.id ASC""",
            tuple(cls_params),
        )
    )

    # Enrolled students per target class
    enr_by_class: dict[int, set[int]] = defaultdict(set)
    if raw_classes:
        target_ids = tuple(int(c["id"]) for c in raw_classes)
        for row in query_all(
            conn,
            "SELECT class_id, student_id FROM enrollments WHERE class_id IN %s AND status = 'confirmed'",
            (target_ids,),
        ):
            enr_by_class[int(row["class_id"])].add(int(row["student_id"]))

    demands: list[ClassDemand] = []
    for c in raw_classes:
        c_start_raw = str(c.get("start_date") or "")[:10]
        c_start = date.fromisoformat(c_start_raw) if len(c_start_raw) == 10 else start_date
        eff_start = max(start_date, c_start)
        demands.append(
            ClassDemand(
                class_id=int(c["id"]),
                class_code=str(c["class_code"]),
                course_id=int(c["course_id"]),
                course_code=str(c["course_code"]),
                course_title=str(c["course_title"]),
                max_students=int(c.get("max_students") or 1),
                sessions_count=max(1, int(c.get("sessions_count") or 12)),
                required_equipment=frozenset(_norm_equipment(c.get("required_equipment"))),
                current_room_id=int(c["room_id"]) if c.get("room_id") is not None else None,
                current_teacher_id=int(c["teacher_id"]) if c.get("teacher_id") is not None else None,
                start_date=eff_start,
                student_ids=frozenset(enr_by_class.get(int(c["id"]), set())),
            )
        )

    # 2. Rooms & Campuses
    room_clauses = ["r.is_active = 1", "cp.is_active = 1"]
    room_params: list[Any] = []
    if campus_id is not None:
        room_clauses.append("r.campus_id = %s")
        room_params.append(campus_id)

    rooms = [
        RoomSpec(
            room_id=int(r["id"]),
            campus_id=int(r["campus_id"]),
            campus_name=str(r["campus_name"]),
            room_code=str(r["room_code"]),
            capacity=int(r["capacity"]),
            equipment=frozenset(_norm_equipment(r.get("equipment"))),
            travel_minutes=int(r.get("travel_minutes") or 0),
            study_days=int(r.get("study_days") or 127),
        )
        for r in query_all(
            conn,
            f"""SELECT r.id, r.campus_id, r.room_code, r.capacity, r.equipment,
                       cp.name AS campus_name, cp.travel_minutes, cp.study_days
                FROM rooms r JOIN campuses cp ON cp.id = r.campus_id
                WHERE {' AND '.join(room_clauses)}
                ORDER BY r.id ASC""",
            tuple(room_params),
        )
    ]

    # 3. Time Slots
    slots_by_campus: dict[int, list[SlotSpec]] = defaultdict(list)
    for sl in query_all(
        conn,
        "SELECT id, campus_id, slot_code, start_time, end_time FROM time_slots WHERE is_active = 1 ORDER BY start_time ASC, id ASC",
    ):
        slots_by_campus[int(sl["campus_id"])].append(
            SlotSpec(
                slot_id=int(sl["id"]),
                campus_id=int(sl["campus_id"]),
                slot_code=str(sl["slot_code"]),
                start_td=_to_timedelta(sl["start_time"]),
                end_td=_to_timedelta(sl["end_time"]),
            )
        )

    # 4. Holidays & Room Closures
    scan_end = start_date + timedelta(days=_MAX_CALENDAR_SCAN_DAYS)
    holidays_global: set[date] = set()
    holidays_by_campus: dict[int, set[date]] = defaultdict(set)
    for h in query_all(
        conn,
        "SELECT campus_id, holiday_date FROM holidays WHERE holiday_date BETWEEN %s AND %s",
        (start_date, scan_end),
    ):
        hd = h["holiday_date"]
        h_date = hd if isinstance(hd, date) else date.fromisoformat(str(hd)[:10])
        if h["campus_id"] is None:
            holidays_global.add(h_date)
        else:
            holidays_by_campus[int(h["campus_id"])].add(h_date)

    room_closures: dict[int, list[tuple[datetime, datetime]]] = defaultdict(list)
    for rc in query_all(
        conn,
        "SELECT room_id, start_at, end_at FROM room_closures WHERE end_at >= %s AND start_at <= %s",
        (datetime.combine(start_date, time.min), datetime.combine(scan_end, time.max)),
    ):
        room_closures[int(rc["room_id"])].append((rc["start_at"], rc["end_at"]))

    # 5. Teachers, qualifications, availability, and approved leaves (LH09)
    quals_by_teacher: dict[int, set[int]] = defaultdict(set)
    for q in query_all(conn, "SELECT teacher_id, course_id FROM teacher_qualifications"):
        quals_by_teacher[int(q["teacher_id"])].add(int(q["course_id"]))

    avail_by_teacher: dict[int, list[tuple[int, timedelta, timedelta, str]]] = defaultdict(list)
    for av in query_all(
        conn,
        "SELECT teacher_id, day_of_week, start_time, end_time, availability_type FROM teacher_availability ORDER BY start_time ASC",
    ):
        avail_by_teacher[int(av["teacher_id"])].append(
            (
                int(av["day_of_week"]),
                _to_timedelta(av["start_time"]),
                _to_timedelta(av["end_time"]),
                str(av["availability_type"]),
            )
        )

    leaves_by_teacher: dict[int, list[tuple[datetime, datetime]]] = defaultdict(list)
    for lv in query_all(
        conn,
        """SELECT teacher_id, start_at, end_at FROM teacher_leave_requests
           WHERE status = 'approved' AND end_at >= %s AND start_at <= %s""",
        (datetime.combine(start_date, time.min), datetime.combine(scan_end, time.max)),
    ):
        leaves_by_teacher[int(lv["teacher_id"])].append((lv["start_at"], lv["end_at"]))

    teachers = [
        TeacherSpec(
            teacher_id=int(t["id"]),
            teacher_code=str(t["teacher_code"]),
            full_name=str(t["full_name"]),
            max_daily_minutes=int(t["max_daily_minutes"]) if t.get("max_daily_minutes") is not None else None,
            max_weekly_minutes=int(t["max_weekly_minutes"]) if t.get("max_weekly_minutes") is not None else None,
            qualified_course_ids=frozenset(quals_by_teacher.get(int(t["id"]), set())),
            availability=tuple(avail_by_teacher.get(int(t["id"]), ())),
            approved_leaves=tuple(leaves_by_teacher.get(int(t["id"]), ())),
        )
        for t in query_all(
            conn,
            "SELECT id, teacher_code, full_name, max_daily_minutes, max_weekly_minutes FROM teachers WHERE is_active = 1 ORDER BY id ASC",
        )
    ]

    # 6. Existing active sessions (room, teacher, student occupancy)
    existing_room_busy: dict[tuple[int, int], list[tuple[datetime, datetime]]] = defaultdict(list)
    existing_teacher_busy: dict[tuple[int, int], list[tuple[datetime, datetime, int, int]]] = defaultdict(list)
    existing_student_busy: dict[tuple[int, int], list[tuple[datetime, datetime, int, int]]] = defaultdict(list)
    existing_teacher_daily: dict[tuple[int, date], int] = defaultdict(int)
    existing_teacher_weekly: dict[tuple[int, int, int], int] = defaultdict(int)

    active_rows = query_all(
        conn,
        """SELECT s.id, s.class_id, s.start_at, s.end_at, s.event_date,
                  COALESCE(sa.teacher_id, c.teacher_id) AS teacher_id,
                  COALESCE(s.room_id, c.room_id) AS room_id,
                  r.campus_id, COALESCE(cp.travel_minutes, 0) AS travel_minutes
           FROM schedules s
           JOIN classes c ON c.id = s.class_id
           LEFT JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
           LEFT JOIN rooms r ON r.id = COALESCE(s.room_id, c.room_id)
           LEFT JOIN campuses cp ON cp.id = r.campus_id
           WHERE s.schedule_type = 'class_session'
             AND s.session_status IN ('scheduled', 'ongoing')
             AND s.event_date BETWEEN %s AND %s
             AND s.start_at IS NOT NULL AND s.end_at IS NOT NULL""",
        (start_date - timedelta(days=7), scan_end),
    )

    # Students enrolled in existing scheduled classes
    existing_class_ids = {int(r["class_id"]) for r in active_rows}
    students_in_existing: dict[int, list[int]] = defaultdict(list)
    if existing_class_ids:
        for e_row in query_all(
            conn,
            "SELECT class_id, student_id FROM enrollments WHERE class_id IN %s AND status = 'confirmed'",
            (tuple(existing_class_ids),),
        ):
            students_in_existing[int(e_row["class_id"])].append(int(e_row["student_id"]))

    for row in active_rows:
        st: datetime = row["start_at"]
        en: datetime = row["end_at"]
        ord_day = st.date().toordinal()
        camp_id = int(row["campus_id"] or 0)
        trav = int(row["travel_minutes"] or 0)
        if row["room_id"] is not None:
            existing_room_busy[(int(row["room_id"]), ord_day)].append((st, en))
        if row["teacher_id"] is not None:
            t_id = int(row["teacher_id"])
            existing_teacher_busy[(t_id, ord_day)].append((st, en, camp_id, trav))
            mins = int((en - st).total_seconds() // 60)
            existing_teacher_daily[(t_id, st.date())] += mins
            iy, iw, _ = st.date().isocalendar()
            existing_teacher_weekly[(t_id, iy, iw)] += mins
        for stu_id in students_in_existing.get(int(row["class_id"]), ()):
            existing_student_busy[(stu_id, ord_day)].append((st, en, camp_id, trav))

    return solve_term_schedule(
        demands=demands,
        rooms=rooms,
        slots_by_campus=slots_by_campus,
        teachers=teachers,
        holidays_global=holidays_global,
        holidays_by_campus=holidays_by_campus,
        room_closures=room_closures,
        existing_room_busy=existing_room_busy,
        existing_teacher_busy=existing_teacher_busy,
        existing_student_busy=existing_student_busy,
        existing_teacher_daily=existing_teacher_daily,
        existing_teacher_weekly=existing_teacher_weekly,
        duration_minutes=duration_minutes,
        weekday_patterns=weekday_patterns,
    )


def run_scale_benchmark(
    *,
    num_teachers: int = 50,
    num_students: int = 1000,
    num_classes: int = 100,
    sessions_per_class: int = 36,
    num_rooms: int = 20,
    start_date: date = date(2027, 1, 4),
) -> dict[str, Any]:
    """Rule 10 synthetic scale benchmark: 50 teachers, 1,000 students, 100 classes x 36 sessions = 3,600 sessions."""
    rooms = [
        RoomSpec(
            room_id=i,
            campus_id=1 if i <= max(1, num_rooms // 2) else 2,
            campus_name="CS1" if i <= max(1, num_rooms // 2) else "CS2",
            room_code=f"P.{100 + i}",
            capacity=20 if i % 2 == 0 else 16,
            equipment=frozenset({"projector", "audio"}),
            travel_minutes=30,
            study_days=127,
        )
        for i in range(1, num_rooms + 1)
    ]
    slots_by_campus: dict[int, list[SlotSpec]] = {}
    for camp_id in (1, 2):
        slots_by_campus[camp_id] = [
            SlotSpec(camp_id * 10 + 1, camp_id, f"C{camp_id}-S1", timedelta(hours=8), timedelta(hours=10)),
            SlotSpec(camp_id * 10 + 2, camp_id, f"C{camp_id}-S2", timedelta(hours=10, minutes=30), timedelta(hours=12, minutes=30)),
            SlotSpec(camp_id * 10 + 3, camp_id, f"C{camp_id}-S3", timedelta(hours=14), timedelta(hours=16)),
            SlotSpec(camp_id * 10 + 4, camp_id, f"C{camp_id}-S4", timedelta(hours=18, minutes=30), timedelta(hours=20, minutes=30)),
        ]
    teachers = [
        TeacherSpec(
            teacher_id=i,
            teacher_code=f"GV-{i:03d}",
            full_name=f"Teacher {i}",
            max_daily_minutes=360,
            max_weekly_minutes=1440,
            qualified_course_ids=frozenset({1, 2, 3, 4}),
            availability=(),
            approved_leaves=(),
        )
        for i in range(1, num_teachers + 1)
    ]

    # Partition 1,000 students evenly across 100 classes (10 students per class)
    per_class = max(1, num_students // max(1, num_classes))
    demands: list[ClassDemand] = []
    for idx in range(num_classes):
        s_start = idx * per_class + 1
        stu_set = frozenset(range(s_start, min(num_students + 1, s_start + per_class)))
        demands.append(
            ClassDemand(
                class_id=idx + 1,
                class_code=f"BENCH-{idx + 1:03d}",
                course_id=(idx % 4) + 1,
                course_code=f"CRS-{(idx % 4) + 1}",
                course_title=f"Course {(idx % 4) + 1}",
                max_students=15,
                sessions_count=sessions_per_class,
                required_equipment=frozenset({"projector"}),
                current_room_id=None,
                current_teacher_id=None,
                start_date=start_date,
                student_ids=stu_set,
            )
        )

    return solve_term_schedule(
        demands=demands,
        rooms=rooms,
        slots_by_campus=slots_by_campus,
        teachers=teachers,
        holidays_global=set(),
        holidays_by_campus={},
        room_closures={},
        existing_room_busy={},
        existing_teacher_busy={},
        existing_student_busy={},
        existing_teacher_daily={},
        existing_teacher_weekly={},
        duration_minutes=120,
        weekday_patterns=[[1, 3, 5], [2, 4, 6]],
    )
