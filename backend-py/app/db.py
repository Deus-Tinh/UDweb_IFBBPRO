from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import pymysql
from pymysql.connections import Connection
from pymysql.cursors import DictCursor

from app.config import load_app_config


def create_connection() -> Connection:
    """Create a fresh UTF-8 MySQL connection configured for Asia/Ho_Chi_Minh."""
    db = load_app_config()["db"]
    conn = pymysql.connect(
        host=db["host"],
        port=int(db["port"]),
        user=db["user"],
        password=db["pass"],
        database=db["name"],
        charset=db["charset"],
        autocommit=True,
        cursorclass=DictCursor,
        init_command="SET time_zone = '+07:00'",
    )
    return conn


def get_db() -> Generator[Connection, None, None]:
    """FastAPI dependency providing a per-request MySQL connection."""
    conn = create_connection()
    try:
        yield conn
    finally:
        try:
            if in_transaction(conn):
                rollback_tx(conn)
        except Exception:
            pass
        conn.close()


def in_transaction(conn: Connection) -> bool:
    """Return True when the connection currently has an active transaction."""
    return not conn.get_autocommit()


def begin_tx(conn: Connection) -> None:
    """Start an explicit transaction by disabling autocommit."""
    conn.autocommit(False)
    conn.begin()


def commit_tx(conn: Connection) -> None:
    """Commit the active transaction and restore autocommit."""
    conn.commit()
    conn.autocommit(True)


def rollback_tx(conn: Connection) -> None:
    """Roll back the active transaction and restore autocommit."""
    try:
        conn.rollback()
    finally:
        conn.autocommit(True)


@contextmanager
def transaction(conn: Connection) -> Generator[None, None, None]:
    """Context manager mirroring PDO beginTransaction/commit/rollBack."""
    begin_tx(conn)
    try:
        yield
        if in_transaction(conn):
            commit_tx(conn)
    except BaseException:
        if in_transaction(conn):
            rollback_tx(conn)
        raise


def serialize_value(value: Any) -> Any:
    """Normalize MySQL/PyMySQL Python types into JSON-safe values matching PHP PDO output."""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, Decimal):
        if value == value.to_integral_value():
            return int(value)
        return float(value)
    if isinstance(value, (bytes, bytearray)):
        return value.decode("utf-8")
    return value


def serialize_row(row: dict[str, Any] | None) -> dict[str, Any] | None:
    """Convert all values in a single DictCursor row into JSON-safe values."""
    if row is None:
        return None
    return {k: serialize_value(v) for k, v in row.items()}


def serialize_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert all rows in a list into JSON-safe dicts."""
    return [{k: serialize_value(v) for k, v in row.items()} for row in rows]


def query_all(
    conn: Connection, sql: str, params: tuple[Any, ...] | list[Any] | None = None
) -> list[dict[str, Any]]:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    return list(rows)


def query_one(
    conn: Connection, sql: str, params: tuple[Any, ...] | list[Any] | None = None
) -> dict[str, Any] | None:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        row = cur.fetchone()
    return dict(row) if row is not None else None


def query_scalar(
    conn: Connection, sql: str, params: tuple[Any, ...] | list[Any] | None = None
) -> Any:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        row = cur.fetchone()
    if not row:
        return None
    return next(iter(row.values()))


def execute_stmt(
    conn: Connection, sql: str, params: tuple[Any, ...] | list[Any] | None = None
) -> tuple[int, int]:
    """Execute an INSERT/UPDATE/DELETE statement and return (lastrowid, rowcount)."""
    with conn.cursor() as cur:
        rowcount = cur.execute(sql, params)
        lastrowid = int(cur.lastrowid or 0)
    return lastrowid, int(rowcount or 0)
