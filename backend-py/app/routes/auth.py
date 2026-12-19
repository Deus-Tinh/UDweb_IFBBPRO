from __future__ import annotations

import hmac
import re
import secrets
import sys
import unicodedata
from datetime import datetime
from typing import Any

import pymysql
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.config import can_auto_activate_registration, load_app_config
from app.core.audit import record_audit_log_strict
from app.core.auth import (
    authenticate_with_session,
    cleanup_inactive_pending_registrations,
    hash_user_password,
    hydrate_user_context,
    is_valid_email,
    is_valid_ymd_date,
    issue_access_token,
    normalize_vn_phone,
    require_auth,
    verify_user_password,
)
from app.core.schedule_helpers import get_app_timezone
from app.core.rate_limit import (
    assert_not_rate_limited,
    clear_rate_limit_bucket,
    consume_rate_limit_or_fail,
    get_client_ip_for_rate_limit,
    record_rate_limit_attempt,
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
)
from app.responses import ApiError, get_json_body, success_response

router = APIRouter(prefix="/auth", tags=["auth"])

_CTRL_RE = re.compile(r"[\x00-\x1F\x7F]")
_ID_CARD_RE = re.compile(r"^(?:\d{9}|\d{12})$")


def _has_unicode_upper(text: str) -> bool:
    return any(unicodedata.category(ch) == "Lu" for ch in text)


def _has_unicode_special(text: str) -> bool:
    return any(
        unicodedata.category(ch)[0] not in {"L", "N"} and not ch.isspace()
        for ch in text
    )


def validate_password_strength(password: str) -> str | None:
    pass_len = len(password)
    if (
        password == ""
        or password.strip() == ""
        or pass_len < 8
        or pass_len > 128
        or not _has_unicode_upper(password)
        or not _has_unicode_special(password)
    ):
        return (
            "Mật khẩu phải có từ 8 đến 128 ký tự, gồm ít nhất 1 chữ cái in hoa và 1 ký tự đặc biệt."
        )
    return None


def _clean_optional_text(
    raw: Any, max_len: int, label: str
) -> tuple[str | None, str | None]:
    if raw is None:
        return None, None
    if not isinstance(raw, str):
        return None, f"{label} không hợp lệ."
    cleaned = re.sub(r"\s+", " ", raw).strip()
    if cleaned == "":
        return None, None
    if len(cleaned) > max_len or _CTRL_RE.search(cleaned) is not None:
        return None, f"{label} tối đa {max_len} ký tự và không chứa ký tự điều khiển."
    return cleaned, None


def compute_profile_completion(
    role: str, profile_data: dict[str, Any]
) -> tuple[int, list[str]]:
    student_p = profile_data.get("studentProfile") or {}
    teacher_p = profile_data.get("teacherProfile") or {}

    def _has_val(val: Any) -> bool:
        return isinstance(val, str) and val.strip() != ""

    # idCardNumber (CCCD/CMND) is optional and strictly excluded from denominator.
    if role == "student":
        checks = [
            ("fullName", _has_val(profile_data.get("fullName"))),
            ("phone", _has_val(profile_data.get("phone"))),
            ("dateOfBirth", _has_val(student_p.get("dateOfBirth"))),
            ("address", _has_val(profile_data.get("address"))),
        ]
    elif role == "teacher":
        checks = [
            ("fullName", _has_val(profile_data.get("fullName"))),
            ("phone", _has_val(profile_data.get("phone"))),
            ("specialization", _has_val(teacher_p.get("specialization"))),
            ("qualification", _has_val(teacher_p.get("qualification"))),
            ("bio", _has_val(profile_data.get("bio"))),
        ]
    elif role == "staff":
        checks = [
            ("fullName", _has_val(profile_data.get("fullName"))),
            ("phone", _has_val(profile_data.get("phone"))),
            ("department", _has_val(profile_data.get("department"))),
            ("address", _has_val(profile_data.get("address"))),
        ]
    else:
        checks = [
            ("fullName", _has_val(profile_data.get("fullName"))),
            ("phone", _has_val(profile_data.get("phone"))),
            ("department", _has_val(profile_data.get("department"))),
        ]

    missing = [key for key, ok in checks if not ok]
    completed = len(checks) - len(missing)
    percent = round((completed / len(checks)) * 100) if checks else 100
    return percent, missing


def _load_profile_payload(conn: Connection, user_id: int) -> dict[str, Any]:
    u = query_one(
        conn,
        """SELECT id, email, full_name, role, is_active, phone, department, address, bio, created_at
           FROM users WHERE id = %s LIMIT 1""",
        (user_id,),
    )
    if u is None:
        raise ApiError("NOT_FOUND", "Không tìm thấy tài khoản người dùng.", 404)

    role = str(u["role"])
    phone: str | None = u.get("phone")
    address: str | None = u.get("address")
    bio: str | None = u.get("bio")
    student_profile: dict[str, Any] | None = None
    teacher_profile: dict[str, Any] | None = None

    if role == "student":
        st = query_one(
            conn,
            """SELECT id, student_code, full_name, phone, email, date_of_birth, id_card_number, address, status
               FROM students WHERE user_id = %s LIMIT 1""",
            (user_id,),
        )
        if st is not None:
            # Source-of-truth fallback: prefer students.phone/address when users.* is NULL
            if not phone and st.get("phone"):
                phone = str(st["phone"])
            if not address and st.get("address"):
                address = str(st["address"])
            dob_raw = st.get("date_of_birth")
            dob_str = (
                dob_raw.strftime("%Y-%m-%d")
                if hasattr(dob_raw, "strftime")
                else (str(dob_raw) if dob_raw else None)
            )
            student_profile = {
                "id": int(st["id"]),
                "studentCode": str(st["student_code"]),
                "phone": str(st["phone"]),
                "dateOfBirth": dob_str,
                "idCardNumber": st.get("id_card_number"),
                "address": st.get("address"),
                "status": str(st["status"]),
            }
    elif role == "teacher":
        tc = query_one(
            conn,
            """SELECT id, teacher_code, full_name, phone, email, specialization, qualification, address, bio, is_active
               FROM teachers WHERE user_id = %s LIMIT 1""",
            (user_id,),
        )
        if tc is not None:
            if not phone and tc.get("phone"):
                phone = str(tc["phone"])
            if not address and tc.get("address"):
                address = str(tc["address"])
            if not bio and tc.get("bio"):
                bio = str(tc["bio"])
            teacher_profile = {
                "id": int(tc["id"]),
                "teacherCode": str(tc["teacher_code"]),
                "phone": str(tc["phone"]),
                "specialization": str(tc["specialization"]),
                "qualification": tc.get("qualification"),
                "address": tc.get("address"),
                "bio": tc.get("bio"),
                "isActive": bool(tc["is_active"]),
            }

    created_raw = u.get("created_at")
    created_at = (
        created_raw.strftime("%Y-%m-%d %H:%M:%S")
        if hasattr(created_raw, "strftime")
        else str(created_raw or "")
    )
    profile: dict[str, Any] = {
        "id": int(u["id"]),
        "email": str(u["email"]),
        "fullName": str(u["full_name"]),
        "role": role,
        "isActive": bool(u["is_active"]),
        "phone": phone,
        "department": u.get("department"),
        "address": address,
        "bio": bio,
        "studentProfile": student_profile,
        "teacherProfile": teacher_profile,
        "createdAt": created_at,
    }
    percent, missing = compute_profile_completion(role, profile)
    profile["completionPercent"] = percent
    profile["missingFields"] = missing
    return profile


def validate_register_payload(body: dict[str, Any]) -> dict[str, Any]:
    raw_name = str(body.get("fullName") or "").strip()
    full_name = re.sub(r"\s+", " ", raw_name)
    email = str(body.get("email") or "").strip().lower()
    raw_phone = str(body.get("phone") or "")
    normalized_phone = normalize_vn_phone(raw_phone)
    password = str(body.get("password") or "")
    password_confirm = str(body.get("passwordConfirm") or "")

    errors: dict[str, list[str]] = {}

    name_len = len(full_name)
    if (
        full_name == ""
        or name_len < 2
        or name_len > 120
        or _CTRL_RE.search(full_name) is not None
    ):
        errors["fullName"] = [
            "Vui lòng nhập họ và tên hợp lệ (từ 2 đến 120 ký tự)."
        ]

    if not is_valid_email(email):
        errors["email"] = ["Vui lòng nhập địa chỉ email hợp lệ."]

    if normalized_phone is None:
        errors["phone"] = [
            "Số điện thoại phải là số Việt Nam hợp lệ bắt đầu bằng 0 hoặc +84 (10–11 chữ số)."
        ]

    pw_error = validate_password_strength(password)
    if pw_error is not None:
        errors["password"] = [pw_error]

    if password_confirm == "" or not hmac.compare_digest(password, password_confirm):
        errors["passwordConfirm"] = [
            "Mật khẩu xác nhận không khớp với mật khẩu đã nhập."
        ]

    return {
        "valid": len(errors) == 0,
        "fullName": full_name,
        "email": email,
        "phone": normalized_phone or "",
        "password": password,
        "errors": errors,
    }


def insert_new_student_with_unique_code(
    conn: Connection, user_id: int, full_name: str, phone: str, email: str
) -> dict[str, Any]:
    max_retries = 5
    for attempt in range(1, max_retries + 1):
        code = "HV-" + secrets.token_hex(3).upper()
        try:
            student_id, _ = execute_stmt(
                conn,
                """INSERT INTO students (user_id, student_code, full_name, phone, email, status)
                   VALUES (%s, %s, %s, %s, %s, 'active')""",
                (user_id, code, full_name, phone, email),
            )
            return {"id": student_id, "studentCode": code}
        except pymysql.err.IntegrityError as exc:
            err_code = int(exc.args[0]) if exc.args else 0
            if (
                err_code == 1062
                and "uq_students_code" in str(exc)
                and attempt < max_retries
            ):
                continue
            raise
    raise RuntimeError(
        "Unable to allocate unique student_code after maximum retries."
    )


@router.post("/login")
def auth_login(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    email = str(body.get("email") or "").strip().lower()
    password = str(body.get("password") or "")
    client_ip = get_client_ip_for_rate_limit(request)

    assert_not_rate_limited(conn, "login_ip", client_ip)
    if email != "":
        assert_not_rate_limited(conn, "login_ip_email", f"{client_ip}|{email}")

    field_errors: dict[str, list[str]] = {}
    if not is_valid_email(email):
        field_errors["email"] = ["Vui lòng nhập địa chỉ email hợp lệ."]
    if password == "" or len(password) > 128:
        field_errors["password"] = ["Vui lòng nhập mật khẩu hợp lệ."]
    if field_errors:
        raise ApiError(
            "VALIDATION_ERROR",
            "Vui lòng kiểm tra lại thông tin đăng nhập.",
            400,
            field_errors,
        )

    cleanup_inactive_pending_registrations(conn, email)

    row = query_one(
        conn,
        """SELECT id, email, password_hash, full_name, role, is_active, account_status, session_version
           FROM users WHERE email = %s LIMIT 1""",
        (email,),
    )

    if row is not None and (row.get("account_status") or "active") == "pending_verification":
        record_rate_limit_attempt(conn, "login_ip", client_ip, 12, 600, 600)
        record_rate_limit_attempt(
            conn, "login_ip_email", f"{client_ip}|{email}", 5, 600, 600
        )
        raise ApiError(
            "ACCOUNT_PENDING_VERIFICATION",
            "Tài khoản đang chờ Giáo vụ xác minh liên kết hồ sơ học viên và chưa được kích hoạt.",
            403,
        )

    if row is None or not verify_user_password(password, str(row["password_hash"])):
        record_rate_limit_attempt(conn, "login_ip", client_ip, 12, 600, 600)
        record_rate_limit_attempt(
            conn, "login_ip_email", f"{client_ip}|{email}", 5, 600, 600
        )
        raise ApiError("INVALID_CREDENTIALS", "Email hoặc mật khẩu không đúng.", 401)

    if not bool(row["is_active"]) or (row.get("account_status") or "active") != "active":
        raise ApiError(
            "ACCOUNT_DISABLED",
            "Tài khoản này đang bị Quản trị viên tạm khóa.",
            403,
        )

    clear_rate_limit_bucket(conn, "login_ip_email", f"{client_ip}|{email}")

    user = hydrate_user_context(conn, row)
    token = issue_access_token(row, host_header=request.headers.get("host"))

    return success_response(
        {"token": token, "user": user},
        "Đăng nhập thành công.",
    )


@router.post("/register")
def auth_register(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    client_ip = get_client_ip_for_rate_limit(request)
    assert_not_rate_limited(conn, "register_ip", client_ip)

    validated = validate_register_payload(body)
    if not validated["valid"]:
        record_rate_limit_attempt(conn, "register_ip", client_ip, 10, 900, 900)
        raise ApiError(
            "VALIDATION_ERROR",
            "Dữ liệu đăng ký chưa hợp lệ. Vui lòng kiểm tra các trường được đánh dấu.",
            400,
            validated["errors"],
        )

    full_name: str = validated["fullName"]
    email: str = validated["email"]
    phone: str = validated["phone"]
    password: str = validated["password"]

    consume_rate_limit_or_fail(conn, "register_ip", client_ip, 10, 900, 900)
    consume_rate_limit_or_fail(conn, "register_email", email, 5, 900, 900)

    auth_config = load_app_config().get("auth", {})
    if not can_auto_activate_registration():
        raise ApiError(
            "EMAIL_VERIFICATION_REQUIRED",
            "Hệ thống chưa mở đăng ký trực tuyến trên môi trường Production khi dịch vụ xác minh email (OTP/Link) chưa được kích hoạt.",
            503,
        )

    cleanup_inactive_pending_registrations(conn, email)

    # Pre-hash password and 256-bit placeholder outside transaction to avoid holding row locks during Argon2id
    active_password_hash = hash_user_password(password)
    locked_placeholder_hash = hash_user_password(secrets.token_hex(32))

    begin_tx(conn)
    try:
        existing_user = query_one(
            conn,
            "SELECT id, account_status FROM users WHERE email = %s LIMIT 1",
            (email,),
        )
        if existing_user is not None:
            rollback_tx(conn)
            if existing_user.get("account_status") == "pending_verification":
                raise ApiError(
                    "EMAIL_PENDING_VERIFICATION",
                    "Email này đang có yêu cầu đăng ký chờ Giáo vụ xác minh hồ sơ học viên.",
                    409,
                    {
                        "email": [
                            "Email này đang chờ Giáo vụ xác minh hồ sơ học viên."
                        ]
                    },
                )
            raise ApiError(
                "EMAIL_ALREADY_EXISTS",
                "Email này đã được đăng ký tài khoản trong hệ thống.",
                409,
                {"email": ["Email này đã được đăng ký tài khoản."]},
            )

        # Step 1: Acquire exclusive lock on uq_users_email BEFORE locking students (monotonic lock order users -> students)
        new_user_id, _ = execute_stmt(
            conn,
            """INSERT INTO users
               (email, password_hash, full_name, role, is_active, account_status, verification_expires_at)
               VALUES (%s, %s, %s, 'student', 0, 'pending_verification', NULL)""",
            (email, locked_placeholder_hash, full_name),
        )

        # Step 2: Check student profiles with matching email
        matching_students = query_all(
            conn,
            """SELECT id, user_id, student_code
               FROM students
               WHERE email = %s OR LOWER(TRIM(email)) = %s
               ORDER BY id ASC
               FOR UPDATE""",
            (email, email),
        )

        # Case A: No matching student profile -> activate student user + create new student profile
        if len(matching_students) == 0:
            execute_stmt(
                conn,
                """UPDATE users
                   SET password_hash = %s, is_active = 1, account_status = 'active',
                       verification_expires_at = NULL
                   WHERE id = %s""",
                (active_password_hash, new_user_id),
            )

            created_student = insert_new_student_with_unique_code(
                conn, new_user_id, full_name, phone, email
            )

            record_audit_log_strict(
                conn,
                {"id": new_user_id, "fullName": full_name, "role": "student"},
                "REGISTER_STUDENT_ACTIVE",
                "students",
                created_student["id"],
                f"Đăng ký tài khoản học viên mới {full_name} ({created_student['studentCode']} - {email})",
            )

            user_row = {
                "id": new_user_id,
                "email": email,
                "full_name": full_name,
                "role": "student",
                "is_active": 1,
                "session_version": 1,
            }
            hydrated_user = hydrate_user_context(conn, user_row)
            commit_tx(conn)

            token = issue_access_token(user_row)
            return success_response(
                {
                    "status": "ACTIVE",
                    "token": token,
                    "user": hydrated_user,
                },
                "Đăng ký tài khoản học viên thành công.",
                201,
            )

        # Case B / Case C: Existing student profile(s) -> never auto-link, discard unverified password
        is_unlinked_single = (
            len(matching_students) == 1 and matching_students[0]["user_id"] is None
        )
        match_case = "unlinked_single" if is_unlinked_single else "multiple_or_linked"
        candidate_student_id = (
            int(matching_students[0]["id"]) if is_unlinked_single else None
        )

        ttl_hours = max(1, int(auth_config.get("pending_verification_ttl_hours", 72)))
        expires_at_val = query_scalar(
            conn, "SELECT DATE_ADD(NOW(), INTERVAL %s HOUR) AS expires_at", (ttl_hours,)
        )
        expires_at = (
            expires_at_val.strftime("%Y-%m-%d %H:%M:%S")
            if hasattr(expires_at_val, "strftime")
            else str(expires_at_val)
        )

        execute_stmt(
            conn,
            "UPDATE users SET verification_expires_at = %s WHERE id = %s",
            (expires_at, new_user_id),
        )

        request_id, _ = execute_stmt(
            conn,
            """INSERT INTO student_link_requests
               (user_id, requested_email, requested_full_name, requested_phone,
                candidate_student_id, match_case, status, password_discarded, expires_at)
               VALUES (%s, %s, %s, %s, %s, %s, 'pending', 1, %s)""",
            (
                new_user_id,
                email,
                full_name,
                phone,
                candidate_student_id,
                match_case,
                expires_at,
            ),
        )

        record_audit_log_strict(
            conn,
            {"id": new_user_id, "fullName": full_name, "role": "student"},
            "REGISTER_PENDING_VERIFICATION",
            "student_link_requests",
            request_id,
            f"Yêu cầu đăng ký {email} trùng hồ sơ học viên ({match_case}), chuyển chờ Giáo vụ xác minh #{request_id}",
        )

        commit_tx(conn)

        return success_response(
            {
                "status": "PENDING_VERIFICATION",
                "expiresAt": expires_at,
                "token": None,
                "user": None,
            },
            "Email này trùng với hồ sơ học viên tại trung tâm. Yêu cầu của bạn đã được chuyển tới Giáo vụ để xác minh danh tính trước khi kích hoạt tài khoản.",
            202,
        )
    except ApiError:
        if in_transaction(conn):
            rollback_tx(conn)
        raise
    except pymysql.MySQLError as exc:
        if in_transaction(conn):
            rollback_tx(conn)
        driver_code = int(exc.args[0]) if exc.args else 0
        if driver_code in {1062, 1213}:
            recheck_row = query_one(
                conn,
                "SELECT account_status FROM users WHERE email = %s LIMIT 1",
                (email,),
            )
            if driver_code == 1062 or recheck_row is not None:
                if (
                    recheck_row is not None
                    and recheck_row.get("account_status") == "pending_verification"
                ):
                    raise ApiError(
                        "EMAIL_PENDING_VERIFICATION",
                        "Email này đang có yêu cầu đăng ký chờ Giáo vụ xác minh hồ sơ học viên.",
                        409,
                        {
                            "email": [
                                "Email này đang chờ Giáo vụ xác minh hồ sơ học viên."
                            ]
                        },
                    ) from exc
                raise ApiError(
                    "EMAIL_ALREADY_EXISTS",
                    "Email này đã được đăng ký tài khoản trong hệ thống.",
                    409,
                    {"email": ["Email này đã được đăng ký tài khoản."]},
                ) from exc
        print(f"[IFBBPRO register_pdo] {exc}", file=sys.stderr)
        raise ApiError(
            "DATABASE_ERROR",
            "Không thể hoàn tất đăng ký tài khoản lúc này. Vui lòng thử lại sau.",
            500,
        ) from exc
    except Exception as exc:
        if in_transaction(conn):
            rollback_tx(conn)
        print(f"[IFBBPRO register_err] {exc}", file=sys.stderr)
        raise ApiError(
            "INTERNAL_ERROR",
            "Lỗi nội bộ máy chủ khi xử lý đăng ký.",
            500,
        ) from exc


@router.get("/me")
def auth_me(request: Request, conn: Connection = Depends(get_db)) -> JSONResponse:
    user = require_auth(conn, request)
    return success_response({"user": user})


@router.get("/profile")
def auth_get_profile(
    request: Request, conn: Connection = Depends(get_db)
) -> JSONResponse:
    user = require_auth(conn, request)
    profile = _load_profile_payload(conn, int(user["id"]))
    return success_response({"profile": profile})


@router.patch("/profile")
def auth_update_profile(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    user_id = int(user["id"])
    role = str(user["role"])

    errors: dict[str, list[str]] = {}
    updates_user: dict[str, Any] = {}
    updates_student: dict[str, Any] = {}
    updates_teacher: dict[str, Any] = {}
    changed_fields: list[str] = []

    if "fullName" in body:
        raw_name = body.get("fullName")
        if not isinstance(raw_name, str):
            errors["fullName"] = ["Họ và tên phải là chuỗi ký tự hợp lệ."]
        else:
            full_name = re.sub(r"\s+", " ", raw_name).strip()
            if (
                len(full_name) < 2
                or len(full_name) > 120
                or _CTRL_RE.search(full_name) is not None
            ):
                errors["fullName"] = [
                    "Vui lòng nhập họ và tên hợp lệ (từ 2 đến 120 ký tự)."
                ]
            else:
                updates_user["full_name"] = full_name
                if role == "student":
                    updates_student["full_name"] = full_name
                elif role == "teacher":
                    updates_teacher["full_name"] = full_name
                changed_fields.append("fullName")

    if "phone" in body:
        raw_phone = body.get("phone")
        if raw_phone is None or (isinstance(raw_phone, str) and raw_phone.strip() == ""):
            if role in {"student", "teacher"}:
                errors["phone"] = [
                    "Số điện thoại là thông tin bắt buộc và không được để trống."
                ]
            else:
                updates_user["phone"] = None
                changed_fields.append("phone")
        elif not isinstance(raw_phone, str):
            errors["phone"] = ["Số điện thoại không hợp lệ."]
        else:
            norm_phone = normalize_vn_phone(raw_phone)
            if norm_phone is None:
                errors["phone"] = [
                    "Số điện thoại phải là số Việt Nam hợp lệ bắt đầu bằng 0 hoặc +84 (10–11 chữ số)."
                ]
            else:
                updates_user["phone"] = norm_phone
                if role == "student":
                    updates_student["phone"] = norm_phone
                elif role == "teacher":
                    updates_teacher["phone"] = norm_phone
                changed_fields.append("phone")

    if "department" in body:
        dept, dept_err = _clean_optional_text(
            body.get("department"), 120, "Bộ phận / chức danh"
        )
        if dept_err:
            errors["department"] = [dept_err]
        else:
            updates_user["department"] = dept
            changed_fields.append("department")

    if "address" in body:
        addr, addr_err = _clean_optional_text(
            body.get("address"), 255, "Địa chỉ liên hệ"
        )
        if addr_err:
            errors["address"] = [addr_err]
        else:
            updates_user["address"] = addr
            if role == "student":
                updates_student["address"] = addr
            elif role == "teacher":
                updates_teacher["address"] = addr
            changed_fields.append("address")

    if "bio" in body:
        bio_val, bio_err = _clean_optional_text(
            body.get("bio"), 500, "Giới thiệu / ghi chú"
        )
        if bio_err:
            errors["bio"] = [bio_err]
        else:
            updates_user["bio"] = bio_val
            if role == "teacher":
                updates_teacher["bio"] = bio_val
            changed_fields.append("bio")

    if role == "student":
        if "dateOfBirth" in body:
            raw_dob = body.get("dateOfBirth")
            if raw_dob is None or (isinstance(raw_dob, str) and raw_dob.strip() == ""):
                updates_student["date_of_birth"] = None
                changed_fields.append("dateOfBirth")
            elif not isinstance(raw_dob, str):
                errors["dateOfBirth"] = ["Ngày sinh không hợp lệ."]
            else:
                dob_str = raw_dob.strip()
                today_ymd = datetime.now(get_app_timezone()).strftime("%Y-%m-%d")
                if not is_valid_ymd_date(dob_str):
                    errors["dateOfBirth"] = [
                        "Ngày sinh phải đúng định dạng YYYY-MM-DD."
                    ]
                elif dob_str > today_ymd:
                    errors["dateOfBirth"] = ["Ngày sinh không được ở tương lai."]
                else:
                    updates_student["date_of_birth"] = dob_str
                    changed_fields.append("dateOfBirth")

        if "idCardNumber" in body:
            raw_id_card = body.get("idCardNumber")
            if raw_id_card is None or (
                isinstance(raw_id_card, str) and raw_id_card.strip() == ""
            ):
                updates_student["id_card_number"] = None
                changed_fields.append("idCardNumber")
            elif not isinstance(raw_id_card, str):
                errors["idCardNumber"] = ["Số CCCD / CMND không hợp lệ."]
            else:
                compact_id = re.sub(r"[\s\-]+", "", raw_id_card.strip())
                if not _ID_CARD_RE.fullmatch(compact_id):
                    errors["idCardNumber"] = [
                        "Số CCCD / CMND phải gồm đúng 9 hoặc 12 chữ số."
                    ]
                else:
                    updates_student["id_card_number"] = compact_id
                    changed_fields.append("idCardNumber")

    if role == "teacher":
        if "specialization" in body:
            raw_spec = body.get("specialization")
            if raw_spec is None or (
                isinstance(raw_spec, str) and raw_spec.strip() == ""
            ):
                errors["specialization"] = [
                    "Chuyên môn giảng dạy là bắt buộc và không được để trống."
                ]
            else:
                spec_val, spec_err = _clean_optional_text(
                    raw_spec, 120, "Chuyên môn giảng dạy"
                )
                if spec_err or not spec_val:
                    errors["specialization"] = [
                        spec_err or "Chuyên môn giảng dạy không hợp lệ."
                    ]
                else:
                    updates_teacher["specialization"] = spec_val
                    changed_fields.append("specialization")

        if "qualification" in body:
            qual_val, qual_err = _clean_optional_text(
                body.get("qualification"), 160, "Học vị / chứng chỉ"
            )
            if qual_err:
                errors["qualification"] = [qual_err]
            else:
                updates_teacher["qualification"] = qual_val
                changed_fields.append("qualification")

    if errors:
        raise ApiError(
            "VALIDATION_ERROR",
            "Thông tin hồ sơ chưa hợp lệ. Vui lòng kiểm tra các trường được đánh dấu.",
            400,
            errors,
        )

    if not changed_fields:
        profile = _load_profile_payload(conn, user_id)
        return success_response(
            {"profile": profile, "user": user},
            "Không có trường nào thay đổi.",
        )

    begin_tx(conn)
    try:
        # Monotonic lock order: users -> students / teachers
        locked_user = query_one(
            conn,
            "SELECT id, email, full_name, role, is_active, session_version FROM users WHERE id = %s FOR UPDATE",
            (user_id,),
        )
        if locked_user is None:
            rollback_tx(conn)
            raise ApiError("NOT_FOUND", "Không tìm thấy tài khoản.", 404)

        if updates_user:
            set_clauses = ", ".join(f"`{col}` = %s" for col in updates_user)
            execute_stmt(
                conn,
                f"UPDATE users SET {set_clauses} WHERE id = %s",
                tuple(updates_user.values()) + (user_id,),
            )

        if role == "student" and updates_student:
            st_row = query_one(
                conn, "SELECT id FROM students WHERE user_id = %s FOR UPDATE", (user_id,)
            )
            if st_row is not None:
                set_clauses = ", ".join(f"`{col}` = %s" for col in updates_student)
                execute_stmt(
                    conn,
                    f"UPDATE students SET {set_clauses} WHERE id = %s",
                    tuple(updates_student.values()) + (int(st_row["id"]),),
                )

        if role == "teacher" and updates_teacher:
            tc_row = query_one(
                conn, "SELECT id FROM teachers WHERE user_id = %s FOR UPDATE", (user_id,)
            )
            if tc_row is not None:
                set_clauses = ", ".join(f"`{col}` = %s" for col in updates_teacher)
                execute_stmt(
                    conn,
                    f"UPDATE teachers SET {set_clauses} WHERE id = %s",
                    tuple(updates_teacher.values()) + (int(tc_row["id"]),),
                )

        refreshed_user_row = query_one(
            conn,
            "SELECT id, email, full_name, role, is_active, session_version FROM users WHERE id = %s LIMIT 1",
            (user_id,),
        )
        assert refreshed_user_row is not None
        hydrated_user = hydrate_user_context(conn, refreshed_user_row)

        # PII-safe audit: ONLY record field names, never plaintext CCCD/address/DOB.
        record_audit_log_strict(
            conn,
            hydrated_user,
            "UPDATE_PROFILE",
            "users",
            user_id,
            f"Cập nhật hồ sơ cá nhân: {', '.join(changed_fields)}",
        )

        profile = _load_profile_payload(conn, user_id)
        commit_tx(conn)
    except ApiError:
        if in_transaction(conn):
            rollback_tx(conn)
        raise
    except Exception as exc:
        if in_transaction(conn):
            rollback_tx(conn)
        print(f"[IFBBPRO update_profile] {exc}", file=sys.stderr)
        raise ApiError("SERVER_ERROR", "Không thể cập nhật hồ sơ cá nhân.", 500) from exc

    return success_response(
        {"profile": profile, "user": hydrated_user},
        "Đã cập nhật hồ sơ cá nhân.",
    )


@router.post("/change-password")
def auth_change_password(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user, auth_session_version = authenticate_with_session(conn, request)
    user_id = int(user["id"])
    client_ip = get_client_ip_for_rate_limit(request)

    assert_not_rate_limited(conn, "change_pw_ip", client_ip)
    assert_not_rate_limited(conn, "change_pw_user", str(user_id))

    current_password = str(body.get("currentPassword") or "")
    new_password = str(body.get("newPassword") or "")
    new_password_confirm = str(body.get("newPasswordConfirm") or "")

    errors: dict[str, list[str]] = {}
    if current_password == "" or len(current_password) > 128:
        errors["currentPassword"] = ["Vui lòng nhập mật khẩu hiện tại."]
    pw_error = validate_password_strength(new_password)
    if pw_error is not None:
        errors["newPassword"] = [pw_error]
    if new_password_confirm == "" or not hmac.compare_digest(
        new_password, new_password_confirm
    ):
        errors["newPasswordConfirm"] = [
            "Mật khẩu xác nhận không khớp với mật khẩu mới."
        ]
    if errors:
        raise ApiError(
            "VALIDATION_ERROR",
            "Thông tin đổi mật khẩu chưa hợp lệ.",
            400,
            errors,
        )

    if hmac.compare_digest(current_password, new_password):
        raise ApiError(
            "PASSWORD_UNCHANGED",
            "Mật khẩu mới phải khác mật khẩu hiện tại.",
            400,
            {"newPassword": ["Mật khẩu mới phải khác mật khẩu hiện tại."]},
        )

    pw_row = query_one(
        conn,
        "SELECT id, password_hash, session_version FROM users WHERE id = %s LIMIT 1",
        (user_id,),
    )
    if pw_row is None or not verify_user_password(
        current_password, str(pw_row["password_hash"])
    ):
        record_rate_limit_attempt(conn, "change_pw_ip", client_ip, 10, 600, 600)
        record_rate_limit_attempt(conn, "change_pw_user", str(user_id), 5, 600, 600)
        raise ApiError(
            "INVALID_CURRENT_PASSWORD",
            "Mật khẩu hiện tại không chính xác.",
            400,
            {"currentPassword": ["Mật khẩu hiện tại không chính xác."]},
        )

    # Hash outside transaction to avoid holding locks during Argon2id
    new_hash = hash_user_password(new_password)

    begin_tx(conn)
    try:
        _, affected = execute_stmt(
            conn,
            """UPDATE users
               SET password_hash = %s, session_version = session_version + 1
               WHERE id = %s AND session_version = %s
                 AND is_active = 1 AND account_status = 'active'""",
            (new_hash, user_id, auth_session_version),
        )
        if affected != 1:
            rollback_tx(conn)
            raise ApiError(
                "SESSION_CONFLICT",
                "Phiên đăng nhập vừa thay đổi do một yêu cầu đổi mật khẩu hoặc phân quyền khác. Vui lòng đăng nhập lại.",
                409,
            )

        updated_row = query_one(
            conn,
            """SELECT id, email, full_name, role, is_active, session_version
               FROM users WHERE id = %s LIMIT 1""",
            (user_id,),
        )
        assert updated_row is not None
        hydrated_user = hydrate_user_context(conn, updated_row)

        record_audit_log_strict(
            conn,
            hydrated_user,
            "CHANGE_PASSWORD",
            "users",
            user_id,
            "Người dùng tự đổi mật khẩu (vô hiệu hóa các JWT cũ)",
        )
        commit_tx(conn)
    except ApiError:
        if in_transaction(conn):
            rollback_tx(conn)
        raise
    except Exception as exc:
        if in_transaction(conn):
            rollback_tx(conn)
        print(f"[IFBBPRO change_password] {exc}", file=sys.stderr)
        raise ApiError("SERVER_ERROR", "Không thể đổi mật khẩu lúc này.", 500) from exc

    clear_rate_limit_bucket(conn, "change_pw_user", str(user_id))
    new_token = issue_access_token(updated_row, host_header=request.headers.get("host"))

    return success_response(
        {"token": new_token, "user": hydrated_user},
        "Đổi mật khẩu thành công. Mọi JWT cũ đã hết hiệu lực; phiên hiện tại đã được cập nhật.",
    )


@router.post("/logout")
def auth_logout(request: Request, conn: Connection = Depends(get_db)) -> JSONResponse:
    require_auth(conn, request)
    return success_response({"loggedOut": True}, "Đã đăng xuất.")
