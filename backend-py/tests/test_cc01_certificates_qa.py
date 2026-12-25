"""QA suite for CC01: Xác nhận hoàn thành khóa học và chứng chỉ (Quy tắc 07 & T18).

Covers:
  1. RBAC & Anti-IDOR (anon -> 401 on protected routes, public GET /certificates/verify works without auth;
     teacher -> 403; student blocked on eligibility/issue/revoke & foreign studentId -> 403)
  2. Strict Rule 07 & T18 blocking scenarios:
     - Student missing required final_score (midterm ok, attendance ok) -> blocked 409 CERTIFICATE_NOT_ELIGIBLE
     - Student below min_attendance_percent (50% < 80%, grades ok) -> blocked 409 CERTIFICATE_NOT_ELIGIBLE
     - Student below passing_score (5.2 < 6.5, attendance ok) -> blocked 409 CERTIFICATE_NOT_ELIGIBLE
     - Student with 0 marked attendance sessions -> blocked 409 CERTIFICATE_NOT_ELIGIBLE
  3. Rule 07 Cancelled-Session Exclusion:
     - Class has 2 completed sessions + 2 cancelled sessions; student attended 2/2 completed sessions ->
       attendanceRate = 100.0% (cancelled sessions excluded!) and passes eligibility!
  4. Issuance & Duplicate Prevention:
     - Eligible student issued certificate (201, unique CERT-YYYY-..., gradeClassification='Giỏi')
     - Duplicate issue attempt -> 409 CERTIFICATE_ALREADY_ISSUED
     - Student GET /certificates returns strictly own certificate
  5. Public Verification & Admin-Only Revocation:
     - Anonymous GET /certificates/verify?code=... -> 200 valid=True (zero phone/email PII leaked!)
     - Staff attempting POST /certificates/{id}/revoke -> 403 FORBIDDEN (Admin only!)
     - Admin revokes with reason -> 200 status='revoked'; double revoke -> 409 CERTIFICATE_ALREADY_REVOKED
     - Anonymous GET /certificates/verify?code=... after revoke -> 200 valid=False, status='revoked', revokeReason shown
     - Unknown code -> 404 CERTIFICATE_NOT_FOUND
  6. Audit logs verification (ISSUE_CERTIFICATE & REVOKE_CERTIFICATE)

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
from app.db import execute_stmt, query_one, query_scalar  # noqa: E402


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


def _make_student(t: ScheduleQA, suffix: str) -> tuple[int, int, str]:
    uid, _ = execute_stmt(
        t.conn,
        """INSERT INTO users (email, password_hash, full_name, role, is_active, account_status)
           VALUES (%s, %s, %s, 'student', 1, 'active')""",
        (
            f"cc01.{suffix.lower()}@example.com",
            hash_user_password("Strong@1234"),
            f"CC01 Student {suffix}",
        ),
    )
    sid, _ = execute_stmt(
        t.conn,
        """INSERT INTO students (user_id, student_code, full_name, phone, email, status)
           VALUES (%s, %s, %s, %s, %s, 'active')""",
        (
            uid,
            f"HV-C1{suffix}",
            f"CC01 Student {suffix}",
            f"0918{secrets.randbelow(899999) + 100000}",
            f"cc01.{suffix.lower()}@example.com",
        ),
    )
    u_row = query_one(
        t.conn, "SELECT id, email, role, session_version FROM users WHERE id = %s", (uid,)
    )
    assert u_row is not None
    return uid, sid, issue_access_token(u_row)


def main() -> int:
    t = ScheduleQA("test_cc01_certificates_qa.py")
    tag = secrets.token_hex(3).upper()

    created_class_ids: list[int] = []
    created_course_ids: list[int] = []
    created_schedule_ids: list[int] = []
    created_student_ids: list[int] = []
    created_user_ids: list[int] = []

    try:
        # Course with strict Rule 07 thresholds: min_attendance=80%, passing_score=6.5, weights 40/60
        course_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label,
                duration_weeks, sessions_count, original_fee, promo_fee, enrollment_status,
                thumbnail_url, min_attendance_percent, passing_score, midterm_weight, final_weight)
               VALUES (%s, 'IELTS', %s, 'CC01 QA Course', 'Trung cấp (B1-B2)',
                       12, 24, 6000000, 5200000, 'open', '/images/cc01.jpg', 80, 6.50, 40, 60)""",
            (f"CC01-{tag}", f"IELTS Cert QA {tag}"),
        )
        created_course_ids.append(course_id)

        cls_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, start_date, max_students, status)
               VALUES (%s, %s, %s, 'CS1', 'P.701', '2026-01-01', 20, 'completed')""",
            (course_id, t.teacher_id, f"C1CLS-{tag}"),
        )
        created_class_ids.append(cls_id)

        # 4 past sessions: 2 completed + 2 cancelled (cancelled MUST be excluded per Rule 07!)
        sch_ids: list[int] = []
        for idx, (dt, st) in enumerate(
            [
                ("2026-02-01", "completed"),
                ("2026-02-03", "completed"),
                ("2026-02-05", "cancelled"),
                ("2026-02-07", "cancelled"),
            ],
            start=1,
        ):
            sid, _ = execute_stmt(
                t.conn,
                """INSERT INTO schedules
                   (class_id, schedule_type, schedule_code, title, event_date, time_slot,
                    start_at, end_at, location, session_status, summary)
                   VALUES (%s, 'class_session', %s, %s, %s, '18:30 - 20:30',
                           %s, %s, 'P.701', %s, 'CC01 QA')""",
                (
                    cls_id,
                    f"SC1-{idx}-{tag}",
                    f"Session {idx}",
                    dt,
                    f"{dt} 18:30:00",
                    f"{dt} 20:30:00",
                    st,
                ),
            )
            sch_ids.append(sid)
            created_schedule_ids.append(sid)

        # Create 5 students covering all eligibility edge cases:
        # S1: ELIGIBLE (attended 2/2 completed sessions = 100%, mid=8.0, fin=8.5 -> overall=8.30 Giỏi)
        # S2: MISSING REQUIRED FINAL GRADE (attended 2/2 = 100%, mid=9.0, fin=NULL -> BLOCKED!)
        # S3: LOW ATTENDANCE (attended 1/2 = 50% < 80%, mid=8.0, fin=8.0 -> BLOCKED!)
        # S4: LOW SCORE (attended 2/2 = 100%, mid=5.0, fin=5.5 -> overall=5.30 < 6.5 -> BLOCKED!)
        # S5: ZERO MARKED ATTENDANCE (0 marked sessions, mid=9.0, fin=9.0 -> BLOCKED!)
        students_meta = []
        for code in ("PASS", "NOGD", "LOWA", "LOWS", "NOAT"):
            uid, sid, tok = _make_student(t, f"{code}{tag}")
            created_user_ids.append(uid)
            created_student_ids.append(sid)
            enr_id, _ = execute_stmt(
                t.conn,
                "INSERT INTO enrollments (student_id, class_id, status, enrolled_at) VALUES (%s, %s, 'confirmed', '2026-01-01 08:00:00')",
                (sid, cls_id),
            )
            students_meta.append((code, uid, sid, tok, enr_id))

        by_code = {m[0]: m for m in students_meta}

        # Attendance records (on the 2 completed sessions sch_ids[0], sch_ids[1])
        # S1 PASS: present, late -> 2/2 = 100%
        execute_stmt(
            t.conn,
            "INSERT INTO attendance (class_id, schedule_id, student_id, session_date, status, marked_by_role) VALUES (%s, %s, %s, '2026-02-01', 'present', 'teacher')",
            (cls_id, sch_ids[0], by_code["PASS"][2]),
        )
        execute_stmt(
            t.conn,
            "INSERT INTO attendance (class_id, schedule_id, student_id, session_date, status, marked_by_role) VALUES (%s, %s, %s, '2026-02-03', 'late', 'teacher')",
            (cls_id, sch_ids[1], by_code["PASS"][2]),
        )
        # S2 NOGD: 2/2 present
        for sc, dt in [(sch_ids[0], "2026-02-01"), (sch_ids[1], "2026-02-03")]:
            execute_stmt(
                t.conn,
                "INSERT INTO attendance (class_id, schedule_id, student_id, session_date, status, marked_by_role) VALUES (%s, %s, %s, %s, 'present', 'teacher')",
                (cls_id, sc, by_code["NOGD"][2], dt),
            )
        # S3 LOWA: 1 present, 1 absent_unexcused -> 50% < 80%
        execute_stmt(
            t.conn,
            "INSERT INTO attendance (class_id, schedule_id, student_id, session_date, status, marked_by_role) VALUES (%s, %s, %s, '2026-02-01', 'present', 'teacher')",
            (cls_id, sch_ids[0], by_code["LOWA"][2]),
        )
        execute_stmt(
            t.conn,
            "INSERT INTO attendance (class_id, schedule_id, student_id, session_date, status, marked_by_role) VALUES (%s, %s, %s, '2026-02-03', 'absent_unexcused', 'teacher')",
            (cls_id, sch_ids[1], by_code["LOWA"][2]),
        )
        # S4 LOWS: 2/2 present
        for sc, dt in [(sch_ids[0], "2026-02-01"), (sch_ids[1], "2026-02-03")]:
            execute_stmt(
                t.conn,
                "INSERT INTO attendance (class_id, schedule_id, student_id, session_date, status, marked_by_role) VALUES (%s, %s, %s, %s, 'present', 'teacher')",
                (cls_id, sc, by_code["LOWS"][2], dt),
            )
        # S5 NOAT: 0 attendance rows!

        # Grades
        execute_stmt(
            t.conn,
            "INSERT INTO grades (enrollment_id, midterm_score, final_score, overall_score, result_label) VALUES (%s, 8.0, 8.5, 8.3, 'Đạt')",
            (by_code["PASS"][4],),
        )
        execute_stmt(
            t.conn,
            "INSERT INTO grades (enrollment_id, midterm_score, final_score, overall_score, result_label) VALUES (%s, 9.0, NULL, NULL, NULL)",
            (by_code["NOGD"][4],),
        )
        execute_stmt(
            t.conn,
            "INSERT INTO grades (enrollment_id, midterm_score, final_score, overall_score, result_label) VALUES (%s, 8.0, 8.0, 8.0, 'Đạt')",
            (by_code["LOWA"][4],),
        )
        execute_stmt(
            t.conn,
            "INSERT INTO grades (enrollment_id, midterm_score, final_score, overall_score, result_label) VALUES (%s, 5.0, 5.5, 5.3, 'Chưa đạt')",
            (by_code["LOWS"][4],),
        )
        execute_stmt(
            t.conn,
            "INSERT INTO grades (enrollment_id, midterm_score, final_score, overall_score, result_label) VALUES (%s, 9.0, 9.0, 9.0, 'Đạt')",
            (by_code["NOAT"][4],),
        )
        t.conn.commit()

        # ── 1. RBAC & Anti-IDOR ───────────────────────────────────────────────────
        call_api(t, None, "GET", "/certificates", 401)
        call_api(t, None, "GET", f"/certificates/eligibility?classId={cls_id}", 401)
        call_api(t, "teacher", "GET", "/certificates", 403)
        call_api(t, "teacher", "POST", "/certificates", 403, {"enrollmentId": by_code["PASS"][4]})
        call_api(t, by_code["PASS"][3], "GET", f"/certificates/eligibility?classId={cls_id}", 403, is_raw_token=True)
        call_api(t, by_code["PASS"][3], "POST", "/certificates", 403, {"enrollmentId": by_code["PASS"][4]}, is_raw_token=True)
        call_api(
            t,
            by_code["PASS"][3],
            "GET",
            f"/certificates?studentId={by_code['NOGD'][2]}",
            403,
            expected_code="FORBIDDEN",
            is_raw_token=True,
        )

        # ── 2. Eligibility Check (Rule 07 Cancelled Excluded + All 4 Blocking Cases) ─
        elig = call_api(t, "staff", "GET", f"/certificates/eligibility?classId={cls_id}", 200)
        elig_map = {int(i["enrollmentId"]): i for i in elig.get("items", [])}
        pass_ev = elig_map[by_code["PASS"][4]]
        t.assert_true(
            pass_ev["eligible"] is True
            and pass_ev["attendanceRate"] == 100.0
            and pass_ev["excludedCancelledSessions"] == 2
            and pass_ev["overallScore"] == 8.3
            and pass_ev["gradeClassification"] == "Giỏi"
            and elig["summary"]["eligible"] == 1
            and elig["summary"]["ineligible"] == 4,
            f"Rule 07 eligibility: PASS has 100% attendance (2 cancelled excluded), overall=8.3 Giỏi; 4 others blocked (got summary={elig.get('summary')})",
        )

        # T18: All 4 ineligible students MUST be blocked 409 CERTIFICATE_NOT_ELIGIBLE!
        for code_key in ("NOGD", "LOWA", "LOWS", "NOAT"):
            call_api(
                t,
                "staff",
                "POST",
                "/certificates",
                409,
                {"enrollmentId": by_code[code_key][4]},
                "CERTIFICATE_NOT_ELIGIBLE",
            )

        # ── 3. Issue Certificate for Eligible Student + Duplicate Block ───────────
        issued = call_api(
            t,
            "staff",
            "POST",
            "/certificates",
            201,
            {"enrollmentId": by_code["PASS"][4], "notes": "Hoàn thành xuất sắc"},
        )
        cert_id = int(issued["id"])
        cert_code = str(issued["certificateCode"])
        t.assert_true(
            cert_code.startswith("CERT-")
            and issued.get("status") == "issued"
            and issued.get("overallScore") == 8.3
            and issued.get("attendanceRate") == 100.0
            and issued.get("gradeClassification") == "Giỏi",
            f"Certificate issued cleanly: {cert_code} ({issued.get('gradeClassification')})",
        )

        # Duplicate issuance blocked 409 CERTIFICATE_ALREADY_ISSUED
        call_api(
            t,
            "staff",
            "POST",
            "/certificates",
            409,
            {"enrollmentId": by_code["PASS"][4]},
            "CERTIFICATE_ALREADY_ISSUED",
        )

        # Student sees strictly own certificate
        own_certs = call_api(t, by_code["PASS"][3], "GET", "/certificates", 200, is_raw_token=True)
        t.assert_true(
            len(own_certs.get("items", [])) == 1 and own_certs["items"][0]["certificateCode"] == cert_code,
            "Student PASS GET /certificates returns strictly own certificate",
        )

        # ── 4. Public Verification (No Auth, Zero Private PII) & Admin-Only Revoke ─
        ver_ok = call_api(t, None, "GET", f"/certificates/verify?code={cert_code}", 200)
        t.assert_true(
            ver_ok.get("valid") is True
            and ver_ok.get("certificateCode") == cert_code
            and "phone" not in ver_ok
            and "email" not in ver_ok,
            "Public GET /certificates/verify confirms valid certificate without exposing private phone/email",
        )
        call_api(t, None, "GET", "/certificates/verify?code=CERT-DOES-NOT-EXIST", 404, expected_code="CERTIFICATE_NOT_FOUND")

        # Staff cannot revoke (Admin only!)
        call_api(
            t,
            "staff",
            "POST",
            f"/certificates/{cert_id}/revoke",
            403,
            {"reason": "Staff forbidden"},
        )
        # Admin revoke without reason -> 400
        call_api(
            t,
            "admin",
            "POST",
            f"/certificates/{cert_id}/revoke",
            400,
            {"reason": ""},
            "VALIDATION_ERROR",
        )
        # Admin revokes cleanly
        revoked = call_api(
            t,
            "admin",
            "POST",
            f"/certificates/{cert_id}/revoke",
            200,
            {"reason": "Phát hiện sai sót bảng điểm cuối kỳ"},
        )
        t.assert_true(
            revoked.get("status") == "revoked" and revoked.get("revokeReason") is not None,
            "Admin revokes certificate cleanly",
        )
        # Double revoke -> 409
        call_api(
            t,
            "admin",
            "POST",
            f"/certificates/{cert_id}/revoke",
            409,
            {"reason": "Repeat"},
            "CERTIFICATE_ALREADY_REVOKED",
        )
        # Public verify after revoke reports valid=False + revokeReason
        ver_rev = call_api(t, None, "GET", f"/certificates/verify?code={cert_code}", 200)
        t.assert_true(
            ver_rev.get("valid") is False
            and ver_rev.get("status") == "revoked"
            and "sai sót" in str(ver_rev.get("revokeReason") or ""),
            "Public verification immediately reflects revoked status and reason",
        )

        # Audit logs check
        t.conn.commit()
        audit_cnt = int(
            query_scalar(
                t.conn,
                """SELECT COUNT(DISTINCT action) FROM audit_logs
                   WHERE target_table = 'certificates'
                     AND action IN ('ISSUE_CERTIFICATE', 'REVOKE_CERTIFICATE')""",
            )
            or 0
        )
        t.assert_true(
            audit_cnt == 2,
            f"Both ISSUE_CERTIFICATE and REVOKE_CERTIFICATE recorded in audit_logs (cnt={audit_cnt})",
        )
    finally:
        if created_student_ids:
            execute_stmt(
                t.conn, "DELETE FROM certificates WHERE student_id IN %s", (tuple(created_student_ids),)
            )
            execute_stmt(
                t.conn, "DELETE FROM attendance WHERE student_id IN %s", (tuple(created_student_ids),)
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
            execute_stmt(
                t.conn, "DELETE FROM schedules WHERE id IN %s", (tuple(created_schedule_ids),)
            )
        if created_class_ids:
            execute_stmt(
                t.conn, "DELETE FROM classes WHERE id IN %s", (tuple(created_class_ids),)
            )
        if created_course_ids:
            execute_stmt(
                t.conn, "DELETE FROM courses WHERE id IN %s", (tuple(created_course_ids),)
            )
        if created_student_ids:
            execute_stmt(
                t.conn, "DELETE FROM students WHERE id IN %s", (tuple(created_student_ids),)
            )
        if created_user_ids:
            execute_stmt(
                t.conn, "DELETE FROM users WHERE id IN %s", (tuple(created_user_ids),)
            )
        execute_stmt(t.conn, "DELETE FROM audit_logs WHERE target_table = 'certificates'")
        t.conn.commit()
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
