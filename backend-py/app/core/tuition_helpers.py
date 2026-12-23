from __future__ import annotations

from typing import Any

from pymysql.connections import Connection

from app.db import query_scalar

INVOICE_AGGREGATE_COLUMNS_SQL = """
    ti.amount_refunded AS rawAmountRefunded,
    COALESCE((SELECT SUM(r.amount) FROM refund_requests r
              WHERE r.invoice_id = ti.id AND r.status = 'approved'), 0) AS approvedRefundAmount,
    COALESCE((SELECT SUM(tp.amount) FROM tuition_payments tp
              WHERE tp.invoice_id = ti.id AND tp.entry_type = 'refund' AND tp.disbursement_status = 'disbursed'), 0) AS disbursedRefundAmount,
    COALESCE((SELECT SUM(tp.amount) FROM tuition_payments tp
              WHERE tp.invoice_id = ti.id AND tp.entry_type = 'refund' AND tp.disbursement_status = 'pending_payout'), 0) AS pendingPayoutAmount,
    COALESCE((SELECT SUM(r.amount) FROM refund_requests r
              WHERE r.invoice_id = ti.id AND r.status = 'approved'
                AND NOT EXISTS (
                    SELECT 1 FROM tuition_payments tp
                    WHERE tp.refund_request_id = r.id AND tp.entry_type = 'refund'
                )), 0) AS unledgeredApprovedAmount
"""


def classify_refund_payout_status(
    status: str, disbursement_status: str | None
) -> str | None:
    """
    Distinguish explicit ledger-backed payout state from legacy approved refunds
    that have no tuition_payments refund row yet.
    """
    if status != "approved":
        return None
    if disbursement_status == "disbursed":
        return "disbursed"
    if disbursement_status == "pending_payout":
        return "pending_payout"
    return "legacy_unreconciled"


def fetch_invoice_refund_aggregates(
    conn: Connection, invoice_id: int, *, for_update: bool = False
) -> dict[str, int]:
    lock_clause = " FOR UPDATE" if for_update else ""
    approved_sum = int(
        query_scalar(
            conn,
            f"SELECT COALESCE(SUM(amount), 0) FROM refund_requests WHERE invoice_id = %s AND status = 'approved'{lock_clause}",
            (invoice_id,),
        )
        or 0
    )
    disbursed_sum = int(
        query_scalar(
            conn,
            f"SELECT COALESCE(SUM(amount), 0) FROM tuition_payments WHERE invoice_id = %s AND entry_type = 'refund' AND disbursement_status = 'disbursed'{lock_clause}",
            (invoice_id,),
        )
        or 0
    )
    pending_payout_sum = int(
        query_scalar(
            conn,
            f"SELECT COALESCE(SUM(amount), 0) FROM tuition_payments WHERE invoice_id = %s AND entry_type = 'refund' AND disbursement_status = 'pending_payout'{lock_clause}",
            (invoice_id,),
        )
        or 0
    )
    unledgered_approved_sum = int(
        query_scalar(
            conn,
            f"""SELECT COALESCE(SUM(r.amount), 0)
                FROM refund_requests r
                WHERE r.invoice_id = %s AND r.status = 'approved'
                  AND NOT EXISTS (
                      SELECT 1 FROM tuition_payments tp
                      WHERE tp.refund_request_id = r.id AND tp.entry_type = 'refund'
                  ){lock_clause}""",
            (invoice_id,),
        )
        or 0
    )
    return {
        "approvedRefundAmount": approved_sum,
        "disbursedRefundAmount": disbursed_sum,
        "pendingPayoutAmount": pending_payout_sum,
        "unledgeredApprovedAmount": unledgered_approved_sum,
    }


def compute_invoice_accounting(
    inv_row: dict[str, Any], aggregates: dict[str, int] | None = None
) -> dict[str, Any]:
    """
    Compute voucher-backed tuition accounting for an invoice:
    - netPaid = amountPaid - disbursedRefundAmount (approved pending_payout is NOT subtracted until disbursed)
    - amountRefunded = disbursedRefundAmount (backwards-compatible field aligned with actual disbursed cash out)
    - refundableBalance reserves disbursed + pending_payout + legacy_unreconciled refunds
    - remainingBalance never re-opens from a refund
    """
    amount_due = int(
        inv_row["amountDue"] if "amountDue" in inv_row else inv_row["amount_due"]
    )
    amount_paid = int(
        inv_row["amountPaid"] if "amountPaid" in inv_row else inv_row["amount_paid"]
    )
    raw_invoice_refunded = int(
        inv_row.get(
            "rawAmountRefunded",
            inv_row.get("amount_refunded", inv_row.get("amountRefunded", 0)),
        )
        or 0
    )
    payment_status = str(
        inv_row["paymentStatus"]
        if "paymentStatus" in inv_row
        else inv_row["payment_status"]
    )

    src = aggregates if aggregates is not None else inv_row
    approved_refund_amount = int(src.get("approvedRefundAmount") or 0)
    disbursed_refund_amount = int(src.get("disbursedRefundAmount") or 0)
    pending_payout_amount = int(src.get("pendingPayoutAmount") or 0)
    unledgered_approved_amount = int(src.get("unledgeredApprovedAmount") or 0)

    legacy_unreconciled_refund_amount = max(
        unledgered_approved_amount,
        max(0, raw_invoice_refunded - disbursed_refund_amount),
    )
    has_legacy_unreconciled_refund = legacy_unreconciled_refund_amount > 0 or (
        payment_status in {"partially_refunded", "refunded"}
        and disbursed_refund_amount == 0
        and pending_payout_amount == 0
    )

    amount_refunded = disbursed_refund_amount
    net_paid = max(0, amount_paid - disbursed_refund_amount)
    reserved_refund_amount = max(
        raw_invoice_refunded,
        disbursed_refund_amount
        + pending_payout_amount
        + legacy_unreconciled_refund_amount,
    )
    # BUG-10/11: an invoice that still carries an unreconciled legacy refund is
    # locked for new refund requests/approvals until reconciled, so nothing is
    # refundable while that amount is unresolved.
    refundable_balance = (
        0
        if payment_status == "refunded" or has_legacy_unreconciled_refund
        else max(0, amount_paid - reserved_refund_amount)
    )
    is_closed = (
        payment_status in {"paid", "partially_refunded", "refunded"}
        or reserved_refund_amount > 0
        or approved_refund_amount > 0
    )
    remaining_balance = 0 if is_closed else max(0, amount_due - amount_paid)

    return {
        "amountDue": amount_due,
        "amountPaid": amount_paid,
        "amountRefunded": amount_refunded,
        "approvedRefundAmount": approved_refund_amount,
        "pendingPayoutAmount": pending_payout_amount,
        "disbursedRefundAmount": disbursed_refund_amount,
        "legacyUnreconciledRefundAmount": legacy_unreconciled_refund_amount,
        "hasLegacyUnreconciledRefund": has_legacy_unreconciled_refund,
        "netPaid": net_paid,
        "remainingBalance": remaining_balance,
        "refundableBalance": refundable_balance,
    }


def compute_amount_refunded_after_payout(
    raw_amount_refunded_before: int,
    aggregates_before: dict[str, int],
    disbursed_after: int,
) -> int:
    """
    Value to store in tuition_invoices.amount_refunded after confirming a payout.

    The column may still hold an invoice-only legacy refund amount that has no
    linked tuition_payments voucher. That portion must be kept (never overwritten
    by the ledger sum), and the stored value must never shrink.
    """
    invoice_only_legacy = max(
        0,
        int(raw_amount_refunded_before)
        - int(aggregates_before.get("disbursedRefundAmount") or 0),
    )
    return max(int(raw_amount_refunded_before), invoice_only_legacy + int(disbursed_after))


def enrich_invoice_row(inv_row: dict[str, Any]) -> dict[str, Any]:
    accounting = compute_invoice_accounting(inv_row)
    cleaned = dict(inv_row)
    cleaned.pop("rawAmountRefunded", None)
    cleaned.pop("unledgeredApprovedAmount", None)
    cleaned.update(accounting)
    return cleaned


def enrich_refund_row(rf_row: dict[str, Any]) -> dict[str, Any]:
    cleaned = dict(rf_row)
    payout_status = classify_refund_payout_status(
        str(cleaned.get("status") or ""),
        cleaned.get("disbursementStatus"),
    )
    cleaned["payoutStatus"] = payout_status
    if "invoiceRawAmountRefunded" in cleaned or "invoiceDisbursedRefundAmount" in cleaned:
        inv_paid = int(cleaned.get("invoiceAmountPaid") or 0)
        inv_disbursed = int(cleaned.get("invoiceDisbursedRefundAmount") or 0)
        cleaned["invoiceAmountRefunded"] = inv_disbursed
        cleaned["invoiceNetPaid"] = max(0, inv_paid - inv_disbursed)
        cleaned.pop("invoiceRawAmountRefunded", None)
    return cleaned
