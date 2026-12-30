"""HP02 integration checks. Run via run-qa-tests.ps1 against a fresh QA database."""

import secrets

from qa_helpers import TestTracker, enforce_isolated_qa_env, http_json, parallel_post
from app.core.auth import issue_access_token
from app.db import create_connection, execute_stmt, query_all, query_one, query_scalar


def main() -> int:
    base = enforce_isolated_qa_env(__file__)
    conn = create_connection()
    t = TestTracker()
    path = "/tuition-discounts"
    code = "HP02-" + secrets.token_hex(6)
    invoice = None
    try:
        users = query_all(
            conn,
            "SELECT id,email,role,session_version FROM users WHERE is_active=1 ORDER BY id",
        )
        tokens = {}
        for row in users:
            tokens.setdefault(row["role"], issue_access_token(row))
        owner = query_scalar(
            conn,
            "SELECT s.user_id FROM students s JOIN enrollments e ON s.id=e.student_id WHERE e.id=1",
        )
        for row in users:
            if row["role"] == "student":
                tokens["owner" if row["id"] == owner else "other"] = issue_access_token(
                    row
                )

        invoice, _ = execute_stmt(
            conn,
            """
            INSERT INTO tuition_invoices (enrollment_id, invoice_code, amount_due, amount_paid, payment_status, due_date)
            VALUES (1,%s,1000010,200000,'partial',CURRENT_DATE)
        """,
            (code,),
        )
        payload = dict(
            invoiceId=invoice,
            discountCategory="scholarship",
            discountType="percent",
            discountValue=25,
            reason="QA internal reason",
        )
        approve = dict(decision="approved", decisionNote="QA private note")

        def post(role, url, body, expected):
            result = http_json(base, "POST", url, body, token=tokens[role])
            t.assert_true(
                result["status"] == expected,
                f"{role} POST {url} expects {expected}, got {result['status']}",
            )
            return result["body"].get("data")

        def visible(role):
            response = http_json(base, "GET", path, token=tokens[role])
            return [
                r
                for r in response["body"]["data"]["discounts"]
                if r["invoiceId"] == invoice
            ]

        def due():
            return query_one(
                conn,
                "SELECT amount_due,amount_paid,payment_status FROM tuition_invoices WHERE id=%s",
                (invoice,),
            )

        for role in ("admin", "teacher", "owner"):
            post(role, path, payload, 403)
        t.assert_true(
            http_json(base, "GET", path, token=tokens["teacher"])["status"] == 403,
            "Teacher denied",
        )
        for invalid in (
            dict(discountValue=101),
            dict(discountValue=0),
            dict(discountValue=True),
            dict(discountValue=1.5),
            dict(reason="  "),
            dict(discountCategory="unknown"),
            dict(discountType="fixed", discountValue=800011),
        ):
            post("staff", path, payload | invalid, 400)
        results = parallel_post(base, path, payload, tokens["staff"])
        t.assert_true(
            sorted(r["status"] for r in results) == [201, 409],
            "Concurrent proposals create only one pending request",
        )
        (pending,) = visible("admin")
        t.assert_true(
            pending["computedAmount"] == 250003 and due()["amount_due"] == 1000010,
            "Round half up on invoice amount, leave pending invoice unchanged",
        )
        t.assert_true(not visible("owner"), "Pending hidden")
        url = f"{path}/{pending['id']}/decision"
        post("staff", url, approve, 403)
        # Simulate a requester promoted to admin after submission.
        admin_id = next(u["id"] for u in users if u["role"] == "admin")
        change_requester = (
            "UPDATE tuition_discounts SET requested_by_user_id=%s WHERE id=%s"
        )
        execute_stmt(conn, change_requester, (admin_id, pending["id"]))
        post("admin", url, approve, 403)
        execute_stmt(
            conn, change_requester, (pending["requestedByUserId"], pending["id"])
        )
        execute_stmt(
            conn,
            """INSERT INTO refund_requests (invoice_id,requested_by_user_id,amount,reason)
                              VALUES (%s,%s,1,'QA HP02')""",
            (invoice, pending["requestedByUserId"]),
        )
        post("admin", url, approve, 409)
        execute_stmt(
            conn,
            "UPDATE refund_requests SET status='rejected' WHERE invoice_id=%s",
            (invoice,),
        )
        results = parallel_post(base, url, approve, tokens["admin"])
        t.assert_true(
            sorted(r["status"] for r in results) == [200, 400],
            "Concurrent approval only applies once",
        )
        t.assert_true(
            due()
            == dict(amount_due=750007, amount_paid=200000, payment_status="partial"),
            "Preserve cash paid",
        )
        student_id = query_scalar(conn, "SELECT student_id FROM enrollments WHERE id=1")
        profile = http_json(base, "GET", f"/students/{student_id}/profile-360", token=tokens["owner"])
        summary = next(i for i in profile["body"]["data"]["tuition"]["invoices"] if i["id"] == invoice)
        t.assert_true(
            summary["amountDue"] == 750007 and summary["remainingBalance"] == 550007,
            "HS05 shows the adjusted balance after HP02 approval",
        )
        def reminders(role):
            response = http_json(base, "GET", "/student/dashboard", token=tokens[role])
            return [i["remainingBalance"] for i in response["body"]["data"]["tuitionInvoices"]
                    if i["id"] == invoice and i["reminderDue"]]

        execute_stmt(conn, "UPDATE tuition_invoices SET due_date='2049-01-01' WHERE id=%s", (invoice,))
        t.assert_true(not reminders("owner"), "TB01: no premature reminder")
        execute_stmt(conn, "UPDATE tuition_invoices SET due_date=CURRENT_DATE WHERE id=%s", (invoice,))
        t.assert_true(reminders("owner") == reminders("owner") == [550007]
                      and not reminders("other"), "TB01: one reminder only for the owner")
        (discount,) = visible("owner")
        t.assert_true(
            discount["status"] == "approved"
            and not (
                {"reason", "decisionNote", "requestedByUserId", "approvedByUserId"}
                & discount.keys()
            ),
            "Student sees approved discount without internal fields",
        )
        t.assert_true(not visible("other"), "Student isolation")
        t.assert_true(
            query_scalar(
                conn,
                "SELECT COUNT(*) FROM audit_logs WHERE target_table='tuition_discounts' AND target_id=%s",
                (pending["id"],),
            )
            == 2,
            "Exactly two audit records",
        )
        fixed = payload | dict(discountType="fixed", discountValue=550007)
        proposal = post("staff", path, fixed, 201)
        url = f"{path}/{proposal['id']}/decision"
        post(
            "staff",
            f"/staff/invoices/{invoice}/collect",
            {"amount": 1, "paymentMethod": "cash"},
            200,
        )
        t.assert_true(reminders("owner") == [550006], "T07: partial payment reduces discounted debt")
        post("admin", url, approve, 400)
        post("admin", url, {"decision": "rejected"}, 200)
        t.assert_true(
            due()["amount_due"] == 750007 and len(visible("owner")) == 1,
            "Rejection after collection preserves balance and privacy",
        )
        proposal = post("staff", path, fixed | dict(discountValue=550006), 201)
        post("admin", f"{path}/{proposal['id']}/decision", approve, 200)
        t.assert_true(
            due() == dict(amount_due=200001, amount_paid=200001, payment_status="paid"),
            "Exact remaining balance closes invoice",
        )
        t.assert_true(not reminders("owner"), "TB01: no reminder after settlement")
        post("staff", path, payload, 400)
        execute_stmt(
            conn,
            "UPDATE tuition_invoices SET amount_due=800000,amount_refunded=1,payment_status='partial' WHERE id=%s",
            (invoice,),
        )
        post("staff", path, payload, 400)
        execute_stmt(
            conn,
            """UPDATE tuition_invoices SET amount_paid=0,amount_refunded=0,
                              payment_status='unpaid' WHERE id=%s""",
            (invoice,),
        )
        proposal = post("staff", path, payload | dict(discountValue=100), 201)
        post("admin", f"{path}/{proposal['id']}/decision", approve, 200)
        t.assert_true(
            due() == dict(amount_due=0, amount_paid=0, payment_status="paid"),
            "Full scholarship closes an unpaid invoice without cash",
        )
        t.assert_true(
            query_scalar(
                conn,
                "SELECT COUNT(*) FROM tuition_payments WHERE invoice_id=%s",
                (invoice,),
            )
            == 1,
            "Only the explicit collection produced a ledger entry",
        )
    finally:
        if invoice:
            execute_stmt(
                conn,
                """DELETE a FROM audit_logs a JOIN tuition_discounts d ON d.id=a.target_id
                                  WHERE a.target_table='tuition_discounts' AND d.invoice_id=%s""",
                (invoice,),
            )
            execute_stmt(
                conn, "DELETE FROM tuition_discounts WHERE invoice_id=%s", (invoice,)
            )
            execute_stmt(
                conn, "DELETE FROM tuition_payments WHERE invoice_id=%s", (invoice,)
            )
            execute_stmt(
                conn, "DELETE FROM refund_requests WHERE invoice_id=%s", (invoice,)
            )
            execute_stmt(conn, "DELETE FROM tuition_invoices WHERE id=%s", (invoice,))
        conn.close()
    print(f"HP02 passed={t.passed} failed={t.failed}")
    return int(t.failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
