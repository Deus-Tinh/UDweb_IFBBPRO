"""QA suite for QT05: Xuất dữ liệu báo cáo (Excel .xlsx / CSV .csv / PDF .pdf) theo quyền.

Covers:
  1. RBAC & Anti-IDOR:
     - anon -> 401; student -> 403 on all report types
     - teacher -> 403 on enrollments, learning, tuition, and foreign teaching_hours?teacherId=...
     - teacher -> 200 on own teaching_hours (contains strictly own teacher row)
     - invalid reportType / format -> 400 VALIDATION_ERROR
  2. Binary format & security headers verification:
     - enrollments .xlsx -> valid OOXML zip parsed via parse_xlsx_bytes, nosniff + no-store + attachment
     - learning .csv -> UTF-8 BOM CSV parsed via parse_csv_rows
     - tuition .pdf -> genuine PDF 1.4 binary (%PDF-1.4 ... xref ... %%EOF) with application/pdf content-type
  3. OWASP formula-injection neutralization:
     - Course title starting with '=CMD()' is neutralized with leading single quote in exported CSV & XLSX
  4. Audit log EXPORT_REPORT verification

Only runs against isolated *_qa/*_test databases.
"""
from __future__ import annotations

import secrets
import sys
import urllib.error
import urllib.request
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TESTS_DIR.parent
for path_str in (str(TESTS_DIR), str(BACKEND_DIR)):
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

from schedule_qa import ScheduleQA  # noqa: E402

from app.core.spreadsheet import parse_csv_rows, parse_xlsx_bytes  # noqa: E402
from app.db import execute_stmt, query_scalar  # noqa: E402


def raw_get(
    api_base: str, path: str, token: str | None
) -> tuple[int, dict[str, str], bytes]:
    headers: dict[str, str] = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"{api_base}{path}", headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            return resp.status, hdrs, resp.read()
    except urllib.error.HTTPError as exc:
        hdrs = {k.lower(): v for k, v in exc.headers.items()}
        return exc.code, hdrs, exc.read()


def main() -> int:
    t = ScheduleQA("test_qt05_report_exports_qa.py")
    tag = secrets.token_hex(3).upper()

    created_course_ids: list[int] = []
    created_class_ids: list[int] = []

    try:
        # Create a course with formula-injection payload in title to verify OWASP sanitization
        inj_course_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label,
                duration_weeks, sessions_count, original_fee, promo_fee, enrollment_status, thumbnail_url)
               VALUES (%s, 'IELTS', '=HYPERLINK("http://evil.test","Click")', 'QT05 formula test', 'Cơ bản',
                       8, 16, 4000000, 3500000, 'open', '/images/q5.jpg')""",
            (f"QT5-{tag}",),
        )
        created_course_ids.append(inj_course_id)
        inj_class_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, start_date, max_students, status)
               VALUES (%s, %s, %s, 'CS1', 'P.505', '2026-11-01', 15, 'open')""",
            (inj_course_id, t.teacher_id, f"Q5CLS-{tag}"),
        )
        created_class_ids.append(inj_class_id)
        t.conn.commit()

        # ── 1. RBAC, Anti-IDOR & Validation ───────────────────────────────────────
        st, _, _ = raw_get(t.api, "/reports/export?reportType=enrollments&format=xlsx", None)
        t.assert_true(st == 401, f"anon GET /reports/export -> 401 (got {st})")

        for rtype in ("enrollments", "learning", "teaching_hours", "tuition"):
            st, _, _ = raw_get(
                t.api, f"/reports/export?reportType={rtype}&format=xlsx", t.tokens["student"]
            )
            t.assert_true(st == 403, f"student blocked 403 on {rtype} export (got {st})")

        for rtype in ("enrollments", "learning", "tuition"):
            st, _, _ = raw_get(
                t.api, f"/reports/export?reportType={rtype}&format=xlsx", t.tokens["teacher"]
            )
            t.assert_true(st == 403, f"teacher blocked 403 on {rtype} export (got {st})")

        st, _, _ = raw_get(
            t.api,
            f"/reports/export?reportType=teaching_hours&format=xlsx&teacherId={t.teacher_id + 999}",
            t.tokens["teacher"],
        )
        t.assert_true(st == 403, f"teacher anti-IDOR blocked 403 on foreign teacherId (got {st})")

        st, _, _ = raw_get(
            t.api, "/reports/export?reportType=unknown&format=xlsx", t.tokens["staff"]
        )
        t.assert_true(st == 400, f"invalid reportType -> 400 (got {st})")

        st, _, _ = raw_get(
            t.api, "/reports/export?reportType=enrollments&format=docx", t.tokens["staff"]
        )
        t.assert_true(st == 400, f"invalid format -> 400 (got {st})")

        # ── 2. Enrollments XLSX + Formula-Injection Neutralization ────────────────
        st, hdrs, raw_xlsx = raw_get(
            t.api,
            f"/reports/export?reportType=enrollments&format=xlsx&courseId={inj_course_id}",
            t.tokens["staff"],
        )
        xlsx_headers, xlsx_rows = parse_xlsx_bytes(raw_xlsx) if st == 200 else ([], [])
        t.assert_true(
            st == 200
            and "spreadsheetml.sheet" in hdrs.get("content-type", "")
            and hdrs.get("x-content-options", hdrs.get("x-content-type-options", "")) == "nosniff"
            and "no-store" in hdrs.get("cache-control", "")
            and "attachment;" in hdrs.get("content-disposition", "")
            and len(xlsx_rows) == 1
            and xlsx_rows[0][1][0] == f"Q5CLS-{tag}"
            and xlsx_rows[0][1][2].startswith("'=HYPERLINK("),
            f"Enrollments .xlsx valid OOXML with security headers & formula neutralized (st={st}, rows={xlsx_rows})",
        )

        # ── 3. Learning CSV + Formula-Injection Neutralization ────────────────────
        st, hdrs, raw_csv = raw_get(
            t.api,
            f"/reports/export?reportType=learning&format=csv&courseId={inj_course_id}",
            t.tokens["admin"],
        )
        csv_text = raw_csv.decode("utf-8") if st == 200 else ""
        csv_headers, csv_rows = parse_csv_rows(csv_text) if st == 200 else ([], [])
        t.assert_true(
            st == 200
            and raw_csv.startswith(b"\xef\xbb\xbf")
            and "text/csv" in hdrs.get("content-type", "")
            and len(csv_headers) >= 10
            and len(csv_rows) == 1
            and csv_rows[0][1][2].startswith("'=HYPERLINK("),
            f"Learning .csv has UTF-8 BOM, valid rows, and neutralizes formula injection (st={st})",
        )

        # ── 4. Tuition PDF Binary Integrity ───────────────────────────────────────
        st, hdrs, raw_pdf = raw_get(
            t.api, "/reports/export?reportType=tuition&format=pdf", t.tokens["admin"]
        )
        t.assert_true(
            st == 200
            and hdrs.get("content-type", "").startswith("application/pdf")
            and raw_pdf.startswith(b"%PDF-1.4\n")
            and b"xref\n" in raw_pdf
            and raw_pdf.rstrip().endswith(b"%%EOF")
            and b"BAO CAO DOI SOAT HOC PHI" in raw_pdf,
            f"Tuition .pdf is a valid PDF 1.4 binary with expected title & structure (st={st}, len={len(raw_pdf)})",
        )

        # ── 5. Teacher Self-Scoped Teaching Hours Export (.xlsx & .pdf) ───────────
        st, _, raw_t_xlsx = raw_get(
            t.api, "/reports/export?reportType=teaching_hours&format=xlsx", t.tokens["teacher"]
        )
        _, t_rows = parse_xlsx_bytes(raw_t_xlsx) if st == 200 else ([], [])
        t.assert_true(
            st == 200 and len(t_rows) == 1,
            f"Teacher self-export teaching_hours .xlsx returns strictly own 1 row (st={st}, len={len(t_rows)})",
        )

        st_p, _, raw_t_pdf = raw_get(
            t.api, "/reports/export?reportType=teaching_hours&format=pdf", t.tokens["teacher"]
        )
        t.assert_true(
            st_p == 200 and raw_t_pdf.startswith(b"%PDF-1.4\n"),
            f"Teacher self-export teaching_hours .pdf returns valid PDF 1.4 (st={st_p})",
        )

        # ── 6. Audit Log Verification ─────────────────────────────────────────────
        t.conn.commit()
        audit_cnt = int(
            query_scalar(
                t.conn,
                "SELECT COUNT(*) FROM audit_logs WHERE action = 'EXPORT_REPORT' AND target_table = 'reports'",
            )
            or 0
        )
        t.assert_true(
            audit_cnt >= 5,
            f"EXPORT_REPORT recorded in audit_logs for all successful exports (cnt={audit_cnt})",
        )
    finally:
        if created_class_ids:
            execute_stmt(t.conn, "DELETE FROM classes WHERE id IN %s", (tuple(created_class_ids),))
        if created_course_ids:
            execute_stmt(t.conn, "DELETE FROM courses WHERE id IN %s", (tuple(created_course_ids),))
        execute_stmt(t.conn, "DELETE FROM audit_logs WHERE action = 'EXPORT_REPORT'")
        t.conn.commit()
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
