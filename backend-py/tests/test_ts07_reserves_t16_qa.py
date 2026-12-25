"""QA suite for TS07 (Quay lại sau bảo lưu) & T16 (Kiểm thử học lại và xử lý số dư).

Covers Rule 05 & Rule 06 end-to-end:
  1. RBAC & Anti-IDOR (anon -> 401; teacher -> 403; student read-only own reserves, blocked on create/preview/return)
  2. Multi-course isolation (Rule 05 exact scenario): Student enrolled in Course 1 & Course 2 reserves Course 1 ->
     Course 2 remains 100% untouched (status, invoice, seat count unchanged)
  3. T16 Expiry enforcement: expired reserve flagged isExpired=True, blocked 409 RESERVE_EXPIRED on return
  4. Return pre-checks: same class (400), closed class (400), full class (409 CLASS_FULL),
     LH04 schedule conflict with untouched Course 2 (409)
  5. Successful return: applies preserved_balance once, creates PT-RET-xxxxxx invoice with amount_due=additionalDue
     and amount_paid=0 (Rule 06: global cash revenue SUM(amount_paid) & tuition_payments unchanged, delta=0!)
  6. T16 One-time credit enforcement:
     - Replaying POST /reserves/{id}/return blocked 409 RESERVE_CREDIT_ALREADY_USED
     - Re-reserving the returned enrollment with 0 new cash paid yields preservedBalance=0 (reserve balance cannot be re-transferred!)
  7. Audit logs verification (CREATE_ENROLLMENT_RESERVE & RETURN_FROM_RESERVE)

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
            f"ts07.{suffix.lower()}@example.com",
            hash_user_password("Strong@1234"),
            f"TS07 Student {suffix}",
        ),
    )
    sid, _ = execute_stmt(
        t.conn,
        """INSERT INTO students (user_id, student_code, full_name, phone, email, status)
           VALUES (%s, %s, %s, %s, %s, 'active')""",
        (
            uid,
            f"HV-T7{suffix}",
            f"TS07 Student {suffix}",
            f"0917{secrets.randbelow(899999) + 100000}",
            f"ts07.{suffix.lower()}@example.com",
        ),
    )
    u_row = query_one(
        t.conn, "SELECT id, email, role, session_version FROM users WHERE id = %s", (uid,)
    )
    assert u_row is not None
    return uid, sid, issue_access_token(u_row)


def main() -> int:
    t = ScheduleQA("test_ts07_reserves_t16_qa.py")
    tag = secrets.token_hex(3).upper()

    created_class_ids: list[int] = []
    created_course_ids: list[int] = []
    created_schedule_ids: list[int] = []
    created_student_ids: list[int] = []
    created_user_ids: list[int] = []

    try:
        # 2 courses: C1 (IELTS 5M), C2 (TOEIC 4M - concurrent unaffected course)
        c1_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label,
                duration_weeks, sessions_count, original_fee, promo_fee, enrollment_status, thumbnail_url)
               VALUES (%s, 'IELTS', %s, 'TS07 Course 1', 'Trung cấp', 12, 24, 5800000, 5000000, 'open', '/images/r1.jpg')""",
            (f"T7C1-{tag}", f"TS07 IELTS {tag}"),
        )
        c2_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label,
                duration_weeks, sessions_count, original_fee, promo_fee, enrollment_status, thumbnail_url)
               VALUES (%s, 'TOEIC', %s, 'TS07 Course 2', 'Cơ bản', 8, 16, 4500000, 4000000, 'open', '/images/r2.jpg')""",
            (f"T7C2-{tag}", f"TS07 TOEIC {tag}"),
        )
        created_course_ids.extend([c1_id, c2_id])

        uid_s1, sid_s1, tok_s1 = _make_student(t, f"A{tag}")
        uid_s2, sid_s2, tok_s2 = _make_student(t, f"B{tag}")
        created_user_ids.extend([uid_s1, uid_s2])
        created_student_ids.extend([sid_s1, sid_s2])

        def _mk_class(course_id: int, code: str, fee: int, max_s: int = 15, status: str = "open") -> int:
            cid, _ = execute_stmt(
                t.conn,
                """INSERT INTO classes
                   (course_id, teacher_id, class_code, campus, room, start_date, max_students, tuition_fee, status)
                   VALUES (%s, %s, %s, 'CS1', 'P.601', '2027-06-01', %s, %s, %s)""",
                (course_id, t.teacher_id, code, max_s, fee, status),
            )
            created_class_ids.append(cid)
            return cid

        cls_src = _mk_class(c1_id, f"R7A-{tag}", 5000000)
        cls_concurrent = _mk_class(c2_id, f"R7CC-{tag}", 4000000)
        cls_ret_ok = _mk_class(c1_id, f"R7OK-{tag}", 5200000)
        cls_ret_alt = _mk_class(c1_id, f"R7AL-{tag}", 5200000)
        cls_ret_conflict = _mk_class(c1_id, f"R7CF-{tag}", 5200000)
        cls_ret_full = _mk_class(c1_id, f"R7FL-{tag}", 5200000, max_s=1)
        cls_ret_closed = _mk_class(c1_id, f"R7CL-{tag}", 5200000, status="completed")

        # Concurrent Course 2 session on 2027-06-10 18:30-20:30 overlaps cls_ret_conflict!
        for cid, scode, start, end in [
            (cls_concurrent, f"SR7CC-{tag}", "2027-06-10 18:30:00", "2027-06-10 20:30:00"),
            (cls_ret_conflict, f"SR7CF-{tag}", "2027-06-10 19:00:00", "2027-06-10 21:00:00"),
        ]:
            sch_id, _ = execute_stmt(
                t.conn,
                """INSERT INTO schedules
                   (class_id, schedule_type, schedule_code, title, event_date, time_slot,
                    start_at, end_at, location, session_status, summary)
                   VALUES (%s, 'class_session', %s, 'TS07 Session', '2027-06-10', '18:30 - 20:30',
                           %s, %s, 'P.601', 'scheduled', 'QA')""",
                (cid, scode, start, end),
            )
            created_schedule_ids.append(sch_id)

        # Student S1 takes Course 1 (cls_src, paid 3.5M) AND Course 2 (cls_concurrent, paid 4.0M)
        enr_s1_c1, _ = execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status, quoted_fee) VALUES (%s, %s, 'confirmed', 5000000)",
            (sid_s1, cls_src),
        )
        inv_s1_c1, _ = execute_stmt(
            t.conn,
            """INSERT INTO tuition_invoices
               (enrollment_id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status, due_date, paid_at)
               VALUES (%s, %s, 5000000, 3500000, 0, 'partial', '2027-06-15', NOW())""",
            (enr_s1_c1, f"PT-R7A-{tag}"),
        )
        execute_stmt(
            t.conn,
            """INSERT INTO tuition_payments
               (invoice_id, entry_type, amount, payment_method, disbursement_status, reference_code, note)
               VALUES (%s, 'payment', 3500000, 'bank_transfer', 'recorded', %s, 'TS07 initial 3.5M')""",
            (inv_s1_c1, f"PAY-R7A-{tag}"),
        )

        enr_s1_c2, _ = execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status, quoted_fee) VALUES (%s, %s, 'confirmed', 4000000)",
            (sid_s1, cls_concurrent),
        )
        inv_s1_c2, _ = execute_stmt(
            t.conn,
            """INSERT INTO tuition_invoices
               (enrollment_id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status, due_date, paid_at)
               VALUES (%s, %s, 4000000, 4000000, 0, 'paid', '2027-06-15', NOW())""",
            (enr_s1_c2, f"PT-R7C-{tag}"),
        )

        # Student S2 occupies cls_ret_full AND has an enrollment for expired-reserve test
        execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status, quoted_fee) VALUES (%s, %s, 'confirmed', 5200000)",
            (sid_s2, cls_ret_full),
        )
        enr_s2_exp, _ = execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status, quoted_fee) VALUES (%s, %s, 'confirmed', 5000000)",
            (sid_s2, cls_src),
        )
        execute_stmt(
            t.conn,
            """INSERT INTO tuition_invoices
               (enrollment_id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status, due_date, paid_at)
               VALUES (%s, %s, 5000000, 2000000, 0, 'partial', '2027-06-15', NOW())""",
            (enr_s2_exp, f"PT-R7E-{tag}"),
        )
        t.conn.commit()

        # ── 1. RBAC & Anti-IDOR ───────────────────────────────────────────────────
        call_api(t, None, "GET", "/reserves", 401)
        call_api(t, "teacher", "GET", "/reserves", 403)
        call_api(
            t,
            "teacher",
            "POST",
            "/reserves",
            403,
            {"enrollmentId": enr_s1_c1, "reason": "Teacher forbidden"},
        )
        call_api(
            t,
            tok_s1,
            "POST",
            "/reserves",
            403,
            {"enrollmentId": enr_s1_c1, "reason": "Student forbidden"},
            is_raw_token=True,
        )
        call_api(
            t,
            tok_s1,
            "GET",
            f"/reserves?studentId={sid_s2}",
            403,
            expected_code="FORBIDDEN",
            is_raw_token=True,
        )

        # ── 2. Rule 05 Multi-Course Isolation: Reserve Course 1 Only ──────────────
        res1 = call_api(
            t,
            "staff",
            "POST",
            "/reserves",
            201,
            {
                "enrollmentId": enr_s1_c1,
                "expiresAt": "2027-12-31",
                "reason": "Tạm nghỉ công tác 3 tháng (Course 1)",
            },
        )
        res1_id = int(res1["id"])
        t.assert_true(
            res1.get("preservedBalance") == 3500000
            and res1.get("creditConsumed") is False
            and res1.get("canReturn") is True
            and res1.get("effectiveStatus") == "active",
            f"Reserve #1 created with preservedBalance=3.5M, creditConsumed=False, canReturn=True (got {res1})",
        )

        # Verify Course 2 (cls_concurrent) is 100% UNTOUCHED!
        t.conn.commit()
        c2_enr_status = query_scalar(t.conn, "SELECT status FROM enrollments WHERE id = %s", (enr_s1_c2,))
        c2_inv = query_one(
            t.conn, "SELECT amount_due, amount_paid, payment_status FROM tuition_invoices WHERE id = %s", (inv_s1_c2,)
        )
        c1_enr_status = query_scalar(t.conn, "SELECT status FROM enrollments WHERE id = %s", (enr_s1_c1,))
        t.assert_true(
            c1_enr_status == "reserved"
            and c2_enr_status == "confirmed"
            and c2_inv == {"amount_due": 4000000, "amount_paid": 4000000, "payment_status": "paid"},
            "Rule 05 isolation: Course 1 is reserved while Course 2 enrollment & invoice remain 100% untouched",
        )

        # Double-reserve same enrollment blocked
        call_api(
            t,
            "staff",
            "POST",
            "/reserves",
            409,
            {"enrollmentId": enr_s1_c1, "reason": "Double reserve"},
            "ENROLLMENT_NOT_RESERVABLE",
        )

        # ── 3. T16 Expiry Enforcement (409 RESERVE_EXPIRED) ───────────────────────
        res_exp = call_api(
            t,
            "staff",
            "POST",
            "/reserves",
            201,
            {
                "enrollmentId": enr_s2_exp,
                "expiresAt": "2020-01-01",
                "reason": "Expired reserve T16 fixture",
            },
        )
        res_exp_id = int(res_exp["id"])
        t.assert_true(
            res_exp.get("isExpired") is True
            and res_exp.get("effectiveStatus") == "expired"
            and res_exp.get("canReturn") is False,
            "T16: past expiresAt reserve immediately flagged isExpired=True, canReturn=False",
        )
        prev_exp = call_api(
            t,
            "staff",
            "GET",
            f"/reserves/{res_exp_id}/return-preview?targetClassId={cls_ret_ok}",
            200,
        )
        t.assert_true(
            prev_exp.get("canReturn") is False and prev_exp.get("isExpired") is True,
            "T16 return preview blocks expired reserve",
        )
        call_api(
            t,
            "staff",
            "POST",
            f"/reserves/{res_exp_id}/return",
            409,
            {"targetClassId": cls_ret_ok, "note": "Should block expired"},
            "RESERVE_EXPIRED",
        )

        # ── 4. Return Pre-Checks (RBAC, Same Class, Closed, Full, LH04 Conflict) ──
        call_api(
            t,
            tok_s1,
            "POST",
            f"/reserves/{res1_id}/return",
            403,
            {"targetClassId": cls_ret_ok},
            is_raw_token=True,
        )
        call_api(
            t,
            "staff",
            "POST",
            f"/reserves/{res1_id}/return",
            400,
            {"targetClassId": cls_src},
            "SAME_CLASS_RETURN",
        )
        call_api(
            t,
            "staff",
            "POST",
            f"/reserves/{res1_id}/return",
            400,
            {"targetClassId": cls_ret_closed},
            "CLASS_NOT_OPEN",
        )
        call_api(
            t,
            "staff",
            "POST",
            f"/reserves/{res1_id}/return",
            409,
            {"targetClassId": cls_ret_full},
            "CLASS_FULL",
        )
        # Rule 04 / LH04 conflict against S1's untouched Course 2 (2027-06-10 18:30-20:30)!
        call_api(
            t,
            "staff",
            "POST",
            f"/reserves/{res1_id}/return",
            409,
            {"targetClassId": cls_ret_conflict},
        )

        # ── 5. TS07 Successful Return + Rule 06 Zero Fake Cash Revenue ────────────
        prev_ok = call_api(
            t,
            "staff",
            "GET",
            f"/reserves/{res1_id}/return-preview?targetClassId={cls_ret_ok}",
            200,
        )
        t.assert_true(
            prev_ok.get("canReturn") is True
            and prev_ok.get("targetFee") == 5200000
            and prev_ok.get("preservedBalance") == 3500000
            and prev_ok.get("creditApplied") == 3500000
            and prev_ok.get("additionalDue") == 1700000
            and prev_ok.get("excessCredit") == 0,
            f"Return preview computes exact creditApplied=3.5M & additionalDue=1.7M (got {prev_ok})",
        )

        t.conn.commit()
        total_paid_before = int(
            query_scalar(t.conn, "SELECT COALESCE(SUM(amount_paid), 0) FROM tuition_invoices") or 0
        )
        pay_rows_before = int(
            query_scalar(t.conn, "SELECT COUNT(*) FROM tuition_payments WHERE entry_type = 'payment'") or 0
        )

        ret_res = call_api(
            t,
            "staff",
            "POST",
            f"/reserves/{res1_id}/return",
            201,
            {"targetClassId": cls_ret_ok, "note": "Quay lại học đợt mới"},
        )
        ret_enr_id = int(ret_res["returnedEnrollmentId"])
        ret_inv_id = int(ret_res["returnedInvoiceId"])
        t.assert_true(
            ret_res.get("creditApplied") == 3500000
            and ret_res.get("additionalDue") == 1700000
            and str(ret_res.get("returnedInvoiceCode") or "").startswith("PT-RET-")
            and ret_res.get("reserve", {}).get("status") == "returned"
            and ret_res.get("reserve", {}).get("creditConsumed") is True,
            "Return succeeds, marks reserve returned with creditConsumed=True, creates PT-RET invoice for 1.7M",
        )

        t.conn.commit()
        total_paid_after = int(
            query_scalar(t.conn, "SELECT COALESCE(SUM(amount_paid), 0) FROM tuition_invoices") or 0
        )
        pay_rows_after = int(
            query_scalar(t.conn, "SELECT COUNT(*) FROM tuition_payments WHERE entry_type = 'payment'") or 0
        )
        ret_inv_row = query_one(
            t.conn,
            "SELECT amount_due, amount_paid, payment_status FROM tuition_invoices WHERE id = %s",
            (ret_inv_id,),
        )
        c2_enr_after = query_scalar(t.conn, "SELECT status FROM enrollments WHERE id = %s", (enr_s1_c2,))
        t.assert_true(
            total_paid_after == total_paid_before
            and pay_rows_after == pay_rows_before
            and ret_inv_row == {"amount_due": 1700000, "amount_paid": 0, "payment_status": "unpaid"}
            and c2_enr_after == "confirmed",
            f"Rule 05 & Rule 06: global cash revenue unchanged ({total_paid_before}=={total_paid_after}), PT-RET amount_paid=0, Course 2 still confirmed",
        )

        # ── 6. T16 One-Time Credit Enforcement (Replay + Anti-Double-Dip Re-Reserve) ─
        # Test A: Replaying POST /reserves/{res1_id}/return blocked 409 RESERVE_CREDIT_ALREADY_USED
        call_api(
            t,
            "staff",
            "POST",
            f"/reserves/{res1_id}/return",
            409,
            {"targetClassId": cls_ret_alt, "note": "Double use attempt"},
            "RESERVE_CREDIT_ALREADY_USED",
        )

        # Test B: Re-reserving the returned enrollment (with 0 new cash paid) yields preservedBalance == 0!
        # Proves reserve credit was consumed strictly ONCE and cannot be bounced/transferred a second time!
        res_second = call_api(
            t,
            "staff",
            "POST",
            "/reserves",
            201,
            {
                "enrollmentId": ret_enr_id,
                "expiresAt": "2027-12-31",
                "reason": "T16 re-reserve anti-double-dip check",
            },
        )
        t.assert_true(
            res_second.get("preservedBalance") == 0,
            f"T16 Rule 05 anti-double-dip: re-reserving returned enrollment with 0 new cash carries preservedBalance=0 (got {res_second.get('preservedBalance')})",
        )

        # Student S1 lists own reserves (sees own 2 reserves, never S2's expired reserve!)
        s1_list = call_api(t, tok_s1, "GET", "/reserves", 200, is_raw_token=True)
        t.assert_true(
            len(s1_list.get("items", [])) == 2
            and all(int(r["studentId"]) == sid_s1 for r in s1_list["items"]),
            "Student S1 GET /reserves returns strictly own 2 reserve records",
        )

        # Audit logs check
        t.conn.commit()
        audit_cnt = int(
            query_scalar(
                t.conn,
                """SELECT COUNT(DISTINCT action) FROM audit_logs
                   WHERE target_table = 'enrollment_reserves'
                     AND action IN ('CREATE_ENROLLMENT_RESERVE', 'RETURN_FROM_RESERVE')""",
            )
            or 0
        )
        t.assert_true(
            audit_cnt == 2,
            f"Both CREATE_ENROLLMENT_RESERVE and RETURN_FROM_RESERVE recorded in audit_logs (cnt={audit_cnt})",
        )
    finally:
        if created_student_ids:
            execute_stmt(
                t.conn,
                "DELETE FROM enrollment_reserves WHERE student_id IN %s",
                (tuple(created_student_ids),),
            )
            execute_stmt(
                t.conn,
                """DELETE tp FROM tuition_payments tp
                   JOIN tuition_invoices ti ON ti.id = tp.invoice_id
                   JOIN enrollments e ON e.id = ti.enrollment_id
                   WHERE e.student_id IN %s""",
                (tuple(created_student_ids),),
            )
            execute_stmt(
                t.conn,
                """DELETE ti FROM tuition_invoices ti
                   JOIN enrollments e ON e.id = ti.enrollment_id
                   WHERE e.student_id IN %s""",
                (tuple(created_student_ids),),
            )
            execute_stmt(
                t.conn,
                "DELETE FROM enrollments WHERE student_id IN %s",
                (tuple(created_student_ids),),
            )
        if created_schedule_ids:
            execute_stmt(
                t.conn,
                "DELETE FROM schedules WHERE id IN %s",
                (tuple(created_schedule_ids),),
            )
        if created_class_ids:
            execute_stmt(
                t.conn,
                "DELETE FROM classes WHERE id IN %s",
                (tuple(created_class_ids),),
            )
        if created_course_ids:
            execute_stmt(
                t.conn,
                "DELETE FROM courses WHERE id IN %s",
                (tuple(created_course_ids),),
            )
        if created_student_ids:
            execute_stmt(
                t.conn,
                "DELETE FROM students WHERE id IN %s",
                (tuple(created_student_ids),),
            )
        if created_user_ids:
            execute_stmt(
                t.conn,
                "DELETE FROM users WHERE id IN %s",
                (tuple(created_user_ids),),
            )
        execute_stmt(t.conn, "DELETE FROM audit_logs WHERE target_table = 'enrollment_reserves'")
        t.conn.commit()
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
