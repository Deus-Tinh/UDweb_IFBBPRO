from __future__ import annotations

import hashlib
import sys

from fastapi import Request
from pymysql.connections import Connection

from app.db import begin_tx, commit_tx, execute_stmt, in_transaction, query_one, rollback_tx
from app.responses import ApiError


def get_client_ip_for_rate_limit(request: Request) -> str:
    remote_addr = (request.client.host if request.client else "") or ""
    remote_addr = remote_addr.strip()
    return remote_addr if remote_addr != "" else "127.0.0.1"


def make_rate_limit_bucket_key(action: str, subject: str) -> str:
    raw = f"{action.lower()}:{subject.strip().lower()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def assert_not_rate_limited(conn: Connection, action: str, subject: str) -> None:
    bucket_key = make_rate_limit_bucket_key(action, subject)
    row = query_one(
        conn,
        """SELECT blocked_until
           FROM auth_rate_limits
           WHERE bucket_key = %s
             AND blocked_until IS NOT NULL
             AND blocked_until > NOW()
           LIMIT 1""",
        (bucket_key,),
    )
    if row is not None:
        raise ApiError(
            "TOO_MANY_ATTEMPTS",
            "Bạn đã thực hiện quá nhiều lần trong thời gian ngắn. Vui lòng thử lại sau ít phút.",
            429,
        )


def record_rate_limit_attempt(
    conn: Connection,
    action: str,
    subject: str,
    max_attempts: int,
    window_seconds: int,
    block_seconds: int,
) -> None:
    bucket_key = make_rate_limit_bucket_key(action, subject)
    own_tx = not in_transaction(conn)
    if own_tx:
        begin_tx(conn)

    try:
        row = query_one(
            conn,
            """SELECT attempts, TIMESTAMPDIFF(SECOND, window_started_at, NOW()) AS elapsed_seconds
               FROM auth_rate_limits
               WHERE bucket_key = %s
               FOR UPDATE""",
            (bucket_key,),
        )

        if row is None:
            if max_attempts <= 1:
                execute_stmt(
                    conn,
                    """INSERT INTO auth_rate_limits
                       (bucket_key, action, attempts, window_started_at, blocked_until)
                       VALUES (%s, %s, 1, NOW(), DATE_ADD(NOW(), INTERVAL %s SECOND))""",
                    (bucket_key, action, block_seconds),
                )
            else:
                execute_stmt(
                    conn,
                    """INSERT INTO auth_rate_limits
                       (bucket_key, action, attempts, window_started_at, blocked_until)
                       VALUES (%s, %s, 1, NOW(), NULL)""",
                    (bucket_key, action),
                )
        else:
            elapsed = int(row.get("elapsed_seconds") or 0)
            reset_window = elapsed > window_seconds or elapsed < 0
            attempts = 1 if reset_window else int(row["attempts"]) + 1
            should_block = attempts >= max_attempts

            if reset_window:
                if should_block:
                    execute_stmt(
                        conn,
                        """UPDATE auth_rate_limits
                           SET attempts = 1, window_started_at = NOW(),
                               blocked_until = DATE_ADD(NOW(), INTERVAL %s SECOND)
                           WHERE bucket_key = %s""",
                        (block_seconds, bucket_key),
                    )
                else:
                    execute_stmt(
                        conn,
                        """UPDATE auth_rate_limits
                           SET attempts = 1, window_started_at = NOW(), blocked_until = NULL
                           WHERE bucket_key = %s""",
                        (bucket_key,),
                    )
            elif should_block:
                execute_stmt(
                    conn,
                    """UPDATE auth_rate_limits
                       SET attempts = %s, blocked_until = DATE_ADD(NOW(), INTERVAL %s SECOND)
                       WHERE bucket_key = %s""",
                    (attempts, block_seconds, bucket_key),
                )
            else:
                execute_stmt(
                    conn,
                    """UPDATE auth_rate_limits
                       SET attempts = %s, blocked_until = NULL
                       WHERE bucket_key = %s""",
                    (attempts, bucket_key),
                )

        if own_tx:
            commit_tx(conn)
    except Exception as exc:
        if own_tx and in_transaction(conn):
            rollback_tx(conn)
        print(f"[IFBBPRO rate_limit] {exc}", file=sys.stderr)


def consume_rate_limit_or_fail(
    conn: Connection,
    action: str,
    subject: str,
    max_attempts: int,
    window_seconds: int,
    block_seconds: int,
) -> None:
    assert_not_rate_limited(conn, action, subject)
    record_rate_limit_attempt(
        conn, action, subject, max_attempts, window_seconds, block_seconds
    )


def clear_rate_limit_bucket(conn: Connection, action: str, subject: str) -> None:
    try:
        bucket_key = make_rate_limit_bucket_key(action, subject)
        execute_stmt(
            conn,
            "DELETE FROM auth_rate_limits WHERE bucket_key = %s",
            (bucket_key,),
        )
    except Exception as exc:
        print(f"[IFBBPRO rate_limit_clear] {exc}", file=sys.stderr)
