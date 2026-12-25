"""QA suite for TS05: Chuyển lớp và xử lý chênh lệch học phí (Quy tắc 02, 04, 06, 08).

Covers:
  1. RBAC & Anti-IDOR (anon -> 401; teacher -> 403; student blocked on POST/preview/eligible & foreign GET)
  2. Validation & Guardrails (missing reason -> 400; same class -> 400; closed class -> 400;
     full target class -> 409 CLASS_FULL; cross-course duplicate -> 409 ALREADY_ENROLLED_IN_COURSE)
  3. Same-shift transfer allowed (old class released before LH04 check) while concurrent-class conflict blocked 409
  4. Rule 06 Case 1 (Higher fee -> additional_due): dual seat update, old enrollment preserved as 'transferred',
     old attendance preserved, old invoice unpaid balance closed, target invoice created for exact delta with
     amount_paid=0, and system total cash revenue SUM(amount_paid) & tuition_payments count unchanged (delta=0!)
  5. Rule 06 Case 2 (Chained transfer A->B->C to cheaper class -> credit_excess): accumulates priorCreditIn +
     new cash paid, computes exact excessCredit, supports staff Maker-Checker autoRequestExcessRefund=True,
     blocks Admin autoRequestExcessRefund=True with 403
  6. Pending refund blocks transfer (409 REFUND_PENDING_ON_SOURCE); pending enrollment transfer creates
     pending target enrollment with no_invoice (0 invoices)
  7. Audit log CLASS_TRANSFER verification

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
            f"ts05.{suffix.lower()}@example.com",
            hash_user_password("Strong@1234"),
            f"TS05 Student {suffix}",
        ),
    )
    sid, _ = execute_stmt(
        t.conn,
        """INSERT INTO students (user_id, student_code, full_name, phone, email, status)
           VALUES (%s, %s, %s, %s, %s, 'active')""",
        (
            uid,
            f"HV-T5{suffix}",
            f"TS05 Student {suffix}",
            f"0915{secrets.randbelow(899999) + 100000}",
            f"ts05.{suffix.lower()}@example.com",
        ),
    )
    u_row = query_one(
        t.conn, "SELECT id, email, role, session_version FROM users WHERE id = %s", (uid,)
    )
    assert u_row is not None
    return uid, sid, issue_access_token(u_row)


def main() -> int:
    t = ScheduleQA("test_ts05_class_transfers_qa.py")
    tag = secrets.token_hex(3).upper()

    created_class_ids: list[int] = []
    created_course_ids: list[int] = []
    created_schedule_ids: list[int] = []
    created_student_ids: list[int] = []
    created_user_ids: list[int] = []

    try:
        # 3 courses: C1 (5M), C2 (6.2M), C3 (3.5M) + C4 (concurrent class course)
        c1_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label,
                duration_weeks, sessions_count, original_fee, promo_fee, enrollment_status, thumbnail_url)
               VALUES (%s, 'IELTS', %s, 'TS05 Course 1', 'Cơ bản', 10, 20, 5500000, 5000000, 'open', '/images/c1.jpg')""",
            (f"T5C1-{tag}", f"TS05 Course 1 {tag}"),
        )
        c2_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label,
                duration_weeks, sessions_count, original_fee, promo_fee, enrollment_status, thumbnail_url)
               VALUES (%s, 'IELTS', %s, 'TS05 Course 2', 'Trung cấp', 12, 24, 7000000, 6200000, 'open', '/images/c2.jpg')""",
            (f"T5C2-{tag}", f"TS05 Course 2 {tag}"),
        )
        c3_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label,
                duration_weeks, sessions_count, original_fee, promo_fee, enrollment_status, thumbnail_url)
               VALUES (%s, 'TOEIC', %s, 'TS05 Course 3', 'Cơ bản', 8, 16, 4000000, 3500000, 'open', '/images/c3.jpg')""",
            (f"T5C3-{tag}", f"TS05 Course 3 {tag}"),
        )
        c4_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label,
                duration_weeks, sessions_count, original_fee, promo_fee, enrollment_status, thumbnail_url)
               VALUES (%s, 'Giao tiếp', %s, 'TS05 Concurrent', 'Mọi trình độ', 8, 16, 4200000, 3800000, 'open', '/images/c4.jpg')""",
            (f"T5C4-{tag}", f"TS05 Course 4 {tag}"),
        )
        created_course_ids.extend([c1_id, c2_id, c3_id, c4_id])

        uid_s1, sid_s1, tok_s1 = _make_student(t, f"A{tag}")
        uid_s2, sid_s2, tok_s2 = _make_student(t, f"B{tag}")
        created_user_ids.extend([uid_s1, uid_s2])
        created_student_ids.extend([sid_s1, sid_s2])

        # Classes:
        # cls_a (C1, 5.0M) — source class for S1
        # cls_b (C2, 6.2M) — higher fee target, SAME time slot as cls_a (must succeed!)
        # cls_c (C3, 3.5M) — lower fee target for chained transfer B -> C
        # cls_full (C2, max=1, occupied by S2) — full target -> 409 CLASS_FULL
        # cls_closed (C2, completed) — closed target -> 400 CLASS_NOT_OPEN
        # cls_concurrent (C4) — S1 also takes this concurrently (2027-05-12 18:30-20:30)
        # cls_conflict (C3) — overlaps cls_concurrent on 2027-05-12 -> 409 conflict!
        def _mk_class(course_id: int, code: str, fee: int, max_s: int = 15, status: str = "open") -> int:
            cid, _ = execute_stmt(
                t.conn,
                """INSERT INTO classes
                   (course_id, teacher_id, class_code, campus, room, start_date, max_students, tuition_fee, status)
                   VALUES (%s, %s, %s, 'CS1', 'P.401', '2027-05-01', %s, %s, %s)""",
                (course_id, t.teacher_id, code, max_s, fee, status),
            )
            created_class_ids.append(cid)
            return cid

        cls_a = _mk_class(c1_id, f"T5A-{tag}", 5000000)
        cls_b = _mk_class(c2_id, f"T5B-{tag}", 6200000)
        cls_c = _mk_class(c3_id, f"T5C-{tag}", 3500000)
        cls_full = _mk_class(c2_id, f"T5F-{tag}", 6200000, max_s=1)
        cls_closed = _mk_class(c2_id, f"T5CL-{tag}", 6200000, status="completed")
        cls_concurrent = _mk_class(c4_id, f"T5CC-{tag}", 3800000)
        cls_conflict = _mk_class(c3_id, f"T5CF-{tag}", 3500000)
        cls_c_alt = _mk_class(c3_id, f"T5CA-{tag}", 3500000)

        # Schedules:
        # cls_a & cls_b BOTH on 2027-05-10 18:30-20:30 (same-shift switch test!)
        # cls_concurrent & cls_conflict BOTH on 2027-05-12 18:30-20:30 (other-class conflict test!)
        for cid, scode, dt, start, end in [
            (cls_a, f"S5A-{tag}", "2027-05-10", "2027-05-10 18:30:00", "2027-05-10 20:30:00"),
            (cls_b, f"S5B-{tag}", "2027-05-10", "2027-05-10 18:30:00", "2027-05-10 20:30:00"),
            (cls_concurrent, f"S5CC-{tag}", "2027-05-12", "2027-05-12 18:30:00", "2027-05-12 20:30:00"),
            (cls_conflict, f"S5CF-{tag}", "2027-05-12", "2027-05-12 19:00:00", "2027-05-12 21:00:00"),
        ]:
            sch_id, _ = execute_stmt(
                t.conn,
                """INSERT INTO schedules
                   (class_id, schedule_type, schedule_code, title, event_date, time_slot,
                    start_at, end_at, location, session_status, summary)
                   VALUES (%s, 'class_session', %s, 'TS05 Session', %s, '18:30 - 20:30',
                           %s, %s, 'P.401', 'scheduled', 'QA')""",
                (cid, scode, dt, start, end),
            )
            created_schedule_ids.append(sch_id)

        # Enroll S1 in cls_a (confirmed, fee 5M) + pay 3M cash via real invoice/payment
        enr_a_id, _ = execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status, quoted_fee) VALUES (%s, %s, 'confirmed', 5000000)",
            (sid_s1, cls_a),
        )
        inv_a_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO tuition_invoices
               (enrollment_id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status, due_date, paid_at)
               VALUES (%s, %s, 5000000, 3000000, 0, 'partial', '2027-05-15', NOW())""",
            (enr_a_id, f"PT-T5A-{tag}"),
        )
        execute_stmt(
            t.conn,
            """INSERT INTO tuition_payments
               (invoice_id, entry_type, amount, payment_method, disbursement_status, reference_code, note)
               VALUES (%s, 'payment', 3000000, 'bank_transfer', 'recorded', %s, 'TS05 initial 3M cash')""",
            (inv_a_id, f"PAY-T5A-{tag}"),
        )
        # Historical attendance record on cls_a (must remain intact after transfer!)
        execute_stmt(
            t.conn,
            """INSERT INTO attendance (class_id, schedule_id, student_id, session_date, status, marked_by_role)
               VALUES (%s, %s, %s, '2027-05-10', 'present', 'teacher')""",
            (cls_a, created_schedule_ids[0], sid_s1),
        )

        # Enroll S1 in cls_concurrent (C4) so we can test cross-course dup & conflict
        execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status, quoted_fee) VALUES (%s, %s, 'confirmed', 3800000)",
            (sid_s1, cls_concurrent),
        )

        # Fill cls_full with S2 + create a pending enrollment for S2 in cls_c
        execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status, quoted_fee) VALUES (%s, %s, 'confirmed', 6200000)",
            (sid_s2, cls_full),
        )
        enr_s2_pending, _ = execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status, quoted_fee) VALUES (%s, %s, 'pending', 3500000)",
            (sid_s2, cls_c),
        )
        t.conn.commit()

        # ── 1. RBAC & Anti-IDOR ───────────────────────────────────────────────────
        call_api(t, None, "GET", "/class-transfers", 401)
        call_api(t, "teacher", "GET", "/class-transfers", 403)
        call_api(
            t,
            "teacher",
            "POST",
            "/class-transfers",
            403,
            {"enrollmentId": enr_a_id, "targetClassId": cls_b, "reason": "Test"},
        )
        call_api(t, tok_s1, "GET", "/class-transfers/eligible-enrollments", 403, is_raw_token=True)
        call_api(
            t,
            tok_s1,
            "GET",
            f"/class-transfers/preview?enrollmentId={enr_a_id}&targetClassId={cls_b}",
            403,
            is_raw_token=True,
        )
        call_api(
            t,
            tok_s1,
            "POST",
            "/class-transfers",
            403,
            {"enrollmentId": enr_a_id, "targetClassId": cls_b, "reason": "Self transfer"},
            is_raw_token=True,
        )
        call_api(
            t,
            tok_s1,
            "GET",
            f"/class-transfers?studentId={sid_s2}",
            403,
            expected_code="FORBIDDEN",
            is_raw_token=True,
        )

        # ── 2. Validation & Guardrails ────────────────────────────────────────────
        call_api(
            t,
            "staff",
            "POST",
            "/class-transfers",
            400,
            {"enrollmentId": enr_a_id, "targetClassId": cls_b, "reason": ""},
            "VALIDATION_ERROR",
        )
        call_api(
            t,
            "staff",
            "POST",
            "/class-transfers",
            400,
            {"enrollmentId": enr_a_id, "targetClassId": cls_a, "reason": "Same class"},
            "SAME_CLASS_TRANSFER",
        )
        call_api(
            t,
            "staff",
            "POST",
            "/class-transfers",
            400,
            {"enrollmentId": enr_a_id, "targetClassId": cls_closed, "reason": "Closed class"},
            "CLASS_NOT_OPEN",
        )
        call_api(
            t,
            "staff",
            "POST",
            "/class-transfers",
            409,
            {"enrollmentId": enr_a_id, "targetClassId": cls_full, "reason": "Full class"},
            "CLASS_FULL",
        )
        # Rule 04 conflict: cls_conflict overlaps S1's concurrent class cls_concurrent -> 409!
        call_api(
            t,
            "staff",
            "POST",
            "/class-transfers",
            409,
            {"enrollmentId": enr_a_id, "targetClassId": cls_conflict, "reason": "Conflict check"},
        )

        # Verify S1's source enrollment is STILL confirmed after all failed attempts
        t.conn.commit()
        enr_a_status = query_scalar(t.conn, "SELECT status FROM enrollments WHERE id = %s", (enr_a_id,))
        t.assert_true(
            enr_a_status == "confirmed",
            f"Source enrollment remains confirmed after rejected transfers (got {enr_a_status})",
        )

        # ── 3. Preview & Case 1: Higher Fee (5M -> 6.2M, paid 3M -> due 3.2M, ZERO new cash revenue) ─
        prev = call_api(
            t,
            "staff",
            "GET",
            f"/class-transfers/preview?enrollmentId={enr_a_id}&targetClassId={cls_b}",
            200,
        )
        t.assert_true(
            prev.get("canTransfer") is True
            and prev.get("fromFee") == 5000000
            and prev.get("toFee") == 6200000
            and prev.get("feeDelta") == 1200000
            and prev.get("transferableCredit") == 3000000
            and prev.get("creditApplied") == 3000000
            and prev.get("additionalDue") == 3200000
            and prev.get("excessCredit") == 0
            and prev.get("settlementType") == "additional_due",
            f"Preview computes exact credit offset & additionalDue=3.2M (got {prev})",
        )

        # Measure global cash revenue BEFORE transfer (Rule 06 invariant!)
        t.conn.commit()
        total_paid_before = int(
            query_scalar(t.conn, "SELECT COALESCE(SUM(amount_paid), 0) FROM tuition_invoices") or 0
        )
        pay_rows_before = int(
            query_scalar(t.conn, "SELECT COUNT(*) FROM tuition_payments WHERE entry_type = 'payment'") or 0
        )

        # Execute transfer A -> B (even though A & B share the exact same time slot 2027-05-10 18:30!)
        tr1 = call_api(
            t,
            "staff",
            "POST",
            "/class-transfers",
            201,
            {
                "enrollmentId": enr_a_id,
                "targetClassId": cls_b,
                "reason": "Nâng trình độ lên IELTS 6.5 cùng ca tối",
            },
        )
        tr1_rec = tr1.get("transfer", {})
        enr_b_id = int(tr1_rec["toEnrollmentId"])
        inv_b_id = int(tr1_rec["targetInvoiceId"])
        t.assert_true(
            tr1.get("fromClassOccupiedSeats") == 0
            and tr1.get("toClassOccupiedSeats") == 1
            and tr1_rec.get("creditApplied") == 3000000
            and tr1_rec.get("additionalDue") == 3200000
            and tr1_rec.get("excessCredit") == 0
            and tr1_rec.get("settlementType") == "additional_due",
            "Case 1: Same-shift transfer A->B succeeds, updates dual seats (0 & 1), applies 3M credit & 3.2M additional due",
        )

        # Verify Rule 06 DB invariants: ZERO fake revenue, old history & attendance preserved, old debt closed
        t.conn.commit()
        total_paid_after = int(
            query_scalar(t.conn, "SELECT COALESCE(SUM(amount_paid), 0) FROM tuition_invoices") or 0
        )
        pay_rows_after = int(
            query_scalar(t.conn, "SELECT COUNT(*) FROM tuition_payments WHERE entry_type = 'payment'") or 0
        )
        inv_a_after = query_one(
            t.conn, "SELECT amount_due, amount_paid, payment_status FROM tuition_invoices WHERE id = %s", (inv_a_id,)
        )
        inv_b_after = query_one(
            t.conn, "SELECT amount_due, amount_paid, payment_status FROM tuition_invoices WHERE id = %s", (inv_b_id,)
        )
        att_a_cnt = int(
            query_scalar(
                t.conn,
                "SELECT COUNT(*) FROM attendance WHERE class_id = %s AND student_id = %s",
                (cls_a, sid_s1),
            )
            or 0
        )
        enr_a_after = query_scalar(t.conn, "SELECT status FROM enrollments WHERE id = %s", (enr_a_id,))
        t.assert_true(
            total_paid_after == total_paid_before
            and pay_rows_after == pay_rows_before
            and enr_a_after == "transferred"
            and att_a_cnt == 1
            and inv_a_after == {"amount_due": 3000000, "amount_paid": 3000000, "payment_status": "paid"}
            and inv_b_after == {"amount_due": 3200000, "amount_paid": 0, "payment_status": "unpaid"},
            f"Rule 06 invariant: total cash revenue unchanged ({total_paid_before}=={total_paid_after}), old attendance preserved, invA closed, invB unpaid 3.2M",
        )

        # Cannot transfer an already-transferred enrollment again -> 409 ENROLLMENT_NOT_TRANSFERABLE
        call_api(
            t,
            "staff",
            "POST",
            "/class-transfers",
            409,
            {"enrollmentId": enr_a_id, "targetClassId": cls_c, "reason": "Double transfer"},
            "ENROLLMENT_NOT_TRANSFERABLE",
        )

        # ── 4. Case 2: Chained Transfer B -> C (Lower Fee 3.5M) + Maker-Checker Excess Refund ─
        # Collect 1,000,000 cash on inv_b (total real cash credit = 3M prior + 1M new = 4M)
        call_api(
            t,
            "staff",
            "POST",
            f"/staff/invoices/{inv_b_id}/collect",
            200,
            {"amount": 1000000, "paymentMethod": "cash", "note": "Đóng đợt 2 lớp B"},
        )

        # Admin attempting autoRequestExcessRefund=True is blocked 403 (Maker-Checker!)
        call_api(
            t,
            "admin",
            "POST",
            "/class-transfers",
            403,
            {
                "enrollmentId": enr_b_id,
                "targetClassId": cls_c,
                "reason": "Admin auto refund test",
                "autoRequestExcessRefund": True,
            },
            "FORBIDDEN",
        )

        # Staff executes chained transfer B -> C (fee 3.5M < 4.0M total credit -> 500k excess!)
        tr2 = call_api(
            t,
            "staff",
            "POST",
            "/class-transfers",
            201,
            {
                "enrollmentId": enr_b_id,
                "targetClassId": cls_c,
                "reason": "Chuyển sang khóa TOEIC nhẹ hơn",
                "autoRequestExcessRefund": True,
            },
        )
        tr2_rec = tr2.get("transfer", {})
        inv_c_id = int(tr2_rec["targetInvoiceId"])
        excess_ref_id = tr2_rec.get("excessRefundRequestId")
        t.assert_true(
            tr2_rec.get("transferableCredit") == 4000000
            and tr2_rec.get("creditApplied") == 3500000
            and tr2_rec.get("additionalDue") == 0
            and tr2_rec.get("excessCredit") == 500000
            and tr2_rec.get("settlementType") == "credit_excess"
            and excess_ref_id is not None,
            f"Case 2: Chained transfer B->C carries 4M credit, applies 3.5M, tracks 500k excess + creates Maker-Checker refund #{excess_ref_id}",
        )

        t.conn.commit()
        inv_c_after = query_one(
            t.conn, "SELECT amount_due, amount_paid, payment_status FROM tuition_invoices WHERE id = %s", (inv_c_id,)
        )
        ref_row = query_one(
            t.conn,
            "SELECT amount, refund_category, status FROM refund_requests WHERE id = %s",
            (excess_ref_id,),
        )
        t.assert_true(
            inv_c_after == {"amount_due": 0, "amount_paid": 0, "payment_status": "paid"}
            and ref_row == {"amount": 500000, "refund_category": "course_transfer", "status": "pending"},
            "Target invoice C is paid (0 due, 0 fake paid) and excess refund request is pending course_transfer 500k",
        )

        # ── 5. Case 3: Pending Refund Blocks Transfer + Pending Enrollment Transfer (no_invoice) ─
        # Create a fresh pending refund on S1's cls_c invoice (simulate paid 500k + pending refund)
        # First test pending enrollment transfer for S2: cls_c -> cls_c_alt (no_invoice!)
        tr3 = call_api(
            t,
            "staff",
            "POST",
            "/class-transfers",
            201,
            {
                "enrollmentId": enr_s2_pending,
                "targetClassId": cls_c_alt,
                "reason": "Đổi lớp trước khi duyệt ghi danh",
            },
        )
        tr3_rec = tr3.get("transfer", {})
        t.assert_true(
            tr3_rec.get("settlementType") == "no_invoice"
            and tr3_rec.get("targetInvoiceId") is None
            and tr3_rec.get("additionalDue") == 0,
            "Case 3: Pending enrollment transfer stays pending with settlementType=no_invoice (0 invoices)",
        )

        # Test REFUND_PENDING_ON_SOURCE: create confirmed enrollment for S2 with paid invoice + pending refund
        enr_s2_ref, _ = execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status, quoted_fee) VALUES (%s, %s, 'confirmed', 5000000)",
            (sid_s2, cls_a),
        )
        inv_s2_ref, _ = execute_stmt(
            t.conn,
            """INSERT INTO tuition_invoices
               (enrollment_id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status, due_date)
               VALUES (%s, %s, 5000000, 2000000, 0, 'partial', '2027-05-20')""",
            (enr_s2_ref, f"PT-T5R-{tag}"),
        )
        execute_stmt(
            t.conn,
            """INSERT INTO refund_requests (invoice_id, requested_by_user_id, amount, reason, refund_category, status)
               VALUES (%s, 2, 500000, 'Pending refund block test', 'other', 'pending')""",
            (inv_s2_ref,),
        )
        t.conn.commit()
        # Rule 02 cross-course duplicate: S2 is already confirmed in cls_full (C2) -> blocked transferring to cls_b (C2)
        call_api(
            t,
            "staff",
            "POST",
            "/class-transfers",
            409,
            {"enrollmentId": enr_s2_ref, "targetClassId": cls_b, "reason": "Rule 02 dup course"},
            "ALREADY_ENROLLED_IN_COURSE",
        )
        # Pending refund block: transfer to cls_concurrent (C4, not enrolled) blocked by pending refund!
        call_api(
            t,
            "staff",
            "POST",
            "/class-transfers",
            409,
            {"enrollmentId": enr_s2_ref, "targetClassId": cls_concurrent, "reason": "Blocked by pending refund"},
            "REFUND_PENDING_ON_SOURCE",
        )

        # Student S1 lists own transfer history (sees 2 transfers, never S2's transfer!)
        s1_hist = call_api(t, tok_s1, "GET", "/class-transfers", 200, is_raw_token=True)
        t.assert_true(
            len(s1_hist.get("items", [])) == 2
            and all(int(row["studentId"]) == sid_s1 for row in s1_hist["items"]),
            "Student S1 GET /class-transfers returns strictly own 2 transfers",
        )

        # Audit log check
        t.conn.commit()
        audit_cnt = int(
            query_scalar(
                t.conn,
                "SELECT COUNT(*) FROM audit_logs WHERE action = 'CLASS_TRANSFER' AND target_table = 'class_transfers'",
            )
            or 0
        )
        t.assert_true(
            audit_cnt >= 3,
            f"CLASS_TRANSFER recorded in audit_logs (cnt={audit_cnt})",
        )
    finally:
        if created_student_ids:
            execute_stmt(
                t.conn,
                "DELETE FROM class_transfers WHERE student_id IN %s",
                (tuple(created_student_ids),),
            )
            execute_stmt(
                t.conn,
                "DELETE FROM attendance WHERE student_id IN %s",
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
                """DELETE rr FROM refund_requests rr
                   JOIN tuition_invoices ti ON ti.id = rr.invoice_id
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
        execute_stmt(t.conn, "DELETE FROM audit_logs WHERE target_table = 'class_transfers'")
        t.conn.commit()
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
