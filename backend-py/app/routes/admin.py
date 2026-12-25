from __future__ import annotations

import secrets
import sys
from typing import Any

import pymysql
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core import calendar, facilities
from app.core.audit import record_audit_log_strict
from app.core.auth import (
    cleanup_inactive_pending_registrations,
    require_auth,
    require_roles,
)
from app.core.schedule_helpers import enrich_schedule_row
from app.core.tuition_helpers import (
    compute_amount_refunded_after_payout,
    compute_invoice_accounting,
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
)
from app.responses import (
    ApiError,
    format_vnd,
    get_json_body,
    parse_strict_bool,
    parse_strict_int,
    success_response,
)

router = APIRouter(prefix="/admin", tags=["admin"])


def _require_admin(request: Request, conn: Connection = Depends(get_db)) -> dict[str, Any]:
    user = require_auth(conn, request)
    require_roles(user, ("admin",))
    return user


@router.post("/campuses")
def admin_create_campus(
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_require_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    new_id = facilities.save_campus(conn, user, body)
    return success_response({"id": new_id}, status_code=201)


@router.patch("/campuses/{campus_id}")
def admin_update_campus(
    campus_id: int,
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_require_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    campus_id = facilities.save_campus(conn, user, body, campus_id)
    return success_response({"id": campus_id})


@router.post("/rooms")
def admin_create_room(
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_require_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    new_id = facilities.save_room(conn, user, body)
    return success_response({"id": new_id}, status_code=201)


@router.patch("/rooms/{room_id}")
def admin_update_room(
    room_id: int,
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_require_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    room_id = facilities.save_room(conn, user, body, room_id)
    return success_response({"id": room_id})


@router.post("/room-closures")
def admin_create_closure(
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_require_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    new_id = facilities.save_closure(conn, user, body)
    return success_response({"id": new_id}, status_code=201)


@router.patch("/room-closures/{closure_id}")
def admin_update_closure(
    closure_id: int,
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_require_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    closure_id = facilities.save_closure(conn, user, body, closure_id)
    return success_response({"id": closure_id})


@router.delete("/room-closures/{closure_id}")
def admin_delete_closure(
    closure_id: int,
    user: dict[str, Any] = Depends(_require_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    facilities.delete_closure(conn, user, closure_id)
    return success_response({"id": closure_id})


@router.patch("/campuses/{campus_id}/study-days")
def admin_update_study_days(
    campus_id: int,
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_require_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    calendar.update_study_days(conn, user, campus_id, body.get("studyDays"))
    return success_response({"id": campus_id})


@router.post("/time-slots")
def admin_create_time_slot(
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_require_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    new_id = calendar.save_time_slot(conn, user, body)
    return success_response({"id": new_id}, status_code=201)


@router.patch("/time-slots/{slot_id}")
def admin_update_time_slot(
    slot_id: int,
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_require_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    calendar.save_time_slot(conn, user, body, slot_id)
    return success_response({"id": slot_id})


@router.post("/holidays")
def admin_create_holiday(
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_require_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    new_id = calendar.save_holiday(conn, user, body)
    return success_response({"id": new_id}, status_code=201)


@router.patch("/holidays/{holiday_id}")
def admin_update_holiday(
    holiday_id: int,
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_require_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    calendar.save_holiday(conn, user, body, holiday_id)
    return success_response({"id": holiday_id})


@router.delete("/holidays/{holiday_id}")
def admin_delete_holiday(
    holiday_id: int,
    user: dict[str, Any] = Depends(_require_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    calendar.delete_holiday(conn, user, holiday_id)
    return success_response({"id": holiday_id})


@router.get("/overview")
def admin_overview(
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    _require_admin(request, conn)
    cleanup_inactive_pending_registrations(conn)

    users = serialize_rows(
        query_all(
            conn,
            """SELECT u.id, u.email, u.full_name AS fullName, u.role, u.is_active AS isActive,
                      u.account_status AS accountStatus, u.verification_expires_at AS verificationExpiresAt,
                      u.session_version AS sessionVersion, u.created_at AS createdAt,
                      u.phone, u.department, u.address, u.bio,
                      t.id AS teacherId, t.teacher_code AS teacherCode,
                      s.id AS studentId, s.student_code AS studentCode
               FROM users u
               LEFT JOIN teachers t ON t.user_id = u.id
               LEFT JOIN students s ON s.user_id = u.id
               ORDER BY u.id ASC""",
        )
    )

    classes = serialize_rows(
        query_all(
            conn,
            """SELECT c.id, c.class_code AS classCode, c.room, c.campus,
                      c.start_date AS startDate, c.status, c.max_students AS maxStudents,
                      co.title AS courseTitle, t.full_name AS teacherName,
                      (SELECT COUNT(*) FROM enrollments e
                       WHERE e.class_id = c.id AND e.status IN ('confirmed', 'pending')) AS studentCount
               FROM classes c
               JOIN courses co ON co.id = c.course_id
               LEFT JOIN teachers t ON t.id = c.teacher_id
               ORDER BY c.id ASC""",
        )
    )

    teachers = serialize_rows(
        query_all(
            conn,
            """SELECT id, user_id AS userId, teacher_code AS teacherCode,
                      full_name AS fullName, email, phone, specialization,
                      qualification, address, bio, is_active AS isActive
               FROM teachers ORDER BY id ASC""",
        )
    )
    teacher_by_id = {
        int(row["id"]): {**row, "courseIds": [], "courseCodes": []}
        for row in teachers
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
            """SELECT id, user_id AS userId, student_code AS studentCode,
                      full_name AS fullName, email, phone, status
               FROM students ORDER BY id ASC""",
        )
    )

    raw_schedules = query_all(
        conn,
        """SELECT s.id, s.schedule_code AS scheduleCode, s.class_id AS classId, c.class_code AS classCode,
                  s.title, s.event_date AS eventDate, s.time_slot AS timeSlot,
                  s.start_at AS startAt, s.end_at AS endAt, s.location,
                  s.session_status AS sessionStatus, s.checkin_open AS checkinOpen, s.is_locked AS isLocked
           FROM schedules s
           LEFT JOIN classes c ON c.id = s.class_id
           WHERE s.schedule_type = 'class_session'
           ORDER BY COALESCE(s.start_at, CONCAT(s.event_date, ' 00:00:00')) ASC, s.id ASC""",
    )
    schedules = [enrich_schedule_row(r) for r in raw_schedules]

    raw_refunds = serialize_rows(
        query_all(
            conn,
            """SELECT r.id, r.invoice_id AS invoiceId, ti.invoice_code AS invoiceCode,
                      st.full_name AS studentName, c.class_code AS classCode,
                      r.amount, r.reason, r.refund_category AS refundCategory, r.status,
                      r.created_at AS createdAt, r.decided_at AS decidedAt, r.disbursed_at AS disbursedAt,
                      r.requested_by_user_id AS requestedByUserId,
                      req.full_name AS requestedByName, app.full_name AS approvedByName,
                      tp.disbursement_status AS disbursementStatus, tp.reference_code AS payoutReferenceCode,
                      ti.amount_paid AS invoiceAmountPaid,
                      ti.amount_refunded AS invoiceRawAmountRefunded,
                      COALESCE((SELECT SUM(tp2.amount) FROM tuition_payments tp2
                                WHERE tp2.invoice_id = ti.id AND tp2.entry_type = 'refund' AND tp2.disbursement_status = 'disbursed'), 0) AS invoiceDisbursedRefundAmount,
                      COALESCE((SELECT SUM(tp3.amount) FROM tuition_payments tp3
                                WHERE tp3.invoice_id = ti.id AND tp3.entry_type = 'refund' AND tp3.disbursement_status = 'pending_payout'), 0) AS invoicePendingPayoutAmount
               FROM refund_requests r
               JOIN tuition_invoices ti ON ti.id = r.invoice_id
               JOIN enrollments e ON e.id = ti.enrollment_id
               JOIN students st ON st.id = e.student_id
               JOIN classes c ON c.id = e.class_id
               JOIN users req ON req.id = r.requested_by_user_id
               LEFT JOIN users app ON app.id = r.approved_by_user_id
               LEFT JOIN tuition_payments tp ON tp.refund_request_id = r.id
               ORDER BY r.id DESC""",
        )
    )
    refunds = [enrich_refund_row(r) for r in raw_refunds]

    audit_logs = serialize_rows(
        query_all(
            conn,
            """SELECT id, actor_user_id AS actorUserId, actor_name AS actorName, actor_role AS actorRole,
                      action, target_table AS targetTable, target_id AS targetId, detail, created_at AS createdAt
               FROM audit_logs
               ORDER BY id DESC
               LIMIT 100""",
        )
    )

    pending_apps_row = query_one(
        conn, "SELECT COUNT(*) AS cnt FROM job_applications WHERE status = 'pending'"
    )
    pending_apps_count = int((pending_apps_row or {}).get("cnt") or 0)

    return success_response(
        {
            "summary": {
                "usersCount": len(users),
                "classesCount": len(classes),
                "teachersCount": len(teachers),
                "studentsCount": len(students),
                "schedulesCount": len(schedules),
                "pendingRefundsCount": sum(1 for r in refunds if r["status"] == "pending"),
                "pendingApplicationsCount": pending_apps_count,
                "auditLogsCount": len(audit_logs),
            },
            "users": users,
            "classes": classes,
            "teachers": teachers,
            "students": students,
            "schedules": schedules,
            "refundRequests": refunds,
            "auditLogs": audit_logs,
        }
    )


@router.patch("/users/{target_id}/role")
def admin_update_user_role(
    target_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = _require_admin(request, conn)

    new_role = str(body.get("role") or "")
    teacher_profile_id = (
        parse_strict_int(body.get("teacherProfileId"))
        if body.get("teacherProfileId") is not None
        else None
    )
    student_profile_id = (
        parse_strict_int(body.get("studentProfileId"))
        if body.get("studentProfileId") is not None
        else None
    )
    is_active: int | None = None
    if "isActive" in body and body["isActive"] is not None:
        parsed_active = parse_strict_bool(body["isActive"])
        if parsed_active is None:
            raise ApiError(
                "VALIDATION_ERROR", "Trạng thái kích hoạt isActive không hợp lệ.", 400
            )
        is_active = 1 if parsed_active else 0

    if new_role == "admin":
        raise ApiError(
            "ADMIN_ROLE_LOCKED",
            "Hệ thống chỉ có 1 tài khoản Admin duy nhất. Chỉ được phân quyền Giáo vụ, Giáo viên hoặc Học viên.",
            403,
        )

    if new_role not in {"staff", "teacher", "student"}:
        raise ApiError(
            "VALIDATION_ERROR",
            "Vai trò không hợp lệ (chỉ chấp nhận staff, teacher, student).",
            400,
        )

    if target_id == int(user["id"]):
        raise ApiError(
            "SELF_ROLE_CHANGE_FORBIDDEN",
            "Không thể tự thay đổi phân quyền hoặc trạng thái tài khoản đang đăng nhập.",
            403,
        )

    begin_tx(conn)
    try:
        target_row = query_one(
            conn,
            """SELECT id, email, full_name, role, is_active, account_status, session_version
               FROM users WHERE id = %s LIMIT 1 FOR UPDATE""",
            (target_id,),
        )
        if target_row is None:
            rollback_tx(conn)
            raise ApiError("NOT_FOUND", "Không tìm thấy tài khoản cần phân quyền.", 404)

        if target_row["role"] == "admin":
            rollback_tx(conn)
            raise ApiError(
                "ADMIN_ACCOUNT_LOCKED",
                "Không thể thay đổi vai trò hoặc khóa tài khoản Admin duy nhất của hệ thống.",
                403,
            )

        if (target_row.get("account_status") or "active") == "pending_verification":
            rollback_tx(conn)
            raise ApiError(
                "PENDING_VERIFICATION_LOCKED",
                "Tài khoản đang chờ xác minh liên kết hồ sơ học viên. Không thể kích hoạt hoặc phân quyền qua chức năng quản lý tài khoản thông thường.",
                403,
            )

        next_is_active = is_active if is_active is not None else int(target_row["is_active"])
        next_account_status = "active" if next_is_active == 1 else "disabled"

        linked_teacher_id: int | None = None
        linked_student_id: int | None = None
        newly_linked_note = ""

        cur_teacher = query_one(
            conn,
            "SELECT id, teacher_code FROM teachers WHERE user_id = %s LIMIT 1 FOR UPDATE",
            (target_id,),
        )
        if cur_teacher is not None:
            linked_teacher_id = int(cur_teacher["id"])

        cur_student = query_one(
            conn,
            "SELECT id, student_code FROM students WHERE user_id = %s LIMIT 1 FOR UPDATE",
            (target_id,),
        )
        if cur_student is not None:
            linked_student_id = int(cur_student["id"])

        if new_role == "teacher" and linked_teacher_id is None:
            if teacher_profile_id is None or teacher_profile_id <= 0:
                rollback_tx(conn)
                raise ApiError(
                    "TEACHER_PROFILE_REQUIRED",
                    "Tài khoản chưa liên kết hồ sơ giảng viên. Vui lòng chọn một hồ sơ giảng viên chưa gắn tài khoản trước khi chuyển sang vai trò Giáo viên.",
                    409,
                )

            cand = query_one(
                conn,
                "SELECT id, user_id, teacher_code, is_active FROM teachers WHERE id = %s LIMIT 1 FOR UPDATE",
                (teacher_profile_id,),
            )
            if cand is None:
                rollback_tx(conn)
                raise ApiError(
                    "PROFILE_NOT_FOUND", "Không tìm thấy hồ sơ giảng viên được chọn.", 404
                )
            if not bool(cand["is_active"]):
                rollback_tx(conn)
                raise ApiError(
                    "TEACHER_INACTIVE",
                    "Không thể gắn tài khoản vào hồ sơ giáo viên đang ngừng hoạt động.",
                    409,
                )
            if cand["user_id"] is not None and int(cand["user_id"]) != target_id:
                rollback_tx(conn)
                raise ApiError(
                    "PROFILE_ALREADY_LINKED",
                    "Hồ sơ giảng viên này đã được liên kết với tài khoản khác.",
                    409,
                )

            execute_stmt(
                conn,
                "UPDATE teachers SET user_id = %s WHERE id = %s",
                (target_id, teacher_profile_id),
            )
            linked_teacher_id = int(cand["id"])
            newly_linked_note = f" (liên kết hồ sơ GV {cand['teacher_code']})"

        if new_role == "student" and linked_student_id is None:
            if student_profile_id is None or student_profile_id <= 0:
                rollback_tx(conn)
                raise ApiError(
                    "STUDENT_PROFILE_REQUIRED",
                    "Tài khoản chưa liên kết hồ sơ học viên. Vui lòng chọn một hồ sơ học viên chưa gắn tài khoản trước khi chuyển sang vai trò Học viên.",
                    409,
                )

            cand = query_one(
                conn,
                "SELECT id, user_id, student_code FROM students WHERE id = %s LIMIT 1 FOR UPDATE",
                (student_profile_id,),
            )
            if cand is None:
                rollback_tx(conn)
                raise ApiError(
                    "PROFILE_NOT_FOUND", "Không tìm thấy hồ sơ học viên được chọn.", 404
                )
            if cand["user_id"] is not None and int(cand["user_id"]) != target_id:
                rollback_tx(conn)
                raise ApiError(
                    "PROFILE_ALREADY_LINKED",
                    "Hồ sơ học viên này đã được liên kết với tài khoản khác.",
                    409,
                )

            execute_stmt(
                conn,
                "UPDATE students SET user_id = %s WHERE id = %s",
                (target_id, student_profile_id),
            )
            linked_student_id = int(cand["id"])
            newly_linked_note = f" (liên kết hồ sơ HV {cand['student_code']})"

        changed = (new_role != target_row["role"]) or (
            next_is_active != int(target_row["is_active"])
        )
        version_bump = 1 if changed else 0

        execute_stmt(
            conn,
            """UPDATE users
               SET role = %s, is_active = %s, account_status = %s,
                   session_version = session_version + %s
               WHERE id = %s""",
            (new_role, next_is_active, next_account_status, version_bump, target_id),
        )
        next_session_version = int(target_row.get("session_version") or 1) + version_bump

        audit_detail = (
            f"Đổi vai trò {target_row['email']} từ {target_row['role']} sang {new_role}{newly_linked_note}"
        )
        if is_active is not None:
            audit_detail += " (kích hoạt)" if is_active == 1 else " (tạm khóa)"

        record_audit_log_strict(
            conn, user, "UPDATE_USER_ROLE", "users", target_id, audit_detail
        )

        commit_tx(conn)

        return success_response(
            {
                "id": target_id,
                "role": new_role,
                "isActive": bool(next_is_active),
                "accountStatus": next_account_status,
                "sessionVersion": next_session_version,
                "linkedTeacherId": linked_teacher_id,
                "linkedStudentId": linked_student_id,
            },
            "Đã cập nhật phân quyền và đồng bộ hồ sơ tài khoản.",
        )
    except ApiError:
        if in_transaction(conn):
            rollback_tx(conn)
        raise
    except pymysql.err.IntegrityError as exc:
        if in_transaction(conn):
            rollback_tx(conn)
        if exc.args and int(exc.args[0]) == 1062:
            raise ApiError(
                "PROFILE_ALREADY_LINKED",
                "Hồ sơ nghiệp vụ đã được liên kết cho tài khoản khác.",
                409,
            ) from exc
        print(f"[IFBBPRO update_user_role_pdo] {exc}", file=sys.stderr)
        raise ApiError(
            "SERVER_ERROR", "Không thể cập nhật phân quyền tài khoản.", 500
        ) from exc
    except Exception as exc:
        if in_transaction(conn):
            rollback_tx(conn)
        print(f"[IFBBPRO update_user_role] {exc}", file=sys.stderr)
        raise ApiError(
            "SERVER_ERROR", "Không thể cập nhật phân quyền tài khoản.", 500
        ) from exc


@router.post("/refunds/{refund_id}/decision")
def admin_refund_decision(
    refund_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = _require_admin(request, conn)
    decision = str(body.get("decision") or "")

    if decision not in {"approved", "rejected"}:
        raise ApiError(
            "VALIDATION_ERROR", "Quyết định chỉ chấp nhận approved hoặc rejected.", 400
        )

    lookup_row = query_one(
        conn, "SELECT id, invoice_id FROM refund_requests WHERE id = %s LIMIT 1", (refund_id,)
    )
    if lookup_row is None:
        raise ApiError("NOT_FOUND", "Không tìm thấy yêu cầu hoàn tiền.", 404)
    invoice_id = int(lookup_row["invoice_id"])

    begin_tx(conn)
    try:
        inv_row = query_one(
            conn,
            """SELECT id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status
               FROM tuition_invoices WHERE id = %s FOR UPDATE""",
            (invoice_id,),
        )
        if inv_row is None:
            rollback_tx(conn)
            raise ApiError(
                "NOT_FOUND",
                "Không tìm thấy phiếu thu liên kết với yêu cầu hoàn tiền.",
                404,
            )

        refund = query_one(
            conn,
            """SELECT id, invoice_id, amount, reason, refund_category, status, requested_by_user_id
               FROM refund_requests WHERE id = %s FOR UPDATE""",
            (refund_id,),
        )
        if refund is None:
            rollback_tx(conn)
            raise ApiError("NOT_FOUND", "Không tìm thấy yêu cầu hoàn tiền.", 404)

        if int(refund["requested_by_user_id"]) == int(user["id"]):
            rollback_tx(conn)
            raise ApiError(
                "SELF_APPROVAL_FORBIDDEN",
                "Không được tự phê duyệt yêu cầu do mình tạo.",
                403,
            )

        if refund["status"] != "pending":
            rollback_tx(conn)
            raise ApiError(
                "ALREADY_DECIDED", "Yêu cầu hoàn tiền này đã được xử lý trước đó.", 400
            )

        aggregates = fetch_invoice_refund_aggregates(conn, invoice_id, for_update=True)
        pre_acct = compute_invoice_accounting(inv_row, aggregates)
        refundable_balance = pre_acct["refundableBalance"]
        refund_amount = int(refund["amount"])

        next_invoice_status = str(inv_row["payment_status"])
        disbursement_status: str | None = None
        payout_status: str | None = None
        payout_ref_code: str | None = None

        if decision == "approved":
            if inv_row["payment_status"] != "refunded" and pre_acct["hasLegacyUnreconciledRefund"]:
                rollback_tx(conn)
                raise ApiError(
                    "RECONCILIATION_REQUIRED",
                    "Phiếu thu còn khoản hoàn lịch sử chưa đối soát chứng từ; cần đối soát trước khi duyệt thêm khoản hoàn.",
                    409,
                )
            if inv_row["payment_status"] == "refunded" or refundable_balance <= 0:
                rollback_tx(conn)
                raise ApiError(
                    "ALREADY_REFUNDED",
                    "Phiếu thu này đã được hoàn đủ tiền trước đó.",
                    409,
                )
            if refund_amount > refundable_balance:
                rollback_tx(conn)
                raise ApiError(
                    "REFUND_EXCEEDS_PAID",
                    f"Số tiền hoàn ({format_vnd(refund_amount)} đ) vượt quá số dư thực thu còn có thể hoàn ({format_vnd(refundable_balance)} đ).",
                    409,
                )

            execute_stmt(
                conn,
                "UPDATE refund_requests SET status = 'approved', approved_by_user_id = %s, decided_at = NOW() WHERE id = %s",
                (user["id"], refund_id),
            )

            payout_ref_code = "REF-" + secrets.token_hex(4).upper()
            disbursement_status = "pending_payout"
            payout_status = "pending_payout"
            execute_stmt(
                conn,
                """INSERT INTO tuition_payments
                   (invoice_id, refund_request_id, entry_type, amount, payment_method,
                    disbursement_status, actor_user_id, reference_code, note, transacted_at)
                   VALUES (%s, %s, 'refund', %s, 'bank_transfer', 'pending_payout', %s, %s, %s, NOW())""",
                (
                    invoice_id,
                    refund_id,
                    refund_amount,
                    user["id"],
                    payout_ref_code,
                    f"Duyệt hoàn tiền ({refund.get('refund_category') or 'other'}): chờ chi tiền thực tế",
                ),
            )
        else:
            execute_stmt(
                conn,
                "UPDATE refund_requests SET status = 'rejected', approved_by_user_id = %s, decided_at = NOW() WHERE id = %s",
                (user["id"], refund_id),
            )

        post_aggregates = fetch_invoice_refund_aggregates(
            conn, invoice_id, for_update=True
        )
        post_acct = compute_invoice_accounting(inv_row, post_aggregates)

        record_audit_log_strict(
            conn,
            user,
            "APPROVE_REFUND" if decision == "approved" else "REJECT_REFUND",
            "refund_requests",
            refund_id,
            f"{'Phê duyệt' if decision == 'approved' else 'Từ chối'} yêu cầu hoàn tiền #{refund_id} phiếu {inv_row['invoice_code']} ({format_vnd(refund_amount)} đ) -> trạng thái hóa đơn: {next_invoice_status}",
        )

        commit_tx(conn)

        if decision == "approved":
            msg = "Admin đã phê duyệt yêu cầu hoàn tiền (chờ xác nhận chi tiền thực tế)."
        else:
            msg = "Admin đã từ chối yêu cầu hoàn tiền."

        return success_response(
            {
                "id": refund_id,
                "status": decision,
                "invoiceStatus": next_invoice_status,
                "amountPaid": post_acct["amountPaid"],
                "approvedRefundAmount": post_acct["approvedRefundAmount"],
                "pendingPayoutAmount": post_acct["pendingPayoutAmount"],
                "disbursedRefundAmount": post_acct["disbursedRefundAmount"],
                "amountRefunded": post_acct["amountRefunded"],
                "refundableBalance": post_acct["refundableBalance"],
                "netPaid": post_acct["netPaid"],
                "disbursementStatus": disbursement_status,
                "payoutStatus": payout_status,
                "referenceCode": payout_ref_code,
            },
            msg,
        )
    except ApiError:
        if in_transaction(conn):
            rollback_tx(conn)
        raise
    except Exception as exc:
        if in_transaction(conn):
            rollback_tx(conn)
        print(f"[IFBBPRO refund_decision] {exc}", file=sys.stderr)
        raise ApiError("SERVER_ERROR", "Không thể xử lý phê duyệt hoàn tiền.", 500) from exc


@router.post("/refunds/{refund_id}/disburse")
def admin_refund_disburse(
    refund_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = _require_admin(request, conn)
    payment_method = str(body.get("paymentMethod") or "bank_transfer").strip()
    if payment_method not in {"cash", "bank_transfer", "card", "other"}:
        raise ApiError("VALIDATION_ERROR", "Phương thức chi hoàn không hợp lệ.", 400)
    reference_code = str(body.get("referenceCode") or "").strip()
    note = str(body.get("note") or "").strip()

    lookup_row = query_one(
        conn, "SELECT id, invoice_id FROM refund_requests WHERE id = %s LIMIT 1", (refund_id,)
    )
    if lookup_row is None:
        raise ApiError("NOT_FOUND", "Không tìm thấy yêu cầu hoàn tiền.", 404)
    invoice_id = int(lookup_row["invoice_id"])

    begin_tx(conn)
    try:
        inv_row = query_one(
            conn,
            "SELECT id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status FROM tuition_invoices WHERE id = %s FOR UPDATE",
            (invoice_id,),
        )
        refund = query_one(
            conn,
            "SELECT id, invoice_id, amount, status, disbursed_at FROM refund_requests WHERE id = %s FOR UPDATE",
            (refund_id,),
        )

        if inv_row is None or refund is None:
            rollback_tx(conn)
            raise ApiError("NOT_FOUND", "Không tìm thấy dữ liệu yêu cầu hoàn tiền.", 404)

        if refund["status"] != "approved":
            rollback_tx(conn)
            raise ApiError(
                "REFUND_NOT_APPROVED",
                "Chỉ được xác nhận chi tiền cho yêu cầu đã được Admin phê duyệt.",
                400,
            )

        ledger_row = query_one(
            conn,
            "SELECT id, disbursement_status, reference_code FROM tuition_payments WHERE refund_request_id = %s LIMIT 1 FOR UPDATE",
            (refund_id,),
        )

        if refund["disbursed_at"] is not None or (
            ledger_row is not None and ledger_row["disbursement_status"] == "disbursed"
        ):
            rollback_tx(conn)
            raise ApiError(
                "ALREADY_DISBURSED",
                "Khoản hoàn tiền này đã được xác nhận chi tiền trước đó.",
                409,
            )

        if ledger_row is None:
            rollback_tx(conn)
            raise ApiError(
                "RECONCILIATION_REQUIRED",
                "Khoản hoàn tiền lịch sử chưa có bút toán sổ cái chờ chi; cần đối soát chứng từ trước khi xác nhận chi.",
                409,
            )

        pre_aggregates = fetch_invoice_refund_aggregates(
            conn, invoice_id, for_update=True
        )

        existing_ref = str(ledger_row.get("reference_code") or "")
        final_ref_code = (
            reference_code
            if reference_code != ""
            else (
                existing_ref
                if existing_ref != ""
                else "PAYOUT-" + secrets.token_hex(4).upper()
            )
        )
        final_note = note if note != "" else "Đã chi tiền hoàn trả học phí thực tế"

        execute_stmt(
            conn,
            "UPDATE refund_requests SET disbursed_at = NOW() WHERE id = %s",
            (refund_id,),
        )

        execute_stmt(
            conn,
            """UPDATE tuition_payments
               SET disbursement_status = 'disbursed', payment_method = %s,
                   reference_code = %s, note = %s, actor_user_id = %s, transacted_at = NOW()
               WHERE id = %s""",
            (
                payment_method,
                final_ref_code,
                final_note,
                user["id"],
                int(ledger_row["id"]),
            ),
        )

        post_aggregates = fetch_invoice_refund_aggregates(
            conn, invoice_id, for_update=True
        )
        disbursed_sum = int(post_aggregates["disbursedRefundAmount"])
        # BUG-10/11: keep any invoice-only legacy refund amount instead of
        # overwriting amount_refunded with the ledger sum.
        next_amount_refunded = compute_amount_refunded_after_payout(
            int(inv_row["amount_refunded"] or 0),
            pre_aggregates,
            disbursed_sum,
        )
        next_invoice_status = (
            "refunded"
            if next_amount_refunded >= int(inv_row["amount_paid"])
            else "partially_refunded"
        )
        execute_stmt(
            conn,
            "UPDATE tuition_invoices SET amount_refunded = %s, payment_status = %s WHERE id = %s",
            (next_amount_refunded, next_invoice_status, invoice_id),
        )

        post_acct = compute_invoice_accounting(
            {
                **inv_row,
                "amount_refunded": next_amount_refunded,
                "payment_status": next_invoice_status,
            },
            post_aggregates,
        )

        record_audit_log_strict(
            conn,
            user,
            "DISBURSE_REFUND",
            "refund_requests",
            refund_id,
            f"Xác nhận đã chi hoàn {format_vnd(int(refund['amount']))} đ cho yêu cầu #{refund_id} (phiếu {inv_row['invoice_code']}, mã GD: {final_ref_code})",
        )

        commit_tx(conn)

        return success_response(
            {
                "id": refund_id,
                "disbursementStatus": "disbursed",
                "payoutStatus": "disbursed",
                "referenceCode": final_ref_code,
                "invoiceStatus": next_invoice_status,
                "amountPaid": post_acct["amountPaid"],
                "approvedRefundAmount": post_acct["approvedRefundAmount"],
                "pendingPayoutAmount": post_acct["pendingPayoutAmount"],
                "disbursedRefundAmount": post_acct["disbursedRefundAmount"],
                "amountRefunded": post_acct["amountRefunded"],
                "refundableBalance": post_acct["refundableBalance"],
                "netPaid": post_acct["netPaid"],
            },
            "Đã xác nhận chi tiền hoàn học phí thành công.",
        )
    except ApiError:
        if in_transaction(conn):
            rollback_tx(conn)
        raise
    except Exception as exc:
        if in_transaction(conn):
            rollback_tx(conn)
        print(f"[IFBBPRO refund_disburse] {exc}", file=sys.stderr)
        raise ApiError(
            "SERVER_ERROR", "Không thể xác nhận chi tiền hoàn học phí.", 500
        ) from exc
