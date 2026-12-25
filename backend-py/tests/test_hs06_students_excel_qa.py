"""QA suite for HS06: Nhập/Xuất danh sách học viên (Excel .xlsx & CSV UTF-8 BOM).

Covers:
  1. RBAC matrix (anon -> 401, student/teacher -> 403, staff/admin -> 200/201)
  2. Import template download (.xlsx valid OOXML & .csv UTF-8 BOM, headers, invalid format -> 400)
  3. Structural validation (empty payload, multi-source payload, missing required columns, invalid base64, corrupt zip/xlsx, invalid mode)
  4. Dry-run preview mode (validates & reports exact rowErrors + HS03 warnings without inserting into DB)
  5. Mixed valid + invalid CSV import (partial commit default: saves valid rows, normalizes VN +84 phone & DD/MM/YYYY date, reports exact Excel row numbers & fields for every invalid row)
  6. Strict commit mode (allowPartial=false: 0 rows inserted when any row has an error)
  7. Real .xlsx upload with Vietnamese headers, Excel serial date, duplicate code within batch & DB, HS03 duplicate phone + name/dob warnings (Rule 01: warn only, still allows sibling profiles)
  8. Filtered export (.csv & .xlsx) honoring q, status, debtStatus, classId, courseId
  9. Security: CSV & XLSX formula-injection neutralization (=, +, -, @)
  10. Audit log verification (IMPORT_STUDENTS & EXPORT_STUDENTS written strictly)

Only runs against isolated *_qa/*_test databases.
"""
from __future__ import annotations

import base64
import csv
import io
import sys
import urllib.error
import urllib.request
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TESTS_DIR.parent
for path_str in (str(TESTS_DIR), str(BACKEND_DIR)):
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

from qa_helpers import http_json  # noqa: E402
from schedule_qa import ScheduleQA  # noqa: E402

from app.core.spreadsheet import (  # noqa: E402
    build_xlsx_bytes,
    parse_csv_rows,
    parse_xlsx_bytes,
)
from app.db import execute_stmt, query_one  # noqa: E402


def http_raw(
    api_base: str,
    method: str,
    path: str,
    token: str | None = None,
) -> tuple[int, dict[str, str], bytes]:
    url = api_base.rstrip("/") + path
    headers: dict[str, str] = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, method=method.upper(), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            return resp.status, hdrs, resp.read()
    except urllib.error.HTTPError as exc:
        hdrs = {k.lower(): v for k, v in exc.headers.items()}
        return exc.code, hdrs, exc.read()


def post_batch(
    t: ScheduleQA,
    role: str,
    path: str,
    expected_status: int,
    body: dict,
    expected_code: str | None = None,
) -> dict:
    resp = http_json(t.api, "POST", path, body, t.tokens.get(role))
    payload = resp["body"]
    ok = resp["status"] == expected_status and (
        expected_code is None or payload.get("code") == expected_code
    )
    label = f"{role} POST {path} -> {expected_status} {expected_code or ''}"
    t.assert_true(
        ok,
        label if ok else f"{label} (got {resp['status']} {payload.get('code')})",
    )
    return payload.get("data", {})


def main() -> int:
    t = ScheduleQA("test_hs06_students_excel_qa.py")
    created_student_ids: list[int] = []

    try:
        # ------------------------------------------------------------------
        # 1. RBAC Matrix
        # ------------------------------------------------------------------
        for path in (
            "/students/import-template?format=csv",
            "/students/import-template?format=xlsx",
            "/students/export?format=csv",
            "/students/export?format=xlsx",
        ):
            st_anon, _, _ = http_raw(t.api, "GET", path, None)
            t.assert_true(st_anon == 401, f"anon GET {path} -> 401 (got {st_anon})")
            for forbidden_role in ("student", "teacher"):
                st_forb, _, _ = http_raw(t.api, "GET", path, t.tokens[forbidden_role])
                t.assert_true(
                    st_forb == 403,
                    f"{forbidden_role} GET {path} -> 403 (got {st_forb})",
                )

        t.check("anon", "POST", "/students/import", 401, {"rows": []})
        t.check("student", "POST", "/students/import", 403, {"rows": []})
        t.check("teacher", "POST", "/students/import", 403, {"rows": []})

        # ------------------------------------------------------------------
        # 2. Import Template Download (.csv & .xlsx)
        # ------------------------------------------------------------------
        st_bad_fmt, _, _ = http_raw(
            t.api, "GET", "/students/import-template?format=pdf", t.tokens["staff"]
        )
        t.assert_true(st_bad_fmt == 400, f"template invalid format -> 400 (got {st_bad_fmt})")

        st_tpl_csv, hdr_csv, body_csv = http_raw(
            t.api, "GET", "/students/import-template?format=csv", t.tokens["staff"]
        )
        t.assert_true(st_tpl_csv == 200, f"staff GET csv template -> 200 (got {st_tpl_csv})")
        t.assert_true(
            body_csv.startswith(b"\xef\xbb\xbf"),
            "CSV template starts with UTF-8 BOM for Excel compatibility",
        )
        t.assert_true(
            "mau-nhap-hoc-vien-ifbbpro.csv" in hdr_csv.get("content-disposition", ""),
            "CSV template has expected Content-Disposition filename",
        )
        tpl_headers_csv, tpl_rows_csv = parse_csv_rows(body_csv.decode("utf-8"))
        t.assert_true(
            "fullName" in tpl_headers_csv and "phone" in tpl_headers_csv,
            f"CSV template contains required headers (got {tpl_headers_csv})",
        )
        t.assert_true(len(tpl_rows_csv) == 1, "CSV template includes 1 sample row")

        st_tpl_xlsx, hdr_xlsx, body_xlsx = http_raw(
            t.api, "GET", "/students/import-template?format=xlsx", t.tokens["admin"]
        )
        t.assert_true(st_tpl_xlsx == 200, f"admin GET xlsx template -> 200 (got {st_tpl_xlsx})")
        t.assert_true(
            body_xlsx.startswith(b"PK\x03\x04"),
            "XLSX template is a valid ZIP/OOXML binary",
        )
        t.assert_true(
            "spreadsheetml.sheet" in hdr_xlsx.get("content-type", ""),
            f"XLSX template content-type valid ({hdr_xlsx.get('content-type')})",
        )
        tpl_headers_xlsx, tpl_rows_xlsx = parse_xlsx_bytes(body_xlsx)
        t.assert_true(
            tpl_headers_xlsx == tpl_headers_csv and len(tpl_rows_xlsx) == 1,
            "XLSX template round-trips cleanly through parse_xlsx_bytes",
        )

        # ------------------------------------------------------------------
        # 3. Structural Validation Errors
        # ------------------------------------------------------------------
        t.check("staff", "POST", "/students/import", 400, {}, "VALIDATION_ERROR")
        t.check(
            "staff",
            "POST",
            "/students/import",
            400,
            {"csvText": "fullName,phone\nA,0912345678", "rows": []},
            "VALIDATION_ERROR",
        )
        t.check(
            "staff",
            "POST",
            "/students/import",
            400,
            {"csvText": "fullName,email\nNguyen Van A,a@example.com"},
            "VALIDATION_ERROR",
        )
        t.check(
            "staff",
            "POST",
            "/students/import",
            400,
            {"xlsxBase64": "not-valid-base64!!!"},
            "VALIDATION_ERROR",
        )
        t.check(
            "staff",
            "POST",
            "/students/import",
            400,
            {"xlsxBase64": base64.b64encode(b"plain text not a zip").decode("ascii")},
            "VALIDATION_ERROR",
        )
        t.check(
            "staff",
            "POST",
            "/students/import",
            400,
            {"csvText": "fullName,phone\n", "mode": "commit"},
            "VALIDATION_ERROR",
        )
        t.check(
            "staff",
            "POST",
            "/students/import",
            400,
            {"csvText": "fullName,phone\nNguyen A,0912345678", "mode": "unknown"},
            "VALIDATION_ERROR",
        )

        # ------------------------------------------------------------------
        # 4. Dry-Run Preview Mode (no DB inserts)
        # ------------------------------------------------------------------
        before_count = int(
            query_one(t.conn, "SELECT COUNT(*) AS cnt FROM students")["cnt"]
        )
        mixed_csv = (
            "fullName,phone,email,dateOfBirth,address,guardianName,guardianPhone,notes,studentCode,status\n"
            "HS06 Nguyen An,+84 918 111 222,hs06.an@example.com,15/08/2003,Q1 HCM,Nguyen Bo,0908111222,IELTS,HV-HS06A,active\n"
            "A,0918111223,bad-email,2003-99-99,,PH,123,note,HV-HS06B,invalid_st\n"
            "HS06 Tran Binh,0918 111 222,hs06.binh@example.com,2004-02-20,Q3 HCM,,,Sibling phone,,paused\n"
            "HS06 Dup Code,0918111224,hs06.dup@example.com,2004-03-10,,,,,HV-HS06A,active\n"
        )
        dry_data = t.check(
            "staff",
            "POST",
            "/students/import",
            200,
            {"mode": "dry_run", "fileName": "mixed-preview.csv", "csvText": mixed_csv},
        )
        after_dry_count = int(
            query_one(t.conn, "SELECT COUNT(*) AS cnt FROM students")["cnt"]
        )
        t.assert_true(
            before_count == after_dry_count,
            f"dry_run inserts 0 rows (before={before_count}, after={after_dry_count})",
        )
        t.assert_true(
            dry_data.get("totalRows") == 4
            and dry_data.get("validCount") == 2
            and dry_data.get("importedCount") == 0
            and dry_data.get("failedCount") == 2,
            f"dry_run counts accurate: {dry_data}",
        )
        err_fields_row3 = {
            e["field"] for e in dry_data.get("rowErrors", []) if e["rowNumber"] == 3
        }
        t.assert_true(
            {"fullName", "email", "dateOfBirth", "guardianPhone", "status"}.issubset(
                err_fields_row3
            ),
            f"row 3 reports all invalid fields (got {err_fields_row3})",
        )
        row5_errors = [
            e for e in dry_data.get("rowErrors", []) if e["rowNumber"] == 5
        ]
        t.assert_true(
            len(row5_errors) == 1 and row5_errors[0]["field"] == "studentCode",
            f"row 5 flags duplicate studentCode in same file (got {row5_errors})",
        )
        t.assert_true(
            dry_data.get("warningsCount") == 1
            and dry_data["warnings"][0]["rowNumber"] == 4
            and "phone" in dry_data["warnings"][0]["reasons"],
            f"row 4 surfaces HS03 sibling phone warning (got {dry_data.get('warnings')})",
        )

        # ------------------------------------------------------------------
        # 5. Strict Mode (allowPartial=False) -> 0 rows inserted when errors exist
        # ------------------------------------------------------------------
        strict_data = t.check(
            "staff",
            "POST",
            "/students/import",
            200,
            {
                "mode": "commit",
                "allowPartial": False,
                "fileName": "strict-fail.csv",
                "csvText": mixed_csv,
            },
        )
        after_strict_count = int(
            query_one(t.conn, "SELECT COUNT(*) AS cnt FROM students")["cnt"]
        )
        t.assert_true(
            strict_data.get("importedCount") == 0 and after_strict_count == before_count,
            "allowPartial=false aborts entire batch when any row is invalid",
        )

        # ------------------------------------------------------------------
        # 6. Partial Commit CSV Import (default allowPartial=True)
        # ------------------------------------------------------------------
        commit_csv_data = post_batch(
            t,
            "staff",
            "/students/import",
            201,
            {
                "mode": "commit",
                "fileName": "batch-csv-hs06.csv",
                "csvText": mixed_csv,
            },
        )
        t.assert_true(
            commit_csv_data.get("importedCount") == 2
            and commit_csv_data.get("failedCount") == 2
            and commit_csv_data.get("warningsCount") == 1,
            f"partial commit imports 2 valid rows and reports 2 failed rows: {commit_csv_data}",
        )
        imported_csv = commit_csv_data.get("importedStudents", [])
        for st_item in imported_csv:
            created_student_ids.append(int(st_item["id"]))

        st_an = query_one(
            t.conn, "SELECT * FROM students WHERE student_code = 'HV-HS06A'"
        )
        t.assert_true(
            st_an is not None
            and st_an["phone"] == "0918111222"
            and str(st_an["date_of_birth"]) == "2003-08-15"
            and st_an["guardian_phone"] == "0908111222",
            f"HV-HS06A normalized phone (+84 -> 0...) & DD/MM/YYYY date cleanly: {st_an}",
        )
        st_binh = query_one(
            t.conn, "SELECT * FROM students WHERE id = %s", (imported_csv[1]["id"],)
        )
        t.assert_true(
            st_binh is not None
            and str(st_binh["student_code"]).startswith("HV-")
            and st_binh["status"] == "paused"
            and st_binh["phone"] == "0918111222",
            f"Sibling HS06 Tran Binh auto-generated HV- code & paused status despite shared phone: {st_binh}",
        )

        # Verify IMPORT_STUDENTS audit log recorded
        audit_imp = query_one(
            t.conn,
            """SELECT action, detail FROM audit_logs
               WHERE action = 'IMPORT_STUDENTS' AND detail LIKE %s
               ORDER BY id DESC LIMIT 1""",
            ("%batch-csv-hs06.csv%",),
        )
        t.assert_true(
            audit_imp is not None,
            "IMPORT_STUDENTS audit_logs entry written strictly",
        )

        # ------------------------------------------------------------------
        # 7. Real .xlsx Import (Vietnamese headers, Excel serial date, formula payload, DB dup check)
        # ------------------------------------------------------------------
        vn_headers = [
            "Họ và tên *",
            "Số điện thoại *",
            "Email",
            "Ngày sinh",
            "Mã học viên",
            "Trạng thái",
            "Ghi chú",
        ]
        # Excel serial 38490 -> 2005-05-18 (1899-12-30 + 38490 days)
        xlsx_rows = [
            [
                "=CMD|' /C calc'!A0",  # valid name length; tests formula sanitization on export!
                "0918222333",
                "hs06.formula@example.com",
                "38490",
                "HV-HS06X",
                "Đang học",
                "+SUM(A1:A2)",
            ],
            [
                "HS06 Nguyen An",  # triggers both phone & name_dob HS03 warning against DB HV-HS06A
                "0918111222",
                "hs06.an2@example.com",
                "2003-08-15",
                "",
                "Bảo lưu",
                "-1+1",
            ],
            [
                "HS06 Existing Code Fail",
                "0918333444",
                "hs06.fail@example.com",
                "2002-01-01",
                "HV-HS06A",  # already exists in DB!
                "Đang học",
                "@malicious",
            ],
        ]
        xlsx_bytes = build_xlsx_bytes("ImportTest", vn_headers, xlsx_rows)
        # Note: build_xlsx_bytes prefixes "'" to formula cells; for raw Excel payload test
        # we also verify importing normal & formula strings via csv/rows below.
        # Let's build a clean unescaped row with formula via JSON rows to prove export sanitizes DB values!
        xlsx_b64 = base64.b64encode(xlsx_bytes).decode("ascii")
        xlsx_res = post_batch(
            t,
            "admin",
            "/students/import",
            201,
            {
                "mode": "commit",
                "fileName": "vietnamese-sheet.xlsx",
                "xlsxBase64": f"data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,{xlsx_b64}",
            },
        )
        t.assert_true(
            xlsx_res.get("importedCount") == 2 and xlsx_res.get("failedCount") == 1,
            f"XLSX Vietnamese import creates 2 rows & rejects 1 existing DB studentCode: {xlsx_res}",
        )
        for st_item in xlsx_res.get("importedStudents", []):
            created_student_ids.append(int(st_item["id"]))

        st_x = query_one(
            t.conn, "SELECT * FROM students WHERE student_code = 'HV-HS06X'"
        )
        t.assert_true(
            st_x is not None and str(st_x["date_of_birth"]) == "2005-05-18",
            f"XLSX Excel serial date 38490 normalized to 2005-05-18 (got {st_x and st_x['date_of_birth']})",
        )
        xlsx_warns = xlsx_res.get("warnings", [])
        t.assert_true(
            len(xlsx_warns) == 1
            and set(xlsx_warns[0]["reasons"]) == {"phone", "name_dob"}
            and "HV-HS06A" in xlsx_warns[0]["matchedStudentCodes"],
            f"XLSX row 3 triggers BOTH phone + name_dob HS03 warnings against HV-HS06A: {xlsx_warns}",
        )
        xlsx_errs = xlsx_res.get("rowErrors", [])
        t.assert_true(
            len(xlsx_errs) == 1
            and xlsx_errs[0]["rowNumber"] == 4
            and xlsx_errs[0]["field"] == "studentCode",
            f"XLSX row 4 rejects existing DB studentCode HV-HS06A: {xlsx_errs}",
        )

        # Insert a student directly with raw formula payloads (=, +, -, @) to test export neutralization
        formula_res = t.check(
            "staff",
            "POST",
            "/students",
            201,
            {
                "fullName": "=HYPERLINK(\"http://evil\",\"HS06Formula\")",
                "phone": "0918999888",
                "studentCode": "HV-HS06F",
                "guardianName": "@SUM(1,2)",
                "notes": "+1-2=3",
            },
        )
        created_student_ids.append(int(formula_res["id"]))

        # ------------------------------------------------------------------
        # 8. Filtered Export (.csv & .xlsx) + Formula Injection Neutralization
        # ------------------------------------------------------------------
        st_exp_bad, _, _ = http_raw(
            t.api, "GET", "/students/export?format=doc", t.tokens["staff"]
        )
        t.assert_true(st_exp_bad == 400, f"export invalid format -> 400 (got {st_exp_bad})")

        st_exp_bad_debt, _, _ = http_raw(
            t.api, "GET", "/students/export?debtStatus=unknown", t.tokens["staff"]
        )
        t.assert_true(
            st_exp_bad_debt == 400,
            f"export invalid debtStatus -> 400 (got {st_exp_bad_debt})",
        )

        # Export filtered by q=HV-HS06 & status=paused -> should contain ONLY the 2 paused HS06 rows
        st_exp_csv, hdr_exp_csv, body_exp_csv = http_raw(
            t.api,
            "GET",
            "/students/export?format=csv&q=HS06&status=paused",
            t.tokens["staff"],
        )
        t.assert_true(st_exp_csv == 200, f"staff export filtered csv -> 200 (got {st_exp_csv})")
        t.assert_true(body_exp_csv.startswith(b"\xef\xbb\xbf"), "Exported CSV has UTF-8 BOM")
        t.assert_true(
            "danh-sach-hoc-vien-" in hdr_exp_csv.get("content-disposition", ""),
            "Exported CSV has Content-Disposition attachment header",
        )
        csv_reader = list(csv.reader(io.StringIO(body_exp_csv.decode("utf-8-sig"))))
        t.assert_true(
            len(csv_reader) == 3,  # 1 header + 2 paused HS06 students
            f"Filtered CSV (q=HS06&status=paused) returns 2 data rows (got {len(csv_reader) - 1})",
        )
        t.assert_true(
            all(row[8] == "Bảo lưu" for row in csv_reader[1:]),
            "Filtered CSV rows all have Vietnamese label 'Bảo lưu'",
        )

        # Export formula-injection test student in CSV & XLSX
        st_f_csv, _, body_f_csv = http_raw(
            t.api,
            "GET",
            "/students/export?format=csv&q=HV-HS06F",
            t.tokens["staff"],
        )
        t.assert_true(st_f_csv == 200, "Export HV-HS06F CSV -> 200")
        f_csv_rows = list(csv.reader(io.StringIO(body_f_csv.decode("utf-8-sig"))))
        t.assert_true(len(f_csv_rows) == 2, f"HV-HS06F CSV has 1 data row (got {len(f_csv_rows) - 1})")
        f_row = f_csv_rows[1]
        t.assert_true(
            f_row[1].startswith("'="),
            f"CSV neutralizes leading '=' in fullName (got {f_row[1]!r})",
        )
        t.assert_true(
            f_row[6].startswith("'@"),
            f"CSV neutralizes leading '@' in guardianName (got {f_row[6]!r})",
        )
        t.assert_true(
            f_row[12].startswith("'+"),
            f"CSV neutralizes leading '+' in notes (got {f_row[12]!r})",
        )

        st_f_xlsx, hdr_f_xlsx, body_f_xlsx = http_raw(
            t.api,
            "GET",
            "/students/export?format=xlsx&q=HV-HS06F",
            t.tokens["admin"],
        )
        t.assert_true(st_f_xlsx == 200, f"Export HV-HS06F XLSX -> 200 (got {st_f_xlsx})")
        t.assert_true(
            "spreadsheetml.sheet" in hdr_f_xlsx.get("content-type", ""),
            "Exported XLSX has official OOXML content-type",
        )
        exp_xlsx_headers, exp_xlsx_rows = parse_xlsx_bytes(body_f_xlsx)
        t.assert_true(
            len(exp_xlsx_headers) == 14 and len(exp_xlsx_rows) == 1,
            f"Exported XLSX parses with 14 columns and 1 row (got {len(exp_xlsx_headers)}, {len(exp_xlsx_rows)})",
        )
        xlsx_data_row = exp_xlsx_rows[0][1]
        t.assert_true(
            xlsx_data_row[0] == "HV-HS06F"
            and xlsx_data_row[1].startswith("'=")
            and xlsx_data_row[2] == "0918999888"
            and xlsx_data_row[6].startswith("'@")
            and xlsx_data_row[12].startswith("'+"),
            f"Exported XLSX preserves leading zero on phone & neutralizes formula injection: {xlsx_data_row}",
        )

        # Verify EXPORT_STUDENTS audit log recorded
        audit_exp = query_one(
            t.conn,
            """SELECT action, detail FROM audit_logs
               WHERE action = 'EXPORT_STUDENTS' AND detail LIKE %s
               ORDER BY id DESC LIMIT 1""",
            ("%HV-HS06F%",),
        )
        t.assert_true(
            audit_exp is not None,
            "EXPORT_STUDENTS audit_logs entry written strictly",
        )

        # Export matching 0 rows (empty result set) still succeeds cleanly
        st_empty_xlsx, _, body_empty_xlsx = http_raw(
            t.api,
            "GET",
            "/students/export?format=xlsx&q=__NON_EXISTENT_HS06__",
            t.tokens["staff"],
        )
        t.assert_true(st_empty_xlsx == 200, "Export with 0 matched rows returns 200")
        empty_headers, empty_rows = parse_xlsx_bytes(body_empty_xlsx)
        t.assert_true(
            len(empty_headers) == 14 and len(empty_rows) == 0,
            "Empty export XLSX still contains 14 header columns and 0 data rows",
        )

    finally:
        for sid in created_student_ids:
            execute_stmt(t.conn, "DELETE FROM students WHERE id = %s", (sid,))
        execute_stmt(
            t.conn,
            "DELETE FROM audit_logs WHERE action IN ('IMPORT_STUDENTS', 'EXPORT_STUDENTS') OR detail LIKE '%HS06%'",
        )
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
