"""BG04 · Cổng kiểm chứng tự động Hồ sơ Xác nhận Bàn giao (Source, Data, Docs, Admin Security).

Kiểm chứng độc lập 4 trụ cột bàn giao ghi trong `docs/handover/BG04-handover-signoff.md`:
  1. Mã nguồn & Live API: `/health` kết nối CSDL, `/openapi.json` công bố đầy đủ các nhóm route trọng yếu.
  2. Cơ sở dữ liệu & Dữ liệu đầu kỳ: `schema.sql`, `opening_catalog_seed.sql`, 24 migration files,
     và kiểm toán `init_opening_data.py --apply-catalog --verify` (37 bảng, 1 Admin, 4 vai trò, 0 lệch sổ cái).
  3. Tài liệu & Biên bản kiểm thử: toàn bộ tài liệu kiến trúc, API contract, UAT (`NT01`, `NT02`),
     hiệu năng (`TK01`), dữ liệu đầu kỳ (`TK03`), đào tạo (`BG02`) và biên bản bàn giao (`BG04`) đầy đủ mục ký.
  4. Quyền quản trị & An ninh vận hành:
     - `bootstrap_admin.py` từ chối ghi đè khi đã có Admin duy nhất (Single-Admin Governance).
     - `validate_runtime_config()` chặn fail-closed khi `IFBBPRO_APP_ENV=production` dùng JWT secret mặc định
       hoặc khi thiếu `IFBBPRO_APP_ENV`.
     - Cô lập phân quyền sống trên `/admin/overview` (401 chưa đăng nhập, 403 vai trò không phải admin, 200 admin).

Only runs against isolated *_qa/*_test databases.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TESTS_DIR.parent
REPO_ROOT = BACKEND_DIR.parent
for path_str in (str(TESTS_DIR), str(BACKEND_DIR)):
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

from app.config import DEFAULT_DEV_JWT_SECRET, validate_runtime_config  # noqa: E402
from app.db import create_connection, query_scalar  # noqa: E402
from qa_helpers import http_json  # noqa: E402
from schedule_qa import ScheduleQA  # noqa: E402


def _resolve_docs_root() -> Path:
    for candidate in (REPO_ROOT / "docs", Path("/docs")):
        if candidate.is_dir():
            return candidate
    raise FileNotFoundError("Cannot locate docs directory (checked repo/docs and /docs).")


def main() -> int:
    t = ScheduleQA("test_bg04_handover_gate_qa.py")
    try:
        docs_root = _resolve_docs_root()

        # ── Pillar 1: Source Code & Live API Surface ──────────────────────────────
        health = http_json(t.api, "GET", "/health")
        t.assert_true(
            health["status"] == 200
            and (health["body"] or {}).get("success") is True
            and ((health["body"] or {}).get("data") or {}).get("database") == "connected",
            f"Pillar 1: /health reports database=connected (status={health['status']})",
        )

        openapi = http_json(t.api, "GET", "/openapi.json")
        paths_dict = (openapi["body"] or {}).get("paths") or {}
        t.assert_true(
            openapi["status"] == 200 and len(paths_dict) >= 80,
            f"Pillar 1: OpenAPI exposes comprehensive route surface (count={len(paths_dict)})",
        )

        required_prefixes = (
            "/auth/",
            "/admin/",
            "/staff/",
            "/teacher/",
            "/student/",
            "/placement-tests",
            "/waitlist",
            "/class-transfers",
            "/reserves",
            "/certificates",
            "/reports/",
            "/schedule-optimizer/",
            "/ai-coordinator/",
        )
        for prefix in required_prefixes:
            has_group = any(p.startswith(prefix) for p in paths_dict)
            t.assert_true(has_group, f"Pillar 1: OpenAPI contains route group '{prefix}'")

        # ── Pillar 2: Database (37 tables) & Opening Data Readiness ───────────────
        migrations_dir = docs_root / "database" / "migrations"
        migration_files = sorted(migrations_dir.glob("*.sql")) if migrations_dir.is_dir() else []
        t.assert_true(
            len(migration_files) >= 24,
            f"Pillar 2: Migration archive contains >= 24 SQL files (found {len(migration_files)})",
        )
        t.assert_true(
            (docs_root / "database" / "schema.sql").is_file(),
            "Pillar 2: Canonical schema.sql exists",
        )
        t.assert_true(
            (docs_root / "database" / "seeds" / "opening_catalog_seed.sql").is_file(),
            "Pillar 2: Idempotent opening_catalog_seed.sql exists",
        )

        init_script = BACKEND_DIR / "scripts" / "init_opening_data.py"
        t.assert_true(init_script.is_file(), "Pillar 2: init_opening_data.py CLI exists")
        init_proc = subprocess.run(
            [sys.executable, str(init_script), "--apply-catalog", "--verify"],
            env=os.environ.copy(),
            capture_output=True,
            text=True,
            timeout=30,
        )
        t.assert_true(
            init_proc.returncode == 0 and "[TK03 PASS]" in init_proc.stdout,
            f"Pillar 2: init_opening_data.py --apply-catalog --verify passes (rc={init_proc.returncode})",
        )

        # ── Pillar 3: Documentation & Verification Evidence ───────────────────────
        required_docs = (
            "requirements/SRS.md",
            "architecture/ARCHITECTURE.md",
            "architecture/DIRECTORY-MAP.md",
            "decisions/DECISIONS.md",
            "api/API-CONTRACT.md",
            "database/ERD.md",
            "database/DATA-DICTIONARY.md",
            "database/BUSINESS-RULES.md",
            "tasks/NT01-uat-staff-teacher.md",
            "tasks/NT02-uat-student-admin.md",
            "tasks/TK01-performance-benchmark.md",
            "tasks/TK03-opening-data-checklist.md",
            "tasks/LH13-term-optimizer.md",
            "tasks/LH14-ai-coordinator.md",
            "handover/BG02-role-training-guide.md",
            "handover/BG04-handover-signoff.md",
        )
        for rel_path in required_docs:
            t.assert_true(
                (docs_root / rel_path).is_file(),
                f"Pillar 3: Required handover document exists ({rel_path})",
            )

        bg04_text = (docs_root / "handover" / "BG04-handover-signoff.md").read_text(
            encoding="utf-8"
        )
        for section_marker in (
            "1. Xác nhận Bàn giao Mã nguồn",
            "2. Xác nhận Bàn giao Cơ sở dữ liệu & Dữ liệu Đầu kỳ",
            "3. Xác nhận Bàn giao Tài liệu & Hồ sơ Kiểm thử",
            "4. Xác nhận Bàn giao Quyền Quản trị & An ninh Vận hành",
            "4.2. Danh mục Bắt buộc Thực hiện Ngay Sau Khi Tiếp nhận Quyền Quản trị",
            "5. Xác nhận Bàn giao & Ký Nghiệm thu Đóng Dự án",
        ):
            t.assert_true(
                section_marker in bg04_text,
                f"Pillar 3: BG04 sign-off contains section '{section_marker}'",
            )

        # ── Pillar 4: Admin Access Governance & Production Security Guardrails ────
        bootstrap_script = BACKEND_DIR / "scripts" / "bootstrap_admin.py"
        t.assert_true(bootstrap_script.is_file(), "Pillar 4: bootstrap_admin.py CLI exists")
        bs_proc = subprocess.run(
            [
                sys.executable,
                str(bootstrap_script),
                "--email=rogue.admin@ifbbpro.vn",
                "--password=RogueAdmin#2026",
            ],
            env=os.environ.copy(),
            capture_output=True,
            text=True,
            timeout=20,
        )
        t.assert_true(
            bs_proc.returncode == 0 and "refusing to overwrite" in bs_proc.stdout.lower(),
            "Pillar 4: bootstrap_admin.py refuses overwriting existing single Admin",
        )

        conn = create_connection()
        try:
            admin_count = int(
                query_scalar(conn, "SELECT COUNT(*) FROM users WHERE role = 'admin'") or 0
            )
            t.assert_true(
                admin_count == 1,
                f"Pillar 4: Database enforces exactly 1 Admin account (found {admin_count})",
            )
        finally:
            conn.close()

        # Production fail-closed validation checks
        missing_env_blocked = False
        try:
            validate_runtime_config({"app_env": "", "auth": {"jwt_secret": "x" * 64}})
        except ValueError:
            missing_env_blocked = True
        t.assert_true(
            missing_env_blocked,
            "Pillar 4: validate_runtime_config rejects missing IFBBPRO_APP_ENV",
        )

        weak_prod_secret_blocked = False
        try:
            validate_runtime_config(
                {"app_env": "production", "auth": {"jwt_secret": DEFAULT_DEV_JWT_SECRET}}
            )
        except ValueError:
            weak_prod_secret_blocked = True
        t.assert_true(
            weak_prod_secret_blocked,
            "Pillar 4: validate_runtime_config rejects default dev JWT secret in production",
        )

        # Live RBAC enforcement on Admin endpoint
        unauth_admin = http_json(t.api, "GET", "/admin/overview")
        t.assert_true(
            unauth_admin["status"] == 401,
            f"Pillar 4: Unauthenticated GET /admin/overview -> 401 (got {unauth_admin['status']})",
        )
        for non_admin_role in ("staff", "teacher", "student"):
            r = http_json(t.api, "GET", "/admin/overview", None, t.tokens[non_admin_role])
            t.assert_true(
                r["status"] == 403,
                f"Pillar 4: Non-admin [{non_admin_role}] GET /admin/overview -> 403 (got {r['status']})",
            )
        ok_admin = http_json(t.api, "GET", "/admin/overview", None, t.tokens["admin"])
        t.assert_true(
            ok_admin["status"] == 200,
            f"Pillar 4: Admin GET /admin/overview -> 200 (got {ok_admin['status']})",
        )
    finally:
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if t.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
