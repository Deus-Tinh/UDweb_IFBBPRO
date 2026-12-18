from __future__ import annotations

import os
import sys
import unicodedata
from pathlib import Path

_BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from app.core.audit import record_audit_log_strict
from app.core.auth import hash_user_password, is_valid_email
from app.db import (
    begin_tx,
    commit_tx,
    create_connection,
    execute_stmt,
    in_transaction,
    query_one,
    rollback_tx,
)


def _parse_cli_args(argv: list[str]) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for arg in argv[1:]:
        if arg.startswith("--") and "=" in arg:
            k, v = arg[2:].split("=", 1)
            parsed[k] = v
    return parsed


def _has_upper(value: str) -> bool:
    return any(unicodedata.category(ch) == "Lu" for ch in value)


def _has_special(value: str) -> bool:
    return any(
        unicodedata.category(ch)[0] not in {"L", "N"} and not ch.isspace()
        for ch in value
    )


def main() -> int:
    cli_args = _parse_cli_args(sys.argv)
    email = (
        cli_args.get("email") or os.getenv("IFBBPRO_ADMIN_EMAIL") or ""
    ).strip().lower()
    password = cli_args.get("password") or os.getenv("IFBBPRO_ADMIN_PASSWORD") or ""
    full_name = (
        cli_args.get("name")
        or os.getenv("IFBBPRO_ADMIN_FULLNAME")
        or "Quản trị viên IFBBPRO (Admin)"
    ).strip()

    conn = None
    try:
        conn = create_connection()
        existing = query_one(
            conn, "SELECT id, email FROM users WHERE role = 'admin' LIMIT 1"
        )
        if existing is not None:
            print(
                f"Admin account already exists (id={int(existing['id'])}, email={existing['email']}); refusing to overwrite or reset password."
            )
            return 0

        if not is_valid_email(email):
            print(
                "ERROR: Invalid or missing Admin email. Set IFBBPRO_ADMIN_EMAIL or --email=...",
                file=sys.stderr,
            )
            return 1

        pass_len = len(password)
        if (
            password == ""
            or password.strip() == ""
            or pass_len < 8
            or pass_len > 128
            or not _has_upper(password)
            or not _has_special(password)
        ):
            print(
                "ERROR: Admin password must be 8..128 chars with at least 1 uppercase letter and 1 special char. Set IFBBPRO_ADMIN_PASSWORD.",
                file=sys.stderr,
            )
            return 1

        if full_name == "":
            full_name = "Quản trị viên IFBBPRO (Admin)"

        pw_hash = hash_user_password(password)

        begin_tx(conn)
        dup_email = query_one(
            conn, "SELECT id FROM users WHERE email = %s LIMIT 1 FOR UPDATE", (email,)
        )
        if dup_email is not None:
            rollback_tx(conn)
            print(
                f"ERROR: Email '{email}' is already used by another account.",
                file=sys.stderr,
            )
            return 1

        admin_id, _ = execute_stmt(
            conn,
            """INSERT INTO users
               (email, password_hash, full_name, role, is_active, account_status, verification_expires_at)
               VALUES (%s, %s, %s, 'admin', 1, 'active', NULL)""",
            (email, pw_hash, full_name),
        )

        record_audit_log_strict(
            conn,
            {"id": admin_id, "fullName": full_name, "role": "admin"},
            "BOOTSTRAP_ADMIN",
            "users",
            admin_id,
            f"Khởi tạo tài khoản Admin duy nhất qua CLI ({email})",
        )

        commit_tx(conn)
        print(
            f"Bootstrapped single Admin account successfully (id={admin_id}, email={email})."
        )
        return 0
    except Exception as exc:
        if conn is not None and in_transaction(conn):
            rollback_tx(conn)
        print(f"Bootstrap failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
