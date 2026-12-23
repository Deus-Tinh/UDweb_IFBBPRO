from __future__ import annotations

import secrets
import sys
from datetime import datetime, timedelta
from pathlib import Path

_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_ROOT = _TESTS_DIR.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))
if str(_TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(_TESTS_DIR))

from app.core.auth import hash_user_password, issue_access_token
from app.core.schedule_helpers import (
    evaluate_schedule_checkin_state,
    get_app_timezone,
    parse_time_slot_bounds,
)
from app.db import create_connection, execute_stmt, query_all, query_one, query_scalar
from qa_helpers import TestTracker, enforce_isolated_qa_env, http_json, parallel_post


def main() -> int:
    api_base = enforce_isolated_qa_env("test_sprint0_phase2_qa.py")
    t = TestTracker()
    conn = create_connection()
    run_tag = "p2qa_" + secrets.token_hex(3)

    created_schedule_ids: list[int] = []
    created_user_ids: list[int] = []
    created_teacher_ids: list[int] = []
    created_student_ids: list[int] = []

    def cleanup() -> None:
        if created_schedule_ids:
            in_sch = ",".join(str(int(x)) for x in created_schedule_ids)
            execute_stmt(
                conn, f"DELETE FROM attendance WHERE schedule_id IN ({in_sch})"
            )
            execute_stmt(conn, f"DELETE FROM schedules WHERE id IN ({in_sch})")
        if created_student_ids:
            in_stu = ",".join(str(int(x)) for x in created_student_ids)
            execute_stmt(
                conn, f"DELETE FROM attendance WHERE student_id IN ({in_stu})"
            )
            execute_stmt(
                conn, f"DELETE FROM enrollments WHERE student_id IN ({in_stu})"
            )
            execute_stmt(conn, f"DELETE FROM students WHERE id IN ({in_stu})")
        if created_teacher_ids:
            in_tea = ",".join(str(int(x)) for x in created_teacher_ids)
            execute_stmt(conn, f"DELETE FROM teachers WHERE id IN ({in_tea})")
        if created_user_ids:
            in_usr = ",".join(str(int(x)) for x in created_user_ids)
            execute_stmt(conn, f"DELETE FROM users WHERE id IN ({in_usr})")
        execute_stmt(
            conn, "DELETE FROM audit_logs WHERE detail LIKE %s", (f"%{run_tag}%",)
        )

    try:
        # 1. Unit tests for schedule_helpers.py
        valid_slot = parse_time_slot_bounds("2026-12-18", "08:30 - 10:30")
        t.assert_true(
            valid_slot is not None
            and valid_slot["startAt"] == "2026-12-18 08:30:00"
            and valid_slot["endAt"] == "2026-12-18 10:30:00",
            "parse_time_slot_bounds() parses valid HH:MM - HH:MM slot",
        )
        t.assert_true(
            parse_time_slot_bounds("2026-12-18", "21:00 - 19:00") is None,
            "parse_time_slot_bounds() rejects end time <= start time",
        )
        t.assert_true(
            parse_time_slot_bounds("2026-12-18", "Buoi toi") is None,
            "parse_time_slot_bounds() rejects non-time slot strings",
        )

        tz = get_app_timezone()
        ref_now = datetime(2026, 12, 18, 10, 0, 0, tzinfo=tz)
        eval_expired = evaluate_schedule_checkin_state(
            {
                "start_at": "2026-12-18 07:00:00",
                "end_at": "2026-12-18 09:00:00",
                "session_status": "scheduled",
                "is_locked": 0,
                "checkin_open": 1,
            },
            ref_now,
        )
        t.assert_true(
            eval_expired["effectiveCheckinOpen"] is False
            and eval_expired["checkinClosedReason"] == "CHECKIN_EXPIRED",
            "evaluate_schedule_checkin_state() closes check-in on expired session even when checkin_open=1",
        )

        eval_window = evaluate_schedule_checkin_state(
            {
                "start_at": "2026-12-18 09:30:00",
                "end_at": "2026-12-18 11:30:00",
                "session_status": "scheduled",
                "is_locked": 0,
                "checkin_open": 1,
            },
            ref_now,
        )
        t.assert_true(
            eval_window["effectiveCheckinOpen"] is True
            and eval_window["canTeacherMarkAttendance"] is True,
            "evaluate_schedule_checkin_state() allows active session inside Asia/Ho_Chi_Minh window",
        )

        # Hydrate tokens from existing QA fixture users
        admin_row = query_one(
            conn,
            "SELECT id, email, role, session_version FROM users WHERE role = 'admin' LIMIT 1",
        )
        teacher1_row = query_one(
            conn,
            "SELECT u.id, u.email, u.role, u.session_version FROM users u JOIN teachers t ON t.user_id = u.id WHERE t.id = 1 LIMIT 1",
        )
        teacher2_row = query_one(
            conn,
            "SELECT u.id, u.email, u.role, u.session_version FROM users u JOIN teachers t ON t.user_id = u.id WHERE t.id = 2 LIMIT 1",
        )
        student1_row = query_one(
            conn,
            "SELECT u.id, u.email, u.role, u.session_version FROM users u JOIN students s ON s.user_id = u.id WHERE s.id = 1 LIMIT 1",
        )
        student2_row = query_one(
            conn,
            "SELECT u.id, u.email, u.role, u.session_version FROM users u JOIN students s ON s.user_id = u.id WHERE s.id = 2 LIMIT 1",
        )

        t.assert_true(
            all(
                r is not None
                for r in (
                    admin_row,
                    teacher1_row,
                    teacher2_row,
                    student1_row,
                    student2_row,
                )
            ),
            "QA fixtures for admin, teachers 1/2, and students 1/2 are present",
        )
        assert (
            admin_row is not None
            and teacher1_row is not None
            and teacher2_row is not None
            and student1_row is not None
            and student2_row is not None
        )

        admin_token = issue_access_token(admin_row)
        teacher1_token = issue_access_token(teacher1_row)
        teacher2_token = issue_access_token(teacher2_row)
        student1_token = issue_access_token(student1_row)
        student2_token = issue_access_token(student2_row)

        now = datetime.now(tz)
        today = now.strftime("%Y-%m-%d")
        yesterday = (now - timedelta(days=1)).strftime("%Y-%m-%d")
        tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")

        ins_sql = """INSERT INTO schedules
            (class_id, schedule_type, schedule_code, title, event_date, time_slot,
             start_at, end_at, location, registration_status, session_status, checkin_open, is_locked, summary)
            VALUES (%s, 'class_session', %s, %s, %s, %s, %s, %s, 'P.204 - QA', 'open', %s, %s, %s, 'QA synthetic schedule')"""

        # Expired session
        sch_expired_id, _ = execute_stmt(
            conn,
            ins_sql,
            (
                1,
                "QA-EXP-" + run_tag[-4:],
                f"{run_tag} Expired Session",
                yesterday,
                "18:30 - 20:30",
                f"{yesterday} 18:30:00",
                f"{yesterday} 20:30:00",
                "scheduled",
                1,
                0,
            ),
        )
        created_schedule_ids.append(sch_expired_id)

        # Future session
        sch_future_id, _ = execute_stmt(
            conn,
            ins_sql,
            (
                1,
                "QA-FUT-" + run_tag[-4:],
                f"{run_tag} Future Session",
                tomorrow,
                "18:30 - 20:30",
                f"{tomorrow} 18:30:00",
                f"{tomorrow} 20:30:00",
                "scheduled",
                0,
                0,
            ),
        )
        created_schedule_ids.append(sch_future_id)

        active_start = (now - timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S")
        active_end1 = (now + timedelta(minutes=60)).strftime("%Y-%m-%d %H:%M:%S")
        active_end2 = (now + timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S")

        # Cancelled session
        sch_cancelled_id, _ = execute_stmt(
            conn,
            ins_sql,
            (
                1,
                "QA-CAN-" + run_tag[-4:],
                f"{run_tag} Cancelled Session",
                today,
                "08:00 - 10:00",
                active_start,
                active_end1,
                "cancelled",
                1,
                0,
            ),
        )
        created_schedule_ids.append(sch_cancelled_id)

        # Locked session
        sch_locked_id, _ = execute_stmt(
            conn,
            ins_sql,
            (
                1,
                "QA-LCK-" + run_tag[-4:],
                f"{run_tag} Locked Session",
                today,
                "10:00 - 12:00",
                active_start,
                active_end1,
                "scheduled",
                0,
                1,
            ),
        )
        created_schedule_ids.append(sch_locked_id)

        # Two distinct sessions on SAME DAY
        sch_same1_id, _ = execute_stmt(
            conn,
            ins_sql,
            (
                1,
                "QA-S1-" + run_tag[-4:],
                f"{run_tag} Same Day Morning",
                today,
                "08:30 - 10:30",
                active_start,
                active_end1,
                "scheduled",
                1,
                0,
            ),
        )
        created_schedule_ids.append(sch_same1_id)

        sch_same2_id, _ = execute_stmt(
            conn,
            ins_sql,
            (
                1,
                "QA-S2-" + run_tag[-4:],
                f"{run_tag} Same Day Afternoon",
                today,
                "13:30 - 15:30",
                active_start,
                active_end2,
                "scheduled",
                0,
                0,
            ),
        )
        created_schedule_ids.append(sch_same2_id)

        # 2. BUG-03: Student cannot check into expired session
        res_exp_checkin = http_json(
            api_base,
            "POST",
            "/student/attendance/check-in",
            {"scheduleId": sch_expired_id},
            token=student1_token,
        )
        t.assert_true(
            res_exp_checkin["status"] == 400
            and res_exp_checkin["body"].get("code") == "CHECKIN_EXPIRED",
            "BUG-03: Student check-in on expired session rejected with 400 CHECKIN_EXPIRED even if checkin_open=1",
        )

        # Teacher can close expired checkin_open=1 -> 0, then cannot re-open
        res_close_exp = http_json(
            api_base,
            "PATCH",
            f"/teacher/schedules/{sch_expired_id}/checkin-toggle",
            token=teacher1_token,
        )
        t.assert_true(
            res_close_exp["status"] == 200
            and res_close_exp["body"].get("data", {}).get("checkinOpen") is False,
            "BUG-03: Teacher can close lingering checkin_open on expired session",
        )
        res_reopen_exp = http_json(
            api_base,
            "PATCH",
            f"/teacher/schedules/{sch_expired_id}/checkin-toggle",
            token=teacher1_token,
        )
        t.assert_true(
            res_reopen_exp["status"] == 400
            and res_reopen_exp["body"].get("code") == "CHECKIN_OUTSIDE_WINDOW",
            "BUG-03: Teacher cannot re-open check-in on expired session (400 CHECKIN_OUTSIDE_WINDOW)",
        )

        # 3. BUG-02 / BUG-03: Future & Cancelled sessions blocked
        res_fut_stu = http_json(
            api_base,
            "POST",
            "/student/attendance/check-in",
            {"scheduleId": sch_future_id},
            token=student1_token,
        )
        t.assert_true(
            res_fut_stu["status"] == 400
            and res_fut_stu["body"].get("code") == "CHECKIN_TOO_EARLY",
            "BUG-03: Student check-in on future session rejected with 400 CHECKIN_TOO_EARLY",
        )

        res_fut_tea = http_json(
            api_base,
            "POST",
            "/teacher/classes/1/attendance",
            {
                "studentId": 1,
                "scheduleId": sch_future_id,
                "sessionDate": tomorrow,
                "status": "present",
            },
            token=teacher1_token,
        )
        t.assert_true(
            res_fut_tea["status"] == 400
            and res_fut_tea["body"].get("code") == "ATTENDANCE_TOO_EARLY",
            "BUG-02: Teacher marking future session blocked with 400 ATTENDANCE_TOO_EARLY",
        )

        res_fut_toggle = http_json(
            api_base,
            "PATCH",
            f"/teacher/schedules/{sch_future_id}/checkin-toggle",
            token=teacher1_token,
        )
        t.assert_true(
            res_fut_toggle["status"] == 400
            and res_fut_toggle["body"].get("code") == "CHECKIN_OUTSIDE_WINDOW",
            "BUG-02: Teacher cannot open check-in portal for future session",
        )

        res_can_stu = http_json(
            api_base,
            "POST",
            "/student/attendance/check-in",
            {"scheduleId": sch_cancelled_id},
            token=student1_token,
        )
        t.assert_true(
            res_can_stu["status"] == 400
            and res_can_stu["body"].get("code") == "SESSION_NOT_ACTIVE",
            "BUG-03: Student check-in on cancelled session rejected with 400 SESSION_NOT_ACTIVE",
        )

        res_can_adm = http_json(
            api_base,
            "POST",
            "/teacher/classes/1/attendance",
            {
                "studentId": 1,
                "scheduleId": sch_cancelled_id,
                "sessionDate": today,
                "status": "present",
                "overrideReason": run_tag,
            },
            token=admin_token,
        )
        t.assert_true(
            res_can_adm["status"] == 400
            and res_can_adm["body"].get("code") == "SESSION_NOT_ACTIVE",
            "BUG-03: Cancelled session rejected even for Admin override",
        )

        # 4. BUG-01: Date mismatch rejected
        res_mismatch = http_json(
            api_base,
            "POST",
            "/teacher/classes/1/attendance",
            {
                "studentId": 1,
                "scheduleId": sch_same2_id,
                "sessionDate": "2099-01-01",
                "status": "present",
            },
            token=teacher1_token,
        )
        t.assert_true(
            res_mismatch["status"] == 400
            and res_mismatch["body"].get("code") == "SESSION_DATE_MISMATCH",
            "BUG-01: Spoofed/mismatched sessionDate rejected with 400 SESSION_DATE_MISMATCH",
        )

        # 5. BUG-04: Two attendance records on the SAME DAY coexist
        res_same1 = http_json(
            api_base,
            "POST",
            "/student/attendance/check-in",
            {"scheduleId": sch_same1_id},
            token=student1_token,
        )
        t.assert_true(
            res_same1["status"] == 200
            and res_same1["body"].get("data", {}).get("sessionDate") == today,
            "BUG-03/04: Student self check-in succeeds on active same-day Morning session",
        )

        res_same1_dup = http_json(
            api_base,
            "POST",
            "/student/attendance/check-in",
            {"scheduleId": sch_same1_id},
            token=student1_token,
        )
        t.assert_true(
            res_same1_dup["status"] == 409
            and res_same1_dup["body"].get("code") == "ALREADY_MARKED",
            "BUG-03: Duplicate student check-in on same schedule blocked with 409 ALREADY_MARKED",
        )

        res_same2 = http_json(
            api_base,
            "POST",
            "/teacher/classes/1/attendance",
            {
                "studentId": 1,
                "scheduleId": sch_same2_id,
                "status": "late",
            },
            token=teacher1_token,
        )
        t.assert_true(
            res_same2["status"] == 200
            and res_same2["body"].get("data", {}).get("sessionDate") == today,
            "BUG-04: Teacher marks student late on same-day Afternoon session omitting sessionDate (derived from DB)",
        )

        two_rows = query_all(
            conn,
            "SELECT schedule_id, status FROM attendance WHERE student_id = 1 AND schedule_id IN (%s, %s) ORDER BY schedule_id ASC",
            (sch_same1_id, sch_same2_id),
        )
        t.assert_true(
            len(two_rows) == 2
            and int(two_rows[0]["schedule_id"]) == sch_same1_id
            and two_rows[0]["status"] == "present"
            and int(two_rows[1]["schedule_id"]) == sch_same2_id
            and two_rows[1]["status"] == "late",
            "BUG-04: Student has 2 distinct attendance records on the same day without overwrite",
        )

        # 5b. BUG-09: Concurrent student self check-in race & teacher-record immutability
        sch_race_id, _ = execute_stmt(
            conn,
            ins_sql,
            (
                1,
                "QA-RC-" + run_tag[-4:],
                f"{run_tag} Concurrent Checkin",
                today,
                "15:45 - 17:45",
                active_start,
                active_end1,
                "scheduled",
                1,
                0,
            ),
        )
        created_schedule_ids.append(sch_race_id)

        race_results = parallel_post(
            api_base,
            "/student/attendance/check-in",
            {"scheduleId": sch_race_id},
            token=student1_token,
            workers=2,
        )
        race_codes = sorted(r["status"] for r in race_results)
        race_409_codes = [
            r["body"].get("code") for r in race_results if r["status"] == 409
        ]
        race_att_cnt = int(
            query_scalar(
                conn,
                "SELECT COUNT(*) FROM attendance WHERE schedule_id = %s AND student_id = 1",
                (sch_race_id,),
            )
            or 0
        )
        race_audit_cnt = int(
            query_scalar(
                conn,
                "SELECT COUNT(*) FROM audit_logs WHERE action = 'STUDENT_SELF_CHECKIN' AND detail LIKE %s",
                (f"%#{sch_race_id}%",),
            )
            or 0
        )
        t.assert_true(
            race_codes == [200, 409]
            and race_409_codes == ["ALREADY_MARKED"]
            and race_att_cnt == 1
            and race_audit_cnt == 1,
            f"BUG-09: Concurrent self check-ins yield [200, 409 ALREADY_MARKED], 1 attendance row, and 1 audit row (got codes={race_codes})",
        )

        # Teacher marks student 1 'late' on an open session -> student self check-in must return 409 and preserve teacher's record
        sch_imm_id, _ = execute_stmt(
            conn,
            ins_sql,
            (
                1,
                "QA-IM-" + run_tag[-4:],
                f"{run_tag} Immutable Teacher Mark",
                today,
                "16:00 - 18:00",
                active_start,
                active_end2,
                "scheduled",
                1,
                0,
            ),
        )
        created_schedule_ids.append(sch_imm_id)

        tea_mark_res = http_json(
            api_base,
            "POST",
            "/teacher/classes/1/attendance",
            {
                "studentId": 1,
                "scheduleId": sch_imm_id,
                "status": "late",
                "note": f"GV ghi đi trễ {run_tag}",
            },
            token=teacher1_token,
        )
        snap_before = query_one(
            conn,
            "SELECT status, marked_by_role, note, checked_in_at FROM attendance WHERE schedule_id = %s AND student_id = 1",
            (sch_imm_id,),
        )
        stu_overwrite_attempt = http_json(
            api_base,
            "POST",
            "/student/attendance/check-in",
            {"scheduleId": sch_imm_id},
            token=student1_token,
        )
        snap_after = query_one(
            conn,
            "SELECT status, marked_by_role, note, checked_in_at FROM attendance WHERE schedule_id = %s AND student_id = 1",
            (sch_imm_id,),
        )
        t.assert_true(
            tea_mark_res["status"] == 200
            and stu_overwrite_attempt["status"] == 409
            and stu_overwrite_attempt["body"].get("code") == "ALREADY_MARKED"
            and snap_before is not None
            and snap_after == snap_before
            and snap_after["status"] == "late"
            and snap_after["marked_by_role"] == "teacher",
            "BUG-09: Student self check-in returns 409 ALREADY_MARKED and never alters existing teacher attendance record",
        )

        # Ownership checks
        res_other_tea = http_json(
            api_base,
            "POST",
            "/teacher/classes/1/attendance",
            {"studentId": 1, "scheduleId": sch_same2_id, "status": "present"},
            token=teacher2_token,
        )
        t.assert_true(
            res_other_tea["status"] == 403,
            "Ownership: Teacher 2 blocked from class 1 attendance (403)",
        )

        res_other_stu = http_json(
            api_base,
            "POST",
            "/student/attendance/check-in",
            {"scheduleId": sch_same1_id},
            token=student2_token,
        )
        t.assert_true(
            res_other_stu["status"] == 403,
            "Ownership: Student 2 blocked from class 1 check-in (403)",
        )

        res_unenrolled_stu = http_json(
            api_base,
            "POST",
            "/teacher/classes/1/attendance",
            {"studentId": 2, "scheduleId": sch_same2_id, "status": "present"},
            token=teacher1_token,
        )
        t.assert_true(
            res_unenrolled_stu["status"] == 403,
            "Ownership: Marking non-enrolled student 2 in class 1 blocked (403)",
        )

        # Admin override on locked session
        res_lock_tea = http_json(
            api_base,
            "POST",
            "/teacher/classes/1/attendance",
            {"studentId": 1, "scheduleId": sch_locked_id, "status": "present"},
            token=teacher1_token,
        )
        t.assert_true(
            res_lock_tea["status"] == 403
            and res_lock_tea["body"].get("code") == "SESSION_LOCKED",
            "Locked session blocks teacher write (403 SESSION_LOCKED)",
        )

        res_lock_adm_no_reason = http_json(
            api_base,
            "POST",
            "/teacher/classes/1/attendance",
            {"studentId": 1, "scheduleId": sch_locked_id, "status": "present"},
            token=admin_token,
        )
        t.assert_true(
            res_lock_adm_no_reason["status"] == 400
            and res_lock_adm_no_reason["body"].get("code")
            == "OVERRIDE_REASON_REQUIRED",
            "Admin override on locked session requires overrideReason (400)",
        )

        res_lock_adm_ok = http_json(
            api_base,
            "POST",
            "/teacher/classes/1/attendance",
            {
                "studentId": 1,
                "scheduleId": sch_locked_id,
                "status": "present",
                "overrideReason": f"QA {run_tag} manual verify",
            },
            token=admin_token,
        )
        t.assert_true(
            res_lock_adm_ok["status"] == 200,
            "Admin override succeeds with overrideReason (200)",
        )

        audit_override_cnt = int(
            query_scalar(
                conn,
                "SELECT COUNT(*) FROM audit_logs WHERE action = 'ADMIN_ATTENDANCE_OVERRIDE' AND detail LIKE %s",
                (f"%{run_tag}%",),
            )
            or 0
        )
        t.assert_true(
            audit_override_cnt == 1,
            "Admin override writes ADMIN_ATTENDANCE_OVERRIDE to audit_logs",
        )

        # 6. BUG-07: Transactional Role & Profile Sync + Session Invalidation
        dummy_hash = hash_user_password("QaTest#2026Valid!")
        u_email1 = f"{run_tag}_user1@ifbbpro.edu.vn"
        u1_id, _ = execute_stmt(
            conn,
            "INSERT INTO users (email, password_hash, full_name, role, is_active, account_status, session_version) VALUES (%s, %s, %s, 'student', 1, 'active', 1)",
            (u_email1, dummy_hash, f"QA User 1 {run_tag}"),
        )
        created_user_ids.append(u1_id)

        u_email2 = f"{run_tag}_user2@ifbbpro.edu.vn"
        u2_id, _ = execute_stmt(
            conn,
            "INSERT INTO users (email, password_hash, full_name, role, is_active, account_status, session_version) VALUES (%s, %s, %s, 'student', 1, 'active', 1)",
            (u_email2, dummy_hash, f"QA User 2 {run_tag}"),
        )
        created_user_ids.append(u2_id)

        s_tmp_id, _ = execute_stmt(
            conn,
            "INSERT INTO students (user_id, student_code, full_name, phone, email, status) VALUES (%s, %s, %s, '0919999888', %s, 'active')",
            (u1_id, "HV-" + run_tag[-5:].upper(), f"QA Stu {run_tag}", u_email1),
        )
        created_student_ids.append(s_tmp_id)

        e_tmp_id, _ = execute_stmt(
            conn,
            "INSERT INTO enrollments (student_id, class_id, status) VALUES (%s, 1, 'confirmed')",
            (s_tmp_id,),
        )

        t_tmp_id, _ = execute_stmt(
            conn,
            "INSERT INTO teachers (user_id, teacher_code, full_name, phone, email, specialization, is_active) VALUES (NULL, %s, %s, '0909888777', %s, 'IELTS QA', 1)",
            (
                "GV-" + run_tag[-5:].upper(),
                f"QA Tea {run_tag}",
                f"{run_tag}_tea@ifbbpro.edu.vn",
            ),
        )
        created_teacher_ids.append(t_tmp_id)

        u1_old_token = issue_access_token(
            {
                "id": u1_id,
                "email": u_email1,
                "role": "student",
                "session_version": 1,
            }
        )

        me_before = http_json(api_base, "GET", "/auth/me", token=u1_old_token)
        t.assert_true(
            me_before["status"] == 200,
            "BUG-07: User token works before role change",
        )

        tea_count_before = int(
            query_scalar(conn, "SELECT COUNT(*) FROM teachers") or 0
        )
        role_no_prof = http_json(
            api_base,
            "PATCH",
            f"/admin/users/{u1_id}/role",
            {"role": "teacher"},
            token=admin_token,
        )
        tea_count_after = int(
            query_scalar(conn, "SELECT COUNT(*) FROM teachers") or 0
        )
        t.assert_true(
            role_no_prof["status"] == 409
            and role_no_prof["body"].get("code") == "TEACHER_PROFILE_REQUIRED"
            and tea_count_after == tea_count_before,
            "BUG-07: Switching to teacher without teacherProfileId returns 409 and never creates blank teacher profile",
        )

        role_with_prof = http_json(
            api_base,
            "PATCH",
            f"/admin/users/{u1_id}/role",
            {"role": "teacher", "teacherProfileId": t_tmp_id},
            token=admin_token,
        )
        t.assert_true(
            role_with_prof["status"] == 200
            and int(role_with_prof["body"].get("data", {}).get("linkedTeacherId") or 0)
            == t_tmp_id
            and int(role_with_prof["body"].get("data", {}).get("sessionVersion") or 0)
            == 2,
            "BUG-07: Switching to teacher with unlinked profile links teacher.user_id and bumps session_version",
        )

        me_after = http_json(api_base, "GET", "/auth/me", token=u1_old_token)
        t.assert_true(
            me_after["status"] == 401
            and me_after["body"].get("code") == "SESSION_INVALIDATED",
            "BUG-07: Old JWT is rejected immediately with 401 SESSION_INVALIDATED after role change",
        )

        enr_still_there = int(
            query_scalar(
                conn, "SELECT COUNT(*) FROM enrollments WHERE id = %s", (e_tmp_id,)
            )
            or 0
        )
        t.assert_true(
            enr_still_there == 1,
            "BUG-07: Prior student profile and enrollment history remain intact after switching to teacher",
        )

        dup_link = http_json(
            api_base,
            "PATCH",
            f"/admin/users/{u2_id}/role",
            {"role": "teacher", "teacherProfileId": t_tmp_id},
            token=admin_token,
        )
        t.assert_true(
            dup_link["status"] == 409
            and dup_link["body"].get("code") == "PROFILE_ALREADY_LINKED",
            "BUG-07: Prevents linking already-assigned teacher profile to another user (409)",
        )

        admin_self = http_json(
            api_base,
            "PATCH",
            f"/admin/users/{int(admin_row['id'])}/role",
            {"role": "staff"},
            token=admin_token,
        )
        t.assert_true(
            admin_self["status"] == 403
            and admin_self["body"].get("code") == "SELF_ROLE_CHANGE_FORBIDDEN",
            "BUG-07: Admin blocked from modifying own role (403)",
        )
    finally:
        cleanup()
        conn.close()

    print(f"\nPhase 2 QA Summary: {t.passed} passed, {t.failed} failed.")
    return 1 if t.failed > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
