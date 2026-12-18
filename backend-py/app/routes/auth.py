from __future__ import annotations

import hmac
import re
import secrets
import sys
import unicodedata
from typing import Any

import pymysql
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.config import load_app_config
from app.core.audit import record_audit_log_strict
from app.core.auth import (
    cleanup_inactive_pending_registrations,
    hash_user_password,
    hydrate_user_context,
    is_local_dev_host,
    is_valid_email,
    issue_access_token,
    normalize_vn_phone,
    require_auth,
    verify_user_password,
)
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


def _has_unicode_upper(text: str) -> bool:
    return any(unicodedata.category(ch) == "Lu" for ch in text)


def _has_unicode_special(text: str) -> bool:
    return any(
        unicodedata.category(ch)[0] not in {"L", "N"} and not ch.isspace()
        for ch in text
    )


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

    pass_len = len(password)
    if (
        password == ""
        or password.strip() == ""
        or pass_len < 8
        or pass_len > 128
        or not _has_unicode_upper(password)
        or not _has_unicode_special(password)
    ):
        errors["password"] = [
            "Mật khẩu phải có từ 8 đến 128 ký tự, gồm ít nhất 1 chữ cái in hoa và 1 ký tự đặc biệt."
        ]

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
    email_verification_enabled = bool(auth_config.get("email_verification_enabled", False))
    allow_localhost_auto_activate = bool(
        auth_config.get("allow_unverified_localhost_signup", True)
    )
    host_header = request.headers.get("host")

    if (
        not is_local_dev_host(host_header) or not allow_localhost_auto_activate
    ) and not email_verification_enabled:
        raise ApiError(
            "EMAIL_VERIFICATION_REQUIRED",
            "Hệ thống yêu cầu kích hoạt dịch vụ xác minh quyền sở hữu email trước khi mở đăng ký trực tuyến trên môi trường này.",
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

            token = issue_access_token(user_row, host_header=host_header)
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


@router.post("/logout")
def auth_logout(request: Request, conn: Connection = Depends(get_db)) -> JSONResponse:
    require_auth(conn, request)
    return success_response({"loggedOut": True}, "Đã đăng xuất.")
