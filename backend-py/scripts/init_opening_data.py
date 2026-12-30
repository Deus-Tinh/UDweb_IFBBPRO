"""TK03 · Khởi tạo danh mục đầu kỳ, tài khoản theo vai trò và đối soát số dư đầu kỳ.

Sử dụng an toàn cho Staging/Production (idempotent, không ghi đè dữ liệu hiện có, không hardcode mật khẩu):
  - `--apply-catalog`: Nạp danh mục cơ sở, phòng học, khung giờ, ngày lễ, khóa học từ `opening_catalog_seed.sql`.
  - `--create-role-accounts`: Khởi tạo tài khoản Giáo vụ / Giáo viên / Học viên đầu kỳ từ biến môi trường
    (`IFBBPRO_INIT_STAFF_EMAIL`, `IFBBPRO_INIT_STAFF_PASSWORD`,
     `IFBBPRO_INIT_TEACHER_EMAIL`, `IFBBPRO_INIT_TEACHER_PASSWORD`,
     `IFBBPRO_INIT_STUDENT_EMAIL`, `IFBBPRO_INIT_STUDENT_PASSWORD`) và gắn hồ sơ tương ứng.
  - `--verify`: Kiểm toán toàn diện trước vận hành (40 bảng schema, đúng 1 Admin duy nhất,
    đủ 4 vai trò hoạt động, đủ danh mục đầu kỳ, đối soát 100% số dư học phí đầu kỳ khớp sổ cái).
"""
from __future__ import annotations

import argparse
import os
import sys
import unicodedata
from pathlib import Path
from typing import Any

_BACKEND_ROOT = Path(__file__).resolve().parent.parent
_REPO_ROOT = _BACKEND_ROOT.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from app.core.audit import record_audit_log_strict  # noqa: E402
from app.core.auth import hash_user_password, is_valid_email  # noqa: E402
from app.db import (  # noqa: E402
    create_connection,
    execute_stmt,
    query_all,
    query_one,
    query_scalar,
    transaction,
)


def _resolve_opening_seed_path() -> Path:
    candidates = [
        _REPO_ROOT / "docs" / "database" / "seeds" / "opening_catalog_seed.sql",
        Path("/docs/database/seeds/opening_catalog_seed.sql"),
    ]
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError(
        "Không tìm thấy docs/database/seeds/opening_catalog_seed.sql"
    )


def _is_strong_password(password: str) -> bool:
    if not password or password.strip() != password or not (8 <= len(password) <= 128):
        return False
    has_upper = any(unicodedata.category(ch) == "Lu" for ch in password)
    has_special = any(
        unicodedata.category(ch)[0] not in {"L", "N"} and not ch.isspace()
        for ch in password
    )
    return has_upper and has_special


def apply_opening_catalog(conn: Any) -> int:
    sql_path = _resolve_opening_seed_path()
    raw_sql = sql_path.read_text(encoding="utf-8")
    statements: list[str] = []
    buf: list[str] = []
    for line in raw_sql.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        buf.append(line)
        if stripped.endswith(";"):
            stmt = "\n".join(buf).strip().rstrip(";").strip()
            if stmt:
                statements.append(stmt)
            buf = []
    if buf:
        stmt = "\n".join(buf).strip().rstrip(";").strip()
        if stmt:
            statements.append(stmt)

    with transaction(conn):
        with conn.cursor() as cur:
            for stmt in statements:
                cur.execute(stmt)
    print(f"[TK03] Applied opening catalog seed ({len(statements)} statements idempotently).")
    return len(statements)


def create_initial_role_accounts(conn: Any) -> dict[str, str]:
    """Create initial staff/teacher/student accounts from env vars without overwriting existing users."""
    specs = [
        (
            "staff",
            os.getenv("IFBBPRO_INIT_STAFF_EMAIL", "").strip().lower(),
            os.getenv("IFBBPRO_INIT_STAFF_PASSWORD", ""),
            os.getenv("IFBBPRO_INIT_STAFF_NAME", "Giáo vụ Điều phối (Đầu kỳ)").strip(),
        ),
        (
            "teacher",
            os.getenv("IFBBPRO_INIT_TEACHER_EMAIL", "").strip().lower(),
            os.getenv("IFBBPRO_INIT_TEACHER_PASSWORD", ""),
            os.getenv("IFBBPRO_INIT_TEACHER_NAME", "Giảng viên Phụ trách (Đầu kỳ)").strip(),
        ),
        (
            "student",
            os.getenv("IFBBPRO_INIT_STUDENT_EMAIL", "").strip().lower(),
            os.getenv("IFBBPRO_INIT_STUDENT_PASSWORD", ""),
            os.getenv("IFBBPRO_INIT_STUDENT_NAME", "Học viên Khởi tạo (Đầu kỳ)").strip(),
        ),
    ]

    admin_row = query_one(
        conn, "SELECT id, full_name FROM users WHERE role = 'admin' AND is_active = 1 LIMIT 1"
    )
    actor = (
        {"id": int(admin_row["id"]), "fullName": str(admin_row["full_name"]), "role": "admin"}
        if admin_row
        else None
    )

    outcomes: dict[str, str] = {}
    for role, email, password, full_name in specs:
        if not email:
            outcomes[role] = "skipped_no_env"
            continue
        if not is_valid_email(email):
            raise ValueError(f"Email không hợp lệ cho vai trò {role}: {email!r}")
        if not _is_strong_password(password):
            raise ValueError(
                f"Mật khẩu đầu kỳ cho vai trò {role} phải 8..128 ký tự, có ít nhất 1 chữ hoa và 1 ký tự đặc biệt."
            )

        with transaction(conn):
            existing = query_one(
                conn, "SELECT id, role FROM users WHERE email = %s LIMIT 1 FOR UPDATE", (email,)
            )
            if existing is not None:
                outcomes[role] = f"exists(id={existing['id']})"
                continue

            pw_hash = hash_user_password(password)
            uid, _ = execute_stmt(
                conn,
                """INSERT INTO users (email, password_hash, full_name, role, is_active, account_status)
                   VALUES (%s, %s, %s, %s, 1, 'active')""",
                (email, pw_hash, full_name or f"Tài khoản {role}", role),
            )
            if role == "teacher":
                t_code = f"GV-INIT-{uid:03d}"
                tid, _ = execute_stmt(
                    conn,
                    """INSERT INTO teachers (user_id, teacher_code, full_name, phone, email, specialization, is_active)
                       VALUES (%s, %s, %s, %s, %s, 'IELTS / TOEIC', 1)""",
                    (uid, t_code, full_name, f"0980{uid:06d}", email),
                )
                first_course = query_scalar(conn, "SELECT id FROM courses ORDER BY id ASC LIMIT 1")
                if first_course is not None:
                    execute_stmt(
                        conn,
                        "INSERT IGNORE INTO teacher_qualifications (teacher_id, course_id) VALUES (%s, %s)",
                        (tid, int(first_course)),
                    )
            elif role == "student":
                s_code = f"HV-INIT-{uid:03d}"
                execute_stmt(
                    conn,
                    """INSERT INTO students (user_id, student_code, full_name, phone, email, status)
                       VALUES (%s, %s, %s, %s, %s, 'active')""",
                    (uid, s_code, full_name, f"0970{uid:06d}", email),
                )

            if actor is not None:
                record_audit_log_strict(
                    conn,
                    actor,
                    "INIT_OPENING_ACCOUNT",
                    "users",
                    uid,
                    f"Khởi tạo tài khoản đầu kỳ ({role}): {email}",
                )
            outcomes[role] = f"created(id={uid})"

    print(f"[TK03] Role account provisioning summary: {outcomes}")
    return outcomes


def verify_opening_readiness(conn: Any) -> tuple[bool, list[str]]:
    """Audit schema, 4-role accounts, catalog completeness, and opening tuition balance integrity."""
    failures: list[str] = []

    table_count = int(
        query_scalar(
            conn,
            "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = DATABASE()",
        )
        or 0
    )
    if table_count != 40:
        failures.append(f"Schema phải có đủ 40 bảng (hiện có {table_count}).")

    # 1. Exactly 1 active admin
    admin_cnt = int(
        query_scalar(conn, "SELECT COUNT(*) FROM users WHERE role = 'admin' AND is_active = 1") or 0
    )
    if admin_cnt != 1:
        failures.append(f"Hệ thống phải có đúng 1 tài khoản Admin hoạt động (hiện có {admin_cnt}).")

    # 2. Operational roles & profile linkage
    staff_cnt = int(
        query_scalar(conn, "SELECT COUNT(*) FROM users WHERE role = 'staff' AND is_active = 1") or 0
    )
    if staff_cnt < 1:
        failures.append("Cần ít nhất 1 tài khoản Giáo vụ (staff) đang hoạt động.")

    linked_teachers = int(
        query_scalar(
            conn,
            """SELECT COUNT(*) FROM teachers t
               JOIN users u ON u.id = t.user_id
               WHERE u.role = 'teacher' AND u.is_active = 1 AND t.is_active = 1""",
        )
        or 0
    )
    if linked_teachers < 1:
        failures.append("Cần ít nhất 1 tài khoản Giáo viên (teacher) liên kết hồ sơ giảng viên hoạt động.")

    linked_students = int(
        query_scalar(
            conn,
            """SELECT COUNT(*) FROM students s
               JOIN users u ON u.id = s.user_id
               WHERE u.role = 'student' AND u.is_active = 1""",
        )
        or 0
    )
    if linked_students < 1:
        failures.append("Cần ít nhất 1 tài khoản Học viên (student) liên kết hồ sơ học viên hoạt động.")

    # 3. Initial catalog readiness
    campuses_cnt = int(query_scalar(conn, "SELECT COUNT(*) FROM campuses WHERE is_active = 1") or 0)
    rooms_cnt = int(query_scalar(conn, "SELECT COUNT(*) FROM rooms WHERE is_active = 1") or 0)
    slots_cnt = int(query_scalar(conn, "SELECT COUNT(*) FROM time_slots WHERE is_active = 1") or 0)
    courses_cnt = int(query_scalar(conn, "SELECT COUNT(*) FROM courses") or 0)
    holidays_cnt = int(query_scalar(conn, "SELECT COUNT(*) FROM holidays") or 0)

    if campuses_cnt < 2:
        failures.append(f"Danh mục cơ sở đầu kỳ cần >= 2 cơ sở hoạt động (hiện có {campuses_cnt}).")
    if rooms_cnt < 4:
        failures.append(f"Danh mục phòng học đầu kỳ cần >= 4 phòng hoạt động (hiện có {rooms_cnt}).")
    if slots_cnt < 4:
        failures.append(f"Danh mục khung giờ đầu kỳ cần >= 4 khung giờ hoạt động (hiện có {slots_cnt}).")
    if courses_cnt < 6:
        failures.append(f"Danh mục khóa học đầu kỳ cần >= 6 khóa học (hiện có {courses_cnt}).")
    if holidays_cnt < 3:
        failures.append(f"Danh mục ngày lễ đầu kỳ cần >= 3 mốc lễ (hiện có {holidays_cnt}).")

    # 4. Opening tuition balance reconciliation (Rule 06: invoices MUST match payment ledger!)
    drifted_invoices = query_all(
        conn,
        """SELECT ti.id, ti.invoice_code, ti.amount_due, ti.amount_paid, ti.amount_refunded,
                  COALESCE((SELECT SUM(tp.amount) FROM tuition_payments tp
                            WHERE tp.invoice_id = ti.id AND tp.entry_type = 'payment'
                            AND NOT EXISTS (SELECT 1 FROM tuition_payment_voids v
                                            WHERE v.active_payment_id=tp.id AND v.status='approved')), 0) AS ledger_paid,
                  COALESCE((SELECT SUM(tp.amount) FROM tuition_payments tp
                            WHERE tp.invoice_id = ti.id AND tp.entry_type = 'refund'
                              AND tp.disbursement_status = 'disbursed'), 0) AS ledger_refunded
           FROM tuition_invoices ti
           HAVING ti.amount_paid <> ledger_paid
               OR ti.amount_refunded <> ledger_refunded
               OR ti.amount_due < 0
               OR ti.amount_paid < 0
               OR ti.amount_paid > ti.amount_due""",
    )
    if drifted_invoices:
        codes = ", ".join(str(r["invoice_code"]) for r in drifted_invoices[:5])
        failures.append(
            f"Phát hiện {len(drifted_invoices)} phiếu thu đầu kỳ lệch sổ cái giao dịch ({codes})."
        )

    if failures:
        for msg in failures:
            print(f"[TK03 FAIL] {msg}", file=sys.stderr)
        return False, failures

    print(
        f"[TK03 PASS] Opening readiness verified: tables={table_count}, admin={admin_cnt}, "
        f"staff={staff_cnt}, teachers={linked_teachers}, students={linked_students}, "
        f"campuses={campuses_cnt}, rooms={rooms_cnt}, slots={slots_cnt}, courses={courses_cnt}, "
        f"holidays={holidays_cnt}, drifted_invoices=0."
    )
    return True, []


def main() -> int:
    parser = argparse.ArgumentParser(description="TK03 Opening Data & Role Accounts Tool")
    parser.add_argument("--apply-catalog", action="store_true", help="Apply idempotent opening catalog seed")
    parser.add_argument("--create-role-accounts", action="store_true", help="Create initial role accounts from env vars")
    parser.add_argument("--verify", action="store_true", help="Verify opening catalog, accounts & balance integrity")
    args = parser.parse_args()

    if not (args.apply_catalog or args.create_role_accounts or args.verify):
        parser.print_help()
        return 1

    conn = create_connection()
    try:
        if args.apply_catalog:
            apply_opening_catalog(conn)
        if args.create_role_accounts:
            create_initial_role_accounts(conn)
        if args.verify:
            ok, _ = verify_opening_readiness(conn)
            return 0 if ok else 1
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
