"""TK03 · QA kiểm thử chuẩn bị dữ liệu đầu kỳ, tài khoản 4 vai trò và đối soát số dư.

Kiểm chứng:
  1. Nạp `opening_catalog_seed.sql` 2 lần liên tiếp hoàn toàn idempotent (không trùng mã,
     đủ cơ sở, phòng, khung giờ, ngày lễ, khóa học).
  2. `init_opening_data.py --create-role-accounts`:
     - Từ chối mật khẩu yếu (thiếu chữ hoa/ký tự đặc biệt).
     - Tạo đủ tài khoản đầu kỳ (staff, teacher gắn hồ sơ + chứng chỉ, student gắn hồ sơ) và
       không ghi đè khi chạy lại lần 2.
  3. Cả 4 vai trò (`admin`, `staff`, `teacher`, `student`) đăng nhập thành công qua `/auth/login`
     và truy cập đúng workspace của mình.
  4. `init_opening_data.py --verify`:
     - PASS (exit code 0) khi toàn bộ 37 bảng, 4 vai trò, danh mục đầu kỳ & số dư khớp sổ cái.
     - FAIL (exit code 1) khi phát hiện phiếu thu đầu kỳ lệch sổ cái (`amount_paid != ledger_paid`).

Only runs against isolated *_qa/*_test databases.
"""
from __future__ import annotations

import os
import secrets
import subprocess
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TESTS_DIR.parent
for path_str in (str(TESTS_DIR), str(BACKEND_DIR)):
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

from qa_helpers import http_json  # noqa: E402
from schedule_qa import ScheduleQA  # noqa: E402

from app.db import execute_stmt, query_scalar  # noqa: E402


def _run_init_script(extra_args: list[str], extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [sys.executable, str(BACKEND_DIR / "scripts" / "init_opening_data.py"), *extra_args],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def main() -> int:
    t = ScheduleQA("test_tk03_opening_data_qa.py")
    tag = secrets.token_hex(3).lower()
    staff_email = f"init.staff.{tag}@ifbbpro.edu.vn"
    teacher_email = f"init.teacher.{tag}@ifbbpro.edu.vn"
    student_email = f"init.student.{tag}@ifbbpro.edu.vn"
    strong_pw = "GoLive2027!@"

    try:
        # ── 1. Idempotent opening catalog seed (run twice) ────────────────────────
        r1 = _run_init_script(["--apply-catalog"])
        t.assert_true(r1.returncode == 0, f"First --apply-catalog exits 0 (stderr={r1.stderr.strip()})")
        counts_1 = (
            int(query_scalar(t.conn, "SELECT COUNT(*) FROM campuses WHERE is_active = 1") or 0),
            int(query_scalar(t.conn, "SELECT COUNT(*) FROM rooms WHERE is_active = 1") or 0),
            int(query_scalar(t.conn, "SELECT COUNT(*) FROM time_slots WHERE is_active = 1") or 0),
            int(query_scalar(t.conn, "SELECT COUNT(*) FROM holidays") or 0),
            int(query_scalar(t.conn, "SELECT COUNT(*) FROM courses") or 0),
        )
        r2 = _run_init_script(["--apply-catalog"])
        counts_2 = (
            int(query_scalar(t.conn, "SELECT COUNT(*) FROM campuses WHERE is_active = 1") or 0),
            int(query_scalar(t.conn, "SELECT COUNT(*) FROM rooms WHERE is_active = 1") or 0),
            int(query_scalar(t.conn, "SELECT COUNT(*) FROM time_slots WHERE is_active = 1") or 0),
            int(query_scalar(t.conn, "SELECT COUNT(*) FROM holidays") or 0),
            int(query_scalar(t.conn, "SELECT COUNT(*) FROM courses") or 0),
        )
        t.assert_true(
            r2.returncode == 0
            and counts_1 == counts_2
            and counts_1[0] >= 2
            and counts_1[1] >= 6
            and counts_1[2] >= 6
            and counts_1[3] >= 4
            and counts_1[4] >= 6,
            f"Opening catalog seed is 100% idempotent (campuses,rooms,slots,holidays,courses={counts_1})",
        )

        # ── 2. Weak password rejected, strong role accounts created & idempotent ──
        r_weak = _run_init_script(
            ["--create-role-accounts"],
            {
                "IFBBPRO_INIT_STAFF_EMAIL": staff_email,
                "IFBBPRO_INIT_STAFF_PASSWORD": "weakpassword",
            },
        )
        t.assert_true(
            r_weak.returncode != 0,
            "Init role account script rejects weak password lacking uppercase/special char",
        )

        role_env = {
            "IFBBPRO_INIT_STAFF_EMAIL": staff_email,
            "IFBBPRO_INIT_STAFF_PASSWORD": strong_pw,
            "IFBBPRO_INIT_TEACHER_EMAIL": teacher_email,
            "IFBBPRO_INIT_TEACHER_PASSWORD": strong_pw,
            "IFBBPRO_INIT_STUDENT_EMAIL": student_email,
            "IFBBPRO_INIT_STUDENT_PASSWORD": strong_pw,
        }
        r_acc1 = _run_init_script(["--create-role-accounts"], role_env)
        r_acc2 = _run_init_script(["--create-role-accounts"], role_env)
        t.assert_true(
            r_acc1.returncode == 0
            and r_acc2.returncode == 0
            and "created(" in r_acc1.stdout
            and "exists(" in r_acc2.stdout,
            f"Initial role accounts created cleanly and re-run is non-destructive (run1={r_acc1.stdout.strip()}, run2={r_acc2.stdout.strip()})",
        )

        # ── 3. All 4 roles login & workspace smoke verification ───────────────────
        for email, role_label, endpoint in (
            (staff_email, "staff", "/staff/overview"),
            (teacher_email, "teacher", "/teacher/classes"),
            (student_email, "student", "/student/dashboard"),
        ):
            login_resp = http_json(
                t.api, "POST", "/auth/login", {"email": email, "password": strong_pw}
            )
            tok = login_resp["body"].get("data", {}).get("token")
            ws_resp = http_json(t.api, "GET", endpoint, None, tok) if tok else {"status": 0}
            t.assert_true(
                login_resp["status"] == 200 and ws_resp["status"] == 200,
                f"Opening {role_label} account logs in and accesses {endpoint} -> 200",
            )

        adm_resp = http_json(t.api, "GET", "/admin/overview", None, t.tokens["admin"])
        t.assert_true(
            adm_resp["status"] == 200,
            "Bootstrapped single Admin account accesses /admin/overview -> 200",
        )

        # ── 4. Opening readiness & opening-balance ledger reconciliation audit ────
        r_ver_ok = _run_init_script(["--verify"])
        t.assert_true(
            r_ver_ok.returncode == 0 and "[TK03 PASS]" in r_ver_ok.stdout,
            f"Opening readiness audit PASSES on reconciled database ({r_ver_ok.stdout.strip()})",
        )

        # Inject a 1 VND opening balance drift -> --verify MUST catch it and exit non-zero!
        orig_paid = int(
            query_scalar(t.conn, "SELECT amount_paid FROM tuition_invoices WHERE id = 2") or 0
        )
        execute_stmt(
            t.conn,
            "UPDATE tuition_invoices SET amount_paid = %s WHERE id = 2",
            (orig_paid + 1,),
        )
        t.conn.commit()
        try:
            r_ver_fail = _run_init_script(["--verify"])
            t.assert_true(
                r_ver_fail.returncode != 0 and "lệch sổ cái" in r_ver_fail.stderr,
                f"Opening balance verifier catches ledger drift accurately ({r_ver_fail.stderr.strip()})",
            )
        finally:
            execute_stmt(
                t.conn,
                "UPDATE tuition_invoices SET amount_paid = %s WHERE id = 2",
                (orig_paid,),
            )
            t.conn.commit()

        r_ver_restored = _run_init_script(["--verify"])
        t.assert_true(
            r_ver_restored.returncode == 0,
            "Opening balance verifier returns PASS after drift remediation",
        )
    finally:
        # Clean up created opening test accounts
        for em in (staff_email, teacher_email, student_email):
            uid = query_scalar(t.conn, "SELECT id FROM users WHERE email = %s", (em,))
            if uid:
                execute_stmt(
                    t.conn,
                    "DELETE FROM teacher_qualifications WHERE teacher_id IN (SELECT id FROM teachers WHERE user_id = %s)",
                    (uid,),
                )
                execute_stmt(t.conn, "DELETE FROM teachers WHERE user_id = %s", (uid,))
                execute_stmt(t.conn, "DELETE FROM students WHERE user_id = %s", (uid,))
                execute_stmt(t.conn, "DELETE FROM audit_logs WHERE target_table = 'users' AND target_id = %s", (uid,))
                execute_stmt(t.conn, "DELETE FROM users WHERE id = %s", (uid,))
        t.conn.commit()
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if t.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
