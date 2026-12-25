"""TS05: Chuyển lớp và xử lý chênh lệch học phí (Quy tắc 02, 04, 06, 08)."""
from __future__ import annotations

import sys
from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.core.auth import require_auth, require_roles
from app.core.schedule_conflicts import schedule_mutex, validate_enrollment
from app.core.schedule_helpers import get_app_timezone
from app.core.tuition_helpers import (
    compute_invoice_accounting,
    fetch_invoice_refund_aggregates,
)
from app.db import (
    begin_tx,
    commit_tx,
    execute_stmt,
    get_db,
    in_transaction,
    query_all,
    query_one,
    query_scalar,
    rollback_tx,
    serialize_row,
    serialize_rows,
)
from app.responses import ApiError, format_vnd, get_json_body, parse_strict_int, success_response

router = APIRouter(tags=["class-transfers"])

OPEN_CLASS_STATUSES = frozenset({"open", "ongoing"})
TRANSFERABLE_ENROLLMENT_STATUSES = frozenset({"confirmed", "pending"})


def _resolve_enrollment_fee(enr: dict[str, Any]) -> int:
    if enr.get("quoted_fee") is not None:
        return int(enr["quoted_fee"])
    if enr.get("class_tuition_fee") is not None:
        return int(enr["class_tuition_fee"])
    return int(enr.get("promo_fee") or 0)


def _resolve_class_fee(cls: dict[str, Any]) -> int:
    if cls.get("tuition_fee") is not None:
        return int(cls["tuition_fee"])
    return int(cls.get("promo_fee") or 0)


def _compute_transfer_financials(
    conn: Connection,
    *,
    from_enr: dict[str, Any],
    to_cls: dict[str, Any],
    for_update: bool = False,
) -> dict[str, Any]:
    """Compute Rule 06 fee delta & credit offset without counting internal transfer as new revenue."""
    from_fee = _resolve_enrollment_fee(from_enr)
    to_fee = _resolve_class_fee(to_cls)
    fee_delta = to_fee - from_fee

    lock_sql = " FOR UPDATE" if for_update else ""
    src_inv = query_one(
        conn,
        f"""SELECT id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status
            FROM tuition_invoices
            WHERE enrollment_id = %s
            LIMIT 1{lock_sql}""",
        (from_enr["id"],),
    )

    prior_credit_in = int(
        query_scalar(
            conn,
            "SELECT COALESCE(SUM(credit_applied), 0) FROM class_transfers WHERE to_enrollment_id = %s",
            (from_enr["id"],),
        )
        or 0
    )

    source_refundable = 0
    has_legacy_unreconciled = False
    has_pending_refund = False
    if src_inv is not None:
        agg = fetch_invoice_refund_aggregates(conn, int(src_inv["id"]), for_update=for_update)
        acct = compute_invoice_accounting(src_inv, agg)
        source_refundable = int(acct["refundableBalance"])
        has_legacy_unreconciled = bool(acct["hasLegacyUnreconciledRefund"])
        pending_ref = query_one(
            conn,
            f"SELECT id FROM refund_requests WHERE invoice_id = %s AND status = 'pending' LIMIT 1{lock_sql}",
            (src_inv["id"],),
        )
        has_pending_refund = pending_ref is not None

    transferable_credit = prior_credit_in + source_refundable

    if str(from_enr["status"]) == "pending" and src_inv is None:
        return {
            "sourceInvoice": None,
            "sourceRefundable": 0,
            "priorCreditIn": prior_credit_in,
            "hasLegacyUnreconciled": False,
            "hasPendingRefund": False,
            "fromFee": from_fee,
            "toFee": to_fee,
            "feeDelta": fee_delta,
            "transferableCredit": 0,
            "creditApplied": 0,
            "additionalDue": 0,
            "excessCredit": 0,
            "settlementType": "no_invoice",
        }

    credit_applied = min(transferable_credit, to_fee)
    additional_due = max(0, to_fee - credit_applied)
    excess_credit = max(0, transferable_credit - to_fee)

    if additional_due > 0:
        settlement_type = "additional_due"
    elif excess_credit > 0:
        settlement_type = "credit_excess"
    else:
        settlement_type = "even"

    return {
        "sourceInvoice": src_inv,
        "sourceRefundable": source_refundable,
        "priorCreditIn": prior_credit_in,
        "hasLegacyUnreconciled": has_legacy_unreconciled,
        "hasPendingRefund": has_pending_refund,
        "fromFee": from_fee,
        "toFee": to_fee,
        "feeDelta": fee_delta,
        "transferableCredit": transferable_credit,
        "creditApplied": credit_applied,
        "additionalDue": additional_due,
        "excessCredit": excess_credit,
        "settlementType": settlement_type,
    }


def _select_transfer_sql() -> str:
    return """SELECT ct.id,
                     ct.student_id AS studentId,
                     st.student_code AS studentCode,
                     st.full_name AS studentName,
                     st.phone AS studentPhone,
                     ct.from_enrollment_id AS fromEnrollmentId,
                     ct.to_enrollment_id AS toEnrollmentId,
                     ct.from_class_id AS fromClassId,
                     fc.class_code AS fromClassCode,
                     fco.course_code AS fromCourseCode,
                     fco.title AS fromCourseTitle,
                     ct.to_class_id AS toClassId,
                     tc.class_code AS toClassCode,
                     tco.course_code AS toCourseCode,
                     tco.title AS toCourseTitle,
                     ct.source_invoice_id AS sourceInvoiceId,
                     si.invoice_code AS sourceInvoiceCode,
                     ct.target_invoice_id AS targetInvoiceId,
                     ti.invoice_code AS targetInvoiceCode,
                     ti.payment_status AS targetInvoiceStatus,
                     ct.excess_refund_request_id AS excessRefundRequestId,
                     rr.status AS excessRefundStatus,
                     ct.from_fee AS fromFee,
                     ct.to_fee AS toFee,
                     ct.fee_delta AS feeDelta,
                     ct.transferable_credit AS transferableCredit,
                     ct.credit_applied AS creditApplied,
                     ct.additional_due AS additionalDue,
                     ct.excess_credit AS excessCredit,
                     ct.settlement_type AS settlementType,
                     ct.reason,
                     ct.transferred_by_user_id AS transferredByUserId,
                     u.full_name AS transferredByName,
                     ct.created_at AS createdAt
              FROM class_transfers ct
              JOIN students st ON st.id = ct.student_id
              JOIN classes fc ON fc.id = ct.from_class_id
              JOIN courses fco ON fco.id = fc.course_id
              JOIN classes tc ON tc.id = ct.to_class_id
              JOIN courses tco ON tco.id = tc.course_id
              LEFT JOIN tuition_invoices si ON si.id = ct.source_invoice_id
              LEFT JOIN tuition_invoices ti ON ti.id = ct.target_invoice_id
              LEFT JOIN refund_requests rr ON rr.id = ct.excess_refund_request_id
              LEFT JOIN users u ON u.id = ct.transferred_by_user_id"""


def _select_transfer(conn: Connection, transfer_id: int) -> dict[str, Any] | None:
    row = query_one(conn, f"{_select_transfer_sql()} WHERE ct.id = %s LIMIT 1", (transfer_id,))
    return serialize_row(row) if row is not None else None


@router.get("/class-transfers/eligible-enrollments")
def list_eligible_enrollments(
    request: Request,
    studentId: str | None = Query(default=None),
    classId: str | None = Query(default=None),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    clauses = ["e.status IN ('confirmed', 'pending')"]
    params: list[Any] = []
    if studentId is not None and studentId.strip() != "":
        sid = parse_strict_int(studentId)
        if sid is None or sid <= 0:
            raise ApiError("VALIDATION_ERROR", "studentId không hợp lệ.", 400)
        clauses.append("e.student_id = %s")
        params.append(sid)
    if classId is not None and classId.strip() != "":
        cid = parse_strict_int(classId)
        if cid is None or cid <= 0:
            raise ApiError("VALIDATION_ERROR", "classId không hợp lệ.", 400)
        clauses.append("e.class_id = %s")
        params.append(cid)

    rows = serialize_rows(
        query_all(
            conn,
            f"""SELECT e.id AS enrollmentId,
                       e.student_id AS studentId,
                       st.student_code AS studentCode,
                       st.full_name AS studentName,
                       st.phone AS studentPhone,
                       e.class_id AS classId,
                       c.class_code AS classCode,
                       c.course_id AS courseId,
                       co.course_code AS courseCode,
                       co.title AS courseTitle,
                       c.campus,
                       c.room,
                       c.status AS classStatus,
                       e.status AS enrollmentStatus,
                       COALESCE(e.quoted_fee, c.tuition_fee, co.promo_fee) AS effectiveFee,
                       ti.id AS invoiceId,
                       ti.invoice_code AS invoiceCode,
                       COALESCE(ti.amount_due, 0) AS amountDue,
                       COALESCE(ti.amount_paid, 0) AS amountPaid,
                       ti.payment_status AS paymentStatus,
                       COALESCE((SELECT SUM(ct_in.credit_applied)
                                 FROM class_transfers ct_in
                                 WHERE ct_in.to_enrollment_id = e.id), 0) AS priorCreditIn
                FROM enrollments e
                JOIN students st ON st.id = e.student_id
                JOIN classes c ON c.id = e.class_id
                JOIN courses co ON co.id = c.course_id
                LEFT JOIN tuition_invoices ti ON ti.enrollment_id = e.id
                WHERE {' AND '.join(clauses)}
                ORDER BY e.id DESC
                LIMIT 250""",
            tuple(params),
        )
    )
    return success_response({"items": rows})


@router.get("/class-transfers/preview")
def preview_class_transfer(
    request: Request,
    enrollmentId: str = Query(...),
    targetClassId: str = Query(...),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    enr_id = parse_strict_int(enrollmentId) or 0
    to_cls_id = parse_strict_int(targetClassId) or 0
    if enr_id <= 0 or to_cls_id <= 0:
        raise ApiError("VALIDATION_ERROR", "Vui lòng chọn lượt ghi danh nguồn và lớp đích.", 400)

    from_enr = query_one(
        conn,
        """SELECT e.id, e.student_id, e.class_id, e.status, e.quoted_fee,
                  st.student_code, st.full_name AS student_name,
                  c.course_id, c.class_code, c.tuition_fee AS class_tuition_fee,
                  co.promo_fee, co.course_code, co.title AS course_title
           FROM enrollments e
           JOIN students st ON st.id = e.student_id
           JOIN classes c ON c.id = e.class_id
           JOIN courses co ON co.id = c.course_id
           WHERE e.id = %s LIMIT 1""",
        (enr_id,),
    )
    if from_enr is None:
        raise ApiError("NOT_FOUND", "Không tìm thấy lượt ghi danh nguồn.", 404)

    to_cls = query_one(
        conn,
        """SELECT c.id, c.course_id, c.class_code, c.status, c.max_students,
                  c.tuition_fee, co.promo_fee, co.course_code, co.title AS course_title
           FROM classes c
           JOIN courses co ON co.id = c.course_id
           WHERE c.id = %s LIMIT 1""",
        (to_cls_id,),
    )
    if to_cls is None:
        raise ApiError("NOT_FOUND", "Không tìm thấy lớp học đích.", 404)

    occ = int(
        query_scalar(
            conn,
            "SELECT COUNT(*) FROM enrollments WHERE class_id = %s AND status IN ('confirmed', 'pending')",
            (to_cls_id,),
        )
        or 0
    )
    max_s = int(to_cls["max_students"] or 0)
    rem = max(0, max_s - occ)

    fin = _compute_transfer_financials(conn, from_enr=from_enr, to_cls=to_cls, for_update=False)

    block_reason: str | None = None
    if str(from_enr["status"]) not in TRANSFERABLE_ENROLLMENT_STATUSES:
        block_reason = f"Lượt ghi danh nguồn đang ở trạng thái '{from_enr['status']}', không thể chuyển."
    elif int(from_enr["class_id"]) == to_cls_id:
        block_reason = "Lớp đích trùng với lớp hiện tại của học viên."
    elif str(to_cls["status"]) not in OPEN_CLASS_STATUSES:
        block_reason = "Lớp đích không ở trạng thái mở hoặc đang học."
    elif max_s > 0 and occ >= max_s:
        block_reason = f"Lớp đích {to_cls['class_code']} đã đủ sĩ số ({occ}/{max_s})."
    elif fin["hasLegacyUnreconciled"]:
        block_reason = "Hóa đơn lớp nguồn có khoản hoàn lịch sử chưa đối soát chứng từ."
    elif fin["hasPendingRefund"]:
        block_reason = "Hóa đơn lớp nguồn đang có đề nghị hoàn tiền chờ Admin duyệt."

    return success_response(
        {
            "enrollmentId": enr_id,
            "studentId": int(from_enr["student_id"]),
            "studentCode": str(from_enr["student_code"]),
            "studentName": str(from_enr["student_name"]),
            "fromClassId": int(from_enr["class_id"]),
            "fromClassCode": str(from_enr["class_code"]),
            "fromCourseTitle": str(from_enr["course_title"]),
            "toClassId": to_cls_id,
            "toClassCode": str(to_cls["class_code"]),
            "toCourseTitle": str(to_cls["course_title"]),
            "targetOccupiedSeats": occ,
            "targetMaxStudents": max_s,
            "targetSeatsRemaining": rem,
            "fromFee": fin["fromFee"],
            "toFee": fin["toFee"],
            "feeDelta": fin["feeDelta"],
            "transferableCredit": fin["transferableCredit"],
            "creditApplied": fin["creditApplied"],
            "additionalDue": fin["additionalDue"],
            "excessCredit": fin["excessCredit"],
            "settlementType": fin["settlementType"],
            "canTransfer": block_reason is None,
            "blockReason": block_reason,
        }
    )


@router.get("/class-transfers")
def list_class_transfers(
    request: Request,
    studentId: str | None = Query(default=None),
    classId: str | None = Query(default=None),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff", "student"))

    clauses = ["1 = 1"]
    params: list[Any] = []

    if user["role"] == "student":
        own_sid = user.get("studentId")
        if own_sid is None:
            raise ApiError("PROFILE_NOT_LINKED", "Tài khoản học viên chưa liên kết hồ sơ.", 403)
        if studentId is not None and studentId.strip() != "":
            req_sid = parse_strict_int(studentId)
            if req_sid is None or req_sid <= 0:
                raise ApiError("VALIDATION_ERROR", "studentId không hợp lệ.", 400)
            if req_sid != int(own_sid):
                raise ApiError("FORBIDDEN", "Học viên chỉ được xem lịch sử chuyển lớp của chính mình.", 403)
        clauses.append("ct.student_id = %s")
        params.append(int(own_sid))
    elif studentId is not None and studentId.strip() != "":
        req_sid = parse_strict_int(studentId)
        if req_sid is None or req_sid <= 0:
            raise ApiError("VALIDATION_ERROR", "studentId không hợp lệ.", 400)
        clauses.append("ct.student_id = %s")
        params.append(req_sid)

    if classId is not None and classId.strip() != "":
        cid = parse_strict_int(classId)
        if cid is None or cid <= 0:
            raise ApiError("VALIDATION_ERROR", "classId không hợp lệ.", 400)
        clauses.append("(ct.from_class_id = %s OR ct.to_class_id = %s)")
        params.extend([cid, cid])

    items = serialize_rows(
        query_all(
            conn,
            f"{_select_transfer_sql()} WHERE {' AND '.join(clauses)} ORDER BY ct.id DESC LIMIT 200",
            tuple(params),
        )
    )
    return success_response({"items": items})


@router.post("/class-transfers")
def create_class_transfer(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    """Atomically transfer a student between classes, preserving history & settling fee delta per Rule 06."""
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    enrollment_id = parse_strict_int(body.get("enrollmentId")) or 0
    target_class_id = parse_strict_int(body.get("targetClassId")) or 0
    reason = str(body.get("reason") or "").strip()
    auto_request_excess_refund = body.get("autoRequestExcessRefund", False)

    if enrollment_id <= 0 or target_class_id <= 0:
        raise ApiError("VALIDATION_ERROR", "Vui lòng chọn lượt ghi danh nguồn và lớp học đích.", 400)
    if reason == "":
        raise ApiError("VALIDATION_ERROR", "Vui lòng nhập lý do chuyển lớp.", 400)
    if len(reason) > 500:
        raise ApiError("VALIDATION_ERROR", "Lý do chuyển lớp tối đa 500 ký tự.", 400)
    if not isinstance(auto_request_excess_refund, bool):
        raise ApiError("VALIDATION_ERROR", "autoRequestExcessRefund phải là kiểu boolean.", 400)

    with schedule_mutex(conn):
        return _execute_transfer_tx(
            conn,
            user,
            enrollment_id,
            target_class_id,
            reason,
            auto_request_excess_refund,
        )


def _execute_transfer_tx(
    conn: Connection,
    user: dict[str, Any],
    enrollment_id: int,
    target_class_id: int,
    reason: str,
    auto_request_excess_refund: bool,
) -> JSONResponse:
    begin_tx(conn)
    try:
        # Read source class_id first so we lock BOTH classes in monotonic ascending ID order
        enr_peek = query_one(
            conn,
            "SELECT id, student_id, class_id FROM enrollments WHERE id = %s LIMIT 1",
            (enrollment_id,),
        )
        if enr_peek is None:
            rollback_tx(conn)
            raise ApiError("NOT_FOUND", "Không tìm thấy lượt ghi danh nguồn.", 404)

        from_class_id = int(enr_peek["class_id"])
        if from_class_id == target_class_id:
            rollback_tx(conn)
            raise ApiError("SAME_CLASS_TRANSFER", "Lớp học đích không được trùng với lớp hiện tại.", 400)

        # Monotonic lock on both classes to prevent deadlock & last-seat race
        lock_ids = sorted({from_class_id, target_class_id})
        query_all(
            conn,
            "SELECT id FROM classes WHERE id IN %s ORDER BY id ASC FOR UPDATE",
            (tuple(lock_ids),),
        )

        from_enr = query_one(
            conn,
            """SELECT e.id, e.student_id, e.class_id, e.status, e.quoted_fee,
                      st.student_code, st.full_name AS student_name,
                      c.course_id, c.class_code, c.tuition_fee AS class_tuition_fee,
                      co.promo_fee, co.course_code, co.title AS course_title
               FROM enrollments e
               JOIN students st ON st.id = e.student_id
               JOIN classes c ON c.id = e.class_id
               JOIN courses co ON co.id = c.course_id
               WHERE e.id = %s
               LIMIT 1 FOR UPDATE""",
            (enrollment_id,),
        )
        if from_enr is None:
            rollback_tx(conn)
            raise ApiError("NOT_FOUND", "Không tìm thấy lượt ghi danh nguồn.", 404)

        source_status = str(from_enr["status"])
        if source_status not in TRANSFERABLE_ENROLLMENT_STATUSES:
            rollback_tx(conn)
            raise ApiError(
                "ENROLLMENT_NOT_TRANSFERABLE",
                f"Lượt ghi danh hiện ở trạng thái '{source_status}', chỉ có thể chuyển lớp khi đang ở trạng thái 'confirmed' hoặc 'pending'.",
                409,
            )

        to_cls = query_one(
            conn,
            """SELECT c.id, c.course_id, c.class_code, c.status, c.max_students,
                      c.tuition_fee, co.promo_fee, co.course_code, co.title AS course_title
               FROM classes c
               JOIN courses co ON co.id = c.course_id
               WHERE c.id = %s LIMIT 1""",
            (target_class_id,),
        )
        if to_cls is None:
            rollback_tx(conn)
            raise ApiError("NOT_FOUND", "Không tìm thấy lớp học đích.", 404)

        if str(to_cls["status"]) not in OPEN_CLASS_STATUSES:
            rollback_tx(conn)
            raise ApiError(
                "CLASS_NOT_OPEN",
                f"Lớp đích {to_cls['class_code']} hiện không mở nhận học viên (trạng thái: {to_cls['status']}).",
                400,
            )

        student_id = int(from_enr["student_id"])

        # Rule 02: prevent duplicate active enrollment in target class or another active class of target course
        existing_target_enr = query_one(
            conn,
            """SELECT id, status FROM enrollments
               WHERE student_id = %s AND class_id = %s
               LIMIT 1 FOR UPDATE""",
            (student_id, target_class_id),
        )
        if existing_target_enr is not None:
            ex_st = str(existing_target_enr["status"])
            if ex_st in {"confirmed", "pending"}:
                rollback_tx(conn)
                raise ApiError(
                    "ALREADY_ENROLLED",
                    f"Học viên đã có lượt ghi danh hiệu lực tại lớp đích {to_cls['class_code']}.",
                    409,
                )
            if ex_st in {"reserved", "transferred"}:
                rollback_tx(conn)
                raise ApiError(
                    "ENROLLMENT_STATUS_LOCKED",
                    f"Học viên đã có lịch sử bảo lưu/chuyển lớp tại lớp {to_cls['class_code']}, không thể ghi đè lịch sử cũ.",
                    409,
                )

        if int(to_cls["course_id"]) != int(from_enr["course_id"]):
            dup_course = query_one(
                conn,
                """SELECT e.id, c.class_code
                   FROM enrollments e
                   JOIN classes c ON c.id = e.class_id
                   WHERE e.student_id = %s
                     AND c.course_id = %s
                     AND c.status IN ('open', 'ongoing')
                     AND e.status IN ('confirmed', 'pending')
                     AND e.id <> %s
                   LIMIT 1 FOR UPDATE""",
                (student_id, to_cls["course_id"], enrollment_id),
            )
            if dup_course is not None:
                rollback_tx(conn)
                raise ApiError(
                    "ALREADY_ENROLLED_IN_COURSE",
                    f"Học viên đã có lượt ghi danh hiệu lực tại lớp {dup_course['class_code']} thuộc khóa học đích.",
                    409,
                )

        # Target class seat capacity check under lock
        target_occ = int(
            query_scalar(
                conn,
                "SELECT COUNT(*) FROM enrollments WHERE class_id = %s AND status IN ('confirmed', 'pending')",
                (target_class_id,),
            )
            or 0
        )
        target_max = int(to_cls["max_students"] or 0)
        if target_max > 0 and target_occ >= target_max:
            rollback_tx(conn)
            raise ApiError(
                "CLASS_FULL",
                f"Lớp đích {to_cls['class_code']} đã đủ sĩ số ({target_occ}/{target_max}).",
                409,
            )

        # Financial & refund reconciliation checks under lock
        fin = _compute_transfer_financials(conn, from_enr=from_enr, to_cls=to_cls, for_update=True)
        if fin["hasLegacyUnreconciled"]:
            rollback_tx(conn)
            raise ApiError(
                "RECONCILIATION_REQUIRED",
                "Hóa đơn lớp nguồn có khoản hoàn lịch sử chưa đối soát; cần đối soát trước khi chuyển lớp.",
                409,
            )
        if fin["hasPendingRefund"]:
            rollback_tx(conn)
            raise ApiError(
                "REFUND_PENDING_ON_SOURCE",
                "Hóa đơn lớp nguồn đang có đề nghị hoàn tiền chờ duyệt; cần xử lý dứt điểm trước khi chuyển lớp.",
                409,
            )
        if auto_request_excess_refund and fin["excessCredit"] > 0 and user["role"] != "staff":
            rollback_tx(conn)
            raise ApiError(
                "FORBIDDEN",
                "Theo nguyên tắc Maker-Checker, chỉ Giáo vụ được lập đề nghị hoàn tiền chênh lệch.",
                403,
            )

        # Step A: mark old enrollment as 'transferred' FIRST (releases source seat, preserves history,
        # and excludes old class from validate_enrollment so same-shift transfers are allowed!)
        execute_stmt(
            conn,
            "UPDATE enrollments SET status = 'transferred' WHERE id = %s",
            (enrollment_id,),
        )

        # Step B: check LH04 schedule & campus travel conflicts against all OTHER active classes
        validate_enrollment(conn, target_class_id, student_id)

        # Step C: create or reactivate target enrollment
        to_fee = fin["toFee"]
        if existing_target_enr is not None and str(existing_target_enr["status"]) == "cancelled":
            to_enrollment_id = int(existing_target_enr["id"])
            execute_stmt(
                conn,
                """UPDATE enrollments
                   SET status = %s, quoted_fee = %s, enrolled_at = NOW()
                   WHERE id = %s""",
                (source_status, to_fee, to_enrollment_id),
            )
        else:
            to_enrollment_id, _ = execute_stmt(
                conn,
                """INSERT INTO enrollments (student_id, class_id, status, quoted_fee)
                   VALUES (%s, %s, %s, %s)""",
                (student_id, target_class_id, source_status, to_fee),
            )

        # Step D: Rule 06 tuition settlement — NEVER count internal credit offset as new cash revenue!
        src_inv = fin["sourceInvoice"]
        source_invoice_id: int | None = int(src_inv["id"]) if src_inv is not None else None
        target_invoice_id: int | None = None
        target_invoice_code: str | None = None
        excess_refund_id: int | None = None

        if fin["settlementType"] != "no_invoice":
            # Close unpaid balance on source invoice WITHOUT mutating amount_paid (actual cash received)
            if src_inv is not None and str(src_inv["payment_status"]) in {"unpaid", "partial"}:
                execute_stmt(
                    conn,
                    """UPDATE tuition_invoices
                       SET amount_due = amount_paid, payment_status = 'paid'
                       WHERE id = %s""",
                    (source_invoice_id,),
                )

            due_date = (datetime.now(get_app_timezone()) + timedelta(days=7)).strftime("%Y-%m-%d")
            target_invoice_code = f"PT-TRF-{to_enrollment_id:06d}"
            additional_due = int(fin["additionalDue"])
            target_inv_status = "paid" if additional_due == 0 else "unpaid"

            existing_t_inv = query_one(
                conn,
                "SELECT id, invoice_code FROM tuition_invoices WHERE enrollment_id = %s LIMIT 1 FOR UPDATE",
                (to_enrollment_id,),
            )
            if existing_t_inv is None:
                target_invoice_id, _ = execute_stmt(
                    conn,
                    """INSERT INTO tuition_invoices
                       (enrollment_id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status, due_date)
                       VALUES (%s, %s, %s, 0, 0, %s, %s)""",
                    (to_enrollment_id, target_invoice_code, additional_due, target_inv_status, due_date),
                )
            else:
                target_invoice_id = int(existing_t_inv["id"])
                target_invoice_code = str(existing_t_inv["invoice_code"])
                execute_stmt(
                    conn,
                    """UPDATE tuition_invoices
                       SET amount_due = %s, payment_status = %s, due_date = %s
                       WHERE id = %s""",
                    (additional_due, target_inv_status, due_date, target_invoice_id),
                )

            # Optional Maker-Checker excess credit refund request (staff only, capped at source_refundable)
            if (
                auto_request_excess_refund
                and fin["excessCredit"] > 0
                and source_invoice_id is not None
                and fin["excessCredit"] <= fin["sourceRefundable"]
            ):
                refund_reason = (
                    f"Hoàn chênh lệch chuyển lớp {from_enr['class_code']} -> {to_cls['class_code']}: {reason}"
                )[:255]
                excess_refund_id, _ = execute_stmt(
                    conn,
                    """INSERT INTO refund_requests
                       (invoice_id, requested_by_user_id, amount, reason, refund_category, status)
                       VALUES (%s, %s, %s, %s, 'course_transfer', 'pending')""",
                    (source_invoice_id, user["id"], int(fin["excessCredit"]), refund_reason),
                )

        transfer_id, _ = execute_stmt(
            conn,
            """INSERT INTO class_transfers
               (student_id, from_enrollment_id, to_enrollment_id,
                from_class_id, to_class_id, source_invoice_id, target_invoice_id,
                excess_refund_request_id, from_fee, to_fee, fee_delta,
                transferable_credit, credit_applied, additional_due, excess_credit,
                settlement_type, reason, transferred_by_user_id)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (
                student_id,
                enrollment_id,
                to_enrollment_id,
                from_class_id,
                target_class_id,
                source_invoice_id,
                target_invoice_id,
                excess_refund_id,
                int(fin["fromFee"]),
                int(fin["toFee"]),
                int(fin["feeDelta"]),
                int(fin["transferableCredit"]),
                int(fin["creditApplied"]),
                int(fin["additionalDue"]),
                int(fin["excessCredit"]),
                str(fin["settlementType"]),
                reason,
                user["id"],
            ),
        )

        record_audit_log_strict(
            conn,
            user,
            "CLASS_TRANSFER",
            "class_transfers",
            transfer_id,
            (
                f"Chuyển lớp {from_enr['student_code']}: {from_enr['class_code']} -> {to_cls['class_code']} "
                f"(cấn trừ {format_vnd(int(fin['creditApplied']))} đ, thu thêm {format_vnd(int(fin['additionalDue']))} đ, "
                f"dư {format_vnd(int(fin['excessCredit']))} đ)"
            )[:255],
        )
        commit_tx(conn)
    except ApiError:
        if in_transaction(conn):
            rollback_tx(conn)
        raise
    except Exception as exc:
        if in_transaction(conn):
            rollback_tx(conn)
        print(f"[IFBBPRO create_class_transfer] {exc}", file=sys.stderr)
        raise ApiError("SERVER_ERROR", "Không thể thực hiện chuyển lớp.", 500) from exc

    record = _select_transfer(conn, transfer_id)
    assert record is not None

    # Fetch updated seat counts on both classes for immediate UI feedback
    from_occ = int(
        query_scalar(
            conn,
            "SELECT COUNT(*) FROM enrollments WHERE class_id = %s AND status IN ('confirmed', 'pending')",
            (from_class_id,),
        )
        or 0
    )
    to_occ = int(
        query_scalar(
            conn,
            "SELECT COUNT(*) FROM enrollments WHERE class_id = %s AND status IN ('confirmed', 'pending')",
            (target_class_id,),
        )
        or 0
    )

    msg = (
        f"Đã chuyển {from_enr['student_name']} từ {from_enr['class_code']} sang {to_cls['class_code']}. "
        + (
            f"Cấn trừ {format_vnd(int(fin['creditApplied']))} đ, cần thu thêm {format_vnd(int(fin['additionalDue']))} đ ({target_invoice_code})."
            if fin["additionalDue"] > 0
            else (
                f"Đã cấn trừ đủ {format_vnd(int(fin['creditApplied']))} đ, còn dư {format_vnd(int(fin['excessCredit']))} đ."
                if fin["excessCredit"] > 0
                else (
                    "Không phát sinh chênh lệch học phí."
                    if fin["settlementType"] == "even"
                    else "Đã chuyển đơn chờ duyệt sang lớp mới (chưa phát sinh phiếu thu)."
                )
            )
        )
    )

    return success_response(
        {
            "transfer": record,
            "fromClassOccupiedSeats": from_occ,
            "toClassOccupiedSeats": to_occ,
        },
        msg,
        201,
    )
