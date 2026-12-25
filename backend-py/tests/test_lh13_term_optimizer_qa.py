"""QA suite for LH13: Bộ tối ưu lịch theo kỳ (Quy tắc 10 + LH04 + LH07 + LH09).

Covers:
  1. RBAC & Validation (anon -> 401; teacher/student -> 403; bad inputs -> 400)
  2. Live DB optimization with hard constraints (capacity, required_equipment, holidays,
     teacher qualifications, approved LH09 leaves) + concrete Vietnamese unscheduled diagnostics
  3. Live re-validation before applying drafts:
     - Concurrent room booking injected after job run -> POST /apply blocked 409 (zero violating drafts!)
     - After clearing conflict -> POST /apply creates LH07 schedule_versions (status='draft'),
       NEVER auto-publishes into live schedules; double-apply blocked 409 JOB_ALREADY_APPLIED
  4. Rule 10 Scale Benchmark (50 teachers, 1,000 students, 100 classes x 36 sessions = 3,600 sessions):
     - Sufficient rooms (20 rooms): schedules 100/100 classes (3,600/3,600 sessions) within < 5,000 ms
     - Room shortage (5 rooms): schedules max feasible classes and reports concrete room-shortage reasons
       for every unscheduled class
  5. Audit log verification (RUN_TERM_OPTIMIZER & APPLY_OPTIMIZER_DRAFTS)

Only runs against isolated *_qa/*_test databases.
"""
from __future__ import annotations

import secrets
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TESTS_DIR.parent
for path_str in (str(TESTS_DIR), str(BACKEND_DIR)):
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

from qa_helpers import http_json  # noqa: E402
from schedule_qa import ScheduleQA  # noqa: E402

from app.core.term_optimizer import run_scale_benchmark  # noqa: E402
from app.db import execute_stmt, query_scalar  # noqa: E402


def call_api(
    t: ScheduleQA,
    role: str | None,
    method: str,
    path: str,
    expected_status: int,
    body: dict | None = None,
    expected_code: str | None = None,
) -> dict:
    token = t.tokens.get(role or "") if role else None
    resp = http_json(t.api, method, path, body, token)
    payload = resp["body"]
    ok = resp["status"] == expected_status and (
        expected_code is None or payload.get("code") == expected_code
    )
    label = f"{role or 'anon'} {method} {path} -> {expected_status} {expected_code or ''}"
    t.assert_true(
        ok,
        label
        if ok
        else f"{label} (got {resp['status']} {payload.get('code')} {payload.get('message')})",
    )
    return payload.get("data", {})


def main() -> int:
    t = ScheduleQA("test_lh13_term_optimizer_qa.py")
    tag = secrets.token_hex(3).upper()

    created_job_ids: list[int] = []
    created_class_ids: list[int] = []
    created_course_ids: list[int] = []
    created_room_ids: list[int] = []
    created_slot_ids: list[int] = []
    created_campus_ids: list[int] = []
    created_holiday_ids: list[int] = []
    created_teacher_ids: list[int] = []
    created_leave_ids: list[int] = []
    blocker_schedule_ids: list[int] = []

    try:
        # ── 0. Dedicated Campus, Rooms, Slots, Holiday, Teacher & Classes ─────────
        camp_id, _ = execute_stmt(
            t.conn,
            "INSERT INTO campuses (campus_code, name, study_days, travel_minutes, is_active) VALUES (%s, %s, 127, 15, 1)",
            (f"CP13-{tag}", f"Campus LH13 {tag}"),
        )
        created_campus_ids.append(camp_id)

        room_ok_id, _ = execute_stmt(
            t.conn,
            "INSERT INTO rooms (campus_id, room_code, capacity, equipment, is_active) VALUES (%s, %s, 20, 'projector, audio', 1)",
            (camp_id, f"R13OK-{tag}"),
        )
        room_small_id, _ = execute_stmt(
            t.conn,
            "INSERT INTO rooms (campus_id, room_code, capacity, equipment, is_active) VALUES (%s, %s, 5, '', 1)",
            (camp_id, f"R13SM-{tag}"),
        )
        created_room_ids.extend([room_ok_id, room_small_id])

        slot1_id, _ = execute_stmt(
            t.conn,
            "INSERT INTO time_slots (campus_id, slot_code, start_time, end_time, is_active) VALUES (%s, %s, '08:00:00', '10:00:00', 1)",
            (camp_id, f"SL13A-{tag}"),
        )
        slot2_id, _ = execute_stmt(
            t.conn,
            "INSERT INTO time_slots (campus_id, slot_code, start_time, end_time, is_active) VALUES (%s, %s, '14:00:00', '16:00:00', 1)",
            (camp_id, f"SL13B-{tag}"),
        )
        created_slot_ids.extend([slot1_id, slot2_id])

        # Holiday on Monday 2027-07-05 (must be skipped!)
        hol_id, _ = execute_stmt(
            t.conn,
            "INSERT INTO holidays (campus_id, holiday_date, title) VALUES (%s, '2027-07-05', 'LH13 QA Holiday')",
            (camp_id,),
        )
        created_holiday_ids.append(hol_id)

        # Dedicated courses: C_OK (6 sessions, projector) & C_VR (6 sessions, vr_lab)
        c_ok_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label,
                duration_weeks, sessions_count, original_fee, promo_fee, enrollment_status,
                thumbnail_url, required_equipment)
               VALUES (%s, 'IELTS', %s, 'LH13 OK Course', 'Trung cấp', 4, 6, 5000000, 4500000,
                       'open', '/images/lh13.jpg', 'projector')""",
            (f"L13OK-{tag}", f"LH13 Course OK {tag}"),
        )
        c_vr_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label,
                duration_weeks, sessions_count, original_fee, promo_fee, enrollment_status,
                thumbnail_url, required_equipment)
               VALUES (%s, 'IELTS', %s, 'LH13 Impossible Course', 'Nâng cao', 4, 6, 6000000, 5500000,
                       'open', '/images/lh13b.jpg', 'vr_lab')""",
            (f"L13VR-{tag}", f"LH13 Course VR {tag}"),
        )
        created_course_ids.extend([c_ok_id, c_vr_id])

        # Dedicated teacher qualified for c_ok_id + approved leave on 2027-07-07 07:00-11:00
        t_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO teachers (teacher_code, full_name, phone, email, specialization, is_active, max_daily_minutes, max_weekly_minutes)
               VALUES (%s, %s, %s, %s, 'IELTS', 1, 360, 1200)""",
            (
                f"GV13-{tag}",
                f"LH13 Teacher {tag}",
                f"0931{secrets.randbelow(899999) + 100000}",
                f"lh13.t.{tag.lower()}@example.com",
            ),
        )
        created_teacher_ids.append(t_id)
        execute_stmt(
            t.conn,
            "INSERT INTO teacher_qualifications (teacher_id, course_id) VALUES (%s, %s)",
            (t_id, c_ok_id),
        )
        lv_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO teacher_leave_requests
               (teacher_id, leave_type, start_at, end_at, reason, status)
               VALUES (%s, 'personal', '2027-07-07 07:00:00', '2027-07-07 11:00:00', 'LH13 leave test', 'approved')""",
            (t_id,),
        )
        created_leave_ids.append(lv_id)

        # 3 classes: 2 schedulable + 1 impossible (capacity 99 & vr_lab)
        cls1_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, room_id, start_date, max_students, status)
               VALUES (%s, %s, %s, %s, %s, %s, '2027-07-05', 15, 'open')""",
            (c_ok_id, t_id, f"L13A-{tag}", f"Campus LH13 {tag}", f"R13OK-{tag}", room_ok_id),
        )
        cls2_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, room_id, start_date, max_students, status)
               VALUES (%s, %s, %s, %s, %s, %s, '2027-07-05', 15, 'open')""",
            (c_ok_id, t_id, f"L13B-{tag}", f"Campus LH13 {tag}", f"R13OK-{tag}", room_ok_id),
        )
        cls_imp_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, room_id, start_date, max_students, status)
               VALUES (%s, %s, %s, %s, %s, %s, '2027-07-05', 99, 'open')""",
            (c_vr_id, t_id, f"L13X-{tag}", f"Campus LH13 {tag}", f"R13OK-{tag}", room_ok_id),
        )
        # Blocker class used for concurrent room-booking test before apply
        cls_blk_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, room_id, start_date, max_students, status)
               VALUES (%s, %s, %s, %s, %s, %s, '2027-07-01', 10, 'open')""",
            (c_ok_id, t.teacher_id, f"L13K-{tag}", f"Campus LH13 {tag}", f"R13OK-{tag}", room_ok_id),
        )
        created_class_ids.extend([cls1_id, cls2_id, cls_imp_id, cls_blk_id])
        t.conn.commit()

        # ── 1. RBAC & Validation ──────────────────────────────────────────────────
        call_api(t, None, "GET", "/schedule-optimizer/jobs", 401)
        call_api(t, "teacher", "GET", "/schedule-optimizer/jobs", 403)
        call_api(t, "student", "POST", "/schedule-optimizer/jobs", 403, {"termLabel": "X", "startDate": "2027-07-05"})
        call_api(t, "staff", "POST", "/schedule-optimizer/jobs", 400, {"termLabel": "", "startDate": "2027-07-05"}, "VALIDATION_ERROR")
        call_api(t, "staff", "POST", "/schedule-optimizer/jobs", 400, {"termLabel": "Bad", "startDate": "2027-99-99"}, "VALIDATION_ERROR")

        # ── 2. Run Live DB Term Optimization ──────────────────────────────────────
        job = call_api(
            t,
            "staff",
            "POST",
            "/schedule-optimizer/jobs",
            201,
            {
                "termLabel": f"Học kỳ Hè LH13 {tag}",
                "startDate": "2027-07-05",
                "campusId": camp_id,
                "classIds": [cls1_id, cls2_id, cls_imp_id],
                "durationMinutes": 120,
            },
        )
        job_id = int(job["id"])
        created_job_ids.append(job_id)
        res = job.get("result", {})
        scheduled = res.get("scheduled", [])
        unscheduled = res.get("unscheduled", [])

        # Check holiday 2027-07-05 and leave 2027-07-07 08:00-10:00 were respected!
        all_dates = [s["eventDate"] for cl in scheduled for s in cl["sessions"]]
        leave_clash = any(
            s["eventDate"] == "2027-07-07" and s["timeSlot"].startswith("08:00")
            for cl in scheduled
            for s in cl["sessions"]
        )
        t.assert_true(
            res.get("totalClasses") == 3
            and res.get("scheduledClasses") == 2
            and res.get("unscheduledClasses") == 1
            and res.get("scheduledSessions") == 12
            and "2027-07-05" not in all_dates
            and not leave_clash
            and len(unscheduled) == 1
            and int(unscheduled[0]["classId"]) == cls_imp_id
            and len(unscheduled[0]["reasons"]) >= 1,
            f"LH13 schedules 2/3 classes (12 sessions), skips holiday & LH09 leave, and reports concrete reasons for impossible class (unscheduled={unscheduled})",
        )

        # GET job list & detail
        jobs_list = call_api(t, "admin", "GET", "/schedule-optimizer/jobs", 200)
        t.assert_true(
            any(int(j["id"]) == job_id for j in jobs_list.get("items", [])),
            "GET /schedule-optimizer/jobs lists newly created job",
        )
        job_detail = call_api(t, "admin", "GET", f"/schedule-optimizer/jobs/{job_id}", 200)
        t.assert_true(
            int(job_detail.get("id") or 0) == job_id and len(job_detail.get("result", {}).get("scheduled", [])) == 2,
            "GET /schedule-optimizer/jobs/{id} returns full proposal & diagnostics",
        )

        # ── 3. Rule 10 Live Re-Validation & LH07 Draft-Only Governance ────────────
        # Inject a concurrent conflicting room booking right on scheduled[0]'s first session!
        first_prop = scheduled[0]
        first_sess = first_prop["sessions"][0]
        s_h, e_h = [p.strip() for p in first_sess["timeSlot"].split("-")]
        blk_sid, _ = execute_stmt(
            t.conn,
            """INSERT INTO schedules
               (class_id, room_id, schedule_type, schedule_code, title, event_date, time_slot,
                start_at, end_at, location, session_status, summary)
               VALUES (%s, %s, 'class_session', %s, 'Concurrent booking', %s, %s, %s, %s, 'R13OK', 'scheduled', 'QA')""",
            (
                cls_blk_id,
                first_prop["roomId"],
                f"BLK13-{tag}",
                first_sess["eventDate"],
                first_sess["timeSlot"],
                f"{first_sess['eventDate']} {s_h}:00",
                f"{first_sess['eventDate']} {e_h}:00",
            ),
        )
        blocker_schedule_ids.append(blk_sid)
        t.conn.commit()

        # Re-validation MUST block apply with 409!
        call_api(t, "staff", "POST", f"/schedule-optimizer/jobs/{job_id}/apply", 409)

        # Remove blocker -> Apply now succeeds and creates LH07 drafts ONLY (0 live schedules!)
        execute_stmt(t.conn, "DELETE FROM schedules WHERE id = %s", (blk_sid,))
        blocker_schedule_ids.clear()
        t.conn.commit()

        applied = call_api(t, "staff", "POST", f"/schedule-optimizer/jobs/{job_id}/apply", 200)
        t.conn.commit()
        live_sch_cnt = int(
            query_scalar(
                t.conn,
                "SELECT COUNT(*) FROM schedules WHERE class_id IN (%s, %s)",
                (cls1_id, cls2_id),
            )
            or 0
        )
        draft_cnt = int(
            query_scalar(
                t.conn,
                "SELECT COUNT(*) FROM schedule_versions WHERE class_id IN (%s, %s) AND status = 'draft'",
                (cls1_id, cls2_id),
            )
            or 0
        )
        t.assert_true(
            applied.get("draftsCreated") == 2 and draft_cnt == 2 and live_sch_cnt == 0,
            f"Apply creates 2 LH07 drafts and NEVER auto-publishes into live schedules (drafts={draft_cnt}, live={live_sch_cnt})",
        )

        # Double apply blocked 409 JOB_ALREADY_APPLIED
        call_api(t, "staff", "POST", f"/schedule-optimizer/jobs/{job_id}/apply", 409, expected_code="JOB_ALREADY_APPLIED")

        # ── 4. Rule 10 Scale Benchmark (50 teachers, 1,000 students, 100 classes x 36 = 3,600 sessions) ─
        bench_ok = run_scale_benchmark(
            num_teachers=50,
            num_students=1000,
            num_classes=100,
            sessions_per_class=36,
            num_rooms=20,
        )
        t.assert_true(
            bench_ok["scheduledClasses"] == 100
            and bench_ok["scheduledSessions"] == 3600
            and bench_ok["unscheduledClasses"] == 0
            and bench_ok["durationMs"] < 5000,
            f"Rule 10 Scale Benchmark (50 GV, 1000 HV, 100 lop x 36 = 3,600 buoi, 20 phong): {bench_ok['scheduledSessions']}/3600 sessions in {bench_ok['durationMs']}ms",
        )

        # Room shortage benchmark: only 5 rooms for 100 classes -> max 40 feasible, >= 60 reported with concrete reasons!
        bench_short = run_scale_benchmark(
            num_teachers=50,
            num_students=1000,
            num_classes=100,
            sessions_per_class=36,
            num_rooms=5,
        )
        t.assert_true(
            bench_short["scheduledClasses"] <= 40
            and bench_short["unscheduledClasses"] >= 60
            and all(len(u["reasons"]) > 0 for u in bench_short["unscheduled"]),
            f"Rule 10 Shortage Benchmark (5 rooms / 100 classes): scheduled={bench_short['scheduledClasses']}, unscheduled={bench_short['unscheduledClasses']} with concrete reasons in {bench_short['durationMs']}ms",
        )

        # ── 5. Audit Logs ─────────────────────────────────────────────────────────
        audit_cnt = int(
            query_scalar(
                t.conn,
                """SELECT COUNT(DISTINCT action) FROM audit_logs
                   WHERE target_table = 'schedule_generation_jobs'
                     AND action IN ('RUN_TERM_OPTIMIZER', 'APPLY_OPTIMIZER_DRAFTS')""",
            )
            or 0
        )
        t.assert_true(
            audit_cnt == 2,
            f"Both RUN_TERM_OPTIMIZER and APPLY_OPTIMIZER_DRAFTS recorded in audit_logs (cnt={audit_cnt})",
        )
    finally:
        if created_job_ids:
            execute_stmt(
                t.conn, "DELETE FROM schedule_generation_jobs WHERE id IN %s", (tuple(created_job_ids),)
            )
        if blocker_schedule_ids:
            execute_stmt(
                t.conn, "DELETE FROM schedules WHERE id IN %s", (tuple(blocker_schedule_ids),)
            )
        if created_class_ids:
            execute_stmt(
                t.conn, "DELETE FROM schedule_versions WHERE class_id IN %s", (tuple(created_class_ids),)
            )
            execute_stmt(
                t.conn, "DELETE FROM classes WHERE id IN %s", (tuple(created_class_ids),)
            )
        if created_leave_ids:
            execute_stmt(
                t.conn, "DELETE FROM teacher_leave_requests WHERE id IN %s", (tuple(created_leave_ids),)
            )
        if created_teacher_ids:
            execute_stmt(
                t.conn, "DELETE FROM teacher_qualifications WHERE teacher_id IN %s", (tuple(created_teacher_ids),)
            )
            execute_stmt(
                t.conn, "DELETE FROM teachers WHERE id IN %s", (tuple(created_teacher_ids),)
            )
        if created_course_ids:
            execute_stmt(t.conn, "DELETE FROM courses WHERE id IN %s", (tuple(created_course_ids),))
        if created_holiday_ids:
            execute_stmt(t.conn, "DELETE FROM holidays WHERE id IN %s", (tuple(created_holiday_ids),))
        if created_slot_ids:
            execute_stmt(t.conn, "DELETE FROM time_slots WHERE id IN %s", (tuple(created_slot_ids),))
        if created_room_ids:
            execute_stmt(t.conn, "DELETE FROM rooms WHERE id IN %s", (tuple(created_room_ids),))
        if created_campus_ids:
            execute_stmt(t.conn, "DELETE FROM campuses WHERE id IN %s", (tuple(created_campus_ids),))
        execute_stmt(t.conn, "DELETE FROM audit_logs WHERE target_table = 'schedule_generation_jobs'")
        t.conn.commit()
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
