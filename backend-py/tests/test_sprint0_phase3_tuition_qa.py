from __future__ import annotations

import secrets
import sys
from pathlib import Path

_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_ROOT = _TESTS_DIR.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))
if str(_TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(_TESTS_DIR))

from app.core.auth import issue_access_token
from app.db import create_connection, execute_stmt, query_all, query_one, query_scalar
from qa_helpers import TestTracker, enforce_isolated_qa_env, http_json, parallel_post


def _find_by_id(rows: list[dict], target_id: int) -> dict | None:
    for r in rows:
        if int(r.get("id") or 0) == target_id:
            return r
    return None


def main() -> int:
    api_base = enforce_isolated_qa_env("test_sprint0_phase3_tuition_qa.py")
    t = TestTracker()
    conn = create_connection()
    run_tag = "p3qa_" + secrets.token_hex(3)

    created_student_ids: list[int] = []
    created_enrollment_ids: list[int] = []
    created_invoice_ids: list[int] = []
    created_refund_ids: list[int] = []

    def cleanup() -> None:
        if created_refund_ids:
            in_rf = ",".join(str(int(x)) for x in created_refund_ids)
            execute_stmt(
                conn, f"DELETE FROM tuition_payments WHERE refund_request_id IN ({in_rf})"
            )
            execute_stmt(conn, f"DELETE FROM refund_requests WHERE id IN ({in_rf})")
        if created_invoice_ids:
            in_inv = ",".join(str(int(x)) for x in created_invoice_ids)
            execute_stmt(
                conn, f"DELETE FROM tuition_payments WHERE invoice_id IN ({in_inv})"
            )
            execute_stmt(
                conn, f"DELETE FROM refund_requests WHERE invoice_id IN ({in_inv})"
            )
            execute_stmt(conn, f"DELETE FROM tuition_invoices WHERE id IN ({in_inv})")
        if created_enrollment_ids:
            in_enr = ",".join(str(int(x)) for x in created_enrollment_ids)
            execute_stmt(conn, f"DELETE FROM enrollments WHERE id IN ({in_enr})")
        if created_student_ids:
            in_stu = ",".join(str(int(x)) for x in created_student_ids)
            execute_stmt(conn, f"DELETE FROM students WHERE id IN ({in_stu})")
        execute_stmt(
            conn, "DELETE FROM audit_logs WHERE detail LIKE %s", (f"%{run_tag}%",)
        )

    try:
        admin_row = query_one(
            conn,
            "SELECT id, email, role, session_version FROM users WHERE role = 'admin' LIMIT 1",
        )
        staff_row = query_one(
            conn,
            "SELECT id, email, role, session_version FROM users WHERE role = 'staff' LIMIT 1",
        )
        t.assert_true(
            admin_row is not None and staff_row is not None,
            "QA fixtures for admin and staff exist",
        )
        assert admin_row is not None and staff_row is not None

        admin_token = issue_access_token(admin_row)
        staff_token = issue_access_token(staff_row)

        # BUG-08: Capture snapshot of all pre-existing invoices before test (no hardcoded ID=1 assumption)
        pre_existing_invoices = query_all(
            conn,
            "SELECT id, amount_due, amount_paid, amount_refunded, payment_status FROM tuition_invoices ORDER BY id ASC",
        )

        # =====================================================================
        # Part A: BUG-10 5,000,000 VND Voucher-Backed Lifecycle
        # =====================================================================
        stu_code = "HV-P3-" + run_tag[-4:].upper()
        stu_id, _ = execute_stmt(
            conn,
            "INSERT INTO students (user_id, student_code, full_name, phone, email, status) VALUES (NULL, %s, %s, '0917777666', %s, 'active')",
            (stu_code, f"QA P3 Student {run_tag}", f"{run_tag}_stu@ifbbpro.edu.vn"),
        )
        created_student_ids.append(stu_id)

        enr_id, _ = execute_stmt(
            conn,
            "INSERT INTO enrollments (student_id, class_id, status) VALUES (%s, 1, 'confirmed')",
            (stu_id,),
        )
        created_enrollment_ids.append(enr_id)

        inv_code = "PT-P3-" + run_tag[-5:].upper()
        inv_id, _ = execute_stmt(
            conn,
            "INSERT INTO tuition_invoices (enrollment_id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status, due_date) VALUES (%s, %s, 5000000, 0, 0, 'unpaid', '2026-12-30')",
            (enr_id, inv_code),
        )
        created_invoice_ids.append(inv_id)

        # 1. Partial collection (2,000,000) -> partial
        col1 = http_json(
            api_base,
            "POST",
            f"/staff/invoices/{inv_id}/collect",
            {"amount": 2000000, "paymentMethod": "cash", "note": f"{run_tag} dot 1"},
            token=staff_token,
        )
        t.assert_true(
            col1["status"] == 200
            and col1["body"].get("data", {}).get("paymentStatus") == "partial"
            and int(col1["body"].get("data", {}).get("remainingBalance", -1)) == 3000000,
            "Collect 2,000,000 on 5,000,000 invoice transitions status to partial with 3,000,000 remaining",
        )

        # 2. Over-collection blocked (3,000,001)
        col_over = http_json(
            api_base,
            "POST",
            f"/staff/invoices/{inv_id}/collect",
            {"amount": 3000001},
            token=staff_token,
        )
        t.assert_true(
            col_over["status"] == 400
            and col_over["body"].get("code") == "PAYMENT_EXCEEDS_BALANCE",
            "Over-collection blocked with 400 PAYMENT_EXCEEDS_BALANCE",
        )

        # 3. Concurrent collection on exact remaining balance (3,000,000 twice)
        collect_results = parallel_post(
            api_base,
            f"/staff/invoices/{inv_id}/collect",
            {"amount": 3000000, "note": f"{run_tag} concurrent dot 2"},
            token=staff_token,
            workers=2,
        )
        collect_codes = sorted(r["status"] for r in collect_results)
        paid_check = int(
            query_scalar(
                conn, "SELECT amount_paid FROM tuition_invoices WHERE id = %s", (inv_id,)
            )
            or 0
        )
        ledger_pay_count = int(
            query_scalar(
                conn,
                "SELECT COUNT(*) FROM tuition_payments WHERE invoice_id = %s AND entry_type = 'payment'",
                (inv_id,),
            )
            or 0
        )
        t.assert_true(
            collect_codes == [200, 400]
            and paid_check == 5000000
            and ledger_pay_count == 2,
            f"Concurrent balance collections: [200, 400], total amount_paid=5,000,000 and 2 ledger rows (got codes={collect_codes})",
        )

        # 4. Maker-Checker: Admin blocked from POST /staff/refunds
        adm_maker = http_json(
            api_base,
            "POST",
            "/staff/refunds",
            {
                "invoiceId": inv_id,
                "amount": 500000,
                "reason": f"Admin attempt {run_tag}",
            },
            token=admin_token,
        )
        t.assert_true(
            adm_maker["status"] == 403,
            "AUTH02/Maker-Checker: Admin blocked from POST /staff/refunds (403)",
        )

        # 5. BUG-10 Step 1: Staff creates 1,000,000 refund request (pending) -> netPaid stays 5,000,000
        rf1_req = http_json(
            api_base,
            "POST",
            "/staff/refunds",
            {
                "invoiceId": inv_id,
                "amount": 1000000,
                "reason": f"{run_tag} partial refund 1",
                "refundCategory": "reserve",
            },
            token=staff_token,
        )
        rf1_id = int(rf1_req["body"].get("data", {}).get("id") or 0)
        if rf1_id > 0:
            created_refund_ids.append(rf1_id)
        t.assert_true(
            rf1_req["status"] == 201 and rf1_id > 0,
            "BUG-05/10: Staff creates 1,000,000 refund request #1 on 5,000,000 invoice (201)",
        )

        # 6. BUG-10 Step 2: Concurrent approval on refund #1 -> [200, 400], pending_payout created,
        #    AND netPaid MUST STAY 5,000,000 until Admin confirms disburse!
        dec_results = parallel_post(
            api_base,
            f"/admin/refunds/{rf1_id}/decision",
            {"decision": "approved"},
            token=admin_token,
            workers=2,
        )
        dec_codes = sorted(r["status"] for r in dec_results)
        rf1_ledger_cnt = int(
            query_scalar(
                conn,
                "SELECT COUNT(*) FROM tuition_payments WHERE refund_request_id = %s",
                (rf1_id,),
            )
            or 0
        )
        dec_200 = next((r for r in dec_results if r["status"] == 200), None)
        dec_data = (dec_200 or {}).get("body", {}).get("data", {})
        t.assert_true(
            dec_codes == [200, 400]
            and rf1_ledger_cnt == 1
            and int(dec_data.get("netPaid", -1)) == 5000000
            and int(dec_data.get("pendingPayoutAmount", -1)) == 1000000
            and int(dec_data.get("disbursedRefundAmount", -1)) == 0
            and int(dec_data.get("refundableBalance", -1)) == 4000000
            and dec_data.get("payoutStatus") == "pending_payout",
            f"BUG-10: Concurrent approvals yield [200, 400]; approved pending_payout keeps netPaid=5,000,000, pendingPayoutAmount=1,000,000, refundableBalance=4,000,000 (got {dec_data})",
        )

        inv_pending_db = query_one(
            conn,
            "SELECT amount_due, amount_paid, amount_refunded, payment_status FROM tuition_invoices WHERE id = %s",
            (inv_id,),
        )
        t.assert_true(
            inv_pending_db is not None
            and int(inv_pending_db["amount_refunded"]) == 0
            and inv_pending_db["payment_status"] == "paid",
            "BUG-10: Before payout confirmation, tuition_invoices keeps amount_refunded=0 and payment_status=paid",
        )

        # Verify consistency across /staff/overview, /student/dashboard, and /admin/overview before disburse
        staff_ov_pending = http_json(api_base, "GET", "/staff/overview", token=staff_token)
        staff_inv_pending = _find_by_id(
            staff_ov_pending["body"].get("data", {}).get("invoices", []), inv_id
        )
        stu_dash_pending = http_json(
            api_base, "GET", f"/student/dashboard?studentId={stu_id}", token=admin_token
        )
        stu_inv_pending = _find_by_id(
            stu_dash_pending["body"].get("data", {}).get("tuitionInvoices", []), inv_id
        )
        adm_ov_pending = http_json(api_base, "GET", "/admin/overview", token=admin_token)
        adm_rf_pending = _find_by_id(
            adm_ov_pending["body"].get("data", {}).get("refundRequests", []), rf1_id
        )
        t.assert_true(
            staff_inv_pending is not None
            and int(staff_inv_pending.get("netPaid", -1)) == 5000000
            and int(staff_inv_pending.get("pendingPayoutAmount", -1)) == 1000000
            and int(staff_inv_pending.get("disbursedRefundAmount", -1)) == 0
            and int(staff_inv_pending.get("refundableBalance", -1)) == 4000000
            and stu_inv_pending is not None
            and int(stu_inv_pending.get("netPaid", -1)) == 5000000
            and int(stu_inv_pending.get("pendingPayoutAmount", -1)) == 1000000
            and adm_rf_pending is not None
            and adm_rf_pending.get("payoutStatus") == "pending_payout"
            and int(adm_rf_pending.get("invoiceNetPaid", -1)) == 5000000,
            "BUG-10: Staff, Student, and Admin views all show Thực thu=5,000,000 & Chờ chi=1,000,000 before disburse",
        )

        # 7. Over-remaining refund while first refund is still pending_payout (4,000,001 > 4,000,000) -> 400
        rf_over = http_json(
            api_base,
            "POST",
            "/staff/refunds",
            {
                "invoiceId": inv_id,
                "amount": 4000001,
                "reason": f"{run_tag} exceed remaining refundable while pending_payout",
            },
            token=staff_token,
        )
        t.assert_true(
            rf_over["status"] == 400
            and rf_over["body"].get("code") == "INVALID_REFUND_AMOUNT",
            "BUG-10: Rejects refund request exceeding remaining refundableBalance (400 INVALID_REFUND_AMOUNT) even while first refund is pending_payout",
        )

        # 8. BUG-10 Step 3: Admin confirms disburse -> netPaid becomes 4,000,000, status becomes partially_refunded; duplicate blocked (409)
        disb1 = http_json(
            api_base,
            "POST",
            f"/admin/refunds/{rf1_id}/disburse",
            {"paymentMethod": "bank_transfer", "referenceCode": f"BNK-{run_tag}"},
            token=admin_token,
        )
        disb_dup = http_json(
            api_base,
            "POST",
            f"/admin/refunds/{rf1_id}/disburse",
            {},
            token=admin_token,
        )
        disb1_data = disb1["body"].get("data", {})
        tp_status_after = str(
            query_scalar(
                conn,
                "SELECT disbursement_status FROM tuition_payments WHERE refund_request_id = %s",
                (rf1_id,),
            )
            or ""
        )
        inv_after_disb1 = query_one(
            conn,
            "SELECT amount_due, amount_paid, amount_refunded, payment_status FROM tuition_invoices WHERE id = %s",
            (inv_id,),
        )
        t.assert_true(
            disb1["status"] == 200
            and tp_status_after == "disbursed"
            and disb1_data.get("invoiceStatus") == "partially_refunded"
            and int(disb1_data.get("netPaid", -1)) == 4000000
            and int(disb1_data.get("disbursedRefundAmount", -1)) == 1000000
            and int(disb1_data.get("pendingPayoutAmount", -1)) == 0
            and inv_after_disb1 is not None
            and int(inv_after_disb1["amount_refunded"]) == 1000000
            and inv_after_disb1["payment_status"] == "partially_refunded"
            and disb_dup["status"] == 409
            and disb_dup["body"].get("code") == "ALREADY_DISBURSED",
            "BUG-10: After disburse, netPaid drops 5M -> 4M, invoice becomes partially_refunded, and duplicate disburse returns 409 ALREADY_DISBURSED",
        )

        # Verify Staff/Student overviews after disburse
        staff_ov_disb1 = http_json(api_base, "GET", "/staff/overview", token=staff_token)
        staff_inv_disb1 = _find_by_id(
            staff_ov_disb1["body"].get("data", {}).get("invoices", []), inv_id
        )
        t.assert_true(
            staff_inv_disb1 is not None
            and int(staff_inv_disb1.get("netPaid", -1)) == 4000000
            and int(staff_inv_disb1.get("disbursedRefundAmount", -1)) == 1000000
            and int(staff_inv_disb1.get("remainingBalance", -1)) == 0
            and int(staff_inv_disb1.get("refundableBalance", -1)) == 4000000,
            "BUG-10: Staff overview reflects netPaid=4,000,000, remainingBalance=0 (no debt reopened), refundableBalance=4,000,000",
        )

        # 9. Second refund exhausting exact remaining balance (4,000,000) -> approve (still netPaid=4M) -> disburse (netPaid=0, status=refunded)
        rf2_req = http_json(
            api_base,
            "POST",
            "/staff/refunds",
            {
                "invoiceId": inv_id,
                "amount": 4000000,
                "reason": f"{run_tag} remaining full refund",
                "refundCategory": "withdrawal",
            },
            token=staff_token,
        )
        rf2_id = int(rf2_req["body"].get("data", {}).get("id") or 0)
        if rf2_id > 0:
            created_refund_ids.append(rf2_id)
        rf2_approve = http_json(
            api_base,
            "POST",
            f"/admin/refunds/{rf2_id}/decision",
            {"decision": "approved"},
            token=admin_token,
        )
        rf2_app_data = rf2_approve["body"].get("data", {})
        t.assert_true(
            rf2_req["status"] == 201
            and rf2_approve["status"] == 200
            and int(rf2_app_data.get("netPaid", -1)) == 4000000
            and int(rf2_app_data.get("pendingPayoutAmount", -1)) == 4000000
            and int(rf2_app_data.get("refundableBalance", -1)) == 0,
            "BUG-10: Second approved refund reserves remaining 4M in pending_payout while netPaid stays 4M before disburse",
        )

        # Further refund while all 5M is reserved (1M disbursed + 4M pending_payout) -> blocked 400 ALREADY_REFUNDED
        rf3_blocked = http_json(
            api_base,
            "POST",
            "/staff/refunds",
            {
                "invoiceId": inv_id,
                "amount": 1000,
                "reason": f"{run_tag} after full reservation",
            },
            token=staff_token,
        )
        t.assert_true(
            rf3_blocked["status"] == 400
            and rf3_blocked["body"].get("code") == "ALREADY_REFUNDED",
            "BUG-10: Rejects 3rd refund when entire 5,000,000 is disbursed/reserved (400 ALREADY_REFUNDED)",
        )

        rf2_disb = http_json(
            api_base,
            "POST",
            f"/admin/refunds/{rf2_id}/disburse",
            {"paymentMethod": "cash", "referenceCode": f"CASH-{run_tag}"},
            token=admin_token,
        )
        rf2_disb_data = rf2_disb["body"].get("data", {})
        t.assert_true(
            rf2_disb["status"] == 200
            and rf2_disb_data.get("invoiceStatus") == "refunded"
            and int(rf2_disb_data.get("disbursedRefundAmount", -1)) == 5000000
            and int(rf2_disb_data.get("amountRefunded", -1)) == 5000000
            and int(rf2_disb_data.get("netPaid", -1)) == 0,
            "BUG-10: Disbursing second refund transitions invoice partially_refunded -> refunded with netPaid=0",
        )

        # =====================================================================
        # Part B: BUG-08 & BUG-10 Synthetic Legacy Unreconciled Fixture
        # =====================================================================
        leg_stu_id, _ = execute_stmt(
            conn,
            "INSERT INTO students (user_id, student_code, full_name, phone, email, status) VALUES (NULL, %s, %s, '0916666555', %s, 'active')",
            ("HV-LG-" + run_tag[-4:].upper(), f"QA Legacy {run_tag}", f"{run_tag}_leg@ifbbpro.edu.vn"),
        )
        created_student_ids.append(leg_stu_id)

        leg_enr_id, _ = execute_stmt(
            conn,
            "INSERT INTO enrollments (student_id, class_id, status) VALUES (%s, 1, 'confirmed')",
            (leg_stu_id,),
        )
        created_enrollment_ids.append(leg_enr_id)

        leg_inv_id, _ = execute_stmt(
            conn,
            "INSERT INTO tuition_invoices (enrollment_id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status, due_date, paid_at) VALUES (%s, %s, 3510000, 3510000, 1000000, 'refunded', '2026-12-05', '2026-12-01 09:30:00')",
            (leg_enr_id, "PT-LG-" + run_tag[-5:].upper()),
        )
        created_invoice_ids.append(leg_inv_id)

        leg_rf_id, _ = execute_stmt(
            conn,
            "INSERT INTO refund_requests (invoice_id, requested_by_user_id, approved_by_user_id, amount, reason, refund_category, status, decided_at, disbursed_at) VALUES (%s, %s, %s, 1000000, %s, 'other', 'approved', '2026-12-17 16:00:47', NULL)",
            (leg_inv_id, int(staff_row["id"]), int(admin_row["id"]), f"{run_tag} legacy unreconciled"),
        )
        created_refund_ids.append(leg_rf_id)

        adm_ov_leg = http_json(api_base, "GET", "/admin/overview", token=admin_token)
        leg_rf_row = _find_by_id(
            adm_ov_leg["body"].get("data", {}).get("refundRequests", []), leg_rf_id
        )
        staff_ov_leg = http_json(api_base, "GET", "/staff/overview", token=staff_token)
        leg_inv_row = _find_by_id(
            staff_ov_leg["body"].get("data", {}).get("invoices", []), leg_inv_id
        )
        t.assert_true(
            leg_rf_row is not None
            and leg_rf_row.get("payoutStatus") == "legacy_unreconciled"
            and leg_inv_row is not None
            and leg_inv_row.get("hasLegacyUnreconciledRefund") is True
            and int(leg_inv_row.get("legacyUnreconciledRefundAmount", 0)) == 1000000
            and int(leg_inv_row.get("disbursedRefundAmount", -1)) == 0,
            "BUG-08/10: Legacy approved refund without tuition_payments row classifies as legacy_unreconciled (not pending_payout or disbursed)",
        )

        # Blind disburse on legacy unreconciled refund must return 409 RECONCILIATION_REQUIRED
        leg_disb = http_json(
            api_base,
            "POST",
            f"/admin/refunds/{leg_rf_id}/disburse",
            {},
            token=admin_token,
        )
        t.assert_true(
            leg_disb["status"] == 409
            and leg_disb["body"].get("code") == "RECONCILIATION_REQUIRED",
            "BUG-10: Rejects blind disburse on legacy unreconciled refund (409 RECONCILIATION_REQUIRED)",
        )

        # New refund on legacy 'refunded' invoice must be blocked
        leg_new_rf = http_json(
            api_base,
            "POST",
            "/staff/refunds",
            {"invoiceId": leg_inv_id, "amount": 50000, "reason": f"{run_tag} after legacy"},
            token=staff_token,
        )
        t.assert_true(
            leg_new_rf["status"] == 400
            and leg_new_rf["body"].get("code") == "ALREADY_REFUNDED",
            "BUG-08: New refund on legacy refunded fixture blocked with 400 ALREADY_REFUNDED",
        )

        # =====================================================================
        # Part C: BUG-10/11 Invoice-Only Legacy Unreconciled Partially-Refunded Fixture
        # =====================================================================
        part_c_stu_id, _ = execute_stmt(
            conn,
            "INSERT INTO students (user_id, student_code, full_name, phone, email, status) VALUES (NULL, %s, %s, '0915555444', %s, 'active')",
            (
                "HV-PC-" + run_tag[-4:].upper(),
                f"QA Part C {run_tag}",
                f"{run_tag}_pc@ifbbpro.edu.vn",
            ),
        )
        created_student_ids.append(part_c_stu_id)

        part_c_enr_id, _ = execute_stmt(
            conn,
            "INSERT INTO enrollments (student_id, class_id, status) VALUES (%s, 1, 'confirmed')",
            (part_c_stu_id,),
        )
        created_enrollment_ids.append(part_c_enr_id)

        part_c_inv_id, _ = execute_stmt(
            conn,
            """INSERT INTO tuition_invoices
               (enrollment_id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status, due_date, paid_at)
               VALUES (%s, %s, 5000000, 5000000, 1000000, 'partially_refunded', '2026-12-08', '2026-12-02 09:00:00')""",
            (part_c_enr_id, "PT-PC-" + run_tag[-5:].upper()),
        )
        created_invoice_ids.append(part_c_inv_id)

        staff_ov_pc1 = http_json(api_base, "GET", "/staff/overview", token=staff_token)
        pc_inv_row1 = _find_by_id(
            staff_ov_pc1["body"].get("data", {}).get("invoices", []), part_c_inv_id
        )
        t.assert_true(
            pc_inv_row1 is not None
            and pc_inv_row1.get("hasLegacyUnreconciledRefund") is True
            and int(pc_inv_row1.get("legacyUnreconciledRefundAmount", 0)) == 1000000
            and int(pc_inv_row1.get("disbursedRefundAmount", -1)) == 0
            and int(pc_inv_row1.get("netPaid", 0)) == 5000000
            and int(pc_inv_row1.get("refundableBalance", -1)) == 0,
            "BUG-10/11: Invoice-only legacy partially_refunded reserve locks refundableBalance=0 while keeping netPaid=5,000,000",
        )

        pc_staff_rf = http_json(
            api_base,
            "POST",
            "/staff/refunds",
            {
                "invoiceId": part_c_inv_id,
                "amount": 500000,
                "reason": f"{run_tag} blocked while legacy unreconciled",
            },
            token=staff_token,
        )
        t.assert_true(
            pc_staff_rf["status"] == 409
            and pc_staff_rf["body"].get("code") == "RECONCILIATION_REQUIRED",
            "BUG-10/11: Staff refund creation blocked with 409 RECONCILIATION_REQUIRED when invoice-only legacy refund is unresolved",
        )

        # Stray pending refund request must be blocked from approval (409), while rejection remains allowed (200)
        pc_stray_rf_id, _ = execute_stmt(
            conn,
            """INSERT INTO refund_requests
               (invoice_id, requested_by_user_id, approved_by_user_id, amount, reason, refund_category, status)
               VALUES (%s, %s, NULL, 500000, %s, 'other', 'pending')""",
            (part_c_inv_id, int(staff_row["id"]), f"{run_tag} stray pending on legacy invoice"),
        )
        created_refund_ids.append(pc_stray_rf_id)

        pc_stray_approve = http_json(
            api_base,
            "POST",
            f"/admin/refunds/{pc_stray_rf_id}/decision",
            {"decision": "approved"},
            token=admin_token,
        )
        pc_stray_reject = http_json(
            api_base,
            "POST",
            f"/admin/refunds/{pc_stray_rf_id}/decision",
            {"decision": "rejected"},
            token=admin_token,
        )
        t.assert_true(
            pc_stray_approve["status"] == 409
            and pc_stray_approve["body"].get("code") == "RECONCILIATION_REQUIRED"
            and pc_stray_reject["status"] == 200,
            "BUG-10/11: Admin approval blocked (409 RECONCILIATION_REQUIRED) while rejection still allowed (200) on unresolved legacy invoice",
        )

        # Pre-existing approved + pending_payout refund on same legacy invoice keeps legacy reserve after disbursement
        pc_payout_rf_id, _ = execute_stmt(
            conn,
            """INSERT INTO refund_requests
               (invoice_id, requested_by_user_id, approved_by_user_id, amount, reason, refund_category, status, decided_at)
               VALUES (%s, %s, %s, 500000, %s, 'other', 'approved', NOW())""",
            (
                part_c_inv_id,
                int(staff_row["id"]),
                int(admin_row["id"]),
                f"{run_tag} approved pending payout alongside legacy",
            ),
        )
        created_refund_ids.append(pc_payout_rf_id)
        execute_stmt(
            conn,
            """INSERT INTO tuition_payments
               (invoice_id, refund_request_id, entry_type, amount, payment_method, disbursement_status, actor_user_id, reference_code, note)
               VALUES (%s, %s, 'refund', 500000, 'bank_transfer', 'pending_payout', %s, %s, %s)""",
            (
                part_c_inv_id,
                pc_payout_rf_id,
                int(admin_row["id"]),
                f"REF-PC-{secrets.token_hex(3).upper()}",
                f"{run_tag} pre-existing pending_payout alongside legacy reserve",
            ),
        )

        pc_disb = http_json(
            api_base,
            "POST",
            f"/admin/refunds/{pc_payout_rf_id}/disburse",
            {"paymentMethod": "bank_transfer", "referenceCode": f"PAYOUT-PC-{secrets.token_hex(3).upper()}"},
            token=admin_token,
        )
        pc_db_after = query_one(
            conn,
            "SELECT amount_refunded, payment_status FROM tuition_invoices WHERE id = %s",
            (part_c_inv_id,),
        )
        staff_ov_pc2 = http_json(api_base, "GET", "/staff/overview", token=staff_token)
        pc_inv_row2 = _find_by_id(
            staff_ov_pc2["body"].get("data", {}).get("invoices", []), part_c_inv_id
        )
        pc_staff_rf_after = http_json(
            api_base,
            "POST",
            "/staff/refunds",
            {
                "invoiceId": part_c_inv_id,
                "amount": 500000,
                "reason": f"{run_tag} still blocked after payout",
            },
            token=staff_token,
        )
        t.assert_true(
            pc_disb["status"] == 200
            and pc_db_after is not None
            and int(pc_db_after["amount_refunded"]) == 1500000
            and pc_db_after["payment_status"] == "partially_refunded"
            and pc_inv_row2 is not None
            and int(pc_inv_row2.get("disbursedRefundAmount", 0)) == 500000
            and int(pc_inv_row2.get("legacyUnreconciledRefundAmount", 0)) == 1000000
            and pc_inv_row2.get("hasLegacyUnreconciledRefund") is True
            and int(pc_inv_row2.get("netPaid", 0)) == 4500000
            and int(pc_inv_row2.get("refundableBalance", -1)) == 0
            and pc_staff_rf_after["status"] == 409
            and pc_staff_rf_after["body"].get("code") == "RECONCILIATION_REQUIRED",
            "BUG-10/11: Payout disbursement preserves 1,000,000 invoice-only legacy reserve (amount_refunded=1,500,000) and keeps new refund blocked",
        )

        # BUG-08: Confirm all pre-existing invoices remain 100% unmutated
        if pre_existing_invoices:
            post_existing = query_all(
                conn,
                "SELECT id, amount_due, amount_paid, amount_refunded, payment_status FROM tuition_invoices WHERE id IN ("
                + ",".join(str(int(r["id"])) for r in pre_existing_invoices)
                + ") ORDER BY id ASC",
            )
            t.assert_true(
                post_existing == pre_existing_invoices,
                "BUG-08: All pre-existing seed/historical invoices preserved without mutation",
            )
    finally:
        cleanup()
        conn.close()

    print(
        f"\nPhase 3 Tuition QA Summary: {t.passed} passed, {t.failed} failed."
    )
    return 1 if t.failed > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
