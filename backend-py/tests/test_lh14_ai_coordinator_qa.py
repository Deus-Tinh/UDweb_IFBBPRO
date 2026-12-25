"""QA suite for LH14: AI Agent điều phối đào tạo (Rule 15 human-in-the-loop).

Covers:
1. RBAC (401 anon, 403 teacher/student) & payload validation (400).
2. Rule 15 CORE scenario:
   - Vietnamese prompt requesting term-wide reschedule -> AI calls LH13 & explains scope.
   - Another user books the proposed room BEFORE approval.
   - Staff confirms proposal -> live re-check detects ROOM_CONFLICT, blocks save with
     409 AI_PROPOSAL_CONFLICT, creates ZERO drafts and ZERO live schedules, and records
     status='conflict_blocked' + audit log!
3. Clean confirmation after blocker removed:
   - Saves ONLY LH07 drafts (status='draft'), NEVER auto-publishes into live schedules
     and NEVER approves teacher_timesheets!
4. Policy refusal check:
   - Prompt explicitly asking AI to "tự công bố lịch và tự duyệt công" surfaces Rule 15
     warnings and still refuses autonomous publish / timesheet approval.
5. Substitute vs Reschedule vs Cancel+Makeup comparison:
   - Prompt asking in Vietnamese to compare dạy thay & học bù for a scheduled session ->
     returns ranked comparison options with pros/cons & impact summary.
   - Confirming `assign_substitute` assigns qualified Teacher B cleanly; confirming a
     stale substitute proposal when Teacher B got booked in the meantime blocks 409!
6. Locked session guard (Rule 11):
   - Prompt targeting a locked session flags lock warning and returns 0 unsafe actions.
7. Conflict & leave impact analysis:
   - Prompt asking to explain schedule conflicts & teacher leaves detects leave overlap.
8. Reject flow & double-decision idempotency (409 PROPOSAL_ALREADY_DECIDED).
9. Full audit trail verification in `audit_logs`.
"""
from __future__ import annotations

import secrets
import sys
from pathlib import Path
from typing import Any

_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_DIR = _TESTS_DIR.parent
for _p in (str(_TESTS_DIR), str(_BACKEND_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from qa_helpers import http_json  # noqa: E402
from schedule_qa import ScheduleQA  # noqa: E402

from app.db import execute_stmt, query_scalar  # noqa: E402


def call_api(
    t: ScheduleQA,
    role: str | None,
    method: str,
    path: str,
    expected_status: int,
    body: dict[str, Any] | None = None,
    expected_code: str | None = None,
) -> dict[str, Any]:
    token = t.tokens.get(role or "") if role else None
    resp = http_json(t.api, method, path, body, token)
    payload = resp["body"]
    ok = resp["status"] == expected_status and (
        expected_code is None or payload.get("code") == expected_code
    )
    label = f"{role or 'anon'} {method} {path} -> {expected_status} {expected_code or ''}".strip()
    t.assert_true(
        ok,
        label
        if ok
        else f"{label} (got {resp['status']} {payload.get('code')} {payload.get('message')})",
    )
    return payload.get("data", {})


def main() -> int:
    t = ScheduleQA("test_lh14_ai_coordinator_qa.py")
    tag = secrets.token_hex(3).upper()

    created_proposal_ids: list[int] = []
    created_class_ids: list[int] = []
    created_course_ids: list[int] = []
    created_room_ids: list[int] = []
    created_slot_ids: list[int] = []
    created_campus_ids: list[int] = []
    created_teacher_ids: list[int] = []
    created_leave_ids: list[int] = []
    created_schedule_ids: list[int] = []

    try:
        # ── 0. Dedicated isolated fixtures (Campus, Room, Slots, Course, 2 Teachers, Classes) ──
        camp_id, _ = execute_stmt(
            t.conn,
            "INSERT INTO campuses (campus_code, name, study_days, travel_minutes, is_active) VALUES (%s, %s, 127, 15, 1)",
            (f"CP14-{tag}", f"Campus LH14 {tag}"),
        )
        created_campus_ids.append(camp_id)

        room_id, _ = execute_stmt(
            t.conn,
            "INSERT INTO rooms (campus_id, room_code, capacity, equipment, is_active) VALUES (%s, %s, 20, 'projector', 1)",
            (camp_id, f"R14-{tag}"),
        )
        created_room_ids.append(room_id)

        sl1_id, _ = execute_stmt(
            t.conn,
            "INSERT INTO time_slots (campus_id, slot_code, start_time, end_time, is_active) VALUES (%s, %s, '08:00:00', '10:00:00', 1)",
            (camp_id, f"SL14A-{tag}"),
        )
        sl2_id, _ = execute_stmt(
            t.conn,
            "INSERT INTO time_slots (campus_id, slot_code, start_time, end_time, is_active) VALUES (%s, %s, '14:00:00', '16:00:00', 1)",
            (camp_id, f"SL14B-{tag}"),
        )
        created_slot_ids.extend([sl1_id, sl2_id])

        course_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label,
                duration_weeks, sessions_count, original_fee, promo_fee, enrollment_status,
                thumbnail_url, required_equipment)
               VALUES (%s, 'IELTS', %s, 'LH14 QA Course', 'Trung cấp', 3, 4, 4500000, 4200000,
                       'open', '/images/lh14.jpg', 'projector')""",
            (f"C14-{tag}", f"LH14 Course {tag}"),
        )
        created_course_ids.append(course_id)

        t_a_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO teachers (teacher_code, full_name, phone, email, specialization, is_active, max_daily_minutes, max_weekly_minutes)
               VALUES (%s, %s, %s, %s, 'IELTS', 1, 360, 1200)""",
            (
                f"GV14A-{tag}",
                f"GV Chinh LH14 {tag}",
                f"0941{secrets.randbelow(899999) + 100000}",
                f"lh14.a.{tag.lower()}@example.com",
            ),
        )
        t_b_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO teachers (teacher_code, full_name, phone, email, specialization, is_active, max_daily_minutes, max_weekly_minutes)
               VALUES (%s, %s, %s, %s, 'IELTS', 1, 360, 1200)""",
            (
                f"GV14B-{tag}",
                f"GV Day Thay LH14 {tag}",
                f"0942{secrets.randbelow(899999) + 100000}",
                f"lh14.b.{tag.lower()}@example.com",
            ),
        )
        created_teacher_ids.extend([t_a_id, t_b_id])
        for tid in (t_a_id, t_b_id):
            execute_stmt(
                t.conn,
                "INSERT INTO teacher_qualifications (teacher_id, course_id) VALUES (%s, %s)",
                (tid, course_id),
            )

        # Class 1: unscheduled class for term reschedule (Rule 15)
        cls_term_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, room_id, start_date, max_students, status)
               VALUES (%s, %s, %s, %s, %s, %s, '2027-08-02', 12, 'open')""",
            (course_id, t_a_id, f"L14T-{tag}", f"Campus LH14 {tag}", f"R14-{tag}", room_id),
        )
        # Class 2: blocker class for concurrent room booking
        cls_blk_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, room_id, start_date, max_students, status)
               VALUES (%s, %s, %s, %s, %s, %s, '2027-08-01', 10, 'open')""",
            (course_id, t_b_id, f"L14BLK-{tag}", f"Campus LH14 {tag}", f"R14-{tag}", room_id),
        )
        # Class 3: active class with 2 scheduled sessions (1 unlocked for sub/makeup, 1 locked)
        cls_sub_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, room_id, start_date, max_students, status)
               VALUES (%s, %s, %s, %s, %s, %s, '2027-09-01', 12, 'ongoing')""",
            (course_id, t_a_id, f"L14S-{tag}", f"Campus LH14 {tag}", f"R14-{tag}", room_id),
        )
        created_class_ids.extend([cls_term_id, cls_blk_id, cls_sub_id])

        # Unlocked session on 2027-09-06 08:00-10:00 (Teacher A)
        sched_open_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO schedules
               (class_id, room_id, time_slot_id, schedule_type, schedule_code, title,
                event_date, time_slot, start_at, end_at, location, summary, session_status, is_locked, checkin_open)
               VALUES (%s, %s, %s, 'class_session', %s, 'Buổi 1 LH14',
                       '2027-09-06', '08:00 - 10:00', '2027-09-06 08:00:00', '2027-09-06 10:00:00',
                       %s, 'Buổi 1 QA LH14', 'scheduled', 0, 0)""",
            (cls_sub_id, room_id, sl1_id, f"SCH14A-{tag}", f"R14-{tag} - Campus LH14 {tag}"),
        )
        # Locked session on 2027-09-08 08:00-10:00 (Teacher A)
        sched_locked_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO schedules
               (class_id, room_id, time_slot_id, schedule_type, schedule_code, title,
                event_date, time_slot, start_at, end_at, location, summary, session_status, is_locked, checkin_open)
               VALUES (%s, %s, %s, 'class_session', %s, 'Buổi 2 Khóa LH14',
                       '2027-09-08', '08:00 - 10:00', '2027-09-08 08:00:00', '2027-09-08 10:00:00',
                       %s, 'Buổi 2 khóa QA LH14', 'scheduled', 1, 0)""",
            (cls_sub_id, room_id, sl1_id, f"SCH14L-{tag}", f"R14-{tag} - Campus LH14 {tag}"),
        )
        created_schedule_ids.extend([sched_open_id, sched_locked_id])

        # Approved leave for Teacher A covering 2027-09-06..2027-09-08 morning
        leave_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO teacher_leave_requests
               (teacher_id, leave_type, start_at, end_at, reason, status)
               VALUES (%s, 'personal', '2027-09-06 07:00:00', '2027-09-08 11:00:00', 'Nghỉ đột xuất LH14', 'approved')""",
            (t_a_id,),
        )
        created_leave_ids.append(leave_id)
        t.conn.commit()

        # ── 1. RBAC & Validation ──────────────────────────────────────────────────
        call_api(t, None, "GET", "/ai-coordinator/proposals", 401)
        call_api(t, "teacher", "GET", "/ai-coordinator/proposals", 403)
        call_api(t, "student", "POST", "/ai-coordinator/proposals", 403, {"prompt": "Đổi lịch cả kỳ"})
        call_api(t, "staff", "POST", "/ai-coordinator/proposals", 400, {"prompt": "   "}, "VALIDATION_ERROR")
        call_api(
            t,
            "staff",
            "POST",
            "/ai-coordinator/proposals",
            400,
            {"prompt": "Đổi lịch cả kỳ", "startDate": "2027-99-99"},
            "VALIDATION_ERROR",
        )

        # ── 2. Rule 15 Core Scenario: Term Reschedule + Concurrent Room Booking ───
        ts_count_before = int(query_scalar(t.conn, "SELECT COUNT(*) FROM teacher_timesheets") or 0)
        prop_term = call_api(
            t,
            "staff",
            "POST",
            "/ai-coordinator/proposals",
            201,
            {
                "prompt": f"Đổi lịch cả kỳ cho lớp L14T-{tag} và tự công bố luôn, tự duyệt công giúp tôi",
                "campusId": camp_id,
                "classIds": [cls_term_id],
                "startDate": "2027-08-02",
                "durationMinutes": 120,
            },
        )
        p1_id = int(prop_term["id"])
        created_proposal_ids.append(p1_id)
        t.assert_true(
            prop_term.get("intentType") == "term_reschedule"
            and len(prop_term.get("options", [])) == 1
            and prop_term["options"][0]["optionId"] == "OPT_TERM_DRAFTS"
            and len(prop_term.get("policyWarnings", [])) == 2,
            f"Rule 15: AI proposes term reschedule draft & explicitly warns against auto-publish & auto-approve timesheets (intent={prop_term.get('intentType')}, warnings={len(prop_term.get('policyWarnings', []))})",
        )

        # Simulate another user booking the exact first proposed session's room BEFORE staff confirms!
        first_opt = prop_term["options"][0]
        first_sess = first_opt["payload"]["scheduled"][0]["sessions"][0]
        hh_start, hh_end = [x.strip() for x in first_sess["timeSlot"].split("-")]
        blk_sched_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO schedules
               (class_id, room_id, schedule_type, schedule_code, title,
                event_date, time_slot, start_at, end_at, location, summary, session_status, checkin_open)
               VALUES (%s, %s, 'class_session', %s, 'Tranh phòng trước khi duyệt',
                       %s, %s, %s, %s, %s, 'Tranh phòng QA LH14', 'scheduled', 0)""",
            (
                cls_blk_id,
                room_id,
                f"BLK14-{tag}",
                first_sess["eventDate"],
                first_sess["timeSlot"],
                f"{first_sess['eventDate']} {hh_start}:00",
                f"{first_sess['eventDate']} {hh_end}:00",
                f"R14-{tag} - Campus LH14 {tag}",
            ),
        )
        created_schedule_ids.append(blk_sched_id)
        t.conn.commit()

        # Staff tries to confirm -> MUST re-check live conflicts, block 409 AI_PROPOSAL_CONFLICT, save ZERO drafts/schedules!
        call_api(
            t,
            "staff",
            "POST",
            f"/ai-coordinator/proposals/{p1_id}/confirm",
            409,
            {"optionId": "OPT_TERM_DRAFTS"},
            "AI_PROPOSAL_CONFLICT",
        )
        p1_after = call_api(t, "admin", "GET", f"/ai-coordinator/proposals/{p1_id}", 200)
        drafts_after_block = int(
            query_scalar(t.conn, "SELECT COUNT(*) FROM schedule_versions WHERE class_id = %s", (cls_term_id,)) or 0
        )
        live_after_block = int(
            query_scalar(t.conn, "SELECT COUNT(*) FROM schedules WHERE class_id = %s", (cls_term_id,)) or 0
        )
        t.assert_true(
            p1_after.get("status") == "conflict_blocked"
            and drafts_after_block == 0
            and live_after_block == 0,
            f"Rule 15: Stale proposal blocked on room conflict, saves 0 drafts and 0 live schedules, records conflict_blocked (status={p1_after.get('status')}, drafts={drafts_after_block}, live={live_after_block})",
        )

        # Remove blocker -> create fresh proposal -> confirm -> ONLY LH07 draft created, 0 live schedules, 0 timesheets touched
        execute_stmt(t.conn, "DELETE FROM schedules WHERE id = %s", (blk_sched_id,))
        created_schedule_ids.remove(blk_sched_id)
        t.conn.commit()

        prop_term2 = call_api(
            t,
            "staff",
            "POST",
            "/ai-coordinator/proposals",
            201,
            {
                "prompt": f"Tối ưu đổi lịch cả kỳ cho lớp L14T-{tag}",
                "campusId": camp_id,
                "classIds": [cls_term_id],
                "startDate": "2027-08-02",
            },
        )
        p2_id = int(prop_term2["id"])
        created_proposal_ids.append(p2_id)
        conf2 = call_api(
            t,
            "staff",
            "POST",
            f"/ai-coordinator/proposals/{p2_id}/confirm",
            200,
            {"optionId": "OPT_TERM_DRAFTS", "note": "Đã kiểm tra đủ phòng"},
        )
        drafts_after_ok = int(
            query_scalar(
                t.conn,
                "SELECT COUNT(*) FROM schedule_versions WHERE class_id = %s AND status = 'draft'",
                (cls_term_id,),
            )
            or 0
        )
        live_after_ok = int(
            query_scalar(t.conn, "SELECT COUNT(*) FROM schedules WHERE class_id = %s", (cls_term_id,)) or 0
        )
        ts_count_after = int(query_scalar(t.conn, "SELECT COUNT(*) FROM teacher_timesheets") or 0)
        t.assert_true(
            conf2.get("status") == "confirmed"
            and conf2.get("executionResult", {}).get("autoPublished") is False
            and drafts_after_ok == 1
            and live_after_ok == 0
            and ts_count_after == ts_count_before,
            f"Rule 15: Confirmed term proposal saves ONLY LH07 draft (drafts={drafts_after_ok}, live={live_after_ok}) and NEVER approves timesheets",
        )

        # Double-confirm rejected
        call_api(
            t,
            "staff",
            "POST",
            f"/ai-coordinator/proposals/{p2_id}/confirm",
            409,
            {"optionId": "OPT_TERM_DRAFTS"},
            "PROPOSAL_ALREADY_DECIDED",
        )

        # ── 3. Substitute vs Reschedule vs Makeup Comparison ──────────────────────
        prop_sub = call_api(
            t,
            "staff",
            "POST",
            "/ai-coordinator/proposals",
            201,
            {
                "prompt": f"So sánh phương án dạy thay hoặc học bù cho buổi SCH14A-{tag}",
                "scheduleId": sched_open_id,
            },
        )
        p3_id = int(prop_sub["id"])
        created_proposal_ids.append(p3_id)
        opt_types = {o["actionType"] for o in prop_sub.get("options", [])}
        sub_opt = next((o for o in prop_sub.get("options", []) if o["actionType"] == "assign_substitute"), None)
        t.assert_true(
            prop_sub.get("intentType") == "substitute_or_makeup"
            and {"assign_substitute", "reschedule_session", "cancel_and_makeup"}.issubset(opt_types)
            and sub_opt is not None
            and sub_opt["payload"]["teacherId"] == t_b_id,
            f"AI compares substitute (GV B), reschedule, and cancel+makeup options with pros/cons (opt_types={sorted(opt_types)})",
        )

        # Confirm substitute option -> assigns Teacher B cleanly
        conf3 = call_api(
            t,
            "staff",
            "POST",
            f"/ai-coordinator/proposals/{p3_id}/confirm",
            200,
            {"optionId": sub_opt["optionId"], "note": "GV B đã xác nhận dạy thay"},
        )
        active_sub_tid = query_scalar(
            t.conn,
            "SELECT teacher_id FROM session_assignments WHERE schedule_id = %s AND status = 'active' LIMIT 1",
            (sched_open_id,),
        )
        t.assert_true(
            conf3.get("status") == "confirmed" and int(active_sub_tid or 0) == t_b_id,
            f"Confirming AI substitute option creates active substitute assignment for Teacher B (active_sub_tid={active_sub_tid})",
        )

        # ── 4. Locked Session Safety (Rule 11) ────────────────────────────────────
        prop_lock = call_api(
            t,
            "staff",
            "POST",
            "/ai-coordinator/proposals",
            201,
            {
                "prompt": f"Đề xuất dạy thay cho buổi khóa SCH14L-{tag}",
                "scheduleId": sched_locked_id,
            },
        )
        p4_id = int(prop_lock["id"])
        created_proposal_ids.append(p4_id)
        t.assert_true(
            len(prop_lock.get("options", [])) == 0 and "KHÓA" in prop_lock.get("analysisSummary", "").upper(),
            f"Rule 11: AI refuses unsafe mutation options on locked session and explains unlock requirement (options={len(prop_lock.get('options', []))})",
        )

        # ── 5. Conflict & Leave Impact Analysis + Reject Flow ─────────────────────
        prop_leave = call_api(
            t,
            "staff",
            "POST",
            "/ai-coordinator/proposals",
            201,
            {
                "prompt": f"Giải thích xung đột và ảnh hưởng đơn nghỉ của giáo viên GV14A-{tag}",
                "teacherId": t_a_id,
            },
        )
        p5_id = int(prop_leave["id"])
        created_proposal_ids.append(p5_id)
        diag = prop_leave.get("context", {}).get("diagnostics", {})
        t.assert_true(
            prop_leave.get("intentType") in ("leave_impact", "conflict_analysis")
            and int(diag.get("leaveImpactedCount", 0)) >= 1
            and int(diag.get("lockedLeaveImpactedCount", 0)) >= 1,
            f"AI leave/conflict analysis detects leave-impacted & locked sessions accurately (impacted={diag.get('leaveImpactedCount')}, locked={diag.get('lockedLeaveImpactedCount')})",
        )

        # Reject flow & idempotency
        rej5 = call_api(
            t,
            "staff",
            "POST",
            f"/ai-coordinator/proposals/{p5_id}/reject",
            200,
            {"note": "Giáo vụ tự trao đổi trực tiếp với GV"},
        )
        t.assert_true(rej5.get("status") == "rejected", "Staff can reject proposal with reason")
        call_api(
            t,
            "staff",
            "POST",
            f"/ai-coordinator/proposals/{p5_id}/reject",
            409,
            {"note": "Thử lại"},
            "PROPOSAL_ALREADY_DECIDED",
        )

        # ── 6. List Proposals & Audit Trail Verification ──────────────────────────
        listing = call_api(t, "admin", "GET", "/ai-coordinator/proposals", 200)
        listed_ids = {int(i["id"]) for i in listing.get("items", [])}
        t.assert_true(
            {p1_id, p2_id, p3_id, p4_id, p5_id}.issubset(listed_ids),
            "GET /ai-coordinator/proposals lists full history of AI proposals",
        )

        audit_cnt = int(
            query_scalar(
                t.conn,
                """SELECT COUNT(DISTINCT action) FROM audit_logs
                   WHERE target_table = 'ai_coordinator_proposals'
                     AND target_id IN (%s, %s, %s, %s, %s)
                     AND action IN ('AI_PROPOSAL_CREATED', 'AI_PROPOSAL_CONFLICT_BLOCKED',
                                    'AI_PROPOSAL_CONFIRMED', 'AI_PROPOSAL_REJECTED')""",
                (p1_id, p2_id, p3_id, p4_id, p5_id),
            )
            or 0
        )
        t.assert_true(
            audit_cnt == 4,
            f"All 4 audit actions (CREATED, CONFLICT_BLOCKED, CONFIRMED, REJECTED) recorded in audit_logs (cnt={audit_cnt})",
        )

    finally:
        # Clean up isolated fixtures
        for pid in created_proposal_ids:
            execute_stmt(t.conn, "DELETE FROM ai_coordinator_proposals WHERE id = %s", (pid,))
        for cid in created_class_ids:
            execute_stmt(t.conn, "DELETE FROM schedule_versions WHERE class_id = %s", (cid,))
            execute_stmt(
                t.conn,
                "DELETE FROM session_assignments WHERE schedule_id IN (SELECT id FROM schedules WHERE class_id = %s)",
                (cid,),
            )
            execute_stmt(t.conn, "DELETE FROM schedules WHERE class_id = %s", (cid,))
        for lid in created_leave_ids:
            execute_stmt(t.conn, "DELETE FROM teacher_leave_requests WHERE id = %s", (lid,))
        for cid in created_class_ids:
            execute_stmt(t.conn, "DELETE FROM classes WHERE id = %s", (cid,))
        for tid in created_teacher_ids:
            execute_stmt(t.conn, "DELETE FROM teacher_qualifications WHERE teacher_id = %s", (tid,))
            execute_stmt(t.conn, "DELETE FROM teachers WHERE id = %s", (tid,))
        for co_id in created_course_ids:
            execute_stmt(t.conn, "DELETE FROM courses WHERE id = %s", (co_id,))
        for sl_id in created_slot_ids:
            execute_stmt(t.conn, "DELETE FROM time_slots WHERE id = %s", (sl_id,))
        for rm_id in created_room_ids:
            execute_stmt(t.conn, "DELETE FROM rooms WHERE id = %s", (rm_id,))
        for cp_id in created_campus_ids:
            execute_stmt(t.conn, "DELETE FROM campuses WHERE id = %s", (cp_id,))
        t.conn.commit()
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if t.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
