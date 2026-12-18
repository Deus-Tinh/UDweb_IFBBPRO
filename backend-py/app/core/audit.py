from __future__ import annotations

import re
import sys
from typing import Any

from pymysql.connections import Connection

from app.db import execute_stmt


def sanitize_audit_detail(detail: str) -> str:
    cleaned = re.sub(r"[\x00-\x1F\x7F]+", " ", detail.strip())
    return cleaned[:250]


def record_audit_log_strict(
    conn: Connection,
    actor: dict[str, Any],
    action: str,
    target_table: str,
    target_id: int | None,
    detail: str,
) -> None:
    """
    Write audit_logs inside a transaction without swallowing exceptions so outer
    transactions roll back if audit logging fails.
    """
    safe_detail = sanitize_audit_detail(detail)
    raw_actor_id = actor.get("id")
    actor_id = int(raw_actor_id) if raw_actor_id is not None else None

    execute_stmt(
        conn,
        """INSERT INTO audit_logs
           (actor_user_id, actor_name, actor_role, action, target_table, target_id, detail)
           VALUES (%s, %s, %s, %s, %s, %s, %s)""",
        (
            actor_id,
            str(actor["fullName"]),
            str(actor["role"]),
            action,
            target_table,
            target_id,
            safe_detail,
        ),
    )


def record_audit_log(
    conn: Connection,
    actor: dict[str, Any],
    action: str,
    target_table: str,
    target_id: int | None,
    detail: str,
) -> None:
    try:
        record_audit_log_strict(conn, actor, action, target_table, target_id, detail)
    except Exception as exc:
        print(f"[IFBBPRO audit_logs] {exc}", file=sys.stderr)
