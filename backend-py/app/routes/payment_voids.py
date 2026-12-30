"""HP04: cancel one receipt without removing the original ledger entry."""

from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.core.auth import require_auth, require_roles
from app.core.tuition_helpers import fetch_invoice_refund_aggregates
from app.db import (
    execute_stmt,
    get_db,
    query_all,
    query_one,
    serialize_rows,
    transaction,
)
from app.responses import ApiError, get_json_body, parse_strict_int, success_response

router = APIRouter(prefix="/payment-voids", tags=["payment-voids"])


def _lock_receipt(conn: Connection, payment_id: int):
    # All cash operations lock the invoice before any child rows.
    invoice = query_one(
        conn,
        """SELECT id, amount_paid, amount_refunded, payment_status
        FROM tuition_invoices WHERE id=(SELECT invoice_id FROM tuition_payments WHERE id=%s)
        FOR UPDATE""",
        (payment_id,),
    )
    if not invoice:
        raise ApiError("NOT_FOUND", "Không tìm thấy giao dịch.", 404)
    receipt = query_one(
        conn,
        """SELECT id,amount,reference_code FROM tuition_payments
        WHERE id=%s AND invoice_id=%s AND entry_type='payment'
        AND disbursement_status='recorded' FOR UPDATE""",
        (payment_id, invoice["id"]),
    )
    if not receipt:
        raise ApiError("INVALID_RECEIPT", "Chỉ hủy được giao dịch thu học phí.", 400)
    return invoice, receipt


def _check_balance(conn: Connection, invoice: dict, receipt: dict):
    iid = invoice["id"]
    if (
        invoice["amount_refunded"]
        or invoice["payment_status"] in ("refunded", "partially_refunded")
        or any(fetch_invoice_refund_aggregates(conn, iid, for_update=True).values())
        or query_one(
            conn,
            "SELECT id FROM refund_requests WHERE invoice_id=%s AND status='pending' LIMIT 1 FOR UPDATE",
            (iid,),
        )
    ):
        raise ApiError(
            "REFUND_CONFLICT", "Hóa đơn đang xử lý hoặc đã phát sinh hoàn phí.", 409
        )
    if query_one(
        conn,
        "SELECT id FROM class_transfers WHERE source_invoice_id=%s LIMIT 1 FOR UPDATE",
        (iid,),
    ) or query_one(
        conn,
        "SELECT id FROM enrollment_reserves WHERE source_invoice_id=%s LIMIT 1 FOR UPDATE",
        (iid,),
    ):
        raise ApiError(
            "CREDIT_CONFLICT",
            "Khoản thu đã liên quan đến chuyển lớp hoặc bảo lưu. Cần đối soát trước.",
            409,
        )
    ledger = query_one(
        conn,
        """SELECT COALESCE(SUM(p.amount),0) AS total,
        MAX(IF(p.id<>%s,p.transacted_at,NULL)) AS last_paid
        FROM tuition_payments p LEFT JOIN tuition_payment_voids v
        ON v.active_payment_id=p.id AND v.status='approved'
        WHERE p.invoice_id=%s AND p.entry_type='payment' AND v.id IS NULL FOR UPDATE""",
        (receipt["id"], iid),
    )
    if (
        not ledger
        or ledger["total"] != invoice["amount_paid"]
        or not 0 < receipt["amount"] <= invoice["amount_paid"]
    ):
        raise ApiError(
            "RECONCILIATION_REQUIRED",
            "Sổ thu lệch với hóa đơn. Cần đối soát trước khi hủy.",
            409,
        )
    return ledger["last_paid"]


@router.get("")
def list_voids(request: Request, conn: Connection = Depends(get_db)) -> JSONResponse:
    actor = require_auth(conn, request)
    require_roles(actor, ("staff", "admin"))
    rows = query_all(
        conn,
        """SELECT v.id,v.payment_id AS paymentId,v.reason,v.status,
        v.created_at AS createdAt,v.decided_at AS decidedAt,v.decision_note AS decisionNote,
        maker.full_name AS requestedBy,reviewer.full_name AS decidedBy,
        p.reference_code AS referenceCode,p.amount,p.transacted_at AS transactedAt,
        i.invoice_code AS invoiceCode,s.full_name AS studentName
        FROM tuition_payment_voids v JOIN tuition_payments p ON p.id=v.payment_id
        JOIN tuition_invoices i ON i.id=p.invoice_id JOIN enrollments e ON e.id=i.enrollment_id
        JOIN students s ON s.id=e.student_id JOIN users maker ON maker.id=v.requested_by_user_id
        LEFT JOIN users reviewer ON reviewer.id=v.decided_by_user_id ORDER BY v.id DESC""",
    )
    receipts = []
    if actor["role"] == "staff":
        receipts = query_all(
            conn,
            """SELECT p.id AS paymentId, p.reference_code AS referenceCode,
                      p.transacted_at AS transactedAt, p.amount, i.invoice_code AS invoiceCode,
                      s.full_name AS studentName
               FROM tuition_payments p JOIN tuition_invoices i ON i.id=p.invoice_id
               JOIN enrollments e ON e.id=i.enrollment_id JOIN students s ON s.id=e.student_id
               WHERE p.entry_type='payment' AND p.disbursement_status='recorded'
                 AND i.amount_refunded=0 AND i.amount_paid>=p.amount
                 AND NOT EXISTS (SELECT 1 FROM tuition_payment_voids v WHERE v.active_payment_id=p.id)
                 AND NOT EXISTS (SELECT 1 FROM refund_requests r WHERE r.invoice_id=i.id AND r.status <> 'rejected')
                 AND NOT EXISTS (SELECT 1 FROM class_transfers c WHERE c.source_invoice_id=i.id)
                 AND NOT EXISTS (SELECT 1 FROM enrollment_reserves b WHERE b.source_invoice_id=i.id)
               ORDER BY p.id DESC""",
        )
    return success_response({"requests": serialize_rows(rows), "receipts": serialize_rows(receipts)})


@router.post("")
def request_void(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = require_auth(conn, request)
    require_roles(actor, ("staff",))
    payment_id = parse_strict_int(body.get("paymentId")) or 0
    reason = body.get("reason")
    if (
        not 1 <= payment_id <= 4294967295
        or not isinstance(reason, str)
        or not 1 <= len(reason.strip()) <= 255
    ):
        raise ApiError(
            "VALIDATION_ERROR", "Chọn phiếu thu và nhập lý do từ 1 đến 255 ký tự.", 400
        )
    with transaction(conn):
        inv, payment = _lock_receipt(conn, payment_id)
        if query_one(
            conn,
            "SELECT id FROM tuition_payment_voids WHERE active_payment_id=%s FOR UPDATE",
            (payment_id,),
        ):
            raise ApiError("VOID_EXISTS", "Phiếu đã hủy hoặc đang chờ duyệt hủy.", 409)
        _check_balance(conn, inv, payment)
        vid, _ = execute_stmt(
            conn,
            """INSERT INTO tuition_payment_voids
           (payment_id,requested_by_user_id,reason) VALUES (%s,%s,%s)""",
            (payment_id, actor["id"], reason.strip()),
        )
        record_audit_log_strict(
            conn,
            actor,
            "REQUEST_PAYMENT_VOID",
            "tuition_payment_voids",
            vid,
            f"Đề nghị hủy giao dịch #{payment_id}, hóa đơn #{inv['id']}, {payment['amount']} đ",
        )
    return success_response({"id": vid, "status": "pending"}, status_code=201)


@router.post("/{void_id}/decision")
def decide_void(
    void_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = require_auth(conn, request)
    require_roles(actor, ("admin",))
    decision = body.get("decision")
    note = body.get("decisionNote") if body.get("decisionNote") is not None else ""
    if (
        decision not in ("approved", "rejected")
        or not isinstance(note, str)
        or len(note.strip()) > 255
    ):
        raise ApiError("VALIDATION_ERROR", "Quyết định hoặc ghi chú không hợp lệ.", 400)
    row = query_one(
        conn, "SELECT payment_id FROM tuition_payment_voids WHERE id=%s", (void_id,)
    )
    if not row:
        raise ApiError("NOT_FOUND", "Không tìm thấy yêu cầu hủy phiếu.", 404)
    pid = row["payment_id"]
    with transaction(conn):
        inv, payment = _lock_receipt(conn, pid)
        item = query_one(
            conn,
            """SELECT requested_by_user_id,status FROM tuition_payment_voids
            WHERE id=%s AND payment_id=%s FOR UPDATE""",
            (void_id, pid),
        )
        if not item or item["status"] != "pending":
            raise ApiError("ALREADY_DECIDED", "Yêu cầu đã được xử lý.", 409)
        if item["requested_by_user_id"] == actor["id"]:
            raise ApiError(
                "SELF_APPROVAL_FORBIDDEN", "Không được tự duyệt yêu cầu của mình.", 403
            )
        approved = decision == "approved"
        if approved:
            last_paid = _check_balance(conn, inv, payment)
            paid = inv["amount_paid"] - payment["amount"]
            execute_stmt(
                conn,
                """UPDATE tuition_invoices SET amount_paid=%s,payment_status=%s,
                paid_at=%s WHERE id=%s""",
                (paid, "partial" if paid else "unpaid", last_paid, inv["id"]),
            )
        execute_stmt(
            conn,
            """UPDATE tuition_payment_voids SET status=%s,decided_by_user_id=%s,
            decision_note=%s,decided_at=NOW() WHERE id=%s""",
            (decision, actor["id"], note.strip() or None, void_id),
        )
        record_audit_log_strict(
            conn,
            actor,
            "APPROVE_PAYMENT_VOID" if approved else "REJECT_PAYMENT_VOID",
            "tuition_payment_voids",
            void_id,
            f"Giao dịch #{pid}, hóa đơn #{inv['id']}, {payment['amount']} đ, {decision}",
        )
    return success_response({"id": void_id, "status": decision})
