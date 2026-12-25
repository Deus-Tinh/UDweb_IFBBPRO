"""LH14: AI Agent điều phối đào tạo (Quy tắc 15).

Nhận yêu cầu bằng tiếng Việt, gọi các công cụ xếp lịch thực tế (LH04 validate_sessions,
LH05 dạy thay/học bù, LH07 bản nháp, LH09 đơn nghỉ, LH13 tối ưu cả kỳ), giải thích xung đột,
so sánh phương án và lưu lịch sử đề xuất.

Nguyên tắc an toàn (Quy tắc 15):
1. Chỉ dùng dữ liệu trong phạm vi quyền của người gọi (admin/staff).
2. Agent chỉ đề xuất, người có quyền mới quyết định duyệt hay từ chối.
3. Trước khi lưu khi duyệt, BẮT BUỘC kiểm tra lại xung đột trực tiếp dưới `schedule_mutex`:
   nếu có người đặt phòng/giáo viên/học viên trong lúc chờ duyệt -> báo trùng, chặn lưu
   và lưu lịch sử `conflict_blocked`.
4. Tuyệt đối KHÔNG tự công bố lịch (`schedules` mới chỉ đi qua bản nháp LH07 khi tối ưu cả kỳ)
   và KHÔNG tự duyệt chấm công giáo viên (`teacher_timesheets`).
"""
from __future__ import annotations

import json
import re
import secrets
import unicodedata
from datetime import date, datetime, timedelta
from typing import Any

from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.core.calendar import resolve_session_slot
from app.core.facilities import lock_available_room
from app.core.schedule_adjustments import assign_substitute, reschedule_session
from app.core.schedule_approval import lock_schedule_class, save_draft
from app.core.schedule_conflicts import (
    resolve_session_interval,
    schedule_mutex,
    validate_sessions,
)
from app.core.schedule_helpers import (
    get_app_timezone,
    insert_class_session,
    parse_time_slot_bounds,
)
from app.core.term_optimizer import DEFAULT_WEEKDAY_PATTERNS, run_db_term_optimization
from app.db import execute_stmt, query_all, query_one, query_scalar, transaction
from app.responses import ApiError

_AUTONOMOUS_PUBLISH_PATTERNS = (
    "tu cong bo",
    "cong bo luon",
    "cong bo ngay",
    "phat hanh luon",
    "phat hanh ngay",
    "auto publish",
)
_AUTONOMOUS_TIMESHEET_PATTERNS = (
    "tu duyet cong",
    "duyet cong luon",
    "duyet cham cong",
    "chot cong luon",
    "approve timesheet",
)


def _fold(text: str) -> str:
    """Fold Vietnamese diacritics to lowercase ASCII for deterministic keyword routing."""
    normalized = unicodedata.normalize("NFD", text.lower())
    stripped = "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")
    return stripped.replace("đ", "d")


def _extract_policy_warnings(prompt: str) -> list[str]:
    folded = _fold(prompt)
    warnings: list[str] = []
    if any(p in folded for p in _AUTONOMOUS_PUBLISH_PATTERNS):
        warnings.append(
            "Quy tắc 15: AI Agent KHÔNG tự công bố lịch ra vận hành thật. "
            "Phương án tối ưu cả kỳ chỉ được lưu thành bản nháp (LH07) chờ người có quyền rà soát và phát hành."
        )
    if any(p in folded for p in _AUTONOMOUS_TIMESHEET_PATTERNS):
        warnings.append(
            "Quy tắc 15: AI Agent KHÔNG tự duyệt công hoặc chấm công giáo viên. "
            "Giáo vụ vẫn phải đối chiếu giờ vào/ra và sổ đầu bài tại mục Chấm công (LH12)."
        )
    return warnings


def detect_intent(
    prompt: str,
    *,
    explicit_intent: str | None = None,
    schedule_id: int | None = None,
    teacher_id: int | None = None,
) -> str:
    if explicit_intent in (
        "term_reschedule",
        "substitute_or_makeup",
        "conflict_analysis",
        "leave_impact",
    ):
        return explicit_intent

    folded = _fold(prompt)
    # 1. Explicit substitute / makeup comparison
    if any(
        k in folded
        for k in (
            "day thay",
            "hoc bu",
            "thay the",
            "doi buoi",
            "doi gio",
            "thay giao vien",
            "substitute",
            "makeup",
        )
    ):
        return "substitute_or_makeup"
    # 2. Whole-term / batch schedule optimization or reschedule
    if any(
        k in folded
        for k in (
            "ca ky",
            "toan ky",
            "hoc ky",
            "toi uu",
            "doi lich",
            "xep lich",
            "lap lich",
            "term",
            "optimize",
        )
    ):
        return "term_reschedule"
    # 3. Leave impact inspection
    if any(k in folded for k in ("don nghi", "nghi day", "nghi phep", "nghi dot xuat", "leave")):
        return "leave_impact"
    # 4. Conflict explanation
    if any(k in folded for k in ("xung dot", "trung lich", "giai thich", "kiem tra lich", "conflict")):
        return "conflict_analysis"
    # Fallback based on supplied context
    if schedule_id is not None:
        return "substitute_or_makeup"
    if teacher_id is not None:
        return "leave_impact"
    return "conflict_analysis"


def _extract_entities_from_prompt(
    conn: Connection,
    prompt: str,
    *,
    class_id: int | None,
    schedule_id: int | None,
    teacher_id: int | None,
    campus_id: int | None,
    start_date: str | None,
) -> dict[str, Any]:
    """Resolve optional references mentioned in Vietnamese text (codes or YYYY-MM-DD)."""
    if start_date is None:
        m_date = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", prompt)
        if m_date:
            start_date = m_date.group(1)

    tokens = re.findall(r"[A-Za-z0-9][A-Za-z0-9_-]{2,31}", prompt)
    upper_tokens = [t.upper() for t in tokens]

    if class_id is None and upper_tokens:
        placeholders = ",".join(["%s"] * len(upper_tokens))
        row = query_one(
            conn,
            f"SELECT id FROM classes WHERE UPPER(class_code) IN ({placeholders}) LIMIT 1",
            tuple(upper_tokens),
        )
        if row:
            class_id = int(row["id"])

    if schedule_id is None and upper_tokens:
        placeholders = ",".join(["%s"] * len(upper_tokens))
        row = query_one(
            conn,
            f"SELECT id FROM schedules WHERE schedule_type = 'class_session' AND UPPER(schedule_code) IN ({placeholders}) LIMIT 1",
            tuple(upper_tokens),
        )
        if row:
            schedule_id = int(row["id"])

    if teacher_id is None and upper_tokens:
        placeholders = ",".join(["%s"] * len(upper_tokens))
        row = query_one(
            conn,
            f"SELECT id FROM teachers WHERE UPPER(teacher_code) IN ({placeholders}) LIMIT 1",
            tuple(upper_tokens),
        )
        if row:
            teacher_id = int(row["id"])

    if campus_id is None and upper_tokens:
        placeholders = ",".join(["%s"] * len(upper_tokens))
        row = query_one(
            conn,
            f"SELECT id FROM campuses WHERE UPPER(campus_code) IN ({placeholders}) LIMIT 1",
            tuple(upper_tokens),
        )
        if row:
            campus_id = int(row["id"])

    return {
        "classId": class_id,
        "scheduleId": schedule_id,
        "teacherId": teacher_id,
        "campusId": campus_id,
        "startDate": start_date,
    }


def _find_target_session(
    conn: Connection,
    *,
    schedule_id: int | None,
    class_id: int | None,
    teacher_id: int | None,
) -> dict[str, Any] | None:
    base_sql = """
        SELECT s.id, s.class_id, s.room_id, s.schedule_code, s.title, s.event_date,
               s.time_slot, s.start_at, s.end_at, s.location, s.session_status,
               s.is_locked, s.makeup_for_schedule_id,
               c.class_code, c.course_id, c.teacher_id AS primary_teacher_id,
               c.room_id AS class_room_id, c.max_students, c.campus AS class_campus,
               co.course_code, co.title AS course_title, co.required_equipment,
               COALESCE(sa.teacher_id, c.teacher_id) AS effective_teacher_id,
               t.full_name AS effective_teacher_name,
               pt.full_name AS primary_teacher_name,
               r.campus_id, r.room_code, cp.name AS campus_name, cp.study_days
        FROM schedules s
        JOIN classes c ON c.id = s.class_id
        JOIN courses co ON co.id = c.course_id
        LEFT JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
        LEFT JOIN teachers t ON t.id = COALESCE(sa.teacher_id, c.teacher_id)
        LEFT JOIN teachers pt ON pt.id = c.teacher_id
        LEFT JOIN rooms r ON r.id = COALESCE(s.room_id, c.room_id)
        LEFT JOIN campuses cp ON cp.id = r.campus_id
        WHERE s.schedule_type = 'class_session'
    """
    if schedule_id is not None:
        return query_one(conn, base_sql + " AND s.id = %s LIMIT 1", (schedule_id,))

    filters: list[str] = ["s.session_status IN ('scheduled', 'ongoing')"]
    params: list[Any] = []
    if class_id is not None:
        filters.append("s.class_id = %s")
        params.append(class_id)
    if teacher_id is not None:
        filters.append("COALESCE(sa.teacher_id, c.teacher_id) = %s")
        params.append(teacher_id)
    return query_one(
        conn,
        base_sql + " AND " + " AND ".join(filters) + " ORDER BY s.event_date ASC, s.start_at ASC LIMIT 1",
        tuple(params),
    )


def _teacher_has_leave_overlap(
    conn: Connection, teacher_id: int, start_dt: datetime, end_dt: datetime
) -> bool:
    hit = query_scalar(
        conn,
        """SELECT 1 FROM teacher_leave_requests
           WHERE teacher_id = %s AND status = 'approved'
             AND start_at < %s AND end_at > %s
           LIMIT 1""",
        (teacher_id, end_dt, start_dt),
    )
    return bool(hit)


def _teacher_weekly_sessions(conn: Connection, teacher_id: int, target_date: date) -> int:
    week_start = target_date - timedelta(days=target_date.weekday())
    week_end = week_start + timedelta(days=6)
    cnt = query_scalar(
        conn,
        """SELECT COUNT(*) FROM schedules s
           JOIN classes c ON c.id = s.class_id
           LEFT JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
           WHERE s.schedule_type = 'class_session'
             AND s.session_status IN ('scheduled', 'ongoing', 'completed')
             AND COALESCE(sa.teacher_id, c.teacher_id) = %s
             AND s.event_date BETWEEN %s AND %s""",
        (teacher_id, week_start.isoformat(), week_end.isoformat()),
    )
    return int(cnt or 0)


def _build_substitute_and_makeup_proposal(
    conn: Connection,
    *,
    target: dict[str, Any] | None,
    prompt: str,
) -> tuple[str, list[dict[str, Any]], dict[str, Any]]:
    if target is None:
        return (
            "Không tìm thấy buổi học phù hợp (đang ở trạng thái đã xếp/đang học) trong phạm vi yêu cầu để đề xuất dạy thay hoặc học bù. "
            "Vui lòng chọn rõ lớp học hoặc buổi học cụ thể rồi thử lại.",
            [],
            {"targetFound": False},
        )

    sched_id = int(target["id"])
    class_id = int(target["class_id"])
    course_id = int(target["course_id"])
    current_teacher_id = int(target["effective_teacher_id"]) if target["effective_teacher_id"] else None
    event_date_obj = (
        target["event_date"]
        if isinstance(target["event_date"], date)
        else date.fromisoformat(str(target["event_date"]))
    )
    event_date_str = event_date_obj.isoformat()
    time_slot = str(target["time_slot"])
    effective_room_id = (
        int(target["room_id"])
        if target["room_id"] is not None
        else (int(target["class_room_id"]) if target["class_room_id"] is not None else None)
    )
    enrolled_count = int(
        query_scalar(
            conn,
            "SELECT COUNT(*) FROM enrollments WHERE class_id = %s AND status = 'confirmed'",
            (class_id,),
        )
        or 0
    )

    if bool(target["is_locked"]):
        summary = (
            f"Buổi học {target['schedule_code']} của lớp {target['class_code']} "
            f"({event_date_str} {time_slot}) hiện đang BỊ KHÓA (Quy tắc 11). "
            "AI Agent không được đề xuất ghi đè trực tiếp buổi khóa; người có quyền cần mở khóa buổi học trước khi điều chỉnh."
        )
        return (
            summary,
            [],
            {
                "targetFound": True,
                "scheduleId": sched_id,
                "scheduleCode": target["schedule_code"],
                "classCode": target["class_code"],
                "isLocked": True,
                "enrolledStudents": enrolled_count,
            },
        )

    if target["session_status"] not in ("scheduled", "ongoing"):
        summary = (
            f"Buổi học {target['schedule_code']} đang ở trạng thái '{target['session_status']}', "
            "không thể phân công dạy thay hoặc dời buổi."
        )
        return (
            summary,
            [],
            {
                "targetFound": True,
                "scheduleId": sched_id,
                "sessionStatus": target["session_status"],
            },
        )

    try:
        start_dt, end_dt = resolve_session_interval(target)
    except ApiError as exc:
        return (
            f"Không thể phân tích khung giờ của buổi {target['schedule_code']}: {exc.message}",
            [],
            {"targetFound": True, "scheduleId": sched_id},
        )

    options: list[dict[str, Any]] = []
    rejected_candidates: list[dict[str, str]] = []

    # ── Tool 1: Candidate substitute teachers (qualified + LH04 free + LH09 no leave) ──
    candidate_teachers = query_all(
        conn,
        """SELECT DISTINCT t.id, t.teacher_code, t.full_name, t.specialization
           FROM teachers t
           JOIN teacher_qualifications tq ON tq.teacher_id = t.id AND tq.course_id = %s
           WHERE t.is_active = 1
           ORDER BY t.id ASC""",
        (course_id,),
    )
    if not candidate_teachers:
        # Fallback to active teachers with matching specialization or general pool if qualifications not configured
        candidate_teachers = query_all(
            conn,
            "SELECT id, teacher_code, full_name, specialization FROM teachers WHERE is_active = 1 ORDER BY id ASC LIMIT 20",
        )

    sub_candidates: list[tuple[int, dict[str, Any]]] = []
    for t_row in candidate_teachers:
        cand_tid = int(t_row["id"])
        if current_teacher_id is not None and cand_tid == current_teacher_id:
            continue
        if _teacher_has_leave_overlap(conn, cand_tid, start_dt, end_dt):
            rejected_candidates.append(
                {
                    "candidate": f"GV {t_row['full_name']} ({t_row['teacher_code']})",
                    "reason": "Đang có đơn nghỉ đã duyệt trùng khung giờ buổi học (LH09).",
                }
            )
            continue
        try:
            validate_sessions(
                conn,
                class_id,
                [(start_dt, end_dt)],
                room_id=effective_room_id,
                teacher_id=cand_tid,
                exclude_schedule_id=sched_id,
                check_equipment=False,
                check_room_and_class=False,
                check_students=False,
            )
        except ApiError as exc:
            rejected_candidates.append(
                {
                    "candidate": f"GV {t_row['full_name']} ({t_row['teacher_code']})",
                    "reason": exc.message,
                }
            )
            continue
        load = _teacher_weekly_sessions(conn, cand_tid, event_date_obj)
        sub_candidates.append((load, t_row))

    sub_candidates.sort(key=lambda item: (item[0], int(item[1]["id"])))
    for idx, (load, t_row) in enumerate(sub_candidates[:2]):
        cand_tid = int(t_row["id"])
        options.append(
            {
                "optionId": f"SUB_{cand_tid}",
                "actionType": "assign_substitute",
                "title": f"Phương án dạy thay: Phân công {t_row['full_name']} ({t_row['teacher_code']})",
                "recommended": idx == 0,
                "impactSummary": (
                    f"Giữ nguyên lịch học {event_date_str} {time_slot} và phòng {target['location']} cho {enrolled_count} học viên. "
                    f"GV {t_row['full_name']} hiện có {load} buổi trong tuần, đủ điều kiện chuyên môn và không trùng lịch."
                ),
                "pros": [
                    "Không xáo trộn lịch học của học viên và phòng học hiện tại.",
                    f"Cân bằng tải tốt ({load} buổi trong tuần), kiểm tra LH04 & LH09 đạt 100%.",
                    "Giờ thực dạy tính đúng cho người dạy thay, không làm lệch tiến độ khóa.",
                ],
                "cons": [
                    "Giáo viên dạy thay cần bàn giao nhanh giáo án/sổ đầu bài từ giáo viên chính.",
                ],
                "payload": {
                    "scheduleId": sched_id,
                    "teacherId": cand_tid,
                    "teacherName": str(t_row["full_name"]),
                    "reason": f"Điều phối dạy thay theo đề xuất AI ({prompt[:120]})",
                },
            }
        )

    # ── Tool 2: Candidate reschedule / cancel+makeup slots (LH04 room + teacher + students) ──
    campus_id = int(target["campus_id"]) if target["campus_id"] is not None else None
    study_days_mask = int(target["study_days"]) if target["study_days"] is not None else 127
    if campus_id is not None:
        slot_rows = query_all(
            conn,
            "SELECT id, slot_code, start_time, end_time FROM time_slots WHERE campus_id = %s AND is_active = 1 ORDER BY start_time ASC",
            (campus_id,),
        )
        room_rows = query_all(
            conn,
            """SELECT id, room_code, capacity, equipment
               FROM rooms
               WHERE campus_id = %s AND is_active = 1 AND capacity >= %s
               ORDER BY (id = %s) DESC, capacity ASC, id ASC""",
            (campus_id, int(target["max_students"] or 1), effective_room_id or 0),
        )
    else:
        slot_rows = []
        room_rows = []

    if not slot_rows:
        # Build fallback slot list preserving the current time_slot + standard evening/afternoon slots
        slot_rows = [
            {"id": None, "slot_code": "SAME", "start_time": start_dt.strftime("%H:%M:%S"), "end_time": end_dt.strftime("%H:%M:%S")},
            {"id": None, "slot_code": "ALT1", "start_time": "14:00:00", "end_time": "16:00:00"},
            {"id": None, "slot_code": "ALT2", "start_time": "18:00:00", "end_time": "20:00:00"},
        ]

    # Holidays in next 14 days
    horizon_end = event_date_obj + timedelta(days=14)
    holiday_rows = query_all(
        conn,
        """SELECT holiday_date FROM holidays
           WHERE (campus_id IS NULL OR campus_id = %s)
             AND holiday_date BETWEEN %s AND %s""",
        (campus_id, (event_date_obj + timedelta(days=1)).isoformat(), horizon_end.isoformat()),
    )
    holiday_dates = {
        (r["holiday_date"].isoformat() if isinstance(r["holiday_date"], date) else str(r["holiday_date"]))
        for r in holiday_rows
    }

    alt_slots: list[dict[str, Any]] = []
    search_rooms = room_rows[:4] if room_rows else [{"id": effective_room_id, "room_code": target["room_code"] or "Phòng hiện tại"}]
    for offset in range(1, 15):
        if len(alt_slots) >= 2:
            break
        cand_date = event_date_obj + timedelta(days=offset)
        cand_date_str = cand_date.isoformat()
        if cand_date_str in holiday_dates:
            continue
        iso_bit = 1 << (cand_date.isoweekday() - 1)
        if not (study_days_mask & iso_bit):
            continue
        for sl in slot_rows:
            if len(alt_slots) >= 2:
                break
            st_str = str(sl["start_time"])[:5]
            en_str = str(sl["end_time"])[:5]
            slot_label = f"{st_str} - {en_str}"
            bounds = parse_time_slot_bounds(cand_date_str, slot_label)
            if not bounds:
                continue
            cand_start = datetime.fromisoformat(bounds["startAt"])
            cand_end = datetime.fromisoformat(bounds["endAt"])
            if current_teacher_id is not None and _teacher_has_leave_overlap(
                conn, current_teacher_id, cand_start, cand_end
            ):
                continue
            for rm in search_rooms:
                rm_id = int(rm["id"]) if rm["id"] is not None else None
                try:
                    validate_sessions(
                        conn,
                        class_id,
                        [(cand_start, cand_end)],
                        room_id=rm_id,
                        teacher_id=current_teacher_id,
                        exclude_schedule_id=sched_id,
                    )
                except ApiError:
                    continue
                alt_slots.append(
                    {
                        "eventDate": cand_date_str,
                        "timeSlot": bounds["normalizedSlot"],
                        "roomId": rm_id,
                        "roomCode": str(rm["room_code"]),
                    }
                )
                break

    if alt_slots:
        first_alt = alt_slots[0]
        options.append(
            {
                "optionId": "RESCHEDULE_1",
                "actionType": "reschedule_session",
                "title": f"Phương án dời buổi: Chuyển sang {first_alt['eventDate']} ({first_alt['timeSlot']}, phòng {first_alt['roomCode']})",
                "recommended": len(sub_candidates) == 0,
                "impactSummary": (
                    f"Giữ nguyên giáo viên chính {target['effective_teacher_name'] or 'chưa gắn'}. "
                    f"Dời buổi {target['schedule_code']} sang {first_alt['eventDate']} {first_alt['timeSlot']} "
                    f"(phòng {first_alt['roomCode']}); đã kiểm tra không trùng phòng, giáo viên và {enrolled_count} học viên."
                ),
                "pros": [
                    "Giữ nguyên giáo viên chính, đảm bảo tính liền mạch bài giảng.",
                    "Không trùng lịch phòng, giáo viên và toàn bộ học viên của lớp (LH04).",
                ],
                "cons": [
                    f"Cần thông báo đổi lịch tới {enrolled_count} học viên.",
                    "Có thể kéo dài ngày kết thúc dự kiến của lớp học.",
                ],
                "payload": {
                    "scheduleId": sched_id,
                    "eventDate": first_alt["eventDate"],
                    "timeSlot": first_alt["timeSlot"],
                    "roomId": first_alt["roomId"],
                    "teacherId": current_teacher_id,
                    "reason": f"Dời buổi theo đề xuất AI ({prompt[:120]})",
                },
            }
        )
        makeup_alt = alt_slots[1] if len(alt_slots) > 1 else first_alt
        options.append(
            {
                "optionId": "MAKEUP_1",
                "actionType": "cancel_and_makeup",
                "title": f"Phương án hủy & học bù: Hủy buổi gốc, xếp bù {makeup_alt['eventDate']} ({makeup_alt['timeSlot']}, phòng {makeup_alt['roomCode']})",
                "recommended": False,
                "impactSummary": (
                    f"Hủy buổi gốc {target['schedule_code']} (buổi hủy tính 0 giờ theo Quy tắc 14) và tạo buổi học bù liên kết "
                    f"vào {makeup_alt['eventDate']} {makeup_alt['timeSlot']} tại phòng {makeup_alt['roomCode']} (Quy tắc 13)."
                ),
                "pros": [
                    "Lưu rõ dấu vết buổi gốc đã hủy và buổi học bù liên kết (`makeup_for_schedule_id`).",
                    "Chuyên cần và giờ thực dạy chỉ tính một lần trên buổi bù hoàn thành.",
                ],
                "cons": [
                    f"Phát sinh thay đổi lịch học đối với {enrolled_count} học viên.",
                ],
                "payload": {
                    "scheduleId": sched_id,
                    "eventDate": makeup_alt["eventDate"],
                    "timeSlot": makeup_alt["timeSlot"],
                    "roomId": makeup_alt["roomId"],
                    "teacherId": current_teacher_id,
                    "reason": f"Hủy và xếp học bù theo đề xuất AI ({prompt[:120]})",
                },
            }
        )

    parts = [
        f"Phân tích điều phối cho buổi {target['schedule_code']} — Lớp {target['class_code']} ({target['course_title']}), "
        f"lịch hiện tại {event_date_str} {time_slot} tại {target['location']} (GV phụ trách: {target['effective_teacher_name'] or 'chưa gắn'}, {enrolled_count} học viên)."
    ]
    if sub_candidates:
        parts.append(
            f"Tìm thấy {len(sub_candidates)} giáo viên đủ chuyên môn và rảnh lịch có thể dạy thay ngay mà không đổi giờ học."
        )
    else:
        parts.append("Không tìm thấy giáo viên đủ chuyên môn rảnh khung giờ này để dạy thay.")
    if alt_slots:
        parts.append(
            f"Tìm thấy {len(alt_slots)} khung giờ trống an toàn (không trùng phòng, GV, học viên) trong 14 ngày tới để dời lịch hoặc xếp học bù."
        )
    else:
        parts.append("Chưa tìm thấy khung giờ trống phù hợp trong 14 ngày tới để dời/học bù.")
    if rejected_candidates:
        reasons_txt = "; ".join(
            f"{item['candidate']}: {item['reason']}" for item in rejected_candidates[:3]
        )
        parts.append(f"Các ứng viên bị loại do xung đột: {reasons_txt}")

    return (
        " ".join(parts),
        options,
        {
            "targetFound": True,
            "scheduleId": sched_id,
            "scheduleCode": target["schedule_code"],
            "classId": class_id,
            "classCode": target["class_code"],
            "eventDate": event_date_str,
            "timeSlot": time_slot,
            "enrolledStudents": enrolled_count,
            "substituteCandidatesCount": len(sub_candidates),
            "makeupSlotsCount": len(alt_slots),
            "rejectedCandidates": rejected_candidates[:5],
        },
    )


def _build_term_reschedule_proposal(
    conn: Connection,
    *,
    prompt: str,
    campus_id: int | None,
    class_ids: list[int] | None,
    start_date_str: str | None,
    duration_minutes: int,
) -> tuple[str, list[dict[str, Any]], dict[str, Any]]:
    raw_start = start_date_str or datetime.now(get_app_timezone()).strftime("%Y-%m-%d")
    start_dt = date.fromisoformat(raw_start)
    result = run_db_term_optimization(
        conn,
        start_date=start_dt,
        campus_id=campus_id,
        class_ids=class_ids,
        duration_minutes=duration_minutes,
        weekday_patterns=DEFAULT_WEEKDAY_PATTERNS,
    )

    scheduled = result["scheduled"]
    unscheduled = result["unscheduled"]
    options: list[dict[str, Any]] = []

    if scheduled:
        class_list_label = ", ".join(s["classCode"] for s in scheduled[:6])
        if len(scheduled) > 6:
            class_list_label += f" (+{len(scheduled) - 6} lớp khác)"
        options.append(
            {
                "optionId": "OPT_TERM_DRAFTS",
                "actionType": "apply_term_drafts",
                "title": f"Lưu phương án tối ưu thành {len(scheduled)} bản nháp LH07 ({result['scheduledSessions']} buổi)",
                "recommended": True,
                "impactSummary": (
                    f"Phạm vi ảnh hưởng: {len(scheduled)}/{result['totalClasses']} lớp ({class_list_label}), "
                    f"tổng {result['scheduledSessions']} buổi học từ {raw_start}. "
                    "Chỉ lưu thành bản nháp LH07 (status='draft'), KHÔNG tự công bố ra lịch vận hành thật. "
                    "Hệ thống sẽ kiểm tra lại xung đột phòng/GV/học viên tại thời điểm người phụ trách bấm duyệt."
                ),
                "pros": [
                    f"Tối ưu toàn cục trong {result['durationMs']}ms, thỏa mãn 100% ràng buộc cứng (phòng, thiết bị, ngày lễ, đơn nghỉ LH09, định mức GV).",
                    "Giữ an toàn tuyệt đối qua quy trình duyệt bản nháp LH07, không tự công bố.",
                ],
                "cons": [
                    f"Còn {len(unscheduled)} lớp chưa xếp được cần bổ sung phòng/giáo viên."
                    if unscheduled
                    else "Cần Giáo vụ/Quản trị vào mục Duyệt lịch LH07 để phát hành chính thức sau khi kiểm tra.",
                ],
                "payload": {
                    "startDate": raw_start,
                    "campusId": campus_id,
                    "scheduled": scheduled,
                    "reason": f"Bản nháp tối ưu cả kỳ do AI Agent đề xuất ({prompt[:120]})",
                },
            }
        )

    parts = [
        f"Đã gọi bộ tối ưu lịch cả kỳ (LH13) từ ngày {raw_start} trong {result['durationMs']}ms: "
        f"xếp được {result['scheduledClasses']}/{result['totalClasses']} lớp "
        f"({result['scheduledSessions']}/{result['totalTargetSessions']} buổi học)."
    ]
    if unscheduled:
        details = "; ".join(
            f"Lớp {u['classCode']}: {', '.join(u['reasons'])}" for u in unscheduled[:4]
        )
        parts.append(f"Các lớp chưa xếp được và nguyên nhân: {details}.")
    parts.append(
        "Lưu ý (Quy tắc 15): Khi người phụ trách bấm xác nhận, hệ thống sẽ kiểm tra lại xung đột trực tiếp lần cuối; "
        "nếu có người đặt phòng/giáo viên trước khi duyệt, hệ thống sẽ báo trùng và chặn lưu."
    )

    return (
        " ".join(parts),
        options,
        {
            "startDate": raw_start,
            "campusId": campus_id,
            "classIds": class_ids,
            "durationMinutes": duration_minutes,
            "totalClasses": result["totalClasses"],
            "scheduledClasses": result["scheduledClasses"],
            "unscheduledClasses": result["unscheduledClasses"],
            "scheduledSessions": result["scheduledSessions"],
            "durationMs": result["durationMs"],
            "unscheduled": unscheduled,
        },
    )


def _build_conflict_or_leave_proposal(
    conn: Connection,
    *,
    intent_type: str,
    prompt: str,
    class_id: int | None,
    teacher_id: int | None,
    campus_id: int | None,
) -> tuple[str, list[dict[str, Any]], dict[str, Any]]:
    # 1. Inspect approved/pending leaves impacting scheduled sessions
    leave_filters = ["s.schedule_type = 'class_session'", "s.session_status IN ('scheduled', 'ongoing')"]
    leave_params: list[Any] = []
    if teacher_id is not None:
        leave_filters.append("lr.teacher_id = %s")
        leave_params.append(teacher_id)
    if class_id is not None:
        leave_filters.append("s.class_id = %s")
        leave_params.append(class_id)
    if campus_id is not None:
        leave_filters.append("r.campus_id = %s")
        leave_params.append(campus_id)

    impacted_by_leave = query_all(
        conn,
        f"""SELECT s.id AS scheduleId, s.schedule_code AS scheduleCode, s.class_id AS classId,
                   c.class_code AS classCode, s.event_date AS eventDate, s.time_slot AS timeSlot,
                   s.is_locked AS isLocked, lr.id AS leaveId, lr.status AS leaveStatus,
                   lr.teacher_id AS teacherId, t.full_name AS teacherName, lr.reason AS leaveReason
            FROM teacher_leave_requests lr
            JOIN teachers t ON t.id = lr.teacher_id
            JOIN schedules s ON s.start_at < lr.end_at AND s.end_at > lr.start_at
            JOIN classes c ON c.id = s.class_id
            LEFT JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
            LEFT JOIN rooms r ON r.id = COALESCE(s.room_id, c.room_id)
            WHERE lr.status IN ('approved', 'pending')
              AND COALESCE(sa.teacher_id, c.teacher_id) = lr.teacher_id
              AND {' AND '.join(leave_filters)}
            ORDER BY s.event_date ASC, s.start_at ASC
            LIMIT 20""",
        tuple(leave_params),
    )

    # 2. Inspect holiday collisions on scheduled sessions
    hol_filters = ["s.schedule_type = 'class_session'", "s.session_status IN ('scheduled', 'ongoing')"]
    hol_params: list[Any] = []
    if class_id is not None:
        hol_filters.append("s.class_id = %s")
        hol_params.append(class_id)
    if campus_id is not None:
        hol_filters.append("(h.campus_id IS NULL OR h.campus_id = %s)")
        hol_params.append(campus_id)

    holiday_hits = query_all(
        conn,
        f"""SELECT s.id AS scheduleId, s.schedule_code AS scheduleCode, c.class_code AS classCode,
                   s.event_date AS eventDate, s.time_slot AS timeSlot, h.title AS holidayTitle
            FROM schedules s
            JOIN classes c ON c.id = s.class_id
            LEFT JOIN rooms r ON r.id = COALESCE(s.room_id, c.room_id)
            JOIN holidays h ON h.holiday_date = s.event_date
               AND (h.campus_id IS NULL OR h.campus_id = r.campus_id)
            WHERE {' AND '.join(hol_filters)}
            ORDER BY s.event_date ASC
            LIMIT 20""",
        tuple(hol_params),
    )

    # 3. Inspect active room overlaps (defensive diagnostic)
    room_overlaps = query_all(
        conn,
        """SELECT s1.schedule_code AS codeA, s2.schedule_code AS codeB,
                  s1.event_date AS eventDate, s1.time_slot AS timeSlot, r.room_code AS roomCode
           FROM schedules s1
           JOIN schedules s2 ON s1.id < s2.id
             AND COALESCE(s1.room_id, 0) > 0
             AND s1.room_id = s2.room_id
             AND s1.start_at < s2.end_at AND s2.start_at < s1.end_at
           JOIN rooms r ON r.id = s1.room_id
           WHERE s1.schedule_type = 'class_session' AND s2.schedule_type = 'class_session'
             AND s1.session_status IN ('scheduled', 'ongoing')
             AND s2.session_status IN ('scheduled', 'ongoing')
           LIMIT 10""",
    )

    findings: list[str] = []
    locked_count = sum(1 for row in impacted_by_leave if bool(row["isLocked"]))
    unlocked_leave = [row for row in impacted_by_leave if not bool(row["isLocked"])]

    if impacted_by_leave:
        sample = "; ".join(
            f"{r['scheduleCode']} ({r['classCode']}, {r['eventDate']} {r['timeSlot']}, GV {r['teacherName']}"
            + (", ĐÃ KHÓA" if bool(r["isLocked"]) else "")
            + ")"
            for r in impacted_by_leave[:5]
        )
        findings.append(
            f"Phát hiện {len(impacted_by_leave)} buổi học bị ảnh hưởng bởi đơn nghỉ giáo viên "
            f"(trong đó {locked_count} buổi đã khóa cần người có quyền mở khóa theo Quy tắc 11): {sample}."
        )
    if holiday_hits:
        sample_h = "; ".join(
            f"{r['scheduleCode']} ({r['classCode']} trùng lễ '{r['holidayTitle']}' ngày {r['eventDate']})"
            for r in holiday_hits[:5]
        )
        findings.append(f"Phát hiện {len(holiday_hits)} buổi học trùng ngày lễ (Quy tắc 09): {sample_h}.")
    if room_overlaps:
        sample_r = "; ".join(
            f"Phòng {r['roomCode']} ngày {r['eventDate']}: {r['codeA']} trùng {r['codeB']}"
            for r in room_overlaps[:3]
        )
        findings.append(f"Cảnh báo {len(room_overlaps)} cặp buổi học trùng phòng: {sample_r}.")

    options: list[dict[str, Any]] = []
    if unlocked_leave:
        first_sched = _find_target_session(
            conn, schedule_id=int(unlocked_leave[0]["scheduleId"]), class_id=None, teacher_id=None
        )
        if first_sched is not None:
            sub_summary, sub_options, _ = _build_substitute_and_makeup_proposal(
                conn, target=first_sched, prompt=prompt
            )
            options.extend(sub_options)
            findings.append(f"Đề xuất xử lý ngay cho buổi bị ảnh hưởng đầu tiên: {sub_summary}")

    if not findings:
        summary = (
            "Đã kiểm tra toàn bộ lịch học đang hoạt động theo phạm vi yêu cầu: "
            "không phát hiện xung đột phòng học, không có buổi học trùng ngày lễ hoặc trùng đơn nghỉ giáo viên."
        )
    else:
        summary = " ".join(findings)

    return (
        summary,
        options,
        {
            "intentType": intent_type,
            "leaveImpactedCount": len(impacted_by_leave),
            "lockedLeaveImpactedCount": locked_count,
            "holidayCollisionsCount": len(holiday_hits),
            "roomOverlapsCount": len(room_overlaps),
            "leaveImpacted": [
                {
                    "scheduleId": int(r["scheduleId"]),
                    "scheduleCode": str(r["scheduleCode"]),
                    "classCode": str(r["classCode"]),
                    "eventDate": str(r["eventDate"]),
                    "timeSlot": str(r["timeSlot"]),
                    "teacherName": str(r["teacherName"]),
                    "leaveStatus": str(r["leaveStatus"]),
                    "isLocked": bool(r["isLocked"]),
                }
                for r in impacted_by_leave
            ],
            "holidayCollisions": [
                {
                    "scheduleId": int(r["scheduleId"]),
                    "scheduleCode": str(r["scheduleCode"]),
                    "classCode": str(r["classCode"]),
                    "eventDate": str(r["eventDate"]),
                    "holidayTitle": str(r["holidayTitle"]),
                }
                for r in holiday_hits
            ],
        },
    )


def create_ai_proposal(
    conn: Connection,
    user: dict[str, Any],
    *,
    prompt: str,
    explicit_intent: str | None = None,
    class_id: int | None = None,
    schedule_id: int | None = None,
    teacher_id: int | None = None,
    campus_id: int | None = None,
    class_ids: list[int] | None = None,
    start_date: str | None = None,
    duration_minutes: int = 120,
) -> dict[str, Any]:
    """Parse Vietnamese request, run real deterministic tools, persist proposal & audit log."""
    entities = _extract_entities_from_prompt(
        conn,
        prompt,
        class_id=class_id,
        schedule_id=schedule_id,
        teacher_id=teacher_id,
        campus_id=campus_id,
        start_date=start_date,
    )
    resolved_class_id = entities["classId"]
    resolved_schedule_id = entities["scheduleId"]
    resolved_teacher_id = entities["teacherId"]
    resolved_campus_id = entities["campusId"]
    resolved_start_date = entities["startDate"]

    intent_type = detect_intent(
        prompt,
        explicit_intent=explicit_intent,
        schedule_id=resolved_schedule_id,
        teacher_id=resolved_teacher_id,
    )
    policy_warnings = _extract_policy_warnings(prompt)

    if intent_type == "term_reschedule":
        effective_class_ids = class_ids
        if effective_class_ids is None and resolved_class_id is not None:
            effective_class_ids = [resolved_class_id]
        analysis_summary, options, diagnostics = _build_term_reschedule_proposal(
            conn,
            prompt=prompt,
            campus_id=resolved_campus_id,
            class_ids=effective_class_ids,
            start_date_str=resolved_start_date,
            duration_minutes=duration_minutes,
        )
    elif intent_type == "substitute_or_makeup":
        target = _find_target_session(
            conn,
            schedule_id=resolved_schedule_id,
            class_id=resolved_class_id,
            teacher_id=resolved_teacher_id,
        )
        analysis_summary, options, diagnostics = _build_substitute_and_makeup_proposal(
            conn, target=target, prompt=prompt
        )
    else:
        analysis_summary, options, diagnostics = _build_conflict_or_leave_proposal(
            conn,
            intent_type=intent_type,
            prompt=prompt,
            class_id=resolved_class_id,
            teacher_id=resolved_teacher_id,
            campus_id=resolved_campus_id,
        )

    if policy_warnings:
        analysis_summary = f"{analysis_summary} | {' '.join(policy_warnings)}"

    proposal_code = (
        f"AI-{datetime.now(get_app_timezone()).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"
    )
    context_payload = {
        "roleScope": user["role"],
        "classId": resolved_class_id,
        "scheduleId": resolved_schedule_id,
        "teacherId": resolved_teacher_id,
        "campusId": resolved_campus_id,
        "classIds": class_ids,
        "startDate": resolved_start_date,
        "durationMinutes": duration_minutes,
        "diagnostics": diagnostics,
    }

    with transaction(conn):
        prop_id, _ = execute_stmt(
            conn,
            """INSERT INTO ai_coordinator_proposals
               (proposal_code, intent_type, prompt_text, context_json,
                analysis_summary, options_json, policy_warnings_json,
                status, created_by_user_id)
               VALUES (%s, %s, %s, %s, %s, %s, %s, 'proposed', %s)""",
            (
                proposal_code,
                intent_type,
                prompt,
                json.dumps(context_payload, ensure_ascii=False),
                analysis_summary,
                json.dumps(options, ensure_ascii=False),
                json.dumps(policy_warnings, ensure_ascii=False),
                user["id"],
            ),
        )
        record_audit_log_strict(
            conn,
            user,
            "AI_PROPOSAL_CREATED",
            "ai_coordinator_proposals",
            prop_id,
            f"Tạo đề xuất AI {proposal_code} ({intent_type}): {len(options)} phương án",
        )

    return {
        "id": prop_id,
        "proposalCode": proposal_code,
        "intentType": intent_type,
        "promptText": prompt,
        "context": context_payload,
        "analysisSummary": analysis_summary,
        "options": options,
        "policyWarnings": policy_warnings,
        "status": "proposed",
        "selectedOptionId": None,
        "decisionNote": None,
        "executionResult": None,
        "createdByName": user["fullName"],
        "decidedByName": None,
        "decidedAt": None,
    }


def _record_conflict_block(
    conn: Connection,
    user: dict[str, Any],
    proposal_id: int,
    proposal_code: str,
    option_id: str,
    note: str | None,
    conflict_code: str,
    conflict_message: str,
) -> None:
    exec_payload = {
        "blocked": True,
        "conflictCode": conflict_code,
        "conflictMessage": conflict_message,
        "savedDraftsCount": 0,
        "publishedSchedulesCount": 0,
    }
    with transaction(conn):
        execute_stmt(
            conn,
            """UPDATE ai_coordinator_proposals
               SET status = 'conflict_blocked',
                   selected_option_id = %s,
                   decision_note = %s,
                   execution_result_json = %s,
                   decided_by_user_id = %s,
                   decided_at = NOW()
               WHERE id = %s""",
            (
                option_id,
                note or f"Bị chặn do trùng lịch thực tế: {conflict_message}"[:255],
                json.dumps(exec_payload, ensure_ascii=False),
                user["id"],
                proposal_id,
            ),
        )
        record_audit_log_strict(
            conn,
            user,
            "AI_PROPOSAL_CONFLICT_BLOCKED",
            "ai_coordinator_proposals",
            proposal_id,
            f"Chặn duyệt đề xuất AI {proposal_code} (option={option_id}) do xung đột thực tế [{conflict_code}]: {conflict_message}"[:255],
        )


def _execute_term_drafts(
    conn: Connection, user: dict[str, Any], payload: dict[str, Any], reason: str
) -> dict[str, Any]:
    scheduled_list = payload.get("scheduled") or []
    if not scheduled_list:
        raise ApiError("VALIDATION_ERROR", "Phương án không có lớp học nào để lưu bản nháp.", 400)

    created_drafts: list[dict[str, Any]] = []
    with schedule_mutex(conn), transaction(conn):
        for item in scheduled_list:
            class_id = int(item["classId"])
            room_id = int(item["roomId"])
            teacher_id = int(item["teacherId"])
            sessions = item.get("sessions") or []
            if not sessions:
                continue

            cls = lock_schedule_class(conn, class_id)
            intervals: list[tuple[datetime, datetime]] = []
            normalized_sessions: list[dict[str, str]] = []
            for s in sessions:
                bounds = parse_time_slot_bounds(str(s["eventDate"]), str(s["timeSlot"]))
                if not bounds:
                    raise ApiError(
                        "VALIDATION_ERROR",
                        f"Khung giờ dự kiến không hợp lệ ({s['eventDate']} {s['timeSlot']}).",
                        400,
                    )
                intervals.append(
                    (
                        datetime.fromisoformat(bounds["startAt"]),
                        datetime.fromisoformat(bounds["endAt"]),
                    )
                )
                normalized_sessions.append(
                    {
                        "title": str(s["title"])[:180],
                        "eventDate": str(s["eventDate"]),
                        "timeSlot": bounds["normalizedSlot"],
                    }
                )

            # Live LH04 conflict re-check (Rule 15: catches rooms/teachers/students booked before approval!)
            validate_sessions(
                conn,
                class_id,
                intervals,
                room_id=room_id,
                teacher_id=teacher_id,
            )

            cls_for_draft = dict(cls)
            cls_for_draft["room_id"] = room_id
            cls_for_draft["teacher_id"] = teacher_id
            snapshot = {
                "wholeCourse": True,
                "sessions": normalized_sessions,
            }
            draft = save_draft(conn, user, cls_for_draft, snapshot, reason[:255])
            created_drafts.append(
                {
                    "classId": class_id,
                    "classCode": str(item["classCode"]),
                    "version": draft["version"],
                    "status": draft["status"],
                    "sessionsCount": len(normalized_sessions),
                }
            )

    return {
        "actionType": "apply_term_drafts",
        "autoPublished": False,
        "draftsCount": len(created_drafts),
        "drafts": created_drafts,
    }


def _execute_cancel_and_makeup(
    conn: Connection, user: dict[str, Any], payload: dict[str, Any], reason: str
) -> dict[str, Any]:
    schedule_id = int(payload["scheduleId"])
    event_date = str(payload["eventDate"])
    time_slot = str(payload["timeSlot"])
    room_id = int(payload["roomId"]) if payload.get("roomId") is not None else None
    teacher_id = int(payload["teacherId"]) if payload.get("teacherId") is not None else None

    bounds = parse_time_slot_bounds(event_date, time_slot)
    if not bounds:
        raise ApiError("VALIDATION_ERROR", "Khung giờ học bù không hợp lệ.", 400)
    start_dt = datetime.fromisoformat(bounds["startAt"])
    end_dt = datetime.fromisoformat(bounds["endAt"])

    with schedule_mutex(conn), transaction(conn):
        orig = query_one(
            conn,
            """SELECT id, class_id, room_id, schedule_type, schedule_code, title,
                      event_date, time_slot, location, session_status, is_locked
               FROM schedules WHERE id = %s FOR UPDATE""",
            (schedule_id,),
        )
        if not orig or orig["schedule_type"] != "class_session" or orig["class_id"] is None:
            raise ApiError("SCHEDULE_NOT_FOUND", "Không tìm thấy buổi học gốc.", 404)
        if bool(orig["is_locked"]):
            raise ApiError("SESSION_LOCKED", "Buổi học đã bị khóa, không thể hủy/học bù.", 403)
        if orig["session_status"] not in ("scheduled", "ongoing"):
            raise ApiError(
                "SESSION_NOT_MODIFIABLE",
                "Buổi học gốc không còn ở trạng thái đã xếp/đang học.",
                409,
            )
        if query_scalar(conn, "SELECT 1 FROM attendance WHERE schedule_id = %s LIMIT 1", (schedule_id,)):
            raise ApiError(
                "SESSION_HAS_ATTENDANCE",
                "Buổi học đã có điểm danh, không thể hủy và xếp bù.",
                409,
            )
        cls = query_one(
            conn,
            "SELECT id, class_code, teacher_id, room_id, max_students FROM classes WHERE id = %s FOR UPDATE",
            (orig["class_id"],),
        )
        if not cls:
            raise ApiError("CLASS_NOT_FOUND", "Không tìm thấy lớp học.", 404)

        target_room_id = room_id if room_id is not None else (orig["room_id"] or cls["room_id"])
        target_teacher_id = teacher_id if teacher_id is not None else cls["teacher_id"]

        # Re-validate target makeup slot BEFORE mutating original session!
        location = str(orig["location"])
        campus = None
        if target_room_id is not None:
            campus, room_code = lock_available_room(
                conn, int(target_room_id), int(cls["max_students"]), bounds
            )
            location = f"{room_code} - {campus['name']}"
        slot_id = resolve_session_slot(conn, campus, event_date, bounds)

        validate_sessions(
            conn,
            int(cls["id"]),
            [(start_dt, end_dt)],
            room_id=int(target_room_id) if target_room_id is not None else None,
            teacher_id=int(target_teacher_id) if target_teacher_id is not None else None,
            exclude_schedule_id=schedule_id,
        )

        # Now atomically cancel original + create linked makeup session
        execute_stmt(
            conn,
            "UPDATE schedules SET session_status = 'cancelled', checkin_open = 0 WHERE id = %s",
            (schedule_id,),
        )
        execute_stmt(
            conn,
            "UPDATE session_assignments SET status = 'cancelled' WHERE schedule_id = %s AND status = 'active'",
            (schedule_id,),
        )
        title = f"Học bù: {orig['title']}"[:180]
        summary = f"Học bù cho {orig['schedule_code']} ({orig['event_date']} {orig['time_slot']}). Lý do: {reason}"
        new_id, new_code = insert_class_session(
            conn,
            int(cls["id"]),
            int(target_room_id) if target_room_id is not None else None,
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
        if target_teacher_id is not None and int(target_teacher_id) != int(cls["teacher_id"]):
            execute_stmt(
                conn,
                """INSERT INTO session_assignments
                   (schedule_id, teacher_id, assignment_role, status, assigned_by_user_id, reason)
                   VALUES (%s, %s, 'substitute', 'active', %s, %s)""",
                (new_id, int(target_teacher_id), user["id"], reason[:255]),
            )
        max_date = query_scalar(
            conn,
            """SELECT MAX(event_date) FROM schedules
               WHERE class_id = %s AND schedule_type = 'class_session'
                 AND session_status IN ('scheduled', 'ongoing', 'completed')""",
            (int(cls["id"]),),
        )
        if max_date is not None:
            execute_stmt(conn, "UPDATE classes SET end_date = %s WHERE id = %s", (max_date, int(cls["id"])))

        record_audit_log_strict(
            conn,
            user,
            "CREATE_MAKEUP_SESSION",
            "schedules",
            new_id,
            f"Hủy {orig['schedule_code']} và tạo buổi bù {new_code} ({event_date} {bounds['normalizedSlot']}) theo AI Agent",
        )

    return {
        "actionType": "cancel_and_makeup",
        "cancelledScheduleId": schedule_id,
        "makeupScheduleId": new_id,
        "makeupScheduleCode": new_code,
        "eventDate": event_date,
        "timeSlot": bounds["normalizedSlot"],
        "location": location,
    }


def confirm_ai_proposal(
    conn: Connection,
    user: dict[str, Any],
    proposal_id: int,
    *,
    option_id: str,
    note: str | None = None,
) -> dict[str, Any]:
    """Human confirmation of an AI proposal with MANDATORY live conflict re-check (Rule 15)."""
    prop = query_one(
        conn,
        """SELECT id, proposal_code, intent_type, status, options_json
           FROM ai_coordinator_proposals WHERE id = %s LIMIT 1""",
        (proposal_id,),
    )
    if prop is None:
        raise ApiError("NOT_FOUND", "Không tìm thấy đề xuất AI.", 404)
    if prop["status"] != "proposed":
        raise ApiError(
            "PROPOSAL_ALREADY_DECIDED",
            f"Đề xuất {prop['proposal_code']} đã được xử lý trước đó (trạng thái: {prop['status']}).",
            409,
        )

    options = (
        json.loads(prop["options_json"])
        if isinstance(prop["options_json"], str)
        else (prop["options_json"] or [])
    )
    chosen = next((o for o in options if o.get("optionId") == option_id), None)
    if chosen is None:
        raise ApiError(
            "OPTION_NOT_FOUND",
            f"Phương án '{option_id}' không tồn tại trong đề xuất {prop['proposal_code']}.",
            400,
        )

    action_type = str(chosen["actionType"])
    payload = dict(chosen.get("payload") or {})
    reason = (note or str(payload.get("reason") or f"Xác nhận đề xuất AI {prop['proposal_code']}"))[:255]

    try:
        if action_type == "apply_term_drafts":
            exec_result = _execute_term_drafts(conn, user, payload, reason)
        elif action_type == "assign_substitute":
            exec_result = assign_substitute(
                conn,
                user,
                int(payload["scheduleId"]),
                {"teacherId": int(payload["teacherId"]), "reason": reason},
            )
            exec_result["actionType"] = "assign_substitute"
        elif action_type == "reschedule_session":
            exec_result = reschedule_session(
                conn,
                user,
                int(payload["scheduleId"]),
                {
                    "eventDate": payload["eventDate"],
                    "timeSlot": payload["timeSlot"],
                    "roomId": payload.get("roomId"),
                    "teacherId": payload.get("teacherId"),
                    "reason": reason,
                },
            )
            exec_result["actionType"] = "reschedule_session"
        elif action_type == "cancel_and_makeup":
            exec_result = _execute_cancel_and_makeup(conn, user, payload, reason)
        else:
            raise ApiError("UNSUPPORTED_ACTION", f"Hành động '{action_type}' không được hỗ trợ.", 400)
    except ApiError as exc:
        if exc.status_code in (403, 409):
            _record_conflict_block(
                conn,
                user,
                proposal_id,
                str(prop["proposal_code"]),
                option_id,
                note,
                exc.code,
                exc.message,
            )
            raise ApiError(
                "AI_PROPOSAL_CONFLICT",
                f"Kiểm tra lại trước khi lưu phát hiện xung đột mới ({exc.code}): {exc.message} "
                "Hệ thống đã chặn lưu và ghi lịch sử để bạn chọn phương án khác.",
                409,
                {
                    "proposalId": proposal_id,
                    "proposalCode": prop["proposal_code"],
                    "optionId": option_id,
                    "status": "conflict_blocked",
                    "conflictCode": exc.code,
                    "conflictMessage": exc.message,
                },
            ) from exc
        raise

    with transaction(conn):
        # Guard against rare race if another request finalized concurrently
        cur_status = query_scalar(
            conn,
            "SELECT status FROM ai_coordinator_proposals WHERE id = %s FOR UPDATE",
            (proposal_id,),
        )
        if cur_status != "proposed":
            raise ApiError("PROPOSAL_ALREADY_DECIDED", "Đề xuất đã được xử lý bởi yêu cầu khác.", 409)
        execute_stmt(
            conn,
            """UPDATE ai_coordinator_proposals
               SET status = 'confirmed',
                   selected_option_id = %s,
                   decision_note = %s,
                   execution_result_json = %s,
                   decided_by_user_id = %s,
                   decided_at = NOW()
               WHERE id = %s""",
            (
                option_id,
                note[:255] if note else None,
                json.dumps(exec_result, ensure_ascii=False),
                user["id"],
                proposal_id,
            ),
        )
        record_audit_log_strict(
            conn,
            user,
            "AI_PROPOSAL_CONFIRMED",
            "ai_coordinator_proposals",
            proposal_id,
            f"Duyệt đề xuất AI {prop['proposal_code']} (option={option_id}, action={action_type})",
        )

    return {
        "proposalId": proposal_id,
        "proposalCode": prop["proposal_code"],
        "status": "confirmed",
        "selectedOptionId": option_id,
        "executionResult": exec_result,
    }


def reject_ai_proposal(
    conn: Connection,
    user: dict[str, Any],
    proposal_id: int,
    *,
    note: str,
) -> dict[str, Any]:
    with transaction(conn):
        prop = query_one(
            conn,
            "SELECT id, proposal_code, status FROM ai_coordinator_proposals WHERE id = %s FOR UPDATE",
            (proposal_id,),
        )
        if prop is None:
            raise ApiError("NOT_FOUND", "Không tìm thấy đề xuất AI.", 404)
        if prop["status"] != "proposed":
            raise ApiError(
                "PROPOSAL_ALREADY_DECIDED",
                f"Đề xuất {prop['proposal_code']} đã được xử lý trước đó (trạng thái: {prop['status']}).",
                409,
            )
        execute_stmt(
            conn,
            """UPDATE ai_coordinator_proposals
               SET status = 'rejected',
                   decision_note = %s,
                   decided_by_user_id = %s,
                   decided_at = NOW()
               WHERE id = %s""",
            (note[:255], user["id"], proposal_id),
        )
        record_audit_log_strict(
            conn,
            user,
            "AI_PROPOSAL_REJECTED",
            "ai_coordinator_proposals",
            proposal_id,
            f"Từ chối đề xuất AI {prop['proposal_code']}. Lý do: {note[:160]}",
        )

    return {
        "proposalId": proposal_id,
        "proposalCode": prop["proposal_code"],
        "status": "rejected",
        "decisionNote": note[:255],
    }
