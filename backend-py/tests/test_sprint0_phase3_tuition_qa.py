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
from app.db import create_connection, execute_stmt, query_one, query_scalar
from qa_helpers import TestTracker, enforce_isolated_qa_env, http_json, parallel_post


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

        # Synthetic student + enrollment + unpaid invoice (3,000,000 VND)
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
            "INSERT INTO tuition_invoices (enrollment_id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status, due_date) VALUES (%s, %s, 3000000, 0, 0, 'unpaid', '2026-12-30')",
            (enr_id, inv_code),
        )
        created_invoice_ids.append(inv_id)

        # 1. Partial collection (1,000,000) -> partial
        col1 = http_json(
            api_base,
            "POST",
            f"/staff/invoices/{inv_id}/collect",
            {"amount": 1000000, "paymentMethod": "cash", "note": f"{run_tag} dot 1"},
            token=staff_token,
        )
        t.assert_true(
            col1["status"] == 200
            and col1["body"].get("data", {}).get("paymentStatus") == "partial"
            and int(col1["body"].get("data", {}).get("remainingBalance", -1)) == 2000000,
            "Collect 1,000,000 on 3,000,000 invoice transitions status to partial with 2,000,000 remaining",
        )

        # 2. Over-collection blocked (2,000,001)
        col_over = http_json(
            api_base,
            "POST",
            f"/staff/invoices/{inv_id}/collect",
            {"amount": 2000001},
            token=staff_token,
        )
        t.assert_true(
            col_over["status"] == 400
            and col_over["body"].get("code") == "PAYMENT_EXCEEDS_BALANCE",
            "Over-collection blocked with 400 PAYMENT_EXCEEDS_BALANCE",
        )

        # 3. Concurrent collection on exact remaining balance (2,000,000 twice)
        collect_results = parallel_post(
            api_base,
            f"/staff/invoices/{inv_id}/collect",
            {"amount": 2000000, "note": f"{run_tag} concurrent dot 2"},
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
            and paid_check == 3000000
            and ledger_pay_count == 2,
            f"Concurrent balance collections: exactly 1 succeeds (200) and 1 fails (400), total amount_paid=3,000,000 and 2 ledger payment rows (got codes={collect_codes})",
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

        # 5. Partial refund #1: 1,000,000 -> partially_refunded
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
            "BUG-05: Staff creates partial refund request #1 (201)",
        )

        # Concurrent approval on same refund request -> [200, 400]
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
        t.assert_true(
            dec_codes == [200, 400] and rf1_ledger_cnt == 1,
            f"Concurrent approvals on same refund request: [200, 400] with 1 tuition_payments refund row (got codes={dec_codes})",
        )

        inv_after_rf1 = query_one(
            conn,
            "SELECT amount_due, amount_paid, amount_refunded, payment_status FROM tuition_invoices WHERE id = %s",
            (inv_id,),
        )
        t.assert_true(
            inv_after_rf1 is not None
            and int(inv_after_rf1["amount_due"]) == 3000000
            and int(inv_after_rf1["amount_paid"]) == 3000000
            and int(inv_after_rf1["amount_refunded"]) == 1000000
            and inv_after_rf1["payment_status"] == "partially_refunded",
            "BUG-05: Partial refund #1 sets status=partially_refunded, amount_refunded=1,000,000, preserving original amount_due/amount_paid",
        )

        tp_status_before = str(
            query_scalar(
                conn,
                "SELECT disbursement_status FROM tuition_payments WHERE refund_request_id = %s",
                (rf1_id,),
            )
            or ""
        )
        t.assert_true(
            tp_status_before == "pending_payout",
            "Approved refund creates ledger row in pending_payout",
        )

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
        tp_status_after = str(
            query_scalar(
                conn,
                "SELECT disbursement_status FROM tuition_payments WHERE refund_request_id = %s",
                (rf1_id,),
            )
            or ""
        )
        t.assert_true(
            disb1["status"] == 200
            and tp_status_after == "disbursed"
            and disb_dup["status"] == 409
            and disb_dup["body"].get("code") == "ALREADY_DISBURSED",
            "Admin confirms payout -> disbursed and blocks duplicate disburse (409 ALREADY_DISBURSED)",
        )

        # 6. Second refund exceeding remaining -> 400 INVALID_REFUND_AMOUNT
        rf_over = http_json(
            api_base,
            "POST",
            "/staff/refunds",
            {
                "invoiceId": inv_id,
                "amount": 2000001,
                "reason": f"{run_tag} exceed remaining refundable",
            },
            token=staff_token,
        )
        t.assert_true(
            rf_over["status"] == 400
            and rf_over["body"].get("code") == "INVALID_REFUND_AMOUNT",
            "BUG-05: Rejects second refund exceeding remaining refundable balance (400 INVALID_REFUND_AMOUNT)",
        )

        # Exact remaining refundable balance (2,000,000) -> refunded
        rf2_req = http_json(
            api_base,
            "POST",
            "/staff/refunds",
            {
                "invoiceId": inv_id,
                "amount": 2000000,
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
        t.assert_true(
            rf2_req["status"] == 201
            and rf2_approve["status"] == 200
            and rf2_approve["body"].get("data", {}).get("invoiceStatus") == "refunded"
            and int(rf2_approve["body"].get("data", {}).get("amountRefunded") or 0)
            == 3000000
            and int(rf2_approve["body"].get("data", {}).get("netPaid", -1)) == 0,
            "BUG-05: Second refund exhausting paid balance transitions invoice from partially_refunded -> refunded cleanly",
        )

        # Further refund on fully refunded invoice -> 400 ALREADY_REFUNDED
        rf3_blocked = http_json(
            api_base,
            "POST",
            "/staff/refunds",
            {
                "invoiceId": inv_id,
                "amount": 1000,
                "reason": f"{run_tag} after full refund",
            },
            token=staff_token,
        )
        t.assert_true(
            rf3_blocked["status"] == 400
            and rf3_blocked["body"].get("code") == "ALREADY_REFUNDED",
            "BUG-05: Rejects refund request after invoice is fully refunded (400 ALREADY_REFUNDED)",
        )

        # Legacy Invoice ID 1 still has unmutated status
        legacy_inv1 = query_one(
            conn,
            "SELECT amount_due, amount_paid, amount_refunded, payment_status FROM tuition_invoices WHERE id = 1",
        )
        t.assert_true(
            legacy_inv1 is not None
            and legacy_inv1["payment_status"] == "refunded"
            and int(legacy_inv1["amount_refunded"]) == 1000000,
            "Legacy Invoice ID 1 financial history preserved without silent mutation",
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
