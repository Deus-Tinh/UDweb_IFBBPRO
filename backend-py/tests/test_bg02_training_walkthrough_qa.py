"""BG02 · Kiểm chứng toàn bộ đường dẫn & kịch bản thực hành đào tạo 4 vai trò.

Đảm bảo mọi luồng thực hành ghi trong `docs/handover/BG02-role-training-guide.md`
đều hoạt động sống trên hệ thống cho cả 4 vai trò (Admin, Staff, Teacher, Student):
  - Admin: /admin/overview, /reports/enrollments, /reports/learning-teaching, /reports/export?format=pdf
  - Staff: /staff/overview, /students, /placement-tests, /waitlist, /schedule-optimizer/jobs,
           /ai-coordinator/proposals, /teacher-leaves, /teacher-timesheets, /certificates
  - Teacher: /teacher/classes, /teacher/availability, /teacher-leaves, /teacher-timesheets,
             /reports/export?reportType=teaching_hours&format=csv
  - Student: /auth/profile, /student/dashboard, /student/attendance-summary, /waitlist, /certificates
  - Tài liệu hướng dẫn BG02 tồn tại đầy đủ 4 bài thực hành & FAQ.

Only runs against isolated *_qa/*_test databases.
"""
from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TESTS_DIR.parent
REPO_ROOT = BACKEND_DIR.parent
for path_str in (str(TESTS_DIR), str(BACKEND_DIR)):
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

from qa_helpers import http_json  # noqa: E402
from schedule_qa import ScheduleQA  # noqa: E402


def _resolve_doc() -> Path:
    for p in (
        REPO_ROOT / "docs" / "handover" / "BG02-role-training-guide.md",
        Path("/docs/handover/BG02-role-training-guide.md"),
    ):
        if p.is_file():
            return p
    raise FileNotFoundError("Missing docs/handover/BG02-role-training-guide.md")


def main() -> int:
    t = ScheduleQA("test_bg02_training_walkthrough_qa.py")
    try:
        # ── 1. Verify training guide document structure ───────────────────────────
        doc_path = _resolve_doc()
        doc_text = doc_path.read_text(encoding="utf-8")
        for heading in (
            "1. Bài Thực hành Vai trò Quản trị viên",
            "2. Bài Thực hành Vai trò Giáo vụ",
            "3. Bài Thực hành Vai trò Giáo viên",
            "4. Bài Thực hành Vai trò Học viên",
            "5. Xử lý Sự cố Thường gặp",
            "6. Phiếu Xác nhận Hoàn thành Đào tạo",
        ):
            t.assert_true(heading in doc_text, f"BG02 guide contains section: {heading}")

        # ── 2. Verify every role's live training lab API endpoints ────────────────
        role_labs: list[tuple[str, str]] = [
            # Admin lab
            ("admin", "/admin/overview"),
            ("admin", "/reports/enrollments"),
            ("admin", "/reports/learning-teaching"),
            # Staff lab
            ("staff", "/staff/overview"),
            ("staff", "/students"),
            ("staff", "/placement-tests"),
            ("staff", "/waitlist"),
            ("staff", "/schedule-optimizer/jobs"),
            ("staff", "/ai-coordinator/proposals"),
            ("staff", "/teacher-leaves"),
            ("staff", "/teacher-timesheets"),
            ("staff", "/certificates"),
            # Teacher lab
            ("teacher", "/teacher/classes"),
            ("teacher", "/teacher/availability"),
            ("teacher", "/teacher-leaves"),
            ("teacher", "/teacher-timesheets"),
            # Student lab
            ("student", "/auth/profile"),
            ("student", "/student/dashboard"),
            ("student", "/student/attendance-summary"),
            ("student", "/waitlist"),
            ("student", "/certificates"),
        ]
        for role, path in role_labs:
            resp = http_json(t.api, "GET", path, None, t.tokens[role])
            t.assert_true(
                resp["status"] == 200,
                f"Training lab [{role}] GET {path} -> 200 (got {resp['status']})",
            )

        # ── 3. Verify Teacher self-export & Admin PDF export in training labs ─────
        for role, path, expected_prefix in (
            ("admin", "/reports/export?reportType=enrollments&format=pdf", b"%PDF-1.4"),
            ("teacher", "/reports/export?reportType=teaching_hours&format=csv", None),
        ):
            req = urllib.request.Request(
                f"{t.api}{path}",
                headers={"Authorization": f"Bearer {t.tokens[role]}"},
                method="GET",
            )
            with urllib.request.urlopen(req, timeout=10) as r:
                raw = r.read()
                ok = r.status == 200 and (
                    expected_prefix is None or raw.startswith(expected_prefix)
                )
                t.assert_true(ok, f"Training lab [{role}] export {path} -> 200 ({len(raw)}B)")
    finally:
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if t.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
