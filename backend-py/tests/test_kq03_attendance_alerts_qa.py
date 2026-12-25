"""QA suite for KQ03: Tỷ lệ chuyên cần và cảnh báo vắng.

Covers:
  1. RBAC matrix (anon -> 401; student -> 403 on class/staff; teacher/staff -> 403 on student; substitute teacher -> 403 on class analytics)
  2. Query param validation (warningOnly, level, studentId)
  3. Exact KQ03 calculation rules (Rule 07 & Rule 13):
     - Excludes cancelled & rescheduled sessions (even if makeup exists)
     - Counts makeup session once
     - Excludes sessions occurring before student's enrollment window (enrolled_at)
     - Does not penalize future unmarked sessions (tracks in upcomingSessions)
     - Counts both 'present' and 'late' as attended
     - Does not raise false alerts when markedSessions == 0
  4. Warning levels ('none', 'warning', 'critical') & severity sorting
  5. Staff center-wide alert filtering (?classId, ?level=all|warning|critical)
  6. Student self-summary & anti-IDOR isolation (passing another studentId is ignored for student role; honored for admin)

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

from app.core.auth import hash_user_password, issue_access_token  # noqa: E402
from app.db import execute_stmt, query_one  # noqa: E402


def call_api(
    t: ScheduleQA,
    role_or_token: str | None,
    method: str,
    path: str,
    expected_status: int,
    body: dict | None = None,
    expected_code: str | None = None,
    *,
    is_raw_token: bool = False,
) -> dict:
    token = (
        role_or_token
        if is_raw_token
        else (t.tokens.get(role_or_token or "") if role_or_token else None)
    )
    resp = http_json(t.api, method, path, body, token)
    payload = resp["body"]
    ok = resp["status"] == expected_status and (
        expected_code is None or payload.get("code") == expected_code
    )
    who = "custom_token" if is_raw_token else (role_or_token or "anon")
    label = f"{who} {method} {path} -> {expected_status} {expected_code or ''}"
    t.assert_true(
        ok,
        label
        if ok
        else f"{label} (got {resp['status']} {payload.get('code')} {payload.get('message')})",
    )
    return payload.get("data", {})


def main() -> int:
    t = ScheduleQA("test_kq03_attendance_alerts_qa.py")
    tag = secrets.token_hex(3).upper()

    created_course_id: int | None = None
    created_class_id: int | None = None
    created_schedule_ids: list[int] = []
    created_student_ids: list[int] = []
    created_user_ids: list[int] = []
    created_teacher_ids: list[int] = []

    try:
        # 1. Create dedicated course (min_attendance_percent = 80%) & ongoing class owned by seeded teacher
        created_course_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label, duration_weeks, sessions_count,
                original_fee, promo_fee, discount_percent, enrollment_status, thumbnail_url,
                min_attendance_percent, passing_score, midterm_weight, final_weight)
               VALUES (%s, 'Tiếng Anh', %s, 'KQ03 QA course', 'B1', 8, 16,
                       5000000, 4500000, 10, 'open', '/images/course-academic.jpg',
                       80, 5.00, 40, 60)""",
            (f"KQ03-{tag}", f"KQ03 Test Course {tag}"),
        )
        created_class_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, start_date, max_students, status)
               VALUES (%s, %s, %s, 'CS1', 'P.301', DATE(NOW() - INTERVAL 35 DAY), 25, 'ongoing')""",
            (created_course_id, t.teacher_id, f"CLS-KQ03-{tag}"),
        )

        # Create substitute teacher B for Rule 12 check
        sub_uid, _ = execute_stmt(
            t.conn,
            """INSERT INTO users (email, password_hash, full_name, role, is_active, account_status)
               VALUES (%s, %s, 'KQ03 Sub Teacher', 'teacher', 1, 'active')""",
            (f"kq03.sub.{tag}@example.com", hash_user_password("Strong@1234")),
        )
        created_user_ids.append(sub_uid)
        sub_tid, _ = execute_stmt(
            t.conn,
            """INSERT INTO teachers (user_id, teacher_code, full_name, phone, email, specialization, is_active)
               VALUES (%s, %s, 'KQ03 Sub Teacher', '0916000111', %s, 'IELTS', 1)""",
            (sub_uid, f"GV-K3{tag}", f"kq03.sub.{tag}@example.com"),
        )
        created_teacher_ids.append(sub_tid)
        sub_user = query_one(
            t.conn, "SELECT id, email, role, session_version FROM users WHERE id = %s", (sub_uid,)
        )
        assert sub_user is not None
        sub_token = issue_access_token(sub_user)

        # Insert 9 sessions:
        # S_BEFORE (20d ago), S_CANCELLED (10d ago, cancelled), S_RESCHED (9d ago, rescheduled),
        # S1..S4 (8..5d ago), S5_MAKEUP (4d ago, makeup for S_CANCELLED), S_FUTURE (+5d)
        def _ins_sch(
            suffix: str,
            day_offset_sql: str,
            status: str = "scheduled",
            makeup_for: int | None = None,
        ) -> int:
            sid, _ = execute_stmt(
                t.conn,
                f"""INSERT INTO schedules
                    (class_id, schedule_type, schedule_code, title, event_date, time_slot,
                     start_at, end_at, location, session_status, makeup_for_schedule_id, summary)
                    VALUES (%s, 'class_session', %s, %s, DATE({day_offset_sql}), '18:00 - 20:00',
                            TIMESTAMP(DATE({day_offset_sql}), '18:00:00'),
                            TIMESTAMP(DATE({day_offset_sql}), '20:00:00'),
                            'P.301', %s, %s, 'KQ03 QA')""",
                (created_class_id, f"K3-{tag}-{suffix}", f"Session {suffix}", status, makeup_for),
            )
            created_schedule_ids.append(sid)
            return sid

        s_before = _ins_sch("BEF", "NOW() - INTERVAL 20 DAY", "completed")
        s_cancel = _ins_sch("CAN", "NOW() - INTERVAL 10 DAY", "cancelled")
        s_resched = _ins_sch("RES", "NOW() - INTERVAL 9 DAY", "rescheduled")
        s1 = _ins_sch("S1", "NOW() - INTERVAL 8 DAY", "completed")
        s2 = _ins_sch("S2", "NOW() - INTERVAL 7 DAY", "completed")
        s3 = _ins_sch("S3", "NOW() - INTERVAL 6 DAY", "completed")
        s4 = _ins_sch("S4", "NOW() - INTERVAL 5 DAY", "completed")
        s5_makeup = _ins_sch("S5", "NOW() - INTERVAL 4 DAY", "completed", makeup_for=s_cancel)
        _ins_sch("FUT", "NOW() + INTERVAL 5 DAY", "scheduled")

        # Assign sub teacher to s1 only
        execute_stmt(
            t.conn,
            """INSERT INTO session_assignments (schedule_id, teacher_id, assignment_role, status, reason)
               VALUES (%s, %s, 'substitute', 'active', 'KQ03 sub test')""",
            (s1, sub_tid),
        )

        # Create 5 students A, B, C, D, E with linked user accounts for B and D
        def _make_student(code_suffix: str, name: str, days_ago_enrolled: int, with_user: bool = False) -> tuple[int, str | None]:
            uid = None
            tok = None
            email = f"kq03.{code_suffix.lower()}.{tag}@example.com"
            if with_user:
                uid, _ = execute_stmt(
                    t.conn,
                    """INSERT INTO users (email, password_hash, full_name, role, is_active, account_status)
                       VALUES (%s, %s, %s, 'student', 1, 'active')""",
                    (email, hash_user_password("Strong@1234"), name),
                )
                created_user_ids.append(uid)
                u_row = query_one(
                    t.conn, "SELECT id, email, role, session_version FROM users WHERE id = %s", (uid,)
                )
                assert u_row is not None
                tok = issue_access_token(u_row)
            sid, _ = execute_stmt(
                t.conn,
                """INSERT INTO students (user_id, student_code, full_name, phone, email, status)
                   VALUES (%s, %s, %s, '0916111222', %s, 'active')""",
                (uid, f"HV-K3{code_suffix}{tag[:2]}", name, email),
            )
            created_student_ids.append(sid)
            execute_stmt(
                t.conn,
                f"""INSERT INTO enrollments (student_id, class_id, enrolled_at, status)
                    VALUES (%s, %s, NOW() - INTERVAL {days_ago_enrolled} DAY, 'confirmed')""",
                (sid, created_class_id),
            )
            return sid, tok

        st_a, _ = _make_student("A", "KQ03 Student A Healthy", 30)
        st_b, tok_b = _make_student("B", "KQ03 Student B LateJoin", 12, with_user=True)
        st_c, _ = _make_student("C", "KQ03 Student C Warning", 12)
        st_d, tok_d = _make_student("D", "KQ03 Student D Critical", 12, with_user=True)
        st_e, _ = _make_student("E", "KQ03 Student E Unmarked", 12)
        assert tok_b is not None and tok_d is not None

        def _mark(student_id: int, schedule_id: int, status: str) -> None:
            execute_stmt(
                t.conn,
                """INSERT INTO attendance (class_id, schedule_id, student_id, session_date, status, marked_by_role)
                   SELECT class_id, id, %s, event_date, %s, 'teacher'
                   FROM schedules WHERE id = %s""",
                (student_id, status, schedule_id),
            )

        # Student A (enrolled 30d ago): S_BEFORE present, S1..S4 present, S5_MAKEUP late -> 6/6 = 100%
        # Plus put an orphan 'absent_unexcused' on cancelled session to verify cancelled is strictly ignored!
        _mark(st_a, s_before, "present")
        _mark(st_a, s_cancel, "absent_unexcused")
        _mark(st_a, s_resched, "absent_unexcused")
        for s_id in (s1, s2, s3, s4):
            _mark(st_a, s_id, "present")
        _mark(st_a, s5_makeup, "late")

        # Student B (enrolled 12d ago -> S_BEFORE excluded!): S1..S5 present -> 5/5 = 100%
        for s_id in (s1, s2, s3, s4, s5_makeup):
            _mark(st_b, s_id, "present")

        # Student C (enrolled 12d ago): 4 present + 1 absent_excused -> 80.0% (in 80..89.9% warning buffer)
        _mark(st_c, s1, "present")
        _mark(st_c, s2, "present")
        _mark(st_c, s3, "present")
        _mark(st_c, s4, "absent_excused")
        _mark(st_c, s5_makeup, "present")

        # Student D (enrolled 12d ago): 2 present + 3 consecutive absent_unexcused -> 40.0% critical
        _mark(st_d, s1, "present")
        _mark(st_d, s2, "present")
        _mark(st_d, s3, "absent_unexcused")
        _mark(st_d, s4, "absent_unexcused")
        _mark(st_d, s5_makeup, "absent_unexcused")

        # Student E: 0 marked sessions -> attendanceRate=None, warningLevel='none'

        # ------------------------------------------------------------------
        # 1. RBAC & Query Validation Checks
        # ------------------------------------------------------------------
        call_api(t, None, "GET", f"/classes/{created_class_id}/attendance-summary", 401)
        call_api(t, None, "GET", "/staff/attendance-alerts", 401)
        call_api(t, None, "GET", "/student/attendance-summary", 401)

        call_api(t, "student", "GET", f"/classes/{created_class_id}/attendance-summary", 403)
        call_api(t, "student", "GET", "/staff/attendance-alerts", 403)
        call_api(t, "teacher", "GET", "/staff/attendance-alerts", 403)
        call_api(t, "teacher", "GET", "/student/attendance-summary", 403)
        call_api(t, "staff", "GET", "/student/attendance-summary", 403)
        # Substitute teacher blocked from class-wide attendance analytics (Rule 12)
        call_api(
            t,
            sub_token,
            "GET",
            f"/classes/{created_class_id}/attendance-summary",
            403,
            expected_code="CLASS_ACCESS_DENIED",
            is_raw_token=True,
        )

        # Validation errors
        call_api(
            t,
            "teacher",
            "GET",
            f"/classes/{created_class_id}/attendance-summary?warningOnly=maybe",
            400,
            expected_code="VALIDATION_ERROR",
        )
        call_api(
            t,
            "staff",
            "GET",
            "/staff/attendance-alerts?level=extreme",
            400,
            expected_code="VALIDATION_ERROR",
        )
        call_api(
            t,
            "admin",
            "GET",
            "/student/attendance-summary?studentId=abc",
            400,
            expected_code="VALIDATION_ERROR",
        )

        # ------------------------------------------------------------------
        # 2. Class Attendance Summary Exact Math Verification
        # ------------------------------------------------------------------
        cls_res = call_api(
            t, "teacher", "GET", f"/classes/{created_class_id}/attendance-summary", 200
        )
        breakdown = cls_res.get("sessionBreakdown", {})
        t.assert_true(
            breakdown.get("totalScheduled") == 9
            and breakdown.get("activeOccurred") == 6
            and breakdown.get("upcoming") == 1
            and breakdown.get("excludedCancelledOrRescheduled") == 2,
            f"Session breakdown exact (6 occurred, 1 upcoming, 2 cancelled/rescheduled): {breakdown}",
        )
        summary = cls_res.get("summary", {})
        # Average of rated students: (100 + 100 + 80 + 40) / 4 = 80.0
        t.assert_true(
            summary.get("totalConfirmedStudents") == 5
            and summary.get("okCount") == 3
            and summary.get("warningCount") == 1
            and summary.get("criticalCount") == 1
            and summary.get("averageAttendanceRate") == 80.0,
            f"Class summary counts & avg=80.0 exact: {summary}",
        )

        students_list = cls_res.get("students", [])
        by_id = {int(s["studentId"]): s for s in students_list}

        # Severity sorting: D (critical) first, C (warning) second
        t.assert_true(
            students_list[0]["studentId"] == st_d and students_list[1]["studentId"] == st_c,
            "Students sorted by severity (critical first, warning second)",
        )

        # Verify Student A: cancelled/rescheduled orphan absences excluded, late counted as attended
        m_a = by_id[st_a]
        t.assert_true(
            m_a["markedSessions"] == 6
            and m_a["presentCount"] == 5
            and m_a["lateCount"] == 1
            and m_a["totalAbsentCount"] == 0
            and m_a["excludedCancelledSessions"] == 2
            and m_a["excludedBeforeEnrollmentSessions"] == 0
            and m_a["upcomingSessions"] == 1
            and m_a["attendanceRate"] == 100.0
            and m_a["warningLevel"] == "none"
            and m_a["meetsAttendanceRequirement"] is True,
            f"Student A excludes cancelled/rescheduled orphan rows & counts late as attended: {m_a}",
        )

        # Verify Student B (late joiner): S_BEFORE excluded cleanly!
        m_b = by_id[st_b]
        t.assert_true(
            m_b["eligibleOccurredSessions"] == 5
            and m_b["markedSessions"] == 5
            and m_b["excludedBeforeEnrollmentSessions"] == 1
            and m_b["attendanceRate"] == 100.0
            and m_b["warningLevel"] == "none",
            f"Student B excludes 1 session before enrollment window: {m_b}",
        )

        # Verify Student C (warning buffer 80.0%)
        m_c = by_id[st_c]
        t.assert_true(
            m_c["attendanceRate"] == 80.0
            and m_c["absentExcusedCount"] == 1
            and m_c["warningLevel"] == "warning"
            and m_c["meetsAttendanceRequirement"] is True
            and len(m_c["warningReasons"]) >= 1,
            f"Student C flagged as early warning at 80.0%: {m_c}",
        )

        # Verify Student D (critical: 40.0%, 3 unexcused, 3 consecutive)
        m_d = by_id[st_d]
        t.assert_true(
            m_d["attendanceRate"] == 40.0
            and m_d["absentUnexcusedCount"] == 3
            and m_d["consecutiveAbsences"] == 3
            and m_d["warningLevel"] == "critical"
            and m_d["meetsAttendanceRequirement"] is False
            and len(m_d["warningReasons"]) == 3,
            f"Student D flagged critical with all 3 reasons: {m_d}",
        )

        # Verify Student E (0 marked -> None, no false alert)
        m_e = by_id[st_e]
        t.assert_true(
            m_e["markedSessions"] == 0
            and m_e["unmarkedSessions"] == 5
            and m_e["attendanceRate"] is None
            and m_e["warningLevel"] == "none",
            f"Student E with 0 marked sessions has attendanceRate=None & no false warning: {m_e}",
        )

        # warningOnly=true returns ONLY [D, C]
        warn_only_res = call_api(
            t, "staff", "GET", f"/classes/{created_class_id}/attendance-summary?warningOnly=true", 200
        )
        warn_ids = [s["studentId"] for s in warn_only_res.get("students", [])]
        t.assert_true(
            warn_ids == [st_d, st_c],
            f"warningOnly=true returns only [st_d, st_c] (got {warn_ids})",
        )

        # ------------------------------------------------------------------
        # 3. Staff Center-Wide Attendance Alerts Filtering
        # ------------------------------------------------------------------
        alerts_all = call_api(
            t, "staff", "GET", f"/staff/attendance-alerts?classId={created_class_id}&level=all", 200
        )
        t.assert_true(
            alerts_all.get("summary") == {"totalAlerts": 2, "criticalCount": 1, "warningCount": 1},
            f"Staff alerts level=all returns 1 critical + 1 warning: {alerts_all.get('summary')}",
        )
        alerts_crit = call_api(
            t, "admin", "GET", f"/staff/attendance-alerts?classId={created_class_id}&level=critical", 200
        )
        t.assert_true(
            len(alerts_crit.get("items", [])) == 1
            and alerts_crit["items"][0]["studentId"] == st_d,
            "Staff alerts level=critical returns only Student D",
        )
        alerts_warn = call_api(
            t, "staff", "GET", f"/staff/attendance-alerts?classId={created_class_id}&level=warning", 200
        )
        t.assert_true(
            len(alerts_warn.get("items", [])) == 1
            and alerts_warn["items"][0]["studentId"] == st_c,
            "Staff alerts level=warning returns only Student C",
        )

        # ------------------------------------------------------------------
        # 4. Student Self-Summary & Anti-IDOR Isolation
        # ------------------------------------------------------------------
        st_d_self = call_api(
            t, tok_d, "GET", "/student/attendance-summary", 200, is_raw_token=True
        )
        t.assert_true(
            st_d_self.get("studentId") == st_d
            and st_d_self.get("summary", {}).get("criticalCount") == 1
            and st_d_self["classes"][0]["attendanceRate"] == 40.0,
            f"Student D sees own 40.0% critical alert: {st_d_self}",
        )
        # Anti-IDOR: Student B tries passing ?studentId=st_d -> MUST still only return Student B!
        st_b_idor = call_api(
            t,
            tok_b,
            "GET",
            f"/student/attendance-summary?studentId={st_d}",
            200,
            is_raw_token=True,
        )
        t.assert_true(
            st_b_idor.get("studentId") == st_b
            and st_b_idor["classes"][0]["attendanceRate"] == 100.0
            and st_b_idor["classes"][0]["excludedBeforeEnrollmentSessions"] == 1,
            "Anti-IDOR: Student B passing ?studentId=D still only receives Student B data",
        )
        # Admin CAN inspect Student D explicitly via ?studentId=st_d
        adm_st_d = call_api(
            t, "admin", "GET", f"/student/attendance-summary?studentId={st_d}", 200
        )
        t.assert_true(
            adm_st_d.get("studentId") == st_d and adm_st_d["classes"][0]["warningLevel"] == "critical",
            "Admin inspects Student D attendance summary cleanly",
        )

    finally:
        if created_class_id is not None:
            execute_stmt(t.conn, "DELETE FROM attendance WHERE class_id = %s", (created_class_id,))
            execute_stmt(t.conn, "DELETE FROM enrollments WHERE class_id = %s", (created_class_id,))
        for sch_id in created_schedule_ids:
            execute_stmt(t.conn, "DELETE FROM session_assignments WHERE schedule_id = %s", (sch_id,))
        # Clear makeup_for_schedule_id self-FK before deleting schedules
        if created_class_id is not None:
            execute_stmt(
                t.conn,
                "UPDATE schedules SET makeup_for_schedule_id = NULL WHERE class_id = %s",
                (created_class_id,),
            )
            execute_stmt(t.conn, "DELETE FROM schedules WHERE class_id = %s", (created_class_id,))
            execute_stmt(t.conn, "DELETE FROM classes WHERE id = %s", (created_class_id,))
        if created_course_id is not None:
            execute_stmt(t.conn, "DELETE FROM courses WHERE id = %s", (created_course_id,))
        for st_id in created_student_ids:
            execute_stmt(t.conn, "DELETE FROM students WHERE id = %s", (st_id,))
        for tid in created_teacher_ids:
            execute_stmt(t.conn, "DELETE FROM teachers WHERE id = %s", (tid,))
        for uid in created_user_ids:
            execute_stmt(t.conn, "DELETE FROM users WHERE id = %s", (uid,))
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
