from __future__ import annotations

import secrets
import sys
from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.audit import record_audit_log, record_audit_log_strict
from app.core.auth import is_valid_ymd_date, require_auth, require_roles
from app.core.calendar import list_calendar
from app.core.facilities import list_facilities, lock_available_room, positive_int
from app.core.schedule_approval import create_single_draft, get_versions, list_reviews, review_schedule
from app.core.schedule_conflicts import schedule_mutex, validate_enrollment
from app.core.schedule_generation import plan_class_schedule
from app.core.schedule_helpers import (
    create_class_session,
    enrich_schedule_row,
    get_app_timezone,
    parse_time_slot_bounds,
)
from app.core.tuition_helpers import (
    INVOICE_AGGREGATE_COLUMNS_SQL,
    compute_invoice_accounting,
    enrich_invoice_row,
    enrich_refund_row,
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
    rollback_tx,
    serialize_rows,
    transaction,
)
from app.responses import (
    ApiError,
    format_vnd,
    get_json_body,
    parse_strict_int,
    success_response,
)

router = APIRouter(prefix="/staff", tags=["staff"])


def _require_staff_or_admin(
    request: Request, conn: Connection = Depends(get_db)
) -> dict[str, Any]:
    user = require_auth(conn, request)
    require_roles(user, ("staff", "admin"))
    return user


def _today_ymd() -> str:
    return datetime.now(get_app_timezone()).strftime("%Y-%m-%d")


@router.get("/facilities")
def staff_list_facilities(
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    _require_staff_or_admin(request, conn)
    return success_response(list_facilities(conn))


@router.get("/calendar")
def staff_calendar(
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    _require_staff_or_admin(request, conn)
    return success_response(list_calendar(conn))


@router.get("/overview")
def staff_overview(
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    _require_staff_or_admin(request, conn)

    courses = serialize_rows(
        query_all(
            conn,
            "SELECT id, course_code AS courseCode, title, promo_fee AS promoFee FROM courses ORDER BY id ASC",
        )
    )
    # Only expose operational teaching fields to Staff (hide qualification/address/bio/contact PII)
    raw_teachers = serialize_rows(
        query_all(
            conn,
            """SELECT id, teacher_code AS teacherCode, full_name AS fullName,
                      specialization, is_active AS isActive
               FROM teachers WHERE is_active = 1 ORDER BY id ASC""",
        )
    )
    teacher_by_id = {
        int(row["id"]): {**row, "courseIds": [], "courseCodes": []}
        for row in raw_teachers
    }
    for qual in query_all(
        conn,
        """SELECT tq.teacher_id AS teacherId, tq.course_id AS courseId,
                  co.course_code AS courseCode
           FROM teacher_qualifications tq
           JOIN courses co ON co.id = tq.course_id
           ORDER BY co.course_code ASC, tq.course_id ASC""",
    ):
        target = teacher_by_id.get(int(qual["teacherId"]))
        if target is not None:
            target["courseIds"].append(int(qual["courseId"]))
            target["courseCodes"].append(str(qual["courseCode"]))
    teachers = list(teacher_by_id.values())
    students = serialize_rows(
        query_all(
            conn,
            "SELECT id, student_code AS studentCode, full_name AS fullName, phone, email, status FROM students ORDER BY id DESC",
        )
    )
    classes = serialize_rows(
        query_all(
            conn,
            """SELECT c.id, c.class_code AS classCode, c.course_id AS courseId, co.title AS courseTitle,
                      c.teacher_id AS teacherId, t.full_name AS teacherName,
                      c.campus, r.campus_id AS campusId, c.room, c.room_id AS roomId, c.start_date AS startDate,
                      c.end_date AS endDate, co.sessions_count AS sessionsCount,
                      c.max_students AS maxStudents, c.status,
                      (SELECT COUNT(*) FROM enrollments e WHERE e.class_id = c.id AND e.status IN ('confirmed', 'pending')) AS studentCount
               FROM classes c
               JOIN courses co ON co.id = c.course_id
               LEFT JOIN teachers t ON t.id = c.teacher_id
               LEFT JOIN rooms r ON r.id = c.room_id
               ORDER BY c.id DESC""",
        )
    )

    raw_schedules = query_all(
        conn,
        """SELECT s.id, s.schedule_code AS scheduleCode, s.class_id AS classId, c.class_code AS classCode,
                  s.title, s.event_date AS eventDate, s.time_slot AS timeSlot,
                  s.start_at AS startAt, s.end_at AS endAt, s.location,
                  s.room_id AS roomId, r.campus_id AS campusId,
                  s.session_status AS sessionStatus, s.checkin_open AS checkinOpen, s.is_locked AS isLocked,
                  c.teacher_id AS primaryTeacherId, pt.full_name AS primaryTeacherName,
                  COALESCE(sa.teacher_id, c.teacher_id) AS teacherId,
                  COALESCE(st.full_name, pt.full_name) AS teacherName,
                  sa.assignment_role AS assignmentRole,
                  (sa.assignment_role = 'substitute') AS isSubstitute,
                  s.makeup_for_schedule_id AS makeupForScheduleId,
                  prev.schedule_code AS makeupForScheduleCode,
                  nxt.id AS replacedByScheduleId,
                  nxt.schedule_code AS replacedByScheduleCode
           FROM schedules s
           JOIN classes c ON c.id = s.class_id
           LEFT JOIN rooms r ON r.id = COALESCE(s.room_id, c.room_id)
           LEFT JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
           LEFT JOIN teachers pt ON pt.id = c.teacher_id
           LEFT JOIN teachers st ON st.id = sa.teacher_id
           LEFT JOIN schedules prev ON prev.id = s.makeup_for_schedule_id
           LEFT JOIN schedules nxt ON nxt.makeup_for_schedule_id = s.id
           WHERE s.schedule_type = 'class_session'
           ORDER BY COALESCE(s.start_at, CONCAT(s.event_date, ' 00:00:00')) ASC, s.id ASC""",
    )
    schedules = [
        {**enrich_schedule_row(r), "isSubstitute": bool(r.get("isSubstitute"))}
        for r in raw_schedules
    ]

    raw_invoices = serialize_rows(
        query_all(
            conn,
            f"""SELECT ti.id, ti.invoice_code AS invoiceCode, ti.enrollment_id AS enrollmentId,
                       st.student_code AS studentCode, st.full_name AS studentName, c.class_code AS classCode,
                       ti.amount_due AS amountDue, ti.amount_paid AS amountPaid,
                       {INVOICE_AGGREGATE_COLUMNS_SQL},
                       ti.payment_status AS paymentStatus, ti.due_date AS dueDate, ti.paid_at AS paidAt
                FROM tuition_invoices ti
                JOIN enrollments e ON e.id = ti.enrollment_id
                JOIN students st ON st.id = e.student_id
                JOIN classes c ON c.id = e.class_id
                ORDER BY ti.id DESC""",
        )
    )
    invoices = [enrich_invoice_row(inv) for inv in raw_invoices]

    raw_refunds = serialize_rows(
        query_all(
            conn,
            """SELECT r.id, r.invoice_id AS invoiceId, ti.invoice_code AS invoiceCode,
                      r.amount, r.reason, r.refund_category AS refundCategory, r.status,
                      r.created_at AS createdAt, r.decided_at AS decidedAt, r.disbursed_at AS disbursedAt,
                      tp.disbursement_status AS disbursementStatus, tp.reference_code AS payoutReferenceCode
               FROM refund_requests r
               JOIN tuition_invoices ti ON ti.id = r.invoice_id
               LEFT JOIN tuition_payments tp ON tp.refund_request_id = r.id
               ORDER BY r.id DESC""",
        )
    )
    refunds = [enrich_refund_row(rf) for rf in raw_refunds]

    tuition_payments = serialize_rows(
        query_all(
            conn,
            """SELECT tp.id, tp.invoice_id AS invoiceId, ti.invoice_code AS invoiceCode,
                      tp.refund_request_id AS refundRequestId, tp.entry_type AS entryType, v.status AS voidStatus,
                      tp.amount, tp.payment_method AS paymentMethod, tp.disbursement_status AS disbursementStatus,
                      tp.reference_code AS referenceCode, tp.note, tp.transacted_at AS transactedAt,
                      u.full_name AS actorName
               FROM tuition_payments tp
               LEFT JOIN tuition_payment_voids v ON v.active_payment_id=tp.id
               JOIN tuition_invoices ti ON ti.id = tp.invoice_id
               LEFT JOIN users u ON u.id = tp.actor_user_id
               ORDER BY tp.id DESC
               LIMIT 50""",
        )
    )

    pending_enrollments = serialize_rows(
        query_all(
            conn,
            """SELECT e.id, e.student_id AS studentId, st.student_code AS studentCode,
                      st.full_name AS studentName, st.phone AS studentPhone,
                      e.class_id AS classId, c.class_code AS classCode,
                      co.title AS courseTitle, e.quoted_fee AS quotedFee,
                      co.promo_fee AS promoFee, e.status, e.enrolled_at AS enrolledAt
               FROM enrollments e
               JOIN students st ON st.id = e.student_id
               JOIN classes c ON c.id = e.class_id
               JOIN courses co ON co.id = c.course_id
               WHERE e.status = 'pending'
               ORDER BY e.enrolled_at ASC, e.id ASC""",
        )
    )

    return success_response(
        {
            "courses": courses,
            "teachers": teachers,
            "students": students,
            "classes": classes,
            "schedules": schedules,
            "invoices": invoices,
            "refundRequests": refunds,
            "tuitionPayments": tuition_payments,
            "pendingEnrollments": pending_enrollments,
        }
    )


@router.post("/students")
def staff_create_student(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = _require_staff_or_admin(request, conn)
    full_name = str(body.get("fullName") or "").strip()
    phone = str(body.get("phone") or "").strip()
    email = str(body.get("email") or "").strip()

    if full_name == "" or phone == "":
        raise ApiError(
            "VALIDATION_ERROR",
            "Vui lòng nhập họ tên và số điện thoại học viên.",
            400,
        )

    code = "HV-" + secrets.token_hex(3).upper()[:5]
    new_id, _ = execute_stmt(
        conn,
        "INSERT INTO students (student_code, full_name, phone, email, status) VALUES (%s, %s, %s, %s, 'active')",
        (code, full_name, phone, email if email != "" else None),
    )

    record_audit_log(
        conn,
        user,
        "CREATE_STUDENT",
        "students",
        new_id,
        f"Tạo hồ sơ học viên {full_name} ({code})",
    )

    return success_response(
        {"id": new_id, "studentCode": code, "fullName": full_name},
        "Đã tạo hồ sơ học viên mới.",
        201,
    )


@router.post("/classes")
def staff_create_class(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = _require_staff_or_admin(request, conn)
    course_id = parse_strict_int(body.get("courseId")) or 0
    teacher_id = parse_strict_int(body.get("teacherId")) or 0
    class_code = str(body.get("classCode") or "").strip().upper()
    room_id = positive_int(body["roomId"], "ID phòng") if body.get("roomId") is not None else None
    max_students = positive_int(body.get("maxStudents", 18), "Sĩ số tối đa", 65535)
    campus = "Cơ sở 1 - 128 Nguyễn Văn Cừ"
    room = str(body.get("room") or "P.101").strip()
    start_date = str(body.get("startDate") or _today_ymd()).strip()

    if course_id <= 0 or class_code == "":
        raise ApiError(
            "VALIDATION_ERROR", "Vui lòng chọn khóa học và nhập mã lớp.", 400
        )
    if not is_valid_ymd_date(start_date):
        raise ApiError(
            "VALIDATION_ERROR", "Ngày khai giảng phải theo định dạng YYYY-MM-DD.", 400
        )

    with transaction(conn):
        if room_id is not None:
            campus_row, room = lock_available_room(conn, room_id, max_students)
            campus = campus_row["name"]
        new_id, _ = execute_stmt(
            conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, room_id, start_date, max_students, status)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'open')""",
            (course_id, teacher_id if teacher_id > 0 else None, class_code,
             campus, room, room_id, start_date, max_students),
        )
        record_audit_log_strict(
            conn, user, "CREATE_CLASS", "classes", new_id,
            f"Mở lớp {class_code} (phòng {room})",
        )

    return success_response(
        {"id": new_id, "classCode": class_code},
        "Đã mở lớp mới và phân công giảng viên.",
        201,
    )


@router.post("/schedules/preview")
def staff_preview_schedule(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = _require_staff_or_admin(request, conn)
    return success_response(plan_class_schedule(conn, user, body, save=False))


@router.post("/schedules/generate")
def staff_generate_schedule(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = _require_staff_or_admin(request, conn)
    result = plan_class_schedule(conn, user, body, save=True)
    return success_response(result, "Đã lưu bản nháp lịch cả khóa.", 201)


@router.post("/schedules/drafts")
def staff_draft_lesson(
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_require_staff_or_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    return success_response(create_single_draft(conn, user, body), "Đã lưu bản nháp buổi học.", 201)


@router.get("/schedule-versions")
def staff_list_reviews(
    _: dict[str, Any] = Depends(_require_staff_or_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    return success_response({"reviews": list_reviews(conn)})


@router.get("/classes/{class_id}/schedule-versions")
def staff_schedule_versions(
    class_id: int,
    _: dict[str, Any] = Depends(_require_staff_or_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    return success_response({"versions": get_versions(conn, class_id)})


@router.post("/classes/{class_id}/schedule-versions")
def staff_review_schedule(
    class_id: int,
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_require_staff_or_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    return success_response(review_schedule(conn, user, class_id, body))


@router.post("/schedules")
def staff_create_schedule(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = _require_staff_or_admin(request, conn)
    class_id = parse_strict_int(body.get("classId")) or 0
    title = str(body.get("title") or "").strip()
    event_date = str(body.get("eventDate") or _today_ymd()).strip()
    time_slot = str(body.get("timeSlot") or "18:30 - 20:30").strip()
    location = str(body.get("location") or "P.204 - Cơ sở 1").strip()

    if class_id <= 0 or title == "":
        raise ApiError(
            "VALIDATION_ERROR", "Vui lòng chọn lớp và nhập tiêu đề buổi học.", 400
        )
    if not is_valid_ymd_date(event_date):
        raise ApiError(
            "VALIDATION_ERROR", "Ngày học phải theo định dạng YYYY-MM-DD.", 400
        )

    bounds = parse_time_slot_bounds(event_date, time_slot)
    if bounds is None:
        raise ApiError(
            "VALIDATION_ERROR",
            "Ca học phải đúng định dạng HH:MM - HH:MM (giờ kết thúc sau giờ bắt đầu).",
            400,
        )

    new_id, code = create_class_session(
        conn, user, class_id, title, event_date, bounds, location
    )

    return success_response(
        {"id": new_id, "scheduleCode": code}, "Đã xếp lịch học mới.", 201
    )


@router.post("/invoices/{invoice_id}/collect")
def staff_collect_tuition(
    invoice_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = _require_staff_or_admin(request, conn)
    parsed_amount = parse_strict_int(body.get("amount"))
    if parsed_amount is None or parsed_amount <= 0:
        raise ApiError(
            "VALIDATION_ERROR", "Số tiền thu phải là số nguyên dương lớn hơn 0.", 400
        )
    add_amount = parsed_amount

    payment_method = str(body.get("paymentMethod") or "bank_transfer").strip()
    if payment_method not in {"cash", "bank_transfer", "card", "other"}:
        raise ApiError("VALIDATION_ERROR", "Phương thức thanh toán không hợp lệ.", 400)
    payment_note = str(body.get("note") or "").strip()

    begin_tx(conn)
    try:
        inv = query_one(
            conn,
            "SELECT id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status FROM tuition_invoices WHERE id = %s FOR UPDATE",
            (invoice_id,),
        )
        if inv is None:
            rollback_tx(conn)
            raise ApiError("NOT_FOUND", "Không tìm thấy phiếu thu học phí.", 404)

        aggregates = fetch_invoice_refund_aggregates(conn, invoice_id, for_update=True)
        if (
            inv["payment_status"] in {"paid", "partially_refunded", "refunded"}
            or inv["amount_refunded"] > 0
            or aggregates["approvedRefundAmount"] > 0
            or aggregates["disbursedRefundAmount"] > 0
            or aggregates["pendingPayoutAmount"] > 0
        ):
            rollback_tx(conn)
            raise ApiError(
                "INVOICE_CLOSED",
                "Phiếu thu này đã hoàn tất hoặc đã phát sinh hoàn tiền, không thể thu thêm.",
                400,
            )

        remaining = int(inv["amount_due"]) - int(inv["amount_paid"])
        if remaining <= 0:
            rollback_tx(conn)
            raise ApiError(
                "INVOICE_CLOSED", "Phiếu thu này không còn công nợ cần thu.", 400
            )

        if "expectedRemaining" in body and parse_strict_int(body["expectedRemaining"]) != remaining:
            raise ApiError(
                "STALE_INVOICE", "Công nợ đã thay đổi. Hãy tải lại và kiểm tra giao dịch trước khi thu.", 409
            )

        if add_amount > remaining:
            rollback_tx(conn)
            raise ApiError(
                "PAYMENT_EXCEEDS_BALANCE", "Số tiền thu vượt quá công nợ còn lại.", 400
            )

        new_paid = int(inv["amount_paid"]) + add_amount
        new_remaining = int(inv["amount_due"]) - new_paid
        new_status = "paid" if new_paid >= int(inv["amount_due"]) else "partial"

        execute_stmt(
            conn,
            "UPDATE tuition_invoices SET amount_paid = %s, payment_status = %s, paid_at = NOW() WHERE id = %s",
            (new_paid, new_status, invoice_id),
        )

        ref_code = "PAY-" + secrets.token_hex(4).upper()
        payment_id, _ = execute_stmt(
            conn,
            """INSERT INTO tuition_payments
               (invoice_id, refund_request_id, entry_type, amount, payment_method,
                disbursement_status, actor_user_id, reference_code, note, transacted_at)
               VALUES (%s, NULL, 'payment', %s, %s, 'recorded', %s, %s, %s, NOW())""",
            (
                invoice_id,
                add_amount,
                payment_method,
                user["id"],
                ref_code,
                payment_note if payment_note != "" else "Thu học phí trực tiếp",
            ),
        )

        record_audit_log_strict(
            conn,
            user,
            "COLLECT_TUITION",
            "tuition_invoices",
            invoice_id,
            f"Thu +{format_vnd(add_amount)} đ cho phiếu {inv['invoice_code']} ({ref_code}, còn nợ: {format_vnd(new_remaining)} đ, trạng thái: {new_status})",
        )

        commit_tx(conn)
    except ApiError:
        if in_transaction(conn):
            rollback_tx(conn)
        raise
    except Exception as exc:
        if in_transaction(conn):
            rollback_tx(conn)
        print(f"[IFBBPRO collect_tuition] {exc}", file=sys.stderr)
        raise ApiError("SERVER_ERROR", "Không thể ghi nhận thu học phí.", 500) from exc

    return success_response(
        {
            "id": invoice_id,
            "paymentId": payment_id,
            "referenceCode": ref_code,
            "collectedAmount": add_amount,
            "amountPaid": new_paid,
            "remainingBalance": new_remaining,
            "paymentStatus": new_status,
        },
        "Đã ghi nhận thu học phí.",
    )


@router.post("/refunds")
def staff_create_refund(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = _require_staff_or_admin(request, conn)
    # Maker-Checker: only staff can create refund requests (admin gets 403)
    require_roles(user, ("staff",))

    invoice_id = parse_strict_int(body.get("invoiceId")) or 0
    amount = parse_strict_int(body.get("amount")) or 0
    reason = str(body.get("reason") or "").strip()
    refund_category = str(body.get("refundCategory") or "other").strip()

    if refund_category not in {
        "overpayment",
        "withdrawal",
        "course_transfer",
        "reserve",
        "other",
    }:
        raise ApiError("VALIDATION_ERROR", "Phân loại hoàn tiền không hợp lệ.", 400)

    if invoice_id <= 0 or amount <= 0 or reason == "":
        raise ApiError(
            "VALIDATION_ERROR",
            "Vui lòng chọn phiếu thu, số tiền và lý do đề nghị hoàn tiền.",
            400,
        )

    begin_tx(conn)
    try:
        # Monotonic lock order: tuition_invoices -> refund_requests
        inv = query_one(
            conn,
            """SELECT id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status
               FROM tuition_invoices WHERE id = %s FOR UPDATE""",
            (invoice_id,),
        )
        if inv is None:
            rollback_tx(conn)
            raise ApiError("NOT_FOUND", "Không tìm thấy phiếu thu học phí.", 404)

        aggregates = fetch_invoice_refund_aggregates(conn, invoice_id, for_update=True)
        acct = compute_invoice_accounting(inv, aggregates)
        refundable_balance = acct["refundableBalance"]

        if inv["payment_status"] != "refunded" and acct["hasLegacyUnreconciledRefund"]:
            rollback_tx(conn)
            raise ApiError(
                "RECONCILIATION_REQUIRED",
                "Phiếu thu còn khoản hoàn lịch sử chưa đối soát chứng từ; cần đối soát trước khi lập thêm đề nghị hoàn.",
                409,
            )

        if inv["payment_status"] == "refunded" or refundable_balance <= 0:
            rollback_tx(conn)
            raise ApiError(
                "ALREADY_REFUNDED",
                "Phiếu thu này đã hoàn đủ số tiền đã thu trước đó.",
                400,
            )

        if amount > refundable_balance:
            rollback_tx(conn)
            raise ApiError(
                "INVALID_REFUND_AMOUNT",
                f"Số tiền đề nghị hoàn ({format_vnd(amount)} đ) vượt quá số dư thực thu còn có thể hoàn ({format_vnd(refundable_balance)} đ).",
                400,
            )

        dup = query_one(
            conn,
            "SELECT id FROM refund_requests WHERE invoice_id = %s AND status = 'pending' LIMIT 1 FOR UPDATE",
            (invoice_id,),
        )
        if dup is not None:
            rollback_tx(conn)
            raise ApiError(
                "REFUND_ALREADY_PENDING",
                "Phiếu thu này đang có đề nghị hoàn tiền chờ Admin duyệt.",
                409,
            )

        new_id, _ = execute_stmt(
            conn,
            """INSERT INTO refund_requests
               (invoice_id, requested_by_user_id, amount, reason, refund_category, status)
               VALUES (%s, %s, %s, %s, %s, 'pending')""",
            (invoice_id, user["id"], amount, reason, refund_category),
        )

        record_audit_log_strict(
            conn,
            user,
            "CREATE_REFUND_REQUEST",
            "refund_requests",
            new_id,
            f"Lập đề nghị hoàn {format_vnd(amount)} đ cho phiếu {inv['invoice_code']} [{refund_category}] (khả hoàn còn lại: {format_vnd(refundable_balance)} đ)",
        )

        commit_tx(conn)
    except ApiError:
        if in_transaction(conn):
            rollback_tx(conn)
        raise
    except Exception as exc:
        if in_transaction(conn):
            rollback_tx(conn)
        print(f"[IFBBPRO create_refund] {exc}", file=sys.stderr)
        raise ApiError("SERVER_ERROR", "Không thể lập đề nghị hoàn tiền.", 500) from exc

    return success_response(
        {
            "id": new_id,
            "status": "pending",
            "refundableBalance": refundable_balance,
        },
        "Đã lập đề nghị hoàn tiền và gửi Admin phê duyệt.",
        201,
    )


@router.post("/enrollments/{enrollment_id}/decision")
def staff_decide_enrollment(
    enrollment_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = _require_staff_or_admin(request, conn)
    decision = str(body.get("decision") or "").strip().lower()
    if decision not in {"confirmed", "cancelled"}:
        raise ApiError(
            "VALIDATION_ERROR",
            "Quyết định duyệt ghi danh phải là 'confirmed' hoặc 'cancelled'.",
            400,
        )

    with schedule_mutex(conn):
        return _decide_enrollment(conn, user, enrollment_id, decision)


def _decide_enrollment(
    conn: Connection, user: dict[str, Any], enrollment_id: int, decision: str
) -> JSONResponse:
    begin_tx(conn)
    try:
        enr = query_one(
            conn,
            """SELECT e.id, e.student_id, e.class_id, e.status, e.quoted_fee,
                      c.class_code, co.promo_fee, st.full_name AS student_name, st.student_code
               FROM enrollments e
               JOIN classes c ON c.id = e.class_id
               JOIN courses co ON co.id = c.course_id
               JOIN students st ON st.id = e.student_id
               WHERE e.id = %s
               LIMIT 1
               FOR UPDATE""",
            (enrollment_id,),
        )
        if enr is None:
            rollback_tx(conn)
            raise ApiError("NOT_FOUND", "Không tìm thấy đơn ghi danh.", 404)

        current_status = str(enr["status"])
        # Idempotent retry for the same decision
        if current_status == decision:
            existing_inv = None
            if decision == "confirmed":
                inv_row = query_one(
                    conn,
                    """SELECT id, invoice_code AS invoiceCode, amount_due AS amountDue,
                              payment_status AS paymentStatus, due_date AS dueDate
                       FROM tuition_invoices WHERE enrollment_id = %s LIMIT 1""",
                    (enrollment_id,),
                )
                if inv_row is not None:
                    due_raw = inv_row.get("dueDate")
                    existing_inv = {
                        "invoiceId": int(inv_row["id"]),
                        "invoiceCode": str(inv_row["invoiceCode"]),
                        "amountDue": int(inv_row["amountDue"]),
                        "paymentStatus": str(inv_row["paymentStatus"]),
                        "dueDate": (
                            due_raw.strftime("%Y-%m-%d")
                            if hasattr(due_raw, "strftime")
                            else str(due_raw)
                        ),
                    }
            commit_tx(conn)
            return success_response(
                {
                    "id": enrollment_id,
                    "status": current_status,
                    "idempotent": True,
                    **(existing_inv or {}),
                },
                "Yêu cầu này đã được xử lý với cùng quyết định trước đó.",
            )

        if current_status != "pending":
            rollback_tx(conn)
            raise ApiError(
                "ENROLLMENT_ALREADY_DECIDED",
                f"Đơn ghi danh hiện ở trạng thái '{current_status}', không thể chuyển sang '{decision}'.",
                409,
            )

        if decision == "cancelled":
            execute_stmt(
                conn,
                "UPDATE enrollments SET status = 'cancelled' WHERE id = %s",
                (enrollment_id,),
            )
            record_audit_log_strict(
                conn,
                user,
                "CANCEL_ENROLLMENT",
                "enrollments",
                enrollment_id,
                f"Hủy đơn ghi danh chờ duyệt #{enrollment_id} ({enr['student_code']} - {enr['class_code']})",
            )
            commit_tx(conn)
            return success_response(
                {"id": enrollment_id, "status": "cancelled", "idempotent": False},
                "Đã hủy đơn ghi danh và giải phóng chỗ trong lớp.",
            )

        # decision == 'confirmed': freeze fee, confirm enrollment, create strictly 1 invoice
        validate_enrollment(conn, enr["class_id"], enr["student_id"])
        fee = (
            int(enr["quoted_fee"])
            if enr["quoted_fee"] is not None
            else int(enr["promo_fee"] or 0)
        )
        due_date = (datetime.now(get_app_timezone()) + timedelta(days=7)).strftime(
            "%Y-%m-%d"
        )
        stable_invoice_code = f"PT-ENR-{enrollment_id:06d}"

        execute_stmt(
            conn,
            "UPDATE enrollments SET status = 'confirmed', quoted_fee = COALESCE(quoted_fee, %s) WHERE id = %s",
            (fee, enrollment_id),
        )

        existing_inv_lock = query_one(
            conn,
            """SELECT id, invoice_code AS invoiceCode, amount_due AS amountDue,
                      payment_status AS paymentStatus, due_date AS dueDate
               FROM tuition_invoices WHERE enrollment_id = %s LIMIT 1 FOR UPDATE""",
            (enrollment_id,),
        )
        if existing_inv_lock is None:
            inv_id, _ = execute_stmt(
                conn,
                """INSERT INTO tuition_invoices
                   (enrollment_id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status, due_date)
                   VALUES (%s, %s, %s, 0, 0, 'unpaid', %s)""",
                (enrollment_id, stable_invoice_code, fee, due_date),
            )
            inv_code = stable_invoice_code
            inv_amount = fee
            inv_due = due_date
        else:
            inv_id = int(existing_inv_lock["id"])
            inv_code = str(existing_inv_lock["invoiceCode"])
            inv_amount = int(existing_inv_lock["amountDue"])
            due_raw = existing_inv_lock.get("dueDate")
            inv_due = (
                due_raw.strftime("%Y-%m-%d")
                if hasattr(due_raw, "strftime")
                else str(due_raw)
            )

        record_audit_log_strict(
            conn,
            user,
            "APPROVE_ENROLLMENT",
            "enrollments",
            enrollment_id,
            f"Duyệt ghi danh #{enrollment_id} ({enr['student_code']} - {enr['class_code']}), sinh phiếu {inv_code} ({format_vnd(inv_amount)} đ)",
        )
        commit_tx(conn)
    except ApiError:
        if in_transaction(conn):
            rollback_tx(conn)
        raise
    except Exception as exc:
        if in_transaction(conn):
            rollback_tx(conn)
        print(f"[IFBBPRO staff_decide_enrollment] {exc}", file=sys.stderr)
        raise ApiError("SERVER_ERROR", "Không thể xử lý đơn ghi danh.", 500) from exc

    return success_response(
        {
            "id": enrollment_id,
            "status": "confirmed",
            "idempotent": False,
            "invoiceId": inv_id,
            "invoiceCode": inv_code,
            "amountDue": inv_amount,
            "paymentStatus": "unpaid",
            "dueDate": inv_due,
        },
        f"Đã duyệt ghi danh và tạo phiếu thu {inv_code} ({format_vnd(inv_amount)} đ).",
    )
