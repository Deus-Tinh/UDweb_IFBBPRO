from __future__ import annotations

import argparse
import os
import re
import secrets
import subprocess
import sys
from pathlib import Path

import pymysql

_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_ROOT = _TESTS_DIR.parent
_REPO_ROOT = _BACKEND_ROOT.parent

if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from app.config import load_app_config

_FORBIDDEN_DB_SWITCH_RE = re.compile(
    r"^\s*(USE\s+|CREATE\s+DATABASE\s+)", re.IGNORECASE | re.MULTILINE
)


def assert_safe_qa_db_name(db_name: str) -> None:
    if db_name == "ifbbpro_center" or (
        not db_name.endswith("_qa") and not db_name.endswith("_test")
    ):
        raise ValueError(
            f"Refused: target QA database must end with '_qa' or '_test' (never 'ifbbpro_center', got '{db_name}')."
        )


def strip_sql_comments(sql_text: str) -> str:
    no_block = re.sub(r"/\*.*?\*/", "", sql_text, flags=re.DOTALL)
    lines = [
        line
        for line in no_block.splitlines()
        if not line.lstrip().startswith("--")
    ]
    return "\n".join(lines)


def split_sql_statements(sql_text: str) -> list[str]:
    statements: list[str] = []
    current: list[str] = []
    in_single = False
    in_double = False
    i = 0
    n = len(sql_text)

    while i < n:
        ch = sql_text[i]
        if ch == "'" and not in_double:
            # Handle SQL escaped single quotes '' or \'
            if in_single and i + 1 < n and sql_text[i + 1] == "'":
                current.append("''")
                i += 2
                continue
            backslashes = 0
            j = i - 1
            while j >= 0 and sql_text[j] == "\\":
                backslashes += 1
                j -= 1
            if backslashes % 2 == 0:
                in_single = not in_single
        elif ch == '"' and not in_single:
            backslashes = 0
            j = i - 1
            while j >= 0 and sql_text[j] == "\\":
                backslashes += 1
                j -= 1
            if backslashes % 2 == 0:
                in_double = not in_double
        elif ch == ";" and not in_single and not in_double:
            stmt = "".join(current).strip()
            if stmt:
                statements.append(stmt)
            current = []
            i += 1
            continue

        current.append(ch)
        i += 1

    tail = "".join(current).strip()
    if tail:
        statements.append(tail)
    return statements


def execute_sql_file_on_db(
    conn: pymysql.connections.Connection, target_db: str, file_path: Path
) -> None:
    raw_sql = file_path.read_text(encoding="utf-8")
    cleaned_sql = strip_sql_comments(raw_sql)
    if _FORBIDDEN_DB_SWITCH_RE.search(cleaned_sql):
        raise RuntimeError(
            f"Refused: '{file_path}' contains USE or CREATE DATABASE which could redirect writes away from '{target_db}'."
        )

    statements = split_sql_statements(cleaned_sql)
    with conn.cursor() as cur:
        cur.execute("SELECT DATABASE() AS db_name")
        row = cur.fetchone()
        active_db = row["db_name"] if isinstance(row, dict) else row[0]
        if active_db != target_db:
            raise RuntimeError(
                f"Active database mismatch before '{file_path.name}': expected '{target_db}', got '{active_db}'."
            )

        for stmt in statements:
            cur.execute(stmt)

        cur.execute("SELECT DATABASE() AS db_name")
        row_after = cur.fetchone()
        after_db = row_after["db_name"] if isinstance(row_after, dict) else row_after[0]
        if after_db != target_db:
            raise RuntimeError(
                f"Active database switched during '{file_path.name}': expected '{target_db}', got '{after_db}'."
            )


def connect_server_without_db() -> pymysql.connections.Connection:
    db_cfg = load_app_config()["db"]
    return pymysql.connect(
        host=db_cfg["host"],
        port=int(db_cfg["port"]),
        user=db_cfg["user"],
        password=db_cfg["pass"],
        charset="utf8mb4",
        autocommit=True,
        cursorclass=pymysql.cursors.DictCursor,
        init_command="SET time_zone = '+07:00'",
    )


def connect_target_db(target_db: str) -> pymysql.connections.Connection:
    assert_safe_qa_db_name(target_db)
    db_cfg = load_app_config()["db"]
    return pymysql.connect(
        host=db_cfg["host"],
        port=int(db_cfg["port"]),
        user=db_cfg["user"],
        password=db_cfg["pass"],
        database=target_db,
        charset="utf8mb4",
        autocommit=True,
        cursorclass=pymysql.cursors.DictCursor,
        init_command="SET time_zone = '+07:00'",
    )


def database_exists(conn: pymysql.connections.Connection, db_name: str) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) AS cnt FROM INFORMATION_SCHEMA.SCHEMATA WHERE SCHEMA_NAME = %s",
            (db_name,),
        )
        row = cur.fetchone() or {}
        cnt = row["cnt"] if isinstance(row, dict) else row[0]
        return int(cnt or 0) > 0


def provision_fresh(target_db: str, *, allow_reset: bool = False) -> None:
    assert_safe_qa_db_name(target_db)

    admin_conn = connect_server_without_db()
    try:
        exists = database_exists(admin_conn, target_db)
        if exists and not allow_reset:
            raise RuntimeError(
                f"Refused: QA database '{target_db}' already exists. Pass --allow-reset to replace it or omit --db/-QaDbName to use an isolated ephemeral DB."
            )
        with admin_conn.cursor() as cur:
            if exists and allow_reset:
                cur.execute(f"DROP DATABASE IF EXISTS `{target_db}`")
            cur.execute(
                f"CREATE DATABASE `{target_db}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
    finally:
        admin_conn.close()

    conn = connect_target_db(target_db)
    try:
        execute_sql_file_on_db(
            conn, target_db, _REPO_ROOT / "docs" / "database" / "schema.sql"
        )
    finally:
        conn.close()

    ephemeral_password = f"QaAdmin_{secrets.token_hex(6)}!A"
    env = os.environ.copy()
    env["IFBBPRO_DB_NAME"] = target_db
    env["IFBBPRO_ADMIN_EMAIL"] = "qa-admin@ifbbpro.local"
    env["IFBBPRO_ADMIN_PASSWORD"] = ephemeral_password
    env["IFBBPRO_ADMIN_FULLNAME"] = "Quản trị viên IFBBPRO QA"

    boot_res = subprocess.run(
        [sys.executable, str(_BACKEND_ROOT / "scripts" / "bootstrap_admin.py")],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if boot_res.returncode != 0:
        raise RuntimeError(
            f"bootstrap_admin.py failed on '{target_db}': {boot_res.stdout}\n{boot_res.stderr}"
        )

    conn2 = connect_target_db(target_db)
    try:
        execute_sql_file_on_db(
            conn2,
            target_db,
            _REPO_ROOT / "docs" / "database" / "seeds" / "dev_seed.sql",
        )
        with conn2.cursor() as cur:
            cur.execute("SHOW TABLES")
            tables = cur.fetchall()
            if len(tables) != 20:
                raise RuntimeError(
                    f"Expected 20 tables on '{target_db}', found {len(tables)}"
                )
    finally:
        conn2.close()

    print(
        f"[PROVISION] Fresh QA database '{target_db}' created with 20 tables, bootstrapped Admin, and dev_seed.sql."
    )


def drop_qa_db(target_db: str, *, allow_reset: bool = False) -> None:
    assert_safe_qa_db_name(target_db)
    if not allow_reset:
        raise RuntimeError(
            f"Refused: dropping QA database '{target_db}' requires explicit --allow-reset."
        )
    admin_conn = connect_server_without_db()
    try:
        with admin_conn.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS `{target_db}`")
    finally:
        admin_conn.close()
    print(f"[CLEANUP] Dropped isolated QA database '{target_db}'.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Provision isolated IFBBPRO QA DB")
    parser.add_argument("--mode", choices=["fresh", "drop"], default="fresh")
    parser.add_argument("--db", required=True)
    parser.add_argument(
        "--allow-reset",
        action="store_true",
        help="Explicitly allow dropping an existing isolated QA database.",
    )
    args = parser.parse_args()

    if args.mode == "fresh":
        provision_fresh(args.db, allow_reset=bool(args.allow_reset))
    elif args.mode == "drop":
        drop_qa_db(args.db, allow_reset=bool(args.allow_reset))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
