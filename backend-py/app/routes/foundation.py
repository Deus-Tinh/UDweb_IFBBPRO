from __future__ import annotations

import secrets
import string
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.core.auth import (
    cleanup_inactive_pending_registrations,
    hash_user_password,
    is_valid_email,
    is_valid_ymd_date,
    normalize_vn_phone,
    require_auth,
    require_roles,
)
from app.core.facilities import lock_available_room, positive_int, validate_code
from app.core.schedule_helpers import get_app_timezone
from app.db import (
    execute_stmt,
    get_db,
    query_all,
    query_one,
    serialize_row,
    serialize_rows,
    transaction,
)
from app.responses import (
    ApiError,
    get_json_body,
    parse_strict_bool,
    parse_strict_int,
    success_response,
)

router = APIRouter(tags=["foundation"])

_ALLOWED_STUDENT_STATUSES = frozenset({"active", "paused", "completed", "inactive"})
_ALLOWED_COURSE_STATUSES = frozenset({"open", "upcoming", "closed"})
_ALLOWED_CLASS_STATUSES = frozenset({"open", "ongoing", "completed", "cancelled"})
_ALLOWED_LINK_REQUEST_STATUSES = frozenset(
    {"pending", "approved", "rejected", "expired", "all"}
)
_CLASS_STATUS_TRANSITIONS: dict[str, set[str]] = {
    "open": {"ongoing", "cancelled"},
    "ongoing": {"completed", "cancelled"},
    "completed": set(),
    "cancelled": set(),
}


def _today_ymd() -> str:
    return datetime.now(get_app_timezone()).strftime("%Y-%m-%d")


def _require_staff_or_admin(request: Request, conn: Connection) -> dict[str, Any]:
    user = require_auth(conn, request)
    require_roles(user, ("staff", "admin"))
    return user


def _generate_temp_strong_password() -> str:
    """Generate a 12-char one-time strong password satisfying AUTH03/AUTH05 password rules."""
    upper = secrets.choice(string.ascii_uppercase)
    lower = secrets.choice(string.ascii_lowercase)
    digit = secrets.choice(string.digits)
    symbol = secrets.choice("@#!$%^&*")
    alphabet = string.ascii_letters + string.digits + "@#!$%^&*"
    rest = [secrets.choice(alphabet) for _ in range(8)]
    chars = [upper, lower, digit, symbol, *rest]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def _parse_float(raw: Any, label: str, min_val: float, max_val: float) -> float:
    if raw is None or isinstance(raw, bool):
        raise ApiError(
            "VALIDATION_ERROR",
            f"{label} phải là số trong khoảng {min_val}–{max_val}.",
            400,
        )
    try:
        value = float(raw)
    except (TypeError, ValueError) as exc:
        raise ApiError(
            "VALIDATION_ERROR",
            f"{label} phải là số trong khoảng {min_val}–{max_val}.",
            400,
        ) from exc
    if value < min_val or value > max_val:
        raise ApiError(
            "VALIDATION_ERROR",
            f"{label} phải nằm trong khoảng {min_val}–{max_val}.",
            400,
        )
    return round(value, 2)


def _generate_unique_code(
    conn: Connection, table: str, column: str, prefix: str
) -> str:
    for _ in range(12):
        candidate = f"{prefix}-{secrets.token_hex(3).upper()[:5]}"
        existing = query_one(
            conn, f"SELECT id FROM `{table}` WHERE `{column}` = %s LIMIT 1", (candidate,)
        )
        if existing is None:
            return candidate
    raise ApiError("INTERNAL_ERROR", f"Không thể sinh mã duy nhất cho {table}.", 500)


# =============================================================================
# AUTH04 (KI-004): Hàng đợi duyệt liên kết hồ sơ học viên cũ
# =============================================================================


@router.get("/staff/student-link-requests")
def list_student_link_requests(
    request: Request,
    status: str = Query(default="pending"),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    _require_staff_or_admin(request, conn)
    cleanup_inactive_pending_registrations(conn)

    normalized_status = status.strip().lower()
    if normalized_status not in _ALLOWED_LINK_REQUEST_STATUSES:
        raise ApiError(
            "VALIDATION_ERROR",
            "Trạng thái lọc phải là pending, approved, rejected, expired hoặc all.",
            400,
        )

    where_clause = ""
    params: list[Any] = []
    if normalized_status != "all":
        where_clause = "WHERE slr.status = %s"
        params.append(normalized_status)

    rows = query_all(
        conn,
        f"""SELECT
              slr.id,
              slr.user_id AS userId,
              slr.requested_email AS requestedEmail,
              slr.requested_full_name AS requestedFullName,
              slr.requested_phone AS requestedPhone,
              slr.candidate_student_id AS candidateStudentId,
              slr.match_case AS matchCase,
              slr.status,
              slr.expires_at AS expiresAt,
              slr.reviewed_by_user_id AS reviewedByUserId,
              slr.reviewed_at AS reviewedAt,
              slr.note,
              slr.created_at AS createdAt,
              s.student_code AS candidateStudentCode,
              s.full_name AS candidateStudentName,
              s.phone AS candidateStudentPhone,
              s.email AS candidateStudentEmail,
              s.user_id AS candidateStudentUserId,
              reviewer.full_name AS reviewedByName
            FROM student_link_requests slr
            LEFT JOIN students s ON s.id = slr.candidate_student_id
            LEFT JOIN users reviewer ON reviewer.id = slr.reviewed_by_user_id
            {where_clause}
            ORDER BY slr.created_at DESC, slr.id DESC""",
        params or None,
    )
    items = serialize_rows(rows)
    return success_response({"items": items, "total": len(items)})


@router.post("/staff/student-link-requests/{request_id}/approve")
async def approve_student_link_request(
    request_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = _require_staff_or_admin(request, conn)
    note = str(body.get("note") or "").strip()[:255]
    explicit_student_id = (
        parse_strict_int(body.get("studentId"))
        if body.get("studentId") is not None
        else None
    )

    with transaction(conn):
        cleanup_inactive_pending_registrations(conn)

        req_row = query_one(
            conn,
            "SELECT *, (expires_at <= NOW()) AS is_expired FROM student_link_requests WHERE id = %s FOR UPDATE",
            (request_id,),
        )
        if req_row is None:
            raise ApiError(
                "LINK_REQUEST_NOT_FOUND",
                "Không tìm thấy yêu cầu liên kết hồ sơ học viên.",
                404,
            )
        if str(req_row["status"]) != "pending":
            raise ApiError(
                "LINK_REQUEST_NOT_PENDING",
                f"Yêu cầu liên kết hiện ở trạng thái '{req_row['status']}', không thể duyệt lại.",
                409,
            )

        if bool(req_row.get("is_expired")):
            execute_stmt(
                conn,
                "UPDATE student_link_requests SET status = 'expired' WHERE id = %s",
                (request_id,),
            )
            raise ApiError(
                "LINK_REQUEST_EXPIRED",
                "Yêu cầu liên kết đã quá hạn 72 giờ xác minh.",
                409,
            )

        target_student_id = (
            explicit_student_id
            if explicit_student_id is not None and explicit_student_id > 0
            else (
                int(req_row["candidate_student_id"])
                if req_row.get("candidate_student_id") is not None
                else None
            )
        )
        if target_student_id is None:
            raise ApiError(
                "VALIDATION_ERROR",
                "Vui lòng chọn hồ sơ học viên (studentId) để liên kết.",
                400,
            )

        student_row = query_one(
            conn,
            "SELECT id, user_id, student_code, full_name FROM students WHERE id = %s FOR UPDATE",
            (target_student_id,),
        )
        if student_row is None:
            raise ApiError(
                "STUDENT_NOT_FOUND", "Không tìm thấy hồ sơ học viên cần liên kết.", 404
            )
        if student_row.get("user_id") is not None:
            raise ApiError(
                "STUDENT_ALREADY_LINKED",
                "Hồ sơ học viên này đã được liên kết với một tài khoản khác.",
                409,
            )

        req_user_id = (
            int(req_row["user_id"]) if req_row.get("user_id") is not None else None
        )
        if req_user_id is None:
            raise ApiError(
                "LINK_USER_MISSING",
                "Tài khoản chờ xác minh của yêu cầu này không còn tồn tại.",
                409,
            )

        user_row = query_one(
            conn,
            "SELECT id, email, account_status FROM users WHERE id = %s FOR UPDATE",
            (req_user_id,),
        )
        if user_row is None:
            raise ApiError(
                "LINK_USER_MISSING",
                "Tài khoản chờ xác minh của yêu cầu này không còn tồn tại.",
                409,
            )

        temp_password = _generate_temp_strong_password()
        password_hash = hash_user_password(temp_password)

        execute_stmt(
            conn,
            """UPDATE users
               SET password_hash = %s,
                   is_active = 1,
                   account_status = 'active',
                   verification_expires_at = NULL,
                   session_version = session_version + 1
               WHERE id = %s""",
            (password_hash, req_user_id),
        )
        execute_stmt(
            conn,
            "UPDATE students SET user_id = %s WHERE id = %s",
            (req_user_id, target_student_id),
        )
        execute_stmt(
            conn,
            """UPDATE student_link_requests
               SET status = 'approved',
                   candidate_student_id = %s,
                   reviewed_by_user_id = %s,
                   reviewed_at = NOW(),
                   note = %s
               WHERE id = %s""",
            (
                target_student_id,
                int(actor["id"]),
                note or "Giáo vụ đã xác minh và phê duyệt liên kết hồ sơ.",
                request_id,
            ),
        )
        record_audit_log_strict(
            conn,
            actor,
            "APPROVE_STUDENT_LINK_REQUEST",
            "student_link_requests",
            request_id,
            f"Duyệt liên kết tài khoản #{req_user_id} với hồ sơ {student_row['student_code']} (cấp mật khẩu tạm 1 lần)",
        )

    return success_response(
        {
            "requestId": request_id,
            "userId": req_user_id,
            "studentId": target_student_id,
            "studentCode": str(student_row["student_code"]),
            "email": str(user_row["email"]),
            "temporaryPassword": temp_password,
        },
        "Đã phê duyệt liên kết hồ sơ học viên và cấp mật khẩu tạm một lần.",
    )


@router.post("/staff/student-link-requests/{request_id}/reject")
async def reject_student_link_request(
    request_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = _require_staff_or_admin(request, conn)
    reason = str(body.get("note") or body.get("reason") or "").strip()[:255]
    if reason == "":
        raise ApiError(
            "VALIDATION_ERROR", "Vui lòng nhập lý do từ chối yêu cầu liên kết.", 400
        )

    with transaction(conn):
        req_row = query_one(
            conn,
            "SELECT * FROM student_link_requests WHERE id = %s FOR UPDATE",
            (request_id,),
        )
        if req_row is None:
            raise ApiError(
                "LINK_REQUEST_NOT_FOUND",
                "Không tìm thấy yêu cầu liên kết hồ sơ học viên.",
                404,
            )
        if str(req_row["status"]) != "pending":
            raise ApiError(
                "LINK_REQUEST_NOT_PENDING",
                f"Yêu cầu liên kết hiện ở trạng thái '{req_row['status']}', không thể từ chối.",
                409,
            )

        req_user_id = (
            int(req_row["user_id"]) if req_row.get("user_id") is not None else None
        )
        execute_stmt(
            conn,
            """UPDATE student_link_requests
               SET status = 'rejected',
                   reviewed_by_user_id = %s,
                   reviewed_at = NOW(),
                   note = %s
               WHERE id = %s""",
            (int(actor["id"]), reason, request_id),
        )
        if req_user_id is not None:
            execute_stmt(
                conn,
                """DELETE FROM users
                   WHERE id = %s AND account_status = 'pending_verification'""",
                (req_user_id,),
            )

        record_audit_log_strict(
            conn,
            actor,
            "REJECT_STUDENT_LINK_REQUEST",
            "student_link_requests",
            request_id,
            f"Từ chối yêu cầu liên kết email {req_row['requested_email']}: {reason}",
        )

    return success_response(
        {"requestId": request_id, "status": "rejected"},
        "Đã từ chối yêu cầu liên kết và giải phóng email đăng ký.",
    )


# =============================================================================
# HS01-HS04: Quản lý hồ sơ học viên, cảnh báo trùng & tìm kiếm đa tiêu chí
# =============================================================================


def query_filtered_students(
    conn: Connection,
    *,
    q: str = "",
    status: str = "",
    class_id: int | None = None,
    course_id: int | None = None,
    debt_status: str = "",
) -> list[dict[str, Any]]:
    where_parts: list[str] = []
    params: list[Any] = []

    q_clean = q.strip()
    if q_clean:
        like = f"%{q_clean}%"
        where_parts.append(
            "(s.student_code LIKE %s OR s.full_name LIKE %s OR s.phone LIKE %s OR COALESCE(s.email, '') LIKE %s)"
        )
        params.extend([like, like, like, like])

    status_clean = status.strip().lower()
    if status_clean:
        if status_clean not in _ALLOWED_STUDENT_STATUSES:
            raise ApiError(
                "VALIDATION_ERROR", "Trạng thái học viên lọc không hợp lệ.", 400
            )
        where_parts.append("s.status = %s")
        params.append(status_clean)

    if class_id is not None and class_id > 0:
        where_parts.append(
            "EXISTS (SELECT 1 FROM enrollments e_f WHERE e_f.student_id = s.id AND e_f.class_id = %s)"
        )
        params.append(class_id)

    if course_id is not None and course_id > 0:
        where_parts.append(
            """EXISTS (
                 SELECT 1 FROM enrollments e_c
                 JOIN classes c_c ON c_c.id = e_c.class_id
                 WHERE e_c.student_id = s.id AND c_c.course_id = %s
               )"""
        )
        params.append(course_id)

    where_sql = f"WHERE {' AND '.join(where_parts)}" if where_parts else ""

    rows = query_all(
        conn,
        f"""SELECT
              s.id,
              s.user_id AS userId,
              s.student_code AS studentCode,
              s.full_name AS fullName,
              s.phone,
              s.email,
              s.date_of_birth AS dateOfBirth,
              s.id_card_number AS idCardNumber,
              s.address,
              s.guardian_name AS guardianName,
              s.guardian_phone AS guardianPhone,
              s.notes,
              s.status,
              s.created_at AS createdAt,
              COALESCE(enr.enrollments_count, 0) AS enrollmentsCount,
              COALESCE(enr.active_enrollments_count, 0) AS activeEnrollmentsCount,
              COALESCE(enr.class_codes, '') AS classCodes,
              COALESCE(inv.total_debt, 0) AS totalDebt
            FROM students s
            LEFT JOIN (
              SELECT
                e.student_id,
                COUNT(*) AS enrollments_count,
                SUM(CASE WHEN e.status IN ('pending', 'confirmed') THEN 1 ELSE 0 END) AS active_enrollments_count,
                GROUP_CONCAT(DISTINCT CONCAT(c.class_code, ' (', e.status, ')') ORDER BY e.id DESC SEPARATOR ', ') AS class_codes
              FROM enrollments e
              JOIN classes c ON c.id = e.class_id
              GROUP BY e.student_id
            ) enr ON enr.student_id = s.id
            LEFT JOIN (
              SELECT
                e2.student_id,
                SUM(GREATEST(CAST(ti.amount_due AS SIGNED) - CAST(ti.amount_paid AS SIGNED), 0)) AS total_debt
              FROM enrollments e2
              JOIN tuition_invoices ti ON ti.enrollment_id = e2.id
              GROUP BY e2.student_id
            ) inv ON inv.student_id = s.id
            {where_sql}
            ORDER BY s.id DESC""",
        params or None,
    )

    items = serialize_rows(rows)
    debt_filter = debt_status.strip().lower()
    if debt_filter == "has_debt":
        items = [row for row in items if int(row.get("totalDebt") or 0) > 0]
    elif debt_filter == "settled":
        items = [row for row in items if int(row.get("totalDebt") or 0) <= 0]
    elif debt_filter != "":
        raise ApiError(
            "VALIDATION_ERROR",
            "Bộ lọc công nợ chỉ chấp nhận 'has_debt' hoặc 'settled'.",
            400,
        )

    for item in items:
        item["hasAccount"] = item.get("userId") is not None
        item["enrollmentsCount"] = int(item.get("enrollmentsCount") or 0)
        item["activeEnrollmentsCount"] = int(item.get("activeEnrollmentsCount") or 0)
        item["totalDebt"] = int(item.get("totalDebt") or 0)

    return items


@router.get("/students")
def list_students(
    request: Request,
    q: str = Query(default=""),
    status: str = Query(default=""),
    classId: int | None = Query(default=None),
    courseId: int | None = Query(default=None),
    debtStatus: str = Query(default=""),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    _require_staff_or_admin(request, conn)
    items = query_filtered_students(
        conn,
        q=q,
        status=status,
        class_id=classId,
        course_id=courseId,
        debt_status=debtStatus,
    )
    return success_response({"items": items, "total": len(items)})


@router.post("/students/check-duplicate")
async def check_student_duplicate(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    _require_staff_or_admin(request, conn)

    raw_phone = str(body.get("phone") or "").strip()
    norm_phone = normalize_vn_phone(raw_phone) if raw_phone else None
    full_name = str(body.get("fullName") or "").strip()
    dob = str(body.get("dateOfBirth") or "").strip()
    exclude_id = parse_strict_int(body.get("excludeStudentId")) or 0

    matches_by_id: dict[int, dict[str, Any]] = {}

    if norm_phone:
        phone_rows = query_all(
            conn,
            """SELECT id, student_code AS studentCode, full_name AS fullName,
                      phone, email, date_of_birth AS dateOfBirth, status
               FROM students
               WHERE REPLACE(REPLACE(phone, ' ', ''), '-', '') = %s
                 AND id <> %s""",
            (norm_phone, exclude_id),
        )
        for row in serialize_rows(phone_rows):
            row["matchReasons"] = ["phone"]
            matches_by_id[int(row["id"])] = row

    if full_name and dob and is_valid_ymd_date(dob):
        name_dob_rows = query_all(
            conn,
            """SELECT id, student_code AS studentCode, full_name AS fullName,
                      phone, email, date_of_birth AS dateOfBirth, status
               FROM students
               WHERE LOWER(TRIM(full_name)) = LOWER(%s)
                 AND date_of_birth = %s
                 AND id <> %s""",
            (full_name, dob, exclude_id),
        )
        for row in serialize_rows(name_dob_rows):
            sid = int(row["id"])
            if sid in matches_by_id:
                if "name_dob" not in matches_by_id[sid]["matchReasons"]:
                    matches_by_id[sid]["matchReasons"].append("name_dob")
            else:
                row["matchReasons"] = ["name_dob"]
                matches_by_id[sid] = row

    matches = list(matches_by_id.values())
    return success_response(
        {
            "hasPotentialDuplicate": len(matches) > 0,
            "matches": matches,
        }
    )


@router.post("/students")
async def create_student_foundation(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = _require_staff_or_admin(request, conn)

    full_name = str(body.get("fullName") or "").strip()
    raw_phone = str(body.get("phone") or "").strip()
    email = str(body.get("email") or "").strip().lower()
    dob = str(body.get("dateOfBirth") or "").strip()
    address = str(body.get("address") or "").strip()[:255]
    guardian_name = str(body.get("guardianName") or "").strip()[:120]
    raw_guardian_phone = str(body.get("guardianPhone") or "").strip()
    notes = str(body.get("notes") or "").strip()[:500]
    raw_code = str(body.get("studentCode") or "").strip()

    if len(full_name) < 2 or len(full_name) > 120:
        raise ApiError(
            "VALIDATION_ERROR", "Họ tên học viên phải từ 2 đến 120 ký tự.", 400
        )

    phone = normalize_vn_phone(raw_phone)
    if phone is None:
        raise ApiError(
            "VALIDATION_ERROR",
            "Số điện thoại học viên không hợp lệ (định dạng Việt Nam 10–11 số).",
            400,
        )

    if email and not is_valid_email(email):
        raise ApiError("VALIDATION_ERROR", "Địa chỉ email không hợp lệ.", 400)

    if dob and not is_valid_ymd_date(dob):
        raise ApiError(
            "VALIDATION_ERROR", "Ngày sinh phải theo định dạng YYYY-MM-DD.", 400
        )

    guardian_phone: str | None = None
    if raw_guardian_phone:
        guardian_phone = normalize_vn_phone(raw_guardian_phone)
        if guardian_phone is None:
            raise ApiError(
                "VALIDATION_ERROR", "Số điện thoại phụ huynh không hợp lệ.", 400
            )

    with transaction(conn):
        if raw_code:
            code = validate_code(raw_code, "Mã học viên")
            dup_code = query_one(
                conn, "SELECT id FROM students WHERE student_code = %s", (code,)
            )
            if dup_code is not None:
                raise ApiError(
                    "DUPLICATE_STUDENT_CODE",
                    f"Mã học viên '{code}' đã tồn tại.",
                    409,
                )
        else:
            code = _generate_unique_code(conn, "students", "student_code", "HV")

        new_id, _ = execute_stmt(
            conn,
            """INSERT INTO students
               (student_code, full_name, phone, email, date_of_birth, address, guardian_name, guardian_phone, notes, status)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'active')""",
            (
                code,
                full_name,
                phone,
                email or None,
                dob or None,
                address or None,
                guardian_name or None,
                guardian_phone,
                notes or None,
            ),
        )
        record_audit_log_strict(
            conn,
            actor,
            "CREATE_STUDENT",
            "students",
            new_id,
            f"Tạo hồ sơ học viên {full_name} ({code})",
        )

    return success_response(
        {
            "id": new_id,
            "studentCode": code,
            "fullName": full_name,
            "phone": phone,
            "email": email or None,
            "dateOfBirth": dob or None,
            "guardianName": guardian_name or None,
            "guardianPhone": guardian_phone,
            "notes": notes or None,
            "status": "active",
        },
        "Đã tạo hồ sơ học viên mới.",
        201,
    )


@router.patch("/students/{student_id}")
async def update_student_foundation(
    student_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = _require_staff_or_admin(request, conn)

    updates: list[str] = []
    params: list[Any] = []
    changed_fields: list[str] = []

    if "fullName" in body:
        full_name = str(body.get("fullName") or "").strip()
        if len(full_name) < 2 or len(full_name) > 120:
            raise ApiError(
                "VALIDATION_ERROR", "Họ tên học viên phải từ 2 đến 120 ký tự.", 400
            )
        updates.append("full_name = %s")
        params.append(full_name)
        changed_fields.append("fullName")

    if "phone" in body:
        phone = normalize_vn_phone(str(body.get("phone") or ""))
        if phone is None:
            raise ApiError("VALIDATION_ERROR", "Số điện thoại học viên không hợp lệ.", 400)
        updates.append("phone = %s")
        params.append(phone)
        changed_fields.append("phone")

    if "email" in body:
        email = str(body.get("email") or "").strip().lower()
        if email and not is_valid_email(email):
            raise ApiError("VALIDATION_ERROR", "Địa chỉ email không hợp lệ.", 400)
        updates.append("email = %s")
        params.append(email or None)
        changed_fields.append("email")

    if "dateOfBirth" in body:
        dob = str(body.get("dateOfBirth") or "").strip()
        if dob and not is_valid_ymd_date(dob):
            raise ApiError(
                "VALIDATION_ERROR", "Ngày sinh phải theo định dạng YYYY-MM-DD.", 400
            )
        updates.append("date_of_birth = %s")
        params.append(dob or None)
        changed_fields.append("dateOfBirth")

    if "address" in body:
        address = str(body.get("address") or "").strip()[:255]
        updates.append("address = %s")
        params.append(address or None)
        changed_fields.append("address")

    if "guardianName" in body:
        g_name = str(body.get("guardianName") or "").strip()[:120]
        updates.append("guardian_name = %s")
        params.append(g_name or None)
        changed_fields.append("guardianName")

    if "guardianPhone" in body:
        raw_gp = str(body.get("guardianPhone") or "").strip()
        gp: str | None = None
        if raw_gp:
            gp = normalize_vn_phone(raw_gp)
            if gp is None:
                raise ApiError(
                    "VALIDATION_ERROR", "Số điện thoại phụ huynh không hợp lệ.", 400
                )
        updates.append("guardian_phone = %s")
        params.append(gp)
        changed_fields.append("guardianPhone")

    if "notes" in body:
        notes = str(body.get("notes") or "").strip()[:500]
        updates.append("notes = %s")
        params.append(notes or None)
        changed_fields.append("notes")

    if "status" in body:
        st = str(body.get("status") or "").strip().lower()
        if st not in _ALLOWED_STUDENT_STATUSES:
            raise ApiError("VALIDATION_ERROR", "Trạng thái học viên không hợp lệ.", 400)
        updates.append("status = %s")
        params.append(st)
        changed_fields.append("status")

    if not updates:
        raise ApiError("VALIDATION_ERROR", "Không có trường thông tin nào để cập nhật.", 400)

    with transaction(conn):
        existing = query_one(
            conn,
            "SELECT id, student_code FROM students WHERE id = %s FOR UPDATE",
            (student_id,),
        )
        if existing is None:
            raise ApiError("STUDENT_NOT_FOUND", "Không tìm thấy hồ sơ học viên.", 404)

        execute_stmt(
            conn,
            f"UPDATE students SET {', '.join(updates)} WHERE id = %s",
            (*params, student_id),
        )
        record_audit_log_strict(
            conn,
            actor,
            "UPDATE_STUDENT",
            "students",
            student_id,
            f"Cập nhật hồ sơ {existing['student_code']} ({', '.join(changed_fields)})",
        )
        updated = query_one(
            conn,
            """SELECT id, user_id AS userId, student_code AS studentCode, full_name AS fullName,
                      phone, email, date_of_birth AS dateOfBirth, address,
                      guardian_name AS guardianName, guardian_phone AS guardianPhone,
                      notes, status
               FROM students WHERE id = %s""",
            (student_id,),
        )

    return success_response(
        serialize_row(updated), "Đã cập nhật thông tin hồ sơ học viên."
    )


# =============================================================================
# GV01: Danh mục & Quản lý hồ sơ giáo viên (tích hợp lịch rảnh & chuyên môn LH04)
# =============================================================================


@router.get("/teachers")
def list_teachers(
    request: Request,
    q: str = Query(default=""),
    activeOnly: bool = Query(default=False),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = require_auth(conn, request)
    require_roles(actor, ("admin", "staff", "teacher"))

    where_parts: list[str] = []
    params: list[Any] = []

    if actor["role"] == "teacher":
        where_parts.append("t.user_id = %s")
        params.append(int(actor["id"]))

    if activeOnly:
        where_parts.append("t.is_active = 1")

    q_clean = q.strip()
    if q_clean:
        like = f"%{q_clean}%"
        where_parts.append(
            "(t.teacher_code LIKE %s OR t.full_name LIKE %s OR t.specialization LIKE %s OR t.email LIKE %s)"
        )
        params.extend([like, like, like, like])

    where_sql = f"WHERE {' AND '.join(where_parts)}" if where_parts else ""

    rows = query_all(
        conn,
        f"""SELECT
              t.id,
              t.user_id AS userId,
              t.teacher_code AS teacherCode,
              t.full_name AS fullName,
              t.phone,
              t.email,
              t.specialization,
              t.qualification,
              t.address,
              t.bio,
              t.is_active AS isActive,
              t.max_daily_minutes AS maxDailyMinutes,
              t.max_weekly_minutes AS maxWeeklyMinutes,
              t.created_at AS createdAt,
              (SELECT COUNT(*) FROM classes c WHERE c.teacher_id = t.id AND c.status IN ('open', 'ongoing')) AS activeClassCount
            FROM teachers t
            {where_sql}
            ORDER BY t.id DESC""",
        params or None,
    )
    items = serialize_rows(rows)
    teacher_ids = [int(item["id"]) for item in items]

    quals_by_teacher: dict[int, list[dict[str, Any]]] = {tid: [] for tid in teacher_ids}
    avail_by_teacher: dict[int, list[dict[str, Any]]] = {tid: [] for tid in teacher_ids}

    if teacher_ids:
        placeholders = ",".join(["%s"] * len(teacher_ids))
        qual_rows = query_all(
            conn,
            f"""SELECT tq.teacher_id AS teacherId, c.id AS courseId, c.course_code AS courseCode, c.title
                FROM teacher_qualifications tq
                JOIN courses c ON c.id = tq.course_id
                WHERE tq.teacher_id IN ({placeholders})
                ORDER BY c.course_code""",
            teacher_ids,
        )
        for qr in serialize_rows(qual_rows):
            quals_by_teacher[int(qr["teacherId"])].append(
                {
                    "courseId": int(qr["courseId"]),
                    "courseCode": qr["courseCode"],
                    "title": qr["title"],
                }
            )

        avail_rows = query_all(
            conn,
            f"""SELECT id, teacher_id AS teacherId, day_of_week AS dayOfWeek,
                       TIME_FORMAT(start_time, '%%H:%%i') AS startTime,
                       TIME_FORMAT(end_time, '%%H:%%i') AS endTime,
                       availability_type AS availabilityType
                FROM teacher_availability
                WHERE teacher_id IN ({placeholders})
                ORDER BY day_of_week, start_time""",
            teacher_ids,
        )
        for ar in serialize_rows(avail_rows):
            avail_by_teacher[int(ar["teacherId"])].append(
                {
                    "id": int(ar["id"]),
                    "dayOfWeek": int(ar["dayOfWeek"]),
                    "startTime": str(ar["startTime"]),
                    "endTime": str(ar["endTime"]),
                    "availabilityType": str(ar["availabilityType"]),
                }
            )

    for item in items:
        tid = int(item["id"])
        item["isActive"] = bool(item["isActive"])
        item["activeClassCount"] = int(item.get("activeClassCount") or 0)
        item["qualifications"] = quals_by_teacher.get(tid, [])
        item["availability"] = avail_by_teacher.get(tid, [])

    return success_response({"items": items, "total": len(items)})


@router.post("/teachers")
async def create_teacher_foundation(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = _require_staff_or_admin(request, conn)

    full_name = str(body.get("fullName") or "").strip()
    phone = normalize_vn_phone(str(body.get("phone") or ""))
    email = str(body.get("email") or "").strip().lower()
    specialization = str(body.get("specialization") or "").strip()[:120]
    qualification = str(body.get("qualification") or "").strip()[:160]
    address = str(body.get("address") or "").strip()[:255]
    bio = str(body.get("bio") or "").strip()[:500]
    raw_code = str(body.get("teacherCode") or "").strip()

    max_daily = (
        positive_int(body["maxDailyMinutes"], "Giới hạn phút dạy/ngày", 1440)
        if body.get("maxDailyMinutes") not in (None, "")
        else None
    )
    max_weekly = (
        positive_int(body["maxWeeklyMinutes"], "Giới hạn phút dạy/tuần", 10080)
        if body.get("maxWeeklyMinutes") not in (None, "")
        else None
    )

    if len(full_name) < 2 or len(full_name) > 120:
        raise ApiError(
            "VALIDATION_ERROR", "Họ tên giảng viên phải từ 2 đến 120 ký tự.", 400
        )
    if phone is None:
        raise ApiError("VALIDATION_ERROR", "Số điện thoại giảng viên không hợp lệ.", 400)
    if not is_valid_email(email):
        raise ApiError("VALIDATION_ERROR", "Email giảng viên không hợp lệ.", 400)
    if specialization == "":
        raise ApiError("VALIDATION_ERROR", "Vui lòng nhập chuyên môn giảng dạy.", 400)

    with transaction(conn):
        if raw_code:
            code = validate_code(raw_code, "Mã giảng viên")
            if query_one(conn, "SELECT id FROM teachers WHERE teacher_code = %s", (code,)):
                raise ApiError(
                    "DUPLICATE_TEACHER_CODE", f"Mã giảng viên '{code}' đã tồn tại.", 409
                )
        else:
            code = _generate_unique_code(conn, "teachers", "teacher_code", "GV")

        if query_one(conn, "SELECT id FROM teachers WHERE email = %s", (email,)):
            raise ApiError(
                "DUPLICATE_TEACHER_EMAIL",
                f"Email '{email}' đã thuộc về một giảng viên khác.",
                409,
            )

        new_id, _ = execute_stmt(
            conn,
            """INSERT INTO teachers
               (teacher_code, full_name, phone, email, specialization, qualification, address, bio, max_daily_minutes, max_weekly_minutes, is_active)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 1)""",
            (
                code,
                full_name,
                phone,
                email,
                specialization,
                qualification or None,
                address or None,
                bio or None,
                max_daily,
                max_weekly,
            ),
        )
        record_audit_log_strict(
            conn,
            actor,
            "CREATE_TEACHER",
            "teachers",
            new_id,
            f"Thêm hồ sơ giảng viên {full_name} ({code})",
        )

    return success_response(
        {
            "id": new_id,
            "teacherCode": code,
            "fullName": full_name,
            "phone": phone,
            "email": email,
            "specialization": specialization,
            "qualification": qualification or None,
            "maxDailyMinutes": max_daily,
            "maxWeeklyMinutes": max_weekly,
            "isActive": True,
        },
        "Đã thêm hồ sơ giảng viên mới.",
        201,
    )


@router.patch("/teachers/{teacher_id}")
async def update_teacher_foundation(
    teacher_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = _require_staff_or_admin(request, conn)

    updates: list[str] = []
    params: list[Any] = []
    changed: list[str] = []

    if "fullName" in body:
        full_name = str(body.get("fullName") or "").strip()
        if len(full_name) < 2 or len(full_name) > 120:
            raise ApiError(
                "VALIDATION_ERROR", "Họ tên giảng viên phải từ 2 đến 120 ký tự.", 400
            )
        updates.append("full_name = %s")
        params.append(full_name)
        changed.append("fullName")

    if "phone" in body:
        phone = normalize_vn_phone(str(body.get("phone") or ""))
        if phone is None:
            raise ApiError("VALIDATION_ERROR", "Số điện thoại giảng viên không hợp lệ.", 400)
        updates.append("phone = %s")
        params.append(phone)
        changed.append("phone")

    if "specialization" in body:
        spec = str(body.get("specialization") or "").strip()[:120]
        if spec == "":
            raise ApiError("VALIDATION_ERROR", "Chuyên môn giảng dạy không được để trống.", 400)
        updates.append("specialization = %s")
        params.append(spec)
        changed.append("specialization")

    if "qualification" in body:
        qual = str(body.get("qualification") or "").strip()[:160]
        updates.append("qualification = %s")
        params.append(qual or None)
        changed.append("qualification")

    if "isActive" in body:
        active = parse_strict_bool(body.get("isActive"))
        if active is None:
            raise ApiError("VALIDATION_ERROR", "Trạng thái hoạt động không hợp lệ.", 400)
        updates.append("is_active = %s")
        params.append(1 if active else 0)
        changed.append("isActive")

    if not updates:
        raise ApiError("VALIDATION_ERROR", "Không có trường thông tin nào để cập nhật.", 400)

    with transaction(conn):
        existing = query_one(
            conn,
            "SELECT id, teacher_code FROM teachers WHERE id = %s FOR UPDATE",
            (teacher_id,),
        )
        if existing is None:
            raise ApiError("TEACHER_NOT_FOUND", "Không tìm thấy hồ sơ giảng viên.", 404)

        execute_stmt(
            conn,
            f"UPDATE teachers SET {', '.join(updates)} WHERE id = %s",
            (*params, teacher_id),
        )
        record_audit_log_strict(
            conn,
            actor,
            "UPDATE_TEACHER",
            "teachers",
            teacher_id,
            f"Cập nhật giảng viên {existing['teacher_code']} ({', '.join(changed)})",
        )
        updated = query_one(
            conn,
            """SELECT id, teacher_code AS teacherCode, full_name AS fullName, phone, email,
                      specialization, qualification, is_active AS isActive,
                      max_daily_minutes AS maxDailyMinutes, max_weekly_minutes AS maxWeeklyMinutes
               FROM teachers WHERE id = %s""",
            (teacher_id,),
        )

    res = serialize_row(updated)
    if res is not None:
        res["isActive"] = bool(res["isActive"])
    return success_response(res, "Đã cập nhật hồ sơ giảng viên.")


# =============================================================================
# DT01-DT03: Danh mục ngoại ngữ, khóa học & cấu hình đánh giá (trọng số, chuyên cần)
# =============================================================================


@router.get("/courses")
def list_courses(
    request: Request,
    languageGroup: str = Query(default=""),
    status: str = Query(default=""),
    q: str = Query(default=""),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = require_auth(conn, request)
    require_roles(actor, ("admin", "staff", "teacher", "student"))

    where_parts: list[str] = []
    params: list[Any] = []

    if languageGroup.strip():
        where_parts.append("c.language_group = %s")
        params.append(languageGroup.strip())

    if status.strip():
        st = status.strip().lower()
        if st not in _ALLOWED_COURSE_STATUSES:
            raise ApiError("VALIDATION_ERROR", "Trạng thái khóa học không hợp lệ.", 400)
        where_parts.append("c.enrollment_status = %s")
        params.append(st)

    if q.strip():
        like = f"%{q.strip()}%"
        where_parts.append(
            "(c.course_code LIKE %s OR c.title LIKE %s OR c.language_group LIKE %s OR c.level_label LIKE %s)"
        )
        params.extend([like, like, like, like])

    where_sql = f"WHERE {' AND '.join(where_parts)}" if where_parts else ""

    rows = query_all(
        conn,
        f"""SELECT
              c.id,
              c.course_code AS courseCode,
              c.language_group AS languageGroup,
              c.title,
              c.summary,
              c.level_label AS levelLabel,
              c.duration_weeks AS durationWeeks,
              c.sessions_count AS sessionsCount,
              c.original_fee AS originalFee,
              c.promo_fee AS promoFee,
              c.discount_percent AS discountPercent,
              c.enrollment_status AS enrollmentStatus,
              c.thumbnail_url AS thumbnailUrl,
              c.is_featured AS isFeatured,
              c.required_equipment AS requiredEquipment,
              c.min_attendance_percent AS minAttendancePercent,
              c.passing_score AS passingScore,
              c.midterm_weight AS midtermWeight,
              c.final_weight AS finalWeight,
              c.session_log_edit_hours AS sessionLogEditHours,
              (SELECT COUNT(*) FROM classes cl WHERE cl.course_id = c.id) AS classCount
            FROM courses c
            {where_sql}
            ORDER BY c.id DESC""",
        params or None,
    )
    items = serialize_rows(rows)
    for item in items:
        item["isFeatured"] = bool(item["isFeatured"])
        item["classCount"] = int(item.get("classCount") or 0)
        item["passingScore"] = float(item.get("passingScore") or 5.0)
        item["minAttendancePercent"] = int(item.get("minAttendancePercent") or 80)
        item["midtermWeight"] = int(item.get("midtermWeight") or 40)
        item["finalWeight"] = int(item.get("finalWeight") or 60)
        item["sessionLogEditHours"] = int(item.get("sessionLogEditHours") or 48)

    return success_response({"items": items, "total": len(items)})


@router.post("/courses")
async def create_course_foundation(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = _require_staff_or_admin(request, conn)

    course_code = validate_code(body.get("courseCode"), "Mã khóa học")
    language_group = str(body.get("languageGroup") or "").strip()[:64]
    title = str(body.get("title") or "").strip()[:180]
    summary = str(body.get("summary") or "").strip() or f"Chương trình đào tạo {title}."
    level_label = str(body.get("levelLabel") or "").strip()[:64]
    duration_weeks = positive_int(body.get("durationWeeks", 8), "Số tuần học", 104)
    sessions_count = positive_int(body.get("sessionsCount", 24), "Số buổi học", 500)
    original_fee = positive_int(body.get("originalFee"), "Học phí gốc", 500_000_000)
    promo_fee = positive_int(
        body.get("promoFee", original_fee), "Học phí ưu đãi", 500_000_000
    )
    enrollment_status = str(body.get("enrollmentStatus") or "open").strip().lower()
    required_equipment = str(body.get("requiredEquipment") or "").strip()[:500]
    thumbnail_url = (
        str(body.get("thumbnailUrl") or "/images/course-academic.jpg").strip()[:255]
    )
    is_featured = bool(parse_strict_bool(body.get("isFeatured", False)))

    min_attendance = parse_strict_int(body.get("minAttendancePercent", 80))
    midterm_weight = parse_strict_int(body.get("midtermWeight", 40))
    final_weight = parse_strict_int(body.get("finalWeight", 60))
    passing_score = _parse_float(body.get("passingScore", 5.0), "Điểm đạt tối thiểu", 0.0, 10.0)

    if language_group == "" or title == "" or level_label == "":
        raise ApiError(
            "VALIDATION_ERROR",
            "Vui lòng nhập đầy đủ nhóm ngoại ngữ, tên khóa học và trình độ.",
            400,
        )
    if promo_fee > original_fee:
        raise ApiError(
            "VALIDATION_ERROR",
            "Học phí ưu đãi không được lớn hơn học phí gốc.",
            400,
        )
    if enrollment_status not in _ALLOWED_COURSE_STATUSES:
        raise ApiError("VALIDATION_ERROR", "Trạng thái tuyển sinh khóa học không hợp lệ.", 400)
    if min_attendance is None or not 0 <= min_attendance <= 100:
        raise ApiError(
            "VALIDATION_ERROR", "Tỷ lệ chuyên cần tối thiểu phải từ 0 đến 100%.", 400
        )
    if (
        midterm_weight is None
        or final_weight is None
        or midterm_weight < 0
        or final_weight < 0
        or (midterm_weight + final_weight) != 100
    ):
        raise ApiError(
            "VALIDATION_ERROR",
            "Tổng trọng số điểm giữa kỳ và cuối kỳ phải bằng đúng 100%.",
            400,
        )

    discount_percent = (
        round((original_fee - promo_fee) * 100 / original_fee)
        if original_fee > 0
        else 0
    )

    with transaction(conn):
        if query_one(
            conn, "SELECT id FROM courses WHERE course_code = %s", (course_code,)
        ):
            raise ApiError(
                "DUPLICATE_COURSE_CODE",
                f"Mã khóa học '{course_code}' đã tồn tại.",
                409,
            )

        new_id, _ = execute_stmt(
            conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label, duration_weeks, sessions_count,
                original_fee, promo_fee, discount_percent, enrollment_status, thumbnail_url, is_featured,
                required_equipment, min_attendance_percent, passing_score, midterm_weight, final_weight)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (
                course_code,
                language_group,
                title,
                summary,
                level_label,
                duration_weeks,
                sessions_count,
                original_fee,
                promo_fee,
                discount_percent,
                enrollment_status,
                thumbnail_url,
                1 if is_featured else 0,
                required_equipment,
                min_attendance,
                passing_score,
                midterm_weight,
                final_weight,
            ),
        )
        record_audit_log_strict(
            conn,
            actor,
            "CREATE_COURSE",
            "courses",
            new_id,
            f"Tạo khóa học {course_code} — {title} (trọng số {midterm_weight}/{final_weight}, chuyên cần >= {min_attendance}%)",
        )

    return success_response(
        {
            "id": new_id,
            "courseCode": course_code,
            "languageGroup": language_group,
            "title": title,
            "levelLabel": level_label,
            "originalFee": original_fee,
            "promoFee": promo_fee,
            "discountPercent": discount_percent,
            "minAttendancePercent": min_attendance,
            "passingScore": passing_score,
            "midtermWeight": midterm_weight,
            "finalWeight": final_weight,
            "enrollmentStatus": enrollment_status,
        },
        "Đã tạo khóa học mới.",
        201,
    )


@router.patch("/courses/{course_id}")
async def update_course_foundation(
    course_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = _require_staff_or_admin(request, conn)

    with transaction(conn):
        existing = query_one(
            conn, "SELECT * FROM courses WHERE id = %s FOR UPDATE", (course_id,)
        )
        if existing is None:
            raise ApiError("COURSE_NOT_FOUND", "Không tìm thấy khóa học.", 404)

        updates: list[str] = []
        params: list[Any] = []
        changed: list[str] = []

        if "title" in body:
            title = str(body.get("title") or "").strip()[:180]
            if not title:
                raise ApiError("VALIDATION_ERROR", "Tên khóa học không được để trống.", 400)
            updates.append("title = %s")
            params.append(title)
            changed.append("title")

        if "languageGroup" in body:
            lg = str(body.get("languageGroup") or "").strip()[:64]
            if not lg:
                raise ApiError("VALIDATION_ERROR", "Nhóm ngoại ngữ không được để trống.", 400)
            updates.append("language_group = %s")
            params.append(lg)
            changed.append("languageGroup")

        if "levelLabel" in body:
            ll = str(body.get("levelLabel") or "").strip()[:64]
            if not ll:
                raise ApiError("VALIDATION_ERROR", "Trình độ không được để trống.", 400)
            updates.append("level_label = %s")
            params.append(ll)
            changed.append("levelLabel")

        if "enrollmentStatus" in body:
            st = str(body.get("enrollmentStatus") or "").strip().lower()
            if st not in _ALLOWED_COURSE_STATUSES:
                raise ApiError("VALIDATION_ERROR", "Trạng thái khóa học không hợp lệ.", 400)
            updates.append("enrollment_status = %s")
            params.append(st)
            changed.append("enrollmentStatus")

        orig_fee = (
            positive_int(body["originalFee"], "Học phí gốc", 500_000_000)
            if "originalFee" in body
            else int(existing["original_fee"])
        )
        promo_fee = (
            positive_int(body["promoFee"], "Học phí ưu đãi", 500_000_000)
            if "promoFee" in body
            else int(existing["promo_fee"])
        )
        if "originalFee" in body or "promoFee" in body:
            if promo_fee > orig_fee:
                raise ApiError(
                    "VALIDATION_ERROR",
                    "Học phí ưu đãi không được lớn hơn học phí gốc.",
                    400,
                )
            disc = round((orig_fee - promo_fee) * 100 / orig_fee) if orig_fee > 0 else 0
            updates.extend(["original_fee = %s", "promo_fee = %s", "discount_percent = %s"])
            params.extend([orig_fee, promo_fee, disc])
            changed.append("fees")

        if "minAttendancePercent" in body:
            ma = parse_strict_int(body.get("minAttendancePercent"))
            if ma is None or not 0 <= ma <= 100:
                raise ApiError(
                    "VALIDATION_ERROR", "Tỷ lệ chuyên cần tối thiểu phải từ 0 đến 100%.", 400
                )
            updates.append("min_attendance_percent = %s")
            params.append(ma)
            changed.append("minAttendancePercent")

        if "passingScore" in body:
            ps = _parse_float(body.get("passingScore"), "Điểm đạt tối thiểu", 0.0, 10.0)
            updates.append("passing_score = %s")
            params.append(ps)
            changed.append("passingScore")

        if "midtermWeight" in body or "finalWeight" in body:
            mw = (
                parse_strict_int(body.get("midtermWeight"))
                if "midtermWeight" in body
                else int(existing["midterm_weight"])
            )
            fw = (
                parse_strict_int(body.get("finalWeight"))
                if "finalWeight" in body
                else int(existing["final_weight"])
            )
            if mw is None or fw is None or mw < 0 or fw < 0 or (mw + fw) != 100:
                raise ApiError(
                    "VALIDATION_ERROR",
                    "Tổng trọng số điểm giữa kỳ và cuối kỳ phải bằng đúng 100%.",
                    400,
                )
            updates.extend(["midterm_weight = %s", "final_weight = %s"])
            params.extend([mw, fw])
            changed.append("weights")

        if not updates:
            raise ApiError("VALIDATION_ERROR", "Không có trường thông tin nào để cập nhật.", 400)

        execute_stmt(
            conn,
            f"UPDATE courses SET {', '.join(updates)} WHERE id = %s",
            (*params, course_id),
        )
        record_audit_log_strict(
            conn,
            actor,
            "UPDATE_COURSE",
            "courses",
            course_id,
            f"Cập nhật khóa học {existing['course_code']} ({', '.join(changed)})",
        )
        updated = query_one(
            conn,
            """SELECT id, course_code AS courseCode, language_group AS languageGroup, title,
                      level_label AS levelLabel, original_fee AS originalFee, promo_fee AS promoFee,
                      discount_percent AS discountPercent, enrollment_status AS enrollmentStatus,
                      min_attendance_percent AS minAttendancePercent, passing_score AS passingScore,
                      midterm_weight AS midtermWeight, final_weight AS finalWeight
               FROM courses WHERE id = %s""",
            (course_id,),
        )

    return success_response(serialize_row(updated), "Đã cập nhật khóa học.")


# =============================================================================
# DT04-DT05: Danh sách lớp học, mở lớp & quản lý vòng đời trạng thái lớp
# =============================================================================


@router.get("/classes")
def list_classes_foundation(
    request: Request,
    status: str = Query(default=""),
    courseId: int | None = Query(default=None),
    teacherId: int | None = Query(default=None),
    q: str = Query(default=""),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    _require_staff_or_admin(request, conn)

    where_parts: list[str] = []
    params: list[Any] = []

    if status.strip():
        st = status.strip().lower()
        if st not in _ALLOWED_CLASS_STATUSES:
            raise ApiError("VALIDATION_ERROR", "Trạng thái lớp lọc không hợp lệ.", 400)
        where_parts.append("cl.status = %s")
        params.append(st)

    if courseId is not None and courseId > 0:
        where_parts.append("cl.course_id = %s")
        params.append(courseId)

    if teacherId is not None and teacherId > 0:
        where_parts.append("cl.teacher_id = %s")
        params.append(teacherId)

    if q.strip():
        like = f"%{q.strip()}%"
        where_parts.append(
            "(cl.class_code LIKE %s OR co.title LIKE %s OR co.course_code LIKE %s OR COALESCE(t.full_name, '') LIKE %s)"
        )
        params.extend([like, like, like, like])

    where_sql = f"WHERE {' AND '.join(where_parts)}" if where_parts else ""

    rows = query_all(
        conn,
        f"""SELECT
              cl.id,
              cl.course_id AS courseId,
              co.course_code AS courseCode,
              co.title AS courseTitle,
              co.language_group AS languageGroup,
              cl.teacher_id AS teacherId,
              t.teacher_code AS teacherCode,
              t.full_name AS teacherName,
              cl.class_code AS classCode,
              cl.campus,
              cl.room,
              cl.room_id AS roomId,
              r.capacity AS roomCapacity,
              cl.start_date AS startDate,
              cl.end_date AS endDate,
              cl.max_students AS maxStudents,
              COALESCE(cl.tuition_fee, co.promo_fee) AS tuitionFee,
              cl.status,
              (SELECT COUNT(*) FROM enrollments e WHERE e.class_id = cl.id AND e.status IN ('confirmed', 'pending')) AS enrolledCount,
              (SELECT COUNT(*) FROM enrollments e2 WHERE e2.class_id = cl.id AND e2.status = 'confirmed') AS confirmedCount
            FROM classes cl
            JOIN courses co ON co.id = cl.course_id
            LEFT JOIN teachers t ON t.id = cl.teacher_id
            LEFT JOIN rooms r ON r.id = cl.room_id
            {where_sql}
            ORDER BY cl.id DESC""",
        params or None,
    )
    items = serialize_rows(rows)
    for item in items:
        item["enrolledCount"] = int(item.get("enrolledCount") or 0)
        item["confirmedCount"] = int(item.get("confirmedCount") or 0)
        item["maxStudents"] = int(item.get("maxStudents") or 0)
        item["tuitionFee"] = int(item.get("tuitionFee") or 0)

    return success_response({"items": items, "total": len(items)})


@router.post("/classes")
async def create_class_foundation(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = _require_staff_or_admin(request, conn)

    course_id = parse_strict_int(body.get("courseId")) or 0
    teacher_id = parse_strict_int(body.get("teacherId")) or 0
    class_code = validate_code(body.get("classCode"), "Mã lớp học")
    room_id = (
        positive_int(body["roomId"], "ID phòng")
        if body.get("roomId") not in (None, "")
        else None
    )
    max_students = positive_int(body.get("maxStudents", 18), "Sĩ số tối đa", 65535)
    campus = str(body.get("campus") or "Cơ sở 1 - 128 Nguyễn Văn Cừ").strip()[:120]
    room = str(body.get("room") or "P.101").strip()[:64]
    start_date = str(body.get("startDate") or _today_ymd()).strip()
    end_date = str(body.get("endDate") or "").strip()
    tuition_fee = (
        positive_int(body["tuitionFee"], "Học phí lớp", 500_000_000)
        if body.get("tuitionFee") not in (None, "")
        else None
    )

    if course_id <= 0:
        raise ApiError("VALIDATION_ERROR", "Vui lòng chọn khóa học cho lớp.", 400)
    if not is_valid_ymd_date(start_date):
        raise ApiError(
            "VALIDATION_ERROR", "Ngày khai giảng phải theo định dạng YYYY-MM-DD.", 400
        )
    if end_date and not is_valid_ymd_date(end_date):
        raise ApiError(
            "VALIDATION_ERROR", "Ngày kết thúc phải theo định dạng YYYY-MM-DD.", 400
        )
    if end_date and end_date < start_date:
        raise ApiError(
            "VALIDATION_ERROR", "Ngày kết thúc không được trước ngày khai giảng.", 400
        )

    with transaction(conn):
        if not query_one(conn, "SELECT id FROM courses WHERE id = %s", (course_id,)):
            raise ApiError("COURSE_NOT_FOUND", "Không tìm thấy khóa học đã chọn.", 404)
        if teacher_id > 0:
            t_row = query_one(
                conn,
                "SELECT id, is_active FROM teachers WHERE id = %s",
                (teacher_id,),
            )
            if t_row is None:
                raise ApiError(
                    "TEACHER_NOT_FOUND", "Không tìm thấy giảng viên đã chọn.", 404
                )
            if not bool(t_row["is_active"]):
                raise ApiError(
                    "TEACHER_INACTIVE", "Giảng viên đang tạm ngưng hoạt động.", 409
                )

        if query_one(conn, "SELECT id FROM classes WHERE class_code = %s", (class_code,)):
            raise ApiError(
                "DUPLICATE_CLASS_CODE", f"Mã lớp '{class_code}' đã tồn tại.", 409
            )

        if room_id is not None:
            campus_row, room = lock_available_room(conn, room_id, max_students)
            campus = str(campus_row["name"])

        new_id, _ = execute_stmt(
            conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, room_id, start_date, end_date, max_students, tuition_fee, status)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'open')""",
            (
                course_id,
                teacher_id if teacher_id > 0 else None,
                class_code,
                campus,
                room,
                room_id,
                start_date,
                end_date or None,
                max_students,
                tuition_fee,
            ),
        )
        record_audit_log_strict(
            conn,
            actor,
            "CREATE_CLASS",
            "classes",
            new_id,
            f"Mở lớp {class_code} (phòng {room}, sĩ số tối đa {max_students})",
        )

    return success_response(
        {
            "id": new_id,
            "classCode": class_code,
            "campus": campus,
            "room": room,
            "roomId": room_id,
            "maxStudents": max_students,
            "tuitionFee": tuition_fee,
            "status": "open",
        },
        "Đã mở lớp học mới.",
        201,
    )


@router.patch("/classes/{class_id}/status")
async def update_class_status(
    class_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = _require_staff_or_admin(request, conn)
    next_status = str(body.get("status") or "").strip().lower()
    reason = str(body.get("reason") or "").strip()[:255]

    if next_status not in _ALLOWED_CLASS_STATUSES:
        raise ApiError(
            "VALIDATION_ERROR",
            "Trạng thái lớp học phải là open, ongoing, completed hoặc cancelled.",
            400,
        )

    with transaction(conn):
        existing = query_one(
            conn,
            "SELECT id, class_code, status FROM classes WHERE id = %s FOR UPDATE",
            (class_id,),
        )
        if existing is None:
            raise ApiError("CLASS_NOT_FOUND", "Không tìm thấy lớp học.", 404)

        current_status = str(existing["status"])
        if current_status == next_status:
            return success_response(
                {"id": class_id, "classCode": existing["class_code"], "status": next_status},
                "Trạng thái lớp học không thay đổi.",
            )

        allowed_next = _CLASS_STATUS_TRANSITIONS.get(current_status, set())
        if next_status not in allowed_next:
            raise ApiError(
                "INVALID_CLASS_STATUS_TRANSITION",
                f"Không thể chuyển trạng thái lớp từ '{current_status}' sang '{next_status}'.",
                409,
            )

        execute_stmt(
            conn,
            "UPDATE classes SET status = %s WHERE id = %s",
            (next_status, class_id),
        )
        detail = f"Chuyển trạng thái lớp {existing['class_code']}: {current_status} -> {next_status}"
        if reason:
            detail += f" ({reason})"
        record_audit_log_strict(
            conn,
            actor,
            "UPDATE_CLASS_STATUS",
            "classes",
            class_id,
            detail,
        )

    return success_response(
        {"id": class_id, "classCode": existing["class_code"], "status": next_status},
        f"Đã chuyển trạng thái lớp {existing['class_code']} sang '{next_status}'.",
    )
