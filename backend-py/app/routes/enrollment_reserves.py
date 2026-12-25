"""TS07 & T16: Bảo lưu theo từng lượt học, kiểm tra hạn bảo lưu, chỗ, lịch và chuyển số dư đúng 1 lần khi quay lại."""
from __future__ import annotations

import sys
from datetime import date, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.core.auth import is_valid_ymd_date, require_auth, require_roles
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

router = APIRouter(tags=["enrollment-reserves"])

OPEN_CLASS_STATUSES = frozenset({"open", "ongoing"})
VALID_RESERVE_STATUSES = frozenset({"active", "returned", "expired", "cancelled"})


def _today_date() -> date:
    return datetime.now(get_app_timezone()).date()


def _parse_date(raw: Any) -> date | None:
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    if raw is None:
        return None
    text = str(raw).strip()[:10]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _select_reserve_sql() -> str:
    return """SELECT r.id,
                     r.student_id AS studentId,
                     st.student_code AS studentCode,
                     st.full_name AS studentName,
                     st.phone AS studentPhone,
                     r.source_enrollment_id AS sourceEnrollmentId,
                     r.source_class_id AS sourceClassId,
                     sc.class_code AS sourceClassCode,
                     sc.course_id AS sourceCourseId,
                     sco.course_code AS sourceCourseCode,
                     sco.title AS sourceCourseTitle,
                     r.source_invoice_id AS sourceInvoiceId,
                     si.invoice_code AS sourceInvoiceCode,
                     r.reserved_at AS reservedAt,
                     r.expires_at AS expiresAt,
                     r.preserved_balance AS preservedBalance,
                     r.credit_consumed AS creditConsumed,
                     r.credit_applied_amount AS creditAppliedAmount,
                     r.additional_due AS additionalDue,
                     r.excess_credit AS excessCredit,
                     r.status,
                     r.returned_enrollment_id AS returnedEnrollmentId,
                     r.returned_class_id AS returnedClassId,
                     rc.class_code AS returnedClassCode,
                     rco.course_code AS returnedCourseCode,
                     rco.title AS returnedCourseTitle,
                     r.returned_invoice_id AS returnedInvoiceId,
                     ri.invoice_code AS returnedInvoiceCode,
                     ri.payment_status AS returnedInvoiceStatus,
                     r.returned_at AS returnedAt,
                     r.reason,
                     r.return_note AS returnNote,
                     cu.full_name AS createdByName,
                     ru.full_name AS returnedByName,
                     r.created_at AS createdAt
              FROM enrollment_reserves r
              JOIN students st ON st.id = r.student_id
              JOIN classes sc ON sc.id = r.source_class_id
              JOIN courses sco ON sco.id = sc.course_id
              LEFT JOIN tuition_invoices si ON si.id = r.source_invoice_id
              LEFT JOIN classes rc ON rc.id = r.returned_class_id
              LEFT JOIN courses rco ON rco.id = rc.course_id
              LEFT JOIN tuition_invoices ri ON ri.id = r.returned_invoice_id
              LEFT JOIN users cu ON cu.id = r.created_by_user_id
              LEFT JOIN users ru ON ru.id = r.returned_by_user_id"""


def _format_reserve_row(row: dict[str, Any]) -> dict[str, Any]:
    out = serialize_row(row)
    today = _today_date()
    exp = _parse_date(row.get("expiresAt"))
    status = str(out["status"])
    credit_consumed = bool(int(out.get("creditConsumed") or 0))
    is_expired = status == "expired" or (status == "active" and exp is not None and exp < today)
    effective_status = "expired" if (status == "active" and is_expired) else status
    days_remaining = (exp - today).days if exp is not None else 0

    out["creditConsumed"] = credit_consumed
    out["isExpired"] = is_expired
    out["effectiveStatus"] = effective_status
    out["daysRemaining"] = days_remaining
    out["canReturn"] = status == "active" and not is_expired and not credit_consumed
    return out


def _select_reserve(conn: Connection, reserve_id: int) -> dict[str, Any] | None:
    row = query_one(conn, f"{_select_reserve_sql()} WHERE r.id = %s LIMIT 1", (reserve_id,))
    return _format_reserve_row(row) if row is not None else None


@router.get("/reserves")
def list_enrollment_reserves(
    request: Request,
    studentId: str | None = Query(default=None),
    status: str | None = Query(default=None),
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
                raise ApiError(
                    "FORBIDDEN",
                    "Học viên chỉ được xem hồ sơ bảo lưu của chính mình.",
                    403,
                )
        clauses.append("r.student_id = %s")
        params.append(int(own_sid))
    elif studentId is not None and studentId.strip() != "":
        req_sid = parse_strict_int(studentId)
        if req_sid is None or req_sid <= 0:
            raise ApiError("VALIDATION_ERROR", "studentId không hợp lệ.", 400)
        clauses.append("r.student_id = %s")
        params.append(req_sid)

    if status is not None and status.strip() != "":
        st_val = status.strip().lower()
        if st_val not in VALID_RESERVE_STATUSES:
            raise ApiError("VALIDATION_ERROR", "Trạng thái bảo lưu không hợp lệ.", 400)
        if st_val == "expired":
            clauses.append("(r.status = 'expired' OR (r.status = 'active' AND r.expires_at < %s))")
            params.append(_today_date().isoformat())
        elif st_val == "active":
            clauses.append("(r.status = 'active' AND r.expires_at >= %s)")
            params.append(_today_date().isoformat())
        else:
            clauses.append("r.status = %s")
            params.append(st_val)

    raw_rows = query_all(
        conn,
        f"{_select_reserve_sql()} WHERE {' AND '.join(clauses)} ORDER BY r.id DESC LIMIT 200",
        tuple(params),
    )
    items = [_format_reserve_row(r) for r in raw_rows]
    summary = {
        "total": len(items),
        "active": sum(1 for i in items if i["effectiveStatus"] == "active"),
        "expired": sum(1 for i in items if i["effectiveStatus"] == "expired"),
        "returned": sum(1 for i in items if i["effectiveStatus"] == "returned"),
        "cancelled": sum(1 for i in items if i["effectiveStatus"] == "cancelled"),
    }
    return success_response({"items": items, "summary": summary})


@router.post("/reserves")
def create_enrollment_reserve(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    """Reserve a single confirmed enrollment, preserving balance & leaving other enrollments untouched."""
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    enrollment_id = parse_strict_int(body.get("enrollmentId")) or 0
    reason = str(body.get("reason") or "").strip()
    raw_expires = str(body.get("expiresAt") or "").strip()

    if enrollment_id <= 0:
        raise ApiError("VALIDATION_ERROR", "Vui lòng chọn lượt ghi danh cần bảo lưu.", 400)
    if reason == "":
        raise ApiError("VALIDATION_ERROR", "Vui lòng nhập lý do bảo lưu.", 400)
    if len(reason) > 500:
        raise ApiError("VALIDATION_ERROR", "Lý do bảo lưu tối đa 500 ký tự.", 400)

    today = _today_date()
    if raw_expires == "":
        expires_at = (today + timedelta(days=180)).isoformat()
    else:
        if not is_valid_ymd_date(raw_expires):
            raise ApiError("VALIDATION_ERROR", "Hạn bảo lưu phải theo định dạng YYYY-MM-DD.", 400)
        expires_at = raw_expires

    begin_tx(conn)
    try:
        enr = query_one(
            conn,
            """SELECT e.id, e.student_id, e.class_id, e.status, e.quoted_fee,
                      st.student_code, st.full_name AS student_name,
                      c.class_code, c.course_id
               FROM enrollments e
               JOIN students st ON st.id = e.student_id
               JOIN classes c ON c.id = e.class_id
               WHERE e.id = %s
               LIMIT 1 FOR UPDATE""",
            (enrollment_id,),
        )
        if enr is None:
            rollback_tx(conn)
            raise ApiError("NOT_FOUND", "Không tìm thấy lượt ghi danh.", 404)

        if str(enr["status"]) != "confirmed":
            rollback_tx(conn)
            raise ApiError(
                "ENROLLMENT_NOT_RESERVABLE",
                f"Chỉ có thể bảo lưu lượt ghi danh ở trạng thái 'confirmed' (hiện tại: '{enr['status']}').",
                409,
            )

        existing_res = query_one(
            conn,
            "SELECT id FROM enrollment_reserves WHERE source_enrollment_id = %s LIMIT 1 FOR UPDATE",
            (enrollment_id,),
        )
        if existing_res is not None:
            rollback_tx(conn)
            raise ApiError("ALREADY_RESERVED", "Lượt ghi danh này đã có hồ sơ bảo lưu.", 409)

        src_inv = query_one(
            conn,
            """SELECT id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status
               FROM tuition_invoices WHERE enrollment_id = %s LIMIT 1 FOR UPDATE""",
            (enrollment_id,),
        )
        source_invoice_id: int | None = None
        source_refundable = 0
        if src_inv is not None:
            source_invoice_id = int(src_inv["id"])
            agg = fetch_invoice_refund_aggregates(conn, source_invoice_id, for_update=True)
            acct = compute_invoice_accounting(src_inv, agg)
            if acct["hasLegacyUnreconciledRefund"]:
                rollback_tx(conn)
                raise ApiError(
                    "RECONCILIATION_REQUIRED",
                    "Hóa đơn có khoản hoàn lịch sử chưa đối soát; không thể bảo lưu.",
                    409,
                )
            pending_ref = query_one(
                conn,
                "SELECT id FROM refund_requests WHERE invoice_id = %s AND status = 'pending' LIMIT 1 FOR UPDATE",
                (source_invoice_id,),
            )
            if pending_ref is not None:
                rollback_tx(conn)
                raise ApiError(
                    "REFUND_PENDING_ON_SOURCE",
                    "Hóa đơn đang có đề nghị hoàn tiền chờ duyệt; cần xử lý trước khi bảo lưu.",
                    409,
                )
            source_refundable = int(acct["refundableBalance"])

        # Prior credit carried into this enrollment via class transfer (TS05)
        prior_transfer_credit = int(
            query_scalar(
                conn,
                "SELECT COALESCE(SUM(credit_applied), 0) FROM class_transfers WHERE to_enrollment_id = %s",
                (enrollment_id,),
            )
            or 0
        )
        # Rule 05: reserve credit can ONLY be transferred once — do NOT re-preserve a previously returned reserve credit!
        preserved_balance = source_refundable + prior_transfer_credit

        # Mark ONLY this enrollment as reserved (releases seat; other enrollments of student are untouched!)
        execute_stmt(
            conn,
            "UPDATE enrollments SET status = 'reserved' WHERE id = %s",
            (enrollment_id,),
        )

        # Close remaining unpaid balance on source invoice WITHOUT altering amount_paid (real cash collected)
        if src_inv is not None and str(src_inv["payment_status"]) in {"unpaid", "partial"}:
            execute_stmt(
                conn,
                "UPDATE tuition_invoices SET amount_due = amount_paid, payment_status = 'paid' WHERE id = %s",
                (source_invoice_id,),
            )

        reserve_id, _ = execute_stmt(
            conn,
            """INSERT INTO enrollment_reserves
               (student_id, source_enrollment_id, source_class_id, source_invoice_id,
                expires_at, preserved_balance, credit_consumed, status, reason, created_by_user_id)
               VALUES (%s, %s, %s, %s, %s, %s, 0, 'active', %s, %s)""",
            (
                enr["student_id"],
                enrollment_id,
                enr["class_id"],
                source_invoice_id,
                expires_at,
                preserved_balance,
                reason,
                user["id"],
            ),
        )

        record_audit_log_strict(
            conn,
            user,
            "CREATE_ENROLLMENT_RESERVE",
            "enrollment_reserves",
            reserve_id,
            f"Bảo lưu lượt ghi danh #{enrollment_id} ({enr['student_code']} - {enr['class_code']}), hạn {expires_at}, số dư bảo lưu {format_vnd(preserved_balance)} đ",
        )
        commit_tx(conn)
    except ApiError:
        if in_transaction(conn):
            rollback_tx(conn)
        raise
    except Exception as exc:
        if in_transaction(conn):
            rollback_tx(conn)
        print(f"[IFBBPRO create_reserve] {exc}", file=sys.stderr)
        raise ApiError("SERVER_ERROR", "Không thể tạo hồ sơ bảo lưu.", 500) from exc

    created = _select_reserve(conn, reserve_id)
    return success_response(
        created,
        f"Đã bảo lưu lớp {enr['class_code']} đến {expires_at} (số dư bảo lưu: {format_vnd(preserved_balance)} đ).",
        201,
    )


@router.get("/reserves/{reserve_id}/return-preview")
def preview_reserve_return(
    reserve_id: int,
    request: Request,
    targetClassId: str = Query(...),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    to_cls_id = parse_strict_int(targetClassId) or 0
    if to_cls_id <= 0:
        raise ApiError("VALIDATION_ERROR", "Vui lòng chọn lớp học đích để quay lại.", 400)

    res_row = _select_reserve(conn, reserve_id)
    if res_row is None:
        raise ApiError("NOT_FOUND", "Không tìm thấy hồ sơ bảo lưu.", 404)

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
    target_fee = (
        int(to_cls["tuition_fee"])
        if to_cls.get("tuition_fee") is not None
        else int(to_cls["promo_fee"] or 0)
    )
    preserved = int(res_row["preservedBalance"])
    credit_applied = 0 if res_row["creditConsumed"] else min(preserved, target_fee)
    additional_due = max(0, target_fee - credit_applied)
    excess_credit = 0 if res_row["creditConsumed"] else max(0, preserved - credit_applied)

    block_reason: str | None = None
    if res_row["creditConsumed"] or res_row["status"] == "returned":
        block_reason = "Hồ sơ bảo lưu này đã hoàn tất quay lại học; số dư bảo lưu chỉ được chuyển một lần."
    elif res_row["isExpired"]:
        block_reason = f"Hồ sơ bảo lưu đã quá hạn ({res_row['expiresAt']})."
    elif res_row["status"] != "active":
        block_reason = f"Hồ sơ bảo lưu đang ở trạng thái '{res_row['status']}', không thể quay lại."
    elif int(res_row["sourceClassId"]) == to_cls_id:
        block_reason = "Vui lòng chọn lớp học mới khác với lớp đã bảo lưu trước đó."
    elif str(to_cls["status"]) not in OPEN_CLASS_STATUSES:
        block_reason = f"Lớp đích {to_cls['class_code']} hiện không mở nhận học viên."
    elif max_s > 0 and occ >= max_s:
        block_reason = f"Lớp đích {to_cls['class_code']} đã đủ sĩ số ({occ}/{max_s})."

    return success_response(
        {
            "reserveId": reserve_id,
            "studentId": int(res_row["studentId"]),
            "studentCode": str(res_row["studentCode"]),
            "studentName": str(res_row["studentName"]),
            "sourceClassCode": str(res_row["sourceClassCode"]),
            "expiresAt": str(res_row["expiresAt"]),
            "isExpired": bool(res_row["isExpired"]),
            "creditConsumed": bool(res_row["creditConsumed"]),
            "targetClassId": to_cls_id,
            "targetClassCode": str(to_cls["class_code"]),
            "targetCourseTitle": str(to_cls["course_title"]),
            "targetOccupiedSeats": occ,
            "targetMaxStudents": max_s,
            "targetSeatsRemaining": rem,
            "targetFee": target_fee,
            "preservedBalance": preserved,
            "creditApplied": credit_applied,
            "additionalDue": additional_due,
            "excessCredit": excess_credit,
            "canReturn": block_reason is None,
            "blockReason": block_reason,
        }
    )


@router.post("/reserves/{reserve_id}/return")
def return_from_reserve(
    reserve_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    """Return a reserved student into a new class: validates expiry, seat, LH04 schedule, and one-time credit use."""
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    target_class_id = parse_strict_int(body.get("targetClassId")) or 0
    return_note = str(body.get("note") or "").strip()

    if target_class_id <= 0:
        raise ApiError("VALIDATION_ERROR", "Vui lòng chọn lớp đích để học viên quay lại.", 400)
    if len(return_note) > 500:
        raise ApiError("VALIDATION_ERROR", "Ghi chú tối đa 500 ký tự.", 400)

    with schedule_mutex(conn):
        return _execute_return_tx(conn, user, reserve_id, target_class_id, return_note)


def _execute_return_tx(
    conn: Connection,
    user: dict[str, Any],
    reserve_id: int,
    target_class_id: int,
    return_note: str,
) -> JSONResponse:
    begin_tx(conn)
    try:
        # Lock target class first, then reserve row (consistent deadlock-free order)
        to_cls = query_one(
            conn,
            """SELECT c.id, c.course_id, c.class_code, c.status, c.max_students,
                      c.tuition_fee, co.promo_fee, co.course_code, co.title AS course_title
               FROM classes c
               JOIN courses co ON co.id = c.course_id
               WHERE c.id = %s
               LIMIT 1 FOR UPDATE""",
            (target_class_id,),
        )
        if to_cls is None:
            rollback_tx(conn)
            raise ApiError("NOT_FOUND", "Không tìm thấy lớp học đích.", 404)

        res = query_one(
            conn,
            """SELECT r.id, r.student_id, r.source_enrollment_id, r.source_class_id,
                      r.expires_at, r.preserved_balance, r.credit_consumed, r.status,
                      st.student_code, st.full_name AS student_name,
                      sc.class_code AS source_class_code
               FROM enrollment_reserves r
               JOIN students st ON st.id = r.student_id
               JOIN classes sc ON sc.id = r.source_class_id
               WHERE r.id = %s
               LIMIT 1 FOR UPDATE""",
            (reserve_id,),
        )
        if res is None:
            rollback_tx(conn)
            raise ApiError("NOT_FOUND", "Không tìm thấy hồ sơ bảo lưu.", 404)

        # Rule 05 & T16: one-time credit transfer enforcement!
        if int(res["credit_consumed"] or 0) == 1 or str(res["status"]) == "returned":
            rollback_tx(conn)
            raise ApiError(
                "RESERVE_CREDIT_ALREADY_USED",
                "Số dư bảo lưu của hồ sơ này đã được chuyển một lần trước đó và không thể sử dụng lại.",
                409,
            )
        if str(res["status"]) != "active":
            rollback_tx(conn)
            raise ApiError(
                "RESERVE_NOT_ACTIVE",
                f"Hồ sơ bảo lưu đang ở trạng thái '{res['status']}', không thể nhận học lại.",
                409,
            )

        # Rule 05 & T16: strict expiry check (Asia/Ho_Chi_Minh date)
        exp_date = _parse_date(res["expires_at"])
        today = _today_date()
        if exp_date is not None and exp_date < today:
            rollback_tx(conn)
            raise ApiError(
                "RESERVE_EXPIRED",
                f"Hồ sơ bảo lưu đã hết hạn vào ngày {exp_date.isoformat()}, không thể nhận học lại.",
                409,
            )

        if int(res["source_class_id"]) == target_class_id:
            rollback_tx(conn)
            raise ApiError(
                "SAME_CLASS_RETURN",
                "Vui lòng chọn lớp học mới khác với lớp cũ đã bảo lưu để giữ nguyên lịch sử.",
                400,
            )

        if str(to_cls["status"]) not in OPEN_CLASS_STATUSES:
            rollback_tx(conn)
            raise ApiError(
                "CLASS_NOT_OPEN",
                f"Lớp đích {to_cls['class_code']} hiện không mở nhận học viên.",
                400,
            )

        student_id = int(res["student_id"])

        # Rule 02: prevent duplicate active enrollment in target class or target course
        existing_enr = query_one(
            conn,
            """SELECT id, status FROM enrollments
               WHERE student_id = %s AND class_id = %s
               LIMIT 1 FOR UPDATE""",
            (student_id, target_class_id),
        )
        if existing_enr is not None:
            ex_st = str(existing_enr["status"])
            if ex_st in {"confirmed", "pending"}:
                rollback_tx(conn)
                raise ApiError(
                    "ALREADY_ENROLLED",
                    f"Học viên đã có ghi danh hiệu lực tại lớp {to_cls['class_code']}.",
                    409,
                )
            if ex_st in {"reserved", "transferred"}:
                rollback_tx(conn)
                raise ApiError(
                    "ENROLLMENT_STATUS_LOCKED",
                    f"Lớp {to_cls['class_code']} đã có lịch sử bảo lưu/chuyển lớp của học viên này.",
                    409,
                )

        dup_course = query_one(
            conn,
            """SELECT e.id, c.class_code
               FROM enrollments e
               JOIN classes c ON c.id = e.class_id
               WHERE e.student_id = %s
                 AND c.course_id = %s
                 AND c.status IN ('open', 'ongoing')
                 AND e.status IN ('confirmed', 'pending')
               LIMIT 1 FOR UPDATE""",
            (student_id, to_cls["course_id"]),
        )
        if dup_course is not None:
            rollback_tx(conn)
            raise ApiError(
                "ALREADY_ENROLLED_IN_COURSE",
                f"Học viên đang có lượt học hiệu lực tại lớp {dup_course['class_code']} cùng khóa học.",
                409,
            )

        # Seat check under class lock
        occ = int(
            query_scalar(
                conn,
                "SELECT COUNT(*) FROM enrollments WHERE class_id = %s AND status IN ('confirmed', 'pending')",
                (target_class_id,),
            )
            or 0
        )
        max_s = int(to_cls["max_students"] or 0)
        if max_s > 0 and occ >= max_s:
            rollback_tx(conn)
            raise ApiError(
                "CLASS_FULL",
                f"Lớp đích {to_cls['class_code']} đã đủ sĩ số ({occ}/{max_s}).",
                409,
            )

        # Rule 04 / LH04: check student schedule conflicts against ALL other currently active courses!
        validate_enrollment(conn, target_class_id, student_id)

        target_fee = (
            int(to_cls["tuition_fee"])
            if to_cls.get("tuition_fee") is not None
            else int(to_cls["promo_fee"] or 0)
        )
        preserved = int(res["preserved_balance"] or 0)
        credit_applied = min(preserved, target_fee)
        additional_due = max(0, target_fee - credit_applied)
        excess_credit = max(0, preserved - credit_applied)

        if existing_enr is not None and str(existing_enr["status"]) == "cancelled":
            returned_enr_id = int(existing_enr["id"])
            execute_stmt(
                conn,
                """UPDATE enrollments
                   SET status = 'confirmed', quoted_fee = %s, enrolled_at = NOW()
                   WHERE id = %s""",
                (target_fee, returned_enr_id),
            )
        else:
            returned_enr_id, _ = execute_stmt(
                conn,
                """INSERT INTO enrollments (student_id, class_id, status, quoted_fee)
                   VALUES (%s, %s, 'confirmed', %s)""",
                (student_id, target_class_id, target_fee),
            )

        # Rule 06: invoice amount_due = additional_due, amount_paid = 0 (NEVER fake new cash revenue!)
        due_date = (datetime.now(get_app_timezone()) + timedelta(days=7)).strftime("%Y-%m-%d")
        ret_inv_code = f"PT-RET-{returned_enr_id:06d}"
        ret_inv_status = "paid" if additional_due == 0 else "unpaid"
        ret_inv_id, _ = execute_stmt(
            conn,
            """INSERT INTO tuition_invoices
               (enrollment_id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status, due_date)
               VALUES (%s, %s, %s, 0, 0, %s, %s)""",
            (returned_enr_id, ret_inv_code, additional_due, ret_inv_status, due_date),
        )

        # Mark reserve returned & credit_consumed = 1 strictly ONCE!
        execute_stmt(
            conn,
            """UPDATE enrollment_reserves
               SET status = 'returned',
                   credit_consumed = 1,
                   credit_applied_amount = %s,
                   additional_due = %s,
                   excess_credit = %s,
                   returned_enrollment_id = %s,
                   returned_class_id = %s,
                   returned_invoice_id = %s,
                   returned_at = NOW(),
                   return_note = %s,
                   returned_by_user_id = %s
               WHERE id = %s""",
            (
                credit_applied,
                additional_due,
                excess_credit,
                returned_enr_id,
                target_class_id,
                ret_inv_id,
                return_note or None,
                user["id"],
                reserve_id,
            ),
        )

        record_audit_log_strict(
            conn,
            user,
            "RETURN_FROM_RESERVE",
            "enrollment_reserves",
            reserve_id,
            (
                f"Nhận học lại {res['student_code']}: bảo lưu #{reserve_id} ({res['source_class_code']}) -> "
                f"{to_cls['class_code']} (cấn trừ 1 lần {format_vnd(credit_applied)} đ, thu thêm {format_vnd(additional_due)} đ, phiếu {ret_inv_code})"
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
        print(f"[IFBBPRO return_from_reserve] {exc}", file=sys.stderr)
        raise ApiError("SERVER_ERROR", "Không thể xử lý quay lại sau bảo lưu.", 500) from exc

    updated = _select_reserve(conn, reserve_id)
    assert updated is not None
    return success_response(
        {
            "reserve": updated,
            "returnedEnrollmentId": returned_enr_id,
            "returnedInvoiceId": ret_inv_id,
            "returnedInvoiceCode": ret_inv_code,
            "creditApplied": credit_applied,
            "additionalDue": additional_due,
            "excessCredit": excess_credit,
        },
        f"Đã tiếp nhận {res['student_name']} quay lại lớp {to_cls['class_code']} (cấn trừ 1 lần {format_vnd(credit_applied)} đ, phải thu thêm {format_vnd(additional_due)} đ).",
        201,
    )
