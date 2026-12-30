"""HP04: immutable receipt history and corrected balances across HP02 and HS05."""

import secrets
from qa_helpers import TestTracker, enforce_isolated_qa_env, http_json, parallel_post
from app.core.auth import issue_access_token
from app.db import create_connection, execute_stmt, query_one, query_all, query_scalar


def main():
    base = enforce_isolated_qa_env(__file__)
    conn = create_connection()
    t = TestTracker()
    path = "/payment-voids"
    code = "QA04-" + secrets.token_hex(5)
    iid = None
    try:
        users = query_all(
            conn,
            "SELECT id,email,role,session_version FROM users WHERE is_active=1 ORDER BY id",
        )
        actors = {}
        for row in users:
            actors.setdefault(row["role"], row)
        tokens = {role: issue_access_token(u) for role, u in actors.items()}
        iid, _ = execute_stmt(
            conn,
            """INSERT INTO tuition_invoices(enrollment_id,invoice_code,amount_due,amount_paid,payment_status,due_date)
            VALUES(1,%s,100000,0,'unpaid',CURRENT_DATE)""",
            (code,),
        )
        collect = f"/staff/invoices/{iid}/collect"

        def call(role, url, body=None, status=200):
            r = http_json(
                base,
                "POST" if body is not None else "GET",
                url,
                body,
                token=tokens[role],
            )
            t.assert_true(
                r["status"] == status,
                f"{role} {url} expected {status} got {r['status']} {r['body'].get('code', '')}",
            )
            return r["body"].get("data")

        def balance():
            return query_one(
                conn,
                "SELECT amount_paid,payment_status,amount_due,paid_at FROM tuition_invoices WHERE id=%s",
                (iid,),
            )

        for amount in (0, -1, 0.5, True, 100001):
            call("staff", collect, dict(amount=amount), 400)
        results = parallel_post(base, collect, dict(amount=60000), tokens["staff"])
        t.assert_true(
            sorted(r["status"] for r in results) == [200, 400]
            and balance()["amount_paid"] == 60000,
            "Concurrent collection cannot overpay",
        )
        first = next(
            r["body"]["data"]["paymentId"] for r in results if r["status"] == 200
        )
        d = call(
            "staff",
            "/tuition-discounts",
            dict(
                invoiceId=iid,
                discountType="fixed",
                discountCategory="policy",
                discountValue=10000,
                reason=code,
            ),
            201,
        )
        call(
            "admin", f"/tuition-discounts/{d['id']}/decision", dict(decision="approved")
        )
        call("staff", collect, dict(amount=30001), 400)
        second = call("staff", collect, dict(amount=30000))["paymentId"]
        t.assert_true(
            balance()["payment_status"] == "paid",
            "Invoice closed after discount and two payments",
        )
        req = dict(paymentId=second, reason=code + " wrong receipt")
        for role in ("teacher", "student", "admin"):
            call(role, path, req, 403)
        for role in ("teacher", "student"):
            call(role, path, status=403)
        call("staff", path, dict(req, reason=" "), 400)
        call("staff", path, dict(req, paymentId=4294967295), 404)
        results = parallel_post(base, path, req, tokens["staff"])
        t.assert_true(
            sorted(r["status"] for r in results) == [201, 409],
            "Only one pending request",
        )
        vid = next(r["body"]["data"]["id"] for r in results if r["status"] == 201)
        url = f"{path}/{vid}/decision"
        approve = dict(decision="approved", decisionNote="private-" + code)
        call("staff", url, approve, 403)
        call("admin", url, dict(decision="invalid"), 400)
        change = "UPDATE tuition_payment_voids SET requested_by_user_id=%s WHERE id=%s"
        execute_stmt(conn, change, (actors["admin"]["id"], vid))
        call("admin", url, approve, 403)
        execute_stmt(conn, change, (actors["staff"]["id"], vid))
        refund = call(
            "staff",
            "/staff/refunds",
            dict(invoiceId=iid, amount=5000, reason=code),
            201,
        )
        call("admin", url, approve, 409)
        call(
            "admin",
            f"/admin/refunds/{refund['id']}/decision",
            dict(decision="rejected"),
        )
        call("admin", url, dict(decision="rejected"))
        t.assert_true(
            balance()["amount_paid"] == 90000, "Rejection preserves collected amount"
        )
        vid = call("staff", path, req, 201)["id"]
        url = f"{path}/{vid}/decision"
        results = parallel_post(base, url, approve, tokens["admin"])
        t.assert_true(
            sorted(r["status"] for r in results) == [200, 409],
            "Only one approval takes effect",
        )
        inv = balance()
        t.assert_true(
            inv["amount_due"] == 90000
            and inv["amount_paid"] == 60000
            and inv["payment_status"] == "partial"
            and inv["paid_at"] is not None,
            "Reopens only the voided amount and preserves discount",
        )
        call("staff", path, req, 409)
        rows = [r for r in call("admin", path)["requests"] if r["paymentId"] == second]
        t.assert_true(
            [r["status"] for r in rows] == ["approved", "rejected"],
            "Both decisions preserved",
        )
        choices = {r["paymentId"] for r in call("staff", path)["receipts"]}
        t.assert_true(first in choices and second not in choices, "Only active receipts are selectable")
        overview = call("staff", "/staff/overview")
        t.assert_true(
            any(
                p["id"] == second and p["voidStatus"] == "approved"
                for p in overview["tuitionPayments"]
            ),
            "Staff ledger flags void",
        )
        profile = call("student", "/students/1/profile-360")
        t.assert_true(
            any(
                p["id"] == second and p["voidedAt"]
                for p in profile["tuition"]["payments"]
            )
            and "private-" + code not in str(profile),
            "Student sees void without internal decision",
        )
        t.assert_true(
            any(
                i["id"] == iid and i["remainingBalance"] == 30000
                for i in profile["tuition"]["invoices"]
            ),
            "HS05 correct debt",
        )
        t.assert_true(
            query_scalar(
                conn,
                "SELECT COUNT(*) FROM audit_logs WHERE target_table='tuition_payment_voids' AND target_id=%s",
                (vid,),
            )
            == 2,
            "Audit request and approval once",
        )
        vid = call("staff", path, dict(req, paymentId=first), 201)["id"]
        call("admin", f"{path}/{vid}/decision", approve)
        t.assert_true(
            balance()
            == dict(
                amount_due=90000, amount_paid=0, paid_at=None, payment_status="unpaid"
            ),
            "Last void clears paid_at",
        )
        t.assert_true(
            query_scalar(
                conn,
                "SELECT SUM(amount) FROM tuition_payments WHERE invoice_id=%s",
                (iid,),
            )
            == 90000,
            "Original payment ledger preserved",
        )
        attempt = dict(amount=20000, expectedRemaining=90000)
        results = parallel_post(base, collect, attempt, tokens["staff"])
        t.assert_true(sorted(r["status"] for r in results) == [200, 409],
                      "T08: duplicate partial collection rejected even below the limit")
        call("staff", collect, attempt, 409)
        t.assert_true(balance()["amount_paid"] == 20000 and query_scalar(
            conn, "SELECT COUNT(*) FROM tuition_payments WHERE invoice_id=%s", (iid,)
        ) == 3, "T08: retry creates no ledger entry")
        call("staff", collect, dict(amount=20000, expectedRemaining=70000))
        t.assert_true(balance()["amount_paid"] == 40000, "T07: equal installments allowed after refresh")
        call("staff", collect, dict(amount=50000, expectedRemaining=50000))
        t.assert_true(balance()["payment_status"] == "paid", "Re-collection works")
    finally:
        if iid:
            execute_stmt(
                conn,
                "DELETE v FROM tuition_payment_voids v JOIN tuition_payments p ON p.id=v.payment_id WHERE p.invoice_id=%s",
                (iid,),
            )
            for table in ("tuition_discounts", "tuition_payments", "refund_requests"):
                execute_stmt(conn, f"DELETE FROM {table} WHERE invoice_id=%s", (iid,))
            execute_stmt(conn, "DELETE FROM tuition_invoices WHERE id=%s", (iid,))
        conn.close()
    print(f"HP04 passed={t.passed} failed={t.failed}")
    return int(t.failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
