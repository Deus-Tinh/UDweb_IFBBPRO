from typing import Any

from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.core.tuition_helpers import (
    compute_invoice_accounting,
    fetch_invoice_refund_aggregates,
)
from app.db import execute_stmt, query_all, query_one, serialize_rows, transaction
from app.responses import ApiError, format_vnd, parse_strict_int


def list_discounts(conn: Connection, actor: dict[str, Any]) -> list[dict[str, Any]]:
    student = actor["role"] == "student"
    internal = (
        ""
        if student
        else """
        , d.reason, d.decision_note AS decisionNote,
          d.requested_by_user_id AS requestedByUserId, d.approved_by_user_id AS approvedByUserId
    """
    )
    scope = "WHERE e.student_id = %s AND d.status = 'approved'" if student else ""
    rows = query_all(
        conn,
        f"""SELECT d.id, d.invoice_id AS invoiceId, i.invoice_code AS invoiceCode,
                   s.full_name AS studentName, d.discount_category AS discountCategory,
                   d.discount_type AS discountType, d.discount_value AS discountValue,
                   d.computed_amount AS computedAmount, d.amount_due_before AS amountDueBefore,
                   d.amount_due_after AS amountDueAfter, d.status,
                   d.created_at AS createdAt, d.decided_at AS decidedAt
                   {internal}
            FROM tuition_discounts d
            JOIN tuition_invoices i ON i.id = d.invoice_id
            JOIN enrollments e ON e.id = i.enrollment_id
            JOIN students s ON s.id = e.student_id
            {scope}
            ORDER BY d.id DESC""",
        (actor["studentId"],) if student else (),
    )
    return serialize_rows(rows)


def _lock_invoice(conn: Connection, invoice_id: int) -> dict[str, Any]:
    invoice = query_one(
        conn,
        """SELECT id, invoice_code, payment_status, amount_due, amount_paid, amount_refunded
           FROM tuition_invoices WHERE id = %s FOR UPDATE""",
        (invoice_id,),
    )
    if invoice is None:
        raise ApiError("NOT_FOUND", "Không tìm thấy phiếu thu.", 404)
    return invoice


def _compute_amount(
    conn: Connection, invoice: dict[str, Any], kind: str, value: int
) -> int:
    invoice_id = invoice["id"]
    aggregates = fetch_invoice_refund_aggregates(conn, invoice_id, for_update=True)
    accounting = compute_invoice_accounting(invoice, aggregates)
    if not accounting["remainingBalance"]:
        raise ApiError(
            "INVOICE_CLOSED", "Phiếu thu đã đóng hoặc đã phát sinh hoàn phí.", 400
        )
    if query_one(
        conn,
        """SELECT id FROM refund_requests
           WHERE invoice_id = %s AND status = 'pending' LIMIT 1 FOR UPDATE""",
        (invoice_id,),
    ):
        raise ApiError(
            "REFUND_ALREADY_PENDING", "Phiếu thu đang chờ duyệt hoàn phí.", 409
        )

    # Round half up to whole VND without floating-point arithmetic.
    amount = (invoice["amount_due"] * value + 50) // 100 if kind == "percent" else value
    if amount <= 0:
        raise ApiError("VALIDATION_ERROR", "Số tiền giảm phải từ 1 đồng.", 400)
    if amount > accounting["remainingBalance"]:
        raise ApiError(
            "DISCOUNT_EXCEEDS_BALANCE", "Mức giảm vượt công nợ còn lại.", 400
        )
    return amount


def create_discount(
    conn: Connection, actor: dict[str, Any], body: dict[str, Any]
) -> dict[str, Any]:
    invoice_id = parse_strict_int(body.get("invoiceId")) or 0
    category = body.get("discountCategory")
    kind = body.get("discountType")
    value = parse_strict_int(body.get("discountValue")) or 0
    reason = body.get("reason")
    if (
        not 1 <= invoice_id <= 4294967295
        or category not in ("scholarship", "sibling", "early_bird", "policy", "special")
        or kind not in ("percent", "fixed")
        or value <= 0
        or (kind == "percent" and value > 100)
        or not isinstance(reason, str)
        or not 1 <= len(reason.strip()) <= 255
    ):
        raise ApiError(
            "VALIDATION_ERROR",
            "Phiếu thu, loại, mức giảm hoặc lý do không hợp lệ.",
            400,
        )

    with transaction(conn):
        invoice = _lock_invoice(conn, invoice_id)
        amount = _compute_amount(conn, invoice, kind, value)
        if query_one(
            conn,
            """SELECT id FROM tuition_discounts
               WHERE invoice_id = %s AND status = 'pending' LIMIT 1 FOR UPDATE""",
            (invoice_id,),
        ):
            raise ApiError(
                "DISCOUNT_ALREADY_PENDING", "Phiếu thu đang chờ duyệt miễn giảm.", 409
            )
        before = invoice["amount_due"]
        discount_id, _ = execute_stmt(
            conn,
            """INSERT INTO tuition_discounts
               (invoice_id, discount_category, discount_type, discount_value, computed_amount,
                amount_due_before, amount_due_after, reason, requested_by_user_id, status)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'pending')""",
            (
                invoice_id,
                category,
                kind,
                value,
                amount,
                before,
                before - amount,
                reason.strip(),
                actor["id"],
            ),
        )
        record_audit_log_strict(
            conn,
            actor,
            "CREATE_TUITION_DISCOUNT",
            "tuition_discounts",
            discount_id,
            f"Đề nghị giảm {format_vnd(amount)} đ cho phiếu {invoice['invoice_code']} [{category}]",
        )
    return {"id": discount_id, "status": "pending"}


def decide_discount(
    conn: Connection, actor: dict[str, Any], discount_id: int, body: dict[str, Any]
) -> dict[str, Any]:
    decision = body.get("decision")
    note = body.get("decisionNote")
    if decision not in ("approved", "rejected") or (
        note is not None and (not isinstance(note, str) or len(note.strip()) > 255)
    ):
        raise ApiError("VALIDATION_ERROR", "Quyết định hoặc ghi chú không hợp lệ.", 400)

    # Resolve the invoice first so collection, refunds and discounts all lock it first.
    lookup = query_one(
        conn, "SELECT invoice_id FROM tuition_discounts WHERE id = %s", (discount_id,)
    )
    if not lookup:
        raise ApiError("NOT_FOUND", "Không tìm thấy đề nghị miễn giảm.", 404)
    with transaction(conn):
        invoice = _lock_invoice(conn, lookup["invoice_id"])
        item = query_one(
            conn,
            """SELECT requested_by_user_id, status, discount_type, discount_value, computed_amount,
                      amount_due_before, amount_due_after FROM tuition_discounts
               WHERE id = %s AND invoice_id = %s FOR UPDATE""",
            (discount_id, invoice["id"]),
        )
        if not item:
            raise ApiError("NOT_FOUND", "Không tìm thấy đề nghị miễn giảm.", 404)
        if item["requested_by_user_id"] == actor["id"]:
            raise ApiError(
                "SELF_APPROVAL_FORBIDDEN", "Không được tự duyệt đề nghị của mình.", 403
            )
        if item["status"] != "pending":
            raise ApiError("ALREADY_DECIDED", "Đề nghị đã được xử lý.", 400)

        approved = decision == "approved"
        if approved:
            amount = _compute_amount(
                conn, invoice, item["discount_type"], item["discount_value"]
            )
            after = invoice["amount_due"] - amount
            if (
                item["amount_due_before"] != invoice["amount_due"]
                or item["computed_amount"] != amount
                or item["amount_due_after"] != after
            ):
                raise ApiError(
                    "INVOICE_CHANGED", "Học phí đã thay đổi, cần lập lại đề nghị.", 409
                )
            status = (
                "paid" if after == invoice["amount_paid"] else invoice["payment_status"]
            )
            execute_stmt(
                conn,
                "UPDATE tuition_invoices SET amount_due = %s, payment_status = %s WHERE id = %s",
                (after, status, invoice["id"]),
            )
        execute_stmt(
            conn,
            """UPDATE tuition_discounts SET status = %s, approved_by_user_id = %s,
               decision_note = %s, decided_at = NOW() WHERE id = %s""",
            (decision, actor["id"], (note or "").strip() or None, discount_id),
        )
        record_audit_log_strict(
            conn,
            actor,
            "APPROVE_TUITION_DISCOUNT" if approved else "REJECT_TUITION_DISCOUNT",
            "tuition_discounts",
            discount_id,
            f"{'Duyệt' if approved else 'Từ chối'} giảm {format_vnd(item['computed_amount'])} đ "
            f"cho phiếu {invoice['invoice_code']}",
        )
    return {"id": discount_id, "status": decision}
