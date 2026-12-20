from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import sys
import time
from datetime import datetime
from typing import Any

import bcrypt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Request
from pymysql.connections import Connection

from app.config import load_app_config, validate_runtime_config
from app.db import (
    begin_tx,
    commit_tx,
    execute_stmt,
    in_transaction,
    query_all,
    query_one,
    rollback_tx,
)
from app.responses import ApiError

_ARGON2_HASHER = PasswordHasher()
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_YMD_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_VN_PHONE_RE = re.compile(r"^0\d{9,10}$")


def base64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def base64url_decode(data: str) -> bytes | None:
    try:
        remainder = len(data) % 4
        if remainder > 0:
            data += "=" * (4 - remainder)
        return base64.urlsafe_b64decode(data.encode("ascii"))
    except Exception:
        return None


def is_dev_or_test_env() -> bool:
    try:
        cfg = validate_runtime_config()
        return cfg["app_env"] in {"development", "test"}
    except ValueError:
        return False


def is_local_dev_host(_host_header: str | None = None) -> bool:
    """Server-side environment check (ignores untrusted HTTP Host header)."""
    return is_dev_or_test_env()


def normalize_vn_phone(raw: str) -> str | None:
    trimmed = raw.strip()
    if trimmed == "":
        return None
    compact = re.sub(r"[\s\-]+", "", trimmed)
    if compact == "":
        return None
    if compact.startswith("+84"):
        compact = "0" + compact[3:]
    if not _VN_PHONE_RE.fullmatch(compact):
        return None
    return compact


def is_valid_email(value: str) -> bool:
    if value == "" or len(value) > 160:
        return False
    return _EMAIL_RE.fullmatch(value) is not None


def is_valid_ymd_date(value: str) -> bool:
    if not _YMD_RE.fullmatch(value):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def hash_user_password(password: str) -> str:
    return _ARGON2_HASHER.hash(password)


def verify_user_password(password: str, stored_hash: str) -> bool:
    if not stored_hash:
        return False
    if stored_hash.startswith("$argon2"):
        try:
            return bool(_ARGON2_HASHER.verify(stored_hash, password))
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False
    if stored_hash.startswith(("$2y$", "$2b$", "$2a$")):
        norm_hash = "$2b$" + stored_hash[4:] if stored_hash.startswith("$2y$") else stored_hash
        try:
            return bcrypt.checkpw(password.encode("utf-8"), norm_hash.encode("utf-8"))
        except ValueError:
            return False
    return False


def get_jwt_secret(_host_header: str | None = None) -> str:
    try:
        cfg = validate_runtime_config()
    except ValueError as exc:
        raise ApiError("SERVER_MISCONFIGURED", str(exc), 500) from exc
    return str(cfg["auth"]["jwt_secret"]).strip()


def cleanup_inactive_pending_registrations(
    conn: Connection, email: str | None = None
) -> None:
    own_tx = not in_transaction(conn)
    if own_tx:
        begin_tx(conn)

    try:
        if email is not None and email != "":
            execute_stmt(
                conn,
                """UPDATE student_link_requests
                   SET status = 'expired',
                       note = COALESCE(note, 'Yêu cầu xác minh đã hết hạn.')
                   WHERE status = 'pending' AND expires_at <= NOW() AND requested_email = %s""",
                (email,),
            )
            execute_stmt(
                conn,
                """DELETE u FROM users u
                   WHERE u.account_status = 'pending_verification'
                     AND u.email = %s
                     AND (
                       (u.verification_expires_at IS NOT NULL AND u.verification_expires_at <= NOW())
                       OR NOT EXISTS (
                         SELECT 1 FROM student_link_requests slr
                         WHERE slr.user_id = u.id AND slr.status = 'pending' AND slr.expires_at > NOW()
                       )
                     )""",
                (email,),
            )
        else:
            execute_stmt(
                conn,
                """UPDATE student_link_requests
                   SET status = 'expired',
                       note = COALESCE(note, 'Yêu cầu xác minh đã hết hạn.')
                   WHERE status = 'pending' AND expires_at <= NOW()""",
            )
            execute_stmt(
                conn,
                """DELETE u FROM users u
                   WHERE u.account_status = 'pending_verification'
                     AND (
                       (u.verification_expires_at IS NOT NULL AND u.verification_expires_at <= NOW())
                       OR NOT EXISTS (
                         SELECT 1 FROM student_link_requests slr
                         WHERE slr.user_id = u.id AND slr.status = 'pending' AND slr.expires_at > NOW()
                       )
                     )""",
            )

        if own_tx:
            commit_tx(conn)
    except Exception as exc:
        if own_tx and in_transaction(conn):
            rollback_tx(conn)
        print(f"[IFBBPRO cleanup_pending] {exc}", file=sys.stderr)


def reject_pending_link_request(
    conn: Connection, request_id: int, reviewer_user_id: int | None, note: str
) -> None:
    own_tx = not in_transaction(conn)
    if own_tx:
        begin_tx(conn)

    try:
        req = query_one(
            conn,
            "SELECT id, user_id, requested_email, status FROM student_link_requests WHERE id = %s FOR UPDATE",
            (request_id,),
        )
        if req is None or req["status"] != "pending":
            if own_tx and in_transaction(conn):
                rollback_tx(conn)
            return

        execute_stmt(
            conn,
            """UPDATE student_link_requests
               SET status = 'rejected', reviewed_by_user_id = %s, reviewed_at = NOW(), note = %s
               WHERE id = %s""",
            (reviewer_user_id, note, request_id),
        )

        if req["user_id"] is not None:
            execute_stmt(
                conn,
                "DELETE FROM users WHERE id = %s AND account_status = 'pending_verification'",
                (int(req["user_id"]),),
            )

        if own_tx:
            commit_tx(conn)
    except Exception:
        if own_tx and in_transaction(conn):
            rollback_tx(conn)
        raise


def issue_access_token(
    user: dict[str, Any], host_header: str | None = None
) -> str:
    auth_cfg = load_app_config()["auth"]
    secret = get_jwt_secret(host_header)
    now = int(time.time())

    header_json = json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8")
    payload_json = json.dumps(
        {
            "sub": int(user["id"]),
            "email": str(user["email"]),
            "role": str(user["role"]),
            "ver": int(user.get("session_version") or 1),
            "iat": now,
            "exp": now + int(auth_cfg["token_ttl_seconds"]),
        },
        separators=(",", ":"),
    ).encode("utf-8")

    header_b64 = base64url_encode(header_json)
    payload_b64 = base64url_encode(payload_json)
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig_b64 = base64url_encode(
        hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    )
    return f"{header_b64}.{payload_b64}.{sig_b64}"


def verify_access_token(
    token: str, host_header: str | None = None
) -> dict[str, Any] | None:
    parts = token.split(".")
    if len(parts) != 3:
        return None
    header_b64, payload_b64, sig_b64 = parts

    header_raw = base64url_decode(header_b64)
    if header_raw is None:
        return None
    try:
        header = json.loads(header_raw.decode("utf-8"))
    except Exception:
        return None
    if not isinstance(header, dict) or header.get("alg") != "HS256":
        return None

    secret = get_jwt_secret(host_header)
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = base64url_encode(
        hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    )
    if not hmac.compare_digest(expected_sig, sig_b64):
        return None

    payload_raw = base64url_decode(payload_b64)
    if payload_raw is None:
        return None
    try:
        payload = json.loads(payload_raw.decode("utf-8"))
    except Exception:
        return None
    if not isinstance(payload, dict) or "sub" not in payload or "exp" not in payload:
        return None

    try:
        if int(payload["exp"]) < int(time.time()):
            return None
    except (TypeError, ValueError):
        return None

    return payload


def extract_bearer_token(request: Request) -> str | None:
    header = request.headers.get("authorization") or ""
    m = re.match(r"^Bearer\s+(.+)$", header.strip(), re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return None


def hydrate_user_context(conn: Connection, user_row: dict[str, Any]) -> dict[str, Any]:
    user_id = int(user_row["id"])
    role = str(user_row["role"])
    teacher_id: int | None = None
    student_id: int | None = None
    assigned_class_ids: list[int] = []

    if role == "teacher":
        row = query_one(
            conn, "SELECT id FROM teachers WHERE user_id = %s LIMIT 1", (user_id,)
        )
        if row is not None:
            teacher_id = int(row["id"])
            cls_rows = query_all(
                conn,
                "SELECT id FROM classes WHERE teacher_id = %s ORDER BY id ASC",
                (teacher_id,),
            )
            assigned_class_ids = [int(r["id"]) for r in cls_rows]
    elif role == "student":
        row = query_one(
            conn, "SELECT id FROM students WHERE user_id = %s LIMIT 1", (user_id,)
        )
        if row is not None:
            student_id = int(row["id"])
            cls_rows = query_all(
                conn,
                """SELECT class_id FROM enrollments
                   WHERE student_id = %s AND status = 'confirmed'
                   ORDER BY class_id ASC""",
                (student_id,),
            )
            assigned_class_ids = [int(r["class_id"]) for r in cls_rows]

    return {
        "id": user_id,
        "email": str(user_row["email"]),
        "fullName": str(user_row["full_name"]),
        "role": role,
        "isActive": bool(user_row["is_active"]),
        "teacherId": teacher_id,
        "studentId": student_id,
        "assignedClassIds": assigned_class_ids,
    }


def authenticate_with_session(
    conn: Connection, request: Request
) -> tuple[dict[str, Any], int]:
    token = extract_bearer_token(request)
    if token is None:
        raise ApiError(
            "UNAUTHORIZED", "Bạn cần đăng nhập để truy cập tài nguyên này.", 401
        )

    host_header = request.headers.get("host")
    payload = verify_access_token(token, host_header=host_header)
    if payload is None:
        raise ApiError(
            "INVALID_TOKEN", "Phiên đăng nhập không hợp lệ hoặc đã hết hạn.", 401
        )

    user_row = query_one(
        conn,
        """SELECT id, email, full_name, role, is_active, account_status, session_version
           FROM users WHERE id = %s LIMIT 1""",
        (int(payload["sub"]),),
    )

    if (
        user_row is None
        or not bool(user_row["is_active"])
        or (user_row.get("account_status") or "active") != "active"
    ):
        raise ApiError(
            "ACCOUNT_DISABLED",
            "Tài khoản không tồn tại, chưa xác minh hoặc đã bị khóa.",
            401,
        )

    token_role = str(payload.get("role") or "")
    token_ver = int(payload["ver"]) if payload.get("ver") is not None else None
    db_ver = int(user_row.get("session_version") or 1)
    if token_role != str(user_row["role"]) or (
        token_ver is not None and token_ver != db_ver
    ):
        raise ApiError(
            "SESSION_INVALIDATED",
            "Quyền hoặc trạng thái phiên đăng nhập đã thay đổi. Vui lòng đăng nhập lại.",
            401,
        )

    return hydrate_user_context(conn, user_row), db_ver


def require_auth(conn: Connection, request: Request) -> dict[str, Any]:
    user, _ = authenticate_with_session(conn, request)
    return user


def require_roles(user: dict[str, Any], allowed_roles: list[str] | tuple[str, ...]) -> None:
    if user["role"] not in allowed_roles:
        raise ApiError(
            "FORBIDDEN",
            f'Vai trò "{user["role"]}" không có quyền thực hiện thao tác này.',
            403,
        )


def assert_can_write_teacher_class(
    conn: Connection, user: dict[str, Any], class_id: int
) -> None:
    require_roles(user, ("admin", "teacher"))
    if user["role"] == "admin":
        exists = query_one(
            conn, "SELECT id FROM classes WHERE id = %s LIMIT 1", (class_id,)
        )
        if exists is None:
            raise ApiError("NOT_FOUND", "Không tìm thấy lớp học.", 404)
        return

    if user["teacherId"] is None:
        raise ApiError("FORBIDDEN", "Tài khoản chưa liên kết hồ sơ giảng viên.", 403)

    row = query_one(
        conn,
        "SELECT id FROM classes WHERE id = %s AND teacher_id = %s LIMIT 1",
        (class_id, user["teacherId"]),
    )
    if row is None:
        raise ApiError(
            "CLASS_ACCESS_DENIED",
            "Giáo viên chỉ được phép truy cập và thao tác trên lớp mình phụ trách.",
            403,
        )


def assert_can_view_teacher_class(
    conn: Connection, user: dict[str, Any], class_id: int
) -> None:
    resolve_teacher_class_access(conn, user, class_id)


def resolve_teacher_class_access(
    conn: Connection, user: dict[str, Any], class_id: int
) -> str:
    """Return 'admin' | 'staff' | 'primary' | 'substitute', or raise 404/403."""
    require_roles(user, ("admin", "staff", "teacher"))
    cls = query_one(
        conn,
        "SELECT id, teacher_id FROM classes WHERE id = %s LIMIT 1",
        (class_id,),
    )
    if cls is None:
        raise ApiError("NOT_FOUND", "Không tìm thấy lớp học.", 404)
    if user["role"] == "admin":
        return "admin"
    if user["role"] == "staff":
        return "staff"
    if user["teacherId"] is None:
        raise ApiError("FORBIDDEN", "Tài khoản chưa liên kết hồ sơ giảng viên.", 403)
    if cls["teacher_id"] == user["teacherId"]:
        return "primary"
    has_sub = query_one(
        conn,
        """SELECT sa.id
           FROM session_assignments sa
           JOIN schedules s ON s.id = sa.schedule_id
           WHERE s.class_id = %s AND s.schedule_type = 'class_session'
             AND sa.teacher_id = %s AND sa.status = 'active'
           LIMIT 1""",
        (class_id, user["teacherId"]),
    )
    if has_sub is not None:
        return "substitute"
    raise ApiError(
        "CLASS_ACCESS_DENIED",
        "Giáo viên chỉ được phép truy cập và thao tác trên lớp mình phụ trách.",
        403,
    )


def assert_can_write_teacher_session(
    conn: Connection,
    user: dict[str, Any],
    schedule_id: int,
    expected_class_id: int | None = None,
) -> dict[str, Any]:
    """Ensure caller is admin or the effective teacher assigned to this specific session."""
    require_roles(user, ("admin", "teacher"))
    row = query_one(
        conn,
        """SELECT s.id, s.class_id, c.teacher_id AS primary_teacher_id,
                  COALESCE(sa.teacher_id, c.teacher_id) AS effective_teacher_id,
                  sa.assignment_role
           FROM schedules s
           JOIN classes c ON c.id = s.class_id
           LEFT JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
           WHERE s.id = %s AND s.schedule_type = 'class_session'
           LIMIT 1""",
        (schedule_id,),
    )
    if row is None or row["class_id"] is None:
        raise ApiError("NOT_FOUND", "Không tìm thấy buổi học.", 404)
    if expected_class_id is not None and int(row["class_id"]) != expected_class_id:
        raise ApiError("SESSION_NOT_IN_CLASS", "Buổi học không thuộc lớp đang thao tác.", 403)
    if user["role"] == "admin":
        return row
    if user["teacherId"] is None:
        raise ApiError("FORBIDDEN", "Tài khoản chưa liên kết hồ sơ giảng viên.", 403)
    if row["effective_teacher_id"] == user["teacherId"]:
        return row
    # Distinguish "belongs to class but not this session" from "unrelated class".
    resolve_teacher_class_access(conn, user, int(row["class_id"]))
    raise ApiError(
        "SESSION_ACCESS_DENIED",
        "Giáo viên chỉ được thao tác trên buổi học mình trực tiếp phụ trách.",
        403,
    )


def assert_student_enrolled_class(
    conn: Connection, student_id: int, class_id: int
) -> int:
    row = query_one(
        conn,
        """SELECT id FROM enrollments
           WHERE student_id = %s AND class_id = %s AND status = 'confirmed'
           LIMIT 1""",
        (student_id, class_id),
    )
    if row is None:
        raise ApiError(
            "CLASS_ACCESS_DENIED",
            "Học viên chỉ được xem và điểm danh trên lớp đã được xác nhận ghi danh.",
            403,
        )
    return int(row["id"])
