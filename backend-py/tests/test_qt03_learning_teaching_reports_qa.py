"""QA suite for QT03: Báo cáo kết quả học tập và giờ thực dạy (kể cả dạy thay).

Covers:
  1. RBAC (anon -> 401; teacher -> 403; student -> 403; staff & admin -> 200)
  2. Validation (bad fromDate -> 400; fromDate > toDate -> 400; bad teacherId -> 400)
  3. Exact learning outcomes & KQ03 attendance reconciliation on a dedicated course:
     - 3 sessions: 2 completed + 1 cancelled (cancelled excluded from both attendance AND teaching hours!)
     - 3 confirmed students:
       * S1: 2/2 attended (100%), mid=8.0, fin=8.5 -> overall 8.3 (PASS), issued certificate
       * S2: 1/2 attended (50%, at-risk), mid=5.0, fin=5.0 -> overall 5.0 < 6.5 (FAIL)
       * S3: 2/2 attended (100%), mid=8.0, fin=NULL -> INCOMPLETE (excluded from passRate denominator!)
     - Average attendance = (2+1+2)/(2+2+2) = 5/6 = 83.33%
     - Pass rate = 1 / 2 = 50.0%, incompleteGradesCount = 1, issuedCertificatesCount = 1, atRisk = 1
  4. Exact Rule 14 teaching hours reconciliation (primary + substitute, cancelled=0, unapproved excluded):
     - Teacher A (primary): 1 approved session of 120 min + 1 submitted (unapproved -> MUST be excluded!)
       + 1 approved timesheet on a CANCELLED session (90 min -> MUST be excluded!)
     - Teacher B (substitute): 1 approved substitute session of 90 min on Teacher A's class
     - Totals: primary=120m (2.0h), substitute=90m (1.5h), total=210m (3.5h), approvedSessions=2
     - Teacher filter (?teacherId=B) isolates Teacher B's 90m substitute cleanly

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

from app.db import execute_stmt  # noqa: E402


def call_api(
    t: ScheduleQA,
    role: str | None,
    method: str,
    path: str,
    expected_status: int,
    expected_code: str | None = None,
) -> dict:
    token = t.tokens.get(role or "") if role else None
    resp = http_json(t.api, method, path, None, token)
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
    t = ScheduleQA("test_qt03_learning_teaching_reports_qa.py")
    tag = secrets.token_hex(3).upper()

    created_course_ids: list[int] = []
    created_class_ids: list[int] = []
    created_schedule_ids: list[int] = []
    created_student_ids: list[int] = []
    created_teacher_ids: list[int] = []

    try:
        # 2 dedicated teachers: Teacher A (primary) & Teacher B (substitute)
        t_a_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO teachers (teacher_code, full_name, phone, email, specialization, is_active)
               VALUES (%s, %s, %s, %s, 'IELTS', 1)""",
            (
                f"GV-Q3A{tag}",
                f"QT03 Teacher A {tag}",
                f"0921{secrets.randbelow(899999) + 100000}",
                f"qt03.ta.{tag.lower()}@example.com",
            ),
        )
        t_b_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO teachers (teacher_code, full_name, phone, email, specialization, is_active)
               VALUES (%s, %s, %s, %s, 'IELTS', 1)""",
            (
                f"GV-Q3B{tag}",
                f"QT03 Teacher B {tag}",
                f"0922{secrets.randbelow(899999) + 100000}",
                f"qt03.tb.{tag.lower()}@example.com",
            ),
        )
        created_teacher_ids.extend([t_a_id, t_b_id])

        # Dedicated course with passing_score=6.5, min_attendance=80%, weights 40/60
        course_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label,
                duration_weeks, sessions_count, original_fee, promo_fee, enrollment_status,
                thumbnail_url, min_attendance_percent, passing_score, midterm_weight, final_weight)
               VALUES (%s, 'IELTS', %s, 'QT03 QA Course', 'Trung cấp', 12, 24, 6000000, 5000000,
                       'open', '/images/qt03.jpg', 80, 6.50, 40, 60)""",
            (f"QT3-{tag}", f"QT03 Learning & Teaching {tag}"),
        )
        created_course_ids.append(course_id)

        cls_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, start_date, max_students, status)
               VALUES (%s, %s, %s, 'CS1', 'P.901', '2026-08-01', 20, 'completed')""",
            (course_id, t_a_id, f"Q3CLS-{tag}"),
        )
        created_class_ids.append(cls_id)

        # 4 sessions in Aug 2026:
        # S1 (completed, 2026-08-10): Teacher A primary approved 120m
        # S2 (completed, 2026-08-12): Teacher B substitute approved 90m
        # S3 (completed, 2026-08-14): Teacher A submitted (NOT approved -> excluded from hours!)
        # S4 (cancelled, 2026-08-16): Teacher A approved 90m on CANCELLED session (MUST be excluded!)
        sch_ids: list[int] = []
        for idx, (dt, st) in enumerate(
            [
                ("2026-08-10", "completed"),
                ("2026-08-12", "completed"),
                ("2026-08-14", "completed"),
                ("2026-08-16", "cancelled"),
            ],
            start=1,
        ):
            sid, _ = execute_stmt(
                t.conn,
                """INSERT INTO schedules
                   (class_id, schedule_type, schedule_code, title, event_date, time_slot,
                    start_at, end_at, location, session_status, summary)
                   VALUES (%s, 'class_session', %s, %s, %s, '18:00 - 20:00',
                           %s, %s, 'P.901', %s, 'QT03 QA')""",
                (cls_id, f"SQ3-{idx}-{tag}", f"Session {idx}", dt, f"{dt} 18:00:00", f"{dt} 20:00:00", st),
            )
            sch_ids.append(sid)
            created_schedule_ids.append(sid)

        # Timesheets
        execute_stmt(
            t.conn,
            """INSERT INTO teacher_timesheets
               (schedule_id, teacher_id, assignment_role, scheduled_minutes, taught_minutes, status)
               VALUES (%s, %s, 'primary', 120, 120, 'approved')""",
            (sch_ids[0], t_a_id),
        )
        execute_stmt(
            t.conn,
            """INSERT INTO teacher_timesheets
               (schedule_id, teacher_id, assignment_role, scheduled_minutes, taught_minutes, status)
               VALUES (%s, %s, 'substitute', 90, 90, 'approved')""",
            (sch_ids[1], t_b_id),
        )
        execute_stmt(
            t.conn,
            """INSERT INTO teacher_timesheets
               (schedule_id, teacher_id, assignment_role, scheduled_minutes, taught_minutes, status)
               VALUES (%s, %s, 'primary', 120, 120, 'submitted')""",
            (sch_ids[2], t_a_id),
        )
        execute_stmt(
            t.conn,
            """INSERT INTO teacher_timesheets
               (schedule_id, teacher_id, assignment_role, scheduled_minutes, taught_minutes, status)
               VALUES (%s, %s, 'primary', 90, 90, 'approved')""",
            (sch_ids[3], t_a_id),
        )

        # 3 Students + Attendance on S1 & S2 (2 marked sessions each; S3 unmarked, S4 cancelled)
        enr_ids: list[int] = []
        for idx in range(1, 4):
            sid, _ = execute_stmt(
                t.conn,
                "INSERT INTO students (student_code, full_name, phone, email, status) VALUES (%s, %s, %s, %s, 'active')",
                (
                    f"HV-Q3{idx}{tag}",
                    f"QT03 Student {idx}",
                    f"0923{idx}{secrets.randbelow(89999) + 10000}",
                    f"qt03.s{idx}.{tag.lower()}@example.com",
                ),
            )
            created_student_ids.append(sid)
            eid, _ = execute_stmt(
                t.conn,
                "INSERT INTO enrollments (student_id, class_id, status, enrolled_at) VALUES (%s, %s, 'confirmed', '2026-08-01 08:00:00')",
                (sid, cls_id),
            )
            enr_ids.append(eid)

        # Attendance: S1 present+present (2/2), S2 present+absent_unexcused (1/2, at-risk), S3 present+late (2/2)
        att_rows = [
            (sch_ids[0], created_student_ids[0], "2026-08-10", "present"),
            (sch_ids[1], created_student_ids[0], "2026-08-12", "present"),
            (sch_ids[0], created_student_ids[1], "2026-08-10", "present"),
            (sch_ids[1], created_student_ids[1], "2026-08-12", "absent_unexcused"),
            (sch_ids[0], created_student_ids[2], "2026-08-10", "present"),
            (sch_ids[1], created_student_ids[2], "2026-08-12", "late"),
        ]
        for sc, st_id, dt, status in att_rows:
            execute_stmt(
                t.conn,
                "INSERT INTO attendance (class_id, schedule_id, student_id, session_date, status, marked_by_role) VALUES (%s, %s, %s, %s, %s, 'teacher')",
                (cls_id, sc, st_id, dt, status),
            )

        # Grades: S1 pass (8.3), S2 fail (5.0 < 6.5), S3 incomplete (final NULL)
        execute_stmt(
            t.conn,
            "INSERT INTO grades (enrollment_id, midterm_score, final_score, overall_score, result_label) VALUES (%s, 8.0, 8.5, 8.3, 'Đạt')",
            (enr_ids[0],),
        )
        execute_stmt(
            t.conn,
            "INSERT INTO grades (enrollment_id, midterm_score, final_score, overall_score, result_label) VALUES (%s, 5.0, 5.0, 5.0, 'Chưa đạt')",
            (enr_ids[1],),
        )
        execute_stmt(
            t.conn,
            "INSERT INTO grades (enrollment_id, midterm_score, final_score, overall_score, result_label) VALUES (%s, 8.0, NULL, NULL, NULL)",
            (enr_ids[2],),
        )
        # 1 issued certificate for S1
        execute_stmt(
            t.conn,
            """INSERT INTO certificates
               (certificate_code, enrollment_id, student_id, class_id, course_id,
                attendance_rate, min_attendance_percent, midterm_score, final_score,
                overall_score, passing_score, grade_classification, status)
               VALUES (%s, %s, %s, %s, %s, 100.0, 80, 8.0, 8.5, 8.3, 6.5, 'Giỏi', 'issued')""",
            (f"CERT-Q3-{tag}", enr_ids[0], created_student_ids[0], cls_id, course_id),
        )
        t.conn.commit()

        # ── 1. RBAC & Validation ──────────────────────────────────────────────────
        call_api(t, None, "GET", "/reports/learning-teaching", 401)
        call_api(t, "teacher", "GET", "/reports/learning-teaching", 403)
        call_api(t, "student", "GET", "/reports/learning-teaching", 403)
        call_api(t, "staff", "GET", "/reports/learning-teaching?fromDate=bad", 400, "VALIDATION_ERROR")
        call_api(
            t,
            "staff",
            "GET",
            "/reports/learning-teaching?fromDate=2026-09-01&toDate=2026-08-01",
            400,
            "VALIDATION_ERROR",
        )
        call_api(t, "staff", "GET", "/reports/learning-teaching?teacherId=abc", 400, "VALIDATION_ERROR")

        # ── 2. Full Course Report Reconciliation ──────────────────────────────────
        rep = call_api(t, "admin", "GET", f"/reports/learning-teaching?courseId={course_id}", 200)
        kpis = rep.get("kpis", {})
        t.assert_true(
            kpis.get("totalEvaluatedEnrollments") == 2
            and kpis.get("passedCount") == 1
            and kpis.get("failedCount") == 1
            and kpis.get("incompleteGradesCount") == 1
            and kpis.get("passRatePercent") == 50.0
            and kpis.get("issuedCertificatesCount") == 1
            and kpis.get("averageAttendanceRatePercent") == 83.33
            and kpis.get("studentsAtRiskCount") == 1,
            f"QT03 learning KPIs match KQ03 + Rule 07 exactly (got {kpis})",
        )
        t.assert_true(
            kpis.get("approvedTeachingSessions") == 2
            and kpis.get("primaryApprovedMinutes") == 120
            and kpis.get("primaryApprovedHours") == 2.0
            and kpis.get("substituteApprovedMinutes") == 90
            and kpis.get("substituteApprovedHours") == 1.5
            and kpis.get("totalApprovedMinutes") == 210
            and kpis.get("totalApprovedHours") == 3.5,
            f"QT03 Rule 14 teaching hours exclude unapproved & cancelled sessions and split primary/substitute accurately (got {kpis})",
        )

        t_map = {int(r["teacherId"]): r for r in rep.get("teachingByTeacher", [])}
        t.assert_true(
            t_map[t_a_id]["primaryMinutes"] == 120
            and t_map[t_a_id]["substituteMinutes"] == 0
            and t_map[t_b_id]["primaryMinutes"] == 0
            and t_map[t_b_id]["substituteMinutes"] == 90
            and t_map[t_b_id]["substituteSessionsCount"] == 1,
            "Teacher A gets 120m primary and Teacher B gets 90m substitute accurately",
        )

        # ── 3. Teacher Filter & Date Filter ───────────────────────────────────────
        rep_tb = call_api(
            t,
            "staff",
            "GET",
            f"/reports/learning-teaching?courseId={course_id}&teacherId={t_b_id}&fromDate=2026-08-11&toDate=2026-08-15",
            200,
        )
        t.assert_true(
            rep_tb["kpis"]["totalApprovedMinutes"] == 90
            and rep_tb["kpis"]["substituteApprovedMinutes"] == 90
            and rep_tb["kpis"]["primaryApprovedMinutes"] == 0
            and len(rep_tb["teachingByTeacher"]) == 1
            and rep_tb["teachingByTeacher"][0]["teacherId"] == t_b_id,
            "Teacher & date window filters isolate Teacher B's 90m substitute session cleanly",
        )
    finally:
        if created_schedule_ids:
            execute_stmt(
                t.conn, "DELETE FROM teacher_timesheets WHERE schedule_id IN %s", (tuple(created_schedule_ids),)
            )
            execute_stmt(
                t.conn, "DELETE FROM attendance WHERE schedule_id IN %s", (tuple(created_schedule_ids),)
            )
        if created_student_ids:
            execute_stmt(
                t.conn, "DELETE FROM certificates WHERE student_id IN %s", (tuple(created_student_ids),)
            )
            execute_stmt(
                t.conn,
                """DELETE g FROM grades g
                   JOIN enrollments e ON e.id = g.enrollment_id
                   WHERE e.student_id IN %s""",
                (tuple(created_student_ids),),
            )
            execute_stmt(
                t.conn, "DELETE FROM enrollments WHERE student_id IN %s", (tuple(created_student_ids),)
            )
        if created_schedule_ids:
            execute_stmt(t.conn, "DELETE FROM schedules WHERE id IN %s", (tuple(created_schedule_ids),))
        if created_class_ids:
            execute_stmt(t.conn, "DELETE FROM classes WHERE id IN %s", (tuple(created_class_ids),))
        if created_course_ids:
            execute_stmt(t.conn, "DELETE FROM courses WHERE id IN %s", (tuple(created_course_ids),))
        if created_student_ids:
            execute_stmt(t.conn, "DELETE FROM students WHERE id IN %s", (tuple(created_student_ids),))
        if created_teacher_ids:
            execute_stmt(t.conn, "DELETE FROM teachers WHERE id IN %s", (tuple(created_teacher_ids),))
        t.conn.commit()
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
