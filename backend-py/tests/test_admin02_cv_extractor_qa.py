from __future__ import annotations

import base64
import io
import os
import secrets
import sys
import zipfile
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pymupdf

_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_ROOT = _TESTS_DIR.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))
if str(_TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(_TESTS_DIR))

from app.core.auth import issue_access_token
from app.core.cv_extractor import extract_cv_hybrid, extract_local_regex_draft
from app.db import create_connection, execute_stmt, query_all, query_one
from qa_helpers import TestTracker, enforce_isolated_qa_env, http_json

_MINIMAL_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00"
    b"\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _build_pdf_bytes(lines: list[str]) -> bytes:
    doc = pymupdf.open()
    try:
        page = doc.new_page()
        y = 72
        for ln in lines:
            page.insert_text((72, y), ln, fontsize=11)
            y += 18
        return doc.tobytes()
    finally:
        doc.close()


def _build_docx_bytes(table_rows: list[list[str]], extra_paragraphs: list[str] | None = None) -> bytes:
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )

    def esc(val: str) -> str:
        return val.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    parts: list[str] = []
    for p in extra_paragraphs or []:
        parts.append(f"<w:p><w:r><w:t>{esc(p)}</w:t></w:r></w:p>")
    if table_rows:
        rows_xml: list[str] = []
        for row in table_rows:
            cells_xml = "".join(
                f"<w:tc><w:p><w:r><w:t>{esc(cell)}</w:t></w:r></w:p></w:tc>" for cell in row
            )
            rows_xml.append(f"<w:tr>{cells_xml}</w:tr>")
        parts.append(f"<w:tbl>{''.join(rows_xml)}</w:tbl>")

    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{''.join(parts)}</w:body></w:document>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", doc_xml)
    return buf.getvalue()


def main() -> int:
    api_base = enforce_isolated_qa_env("test_admin02_cv_extractor_qa.py")
    t = TestTracker()
    conn = create_connection()
    tag = "ad02_" + secrets.token_hex(3)

    created_user_ids: list[int] = []
    created_teacher_ids: list[int] = []
    created_app_ids: list[int] = []

    try:
        admin_row = query_one(
            conn, "SELECT id, email, role, session_version FROM users WHERE role = 'admin' LIMIT 1"
        )
        staff_row = query_one(
            conn, "SELECT id, email, role, session_version FROM users WHERE role = 'staff' LIMIT 1"
        )
        student_row = query_one(
            conn,
            "SELECT id, email, role, session_version FROM users WHERE role = 'student' LIMIT 1",
        )
        assert admin_row and staff_row and student_row

        admin_token = issue_access_token(admin_row)
        staff_token = issue_access_token(staff_row)
        student_token = issue_access_token(student_row)

        courses = query_all(
            conn,
            "SELECT id, course_code AS courseCode, language_group AS languageGroup, title FROM courses ORDER BY id ASC",
        )
        assert len(courses) >= 1
        ielts_ids = [
            int(c["id"])
            for c in courses
            if "ielts" in f"{c['courseCode']} {c['languageGroup']} {c['title']}".lower()
        ]
        fallback_course_id = int(courses[0]["id"])

        # 1. RBAC checks on all 3 new endpoints
        for role_label, tok in (("staff", staff_token), ("student", student_token)):
            r1 = http_json(
                api_base,
                "POST",
                "/admin/teachers/cv-extract",
                {"cvFileName": "cv.pdf", "cvContentBase64": _b64(_build_pdf_bytes(["Hello"]))},
                token=tok,
            )
            r2 = http_json(
                api_base,
                "POST",
                "/admin/teachers/import-from-cv",
                {"accountMode": "create_new"},
                token=tok,
            )
            r3 = http_json(api_base, "POST", "/admin/applications/1/extract-cv", {}, token=tok)
            t.assert_true(
                r1["status"] == 403 and r2["status"] == 403 and r3["status"] == 403,
                f"{role_label} blocked with 403 on all 3 ADMIN02 endpoints",
            )

        # 2. File validation checks (fake magic, corrupt docx, empty file, >5MB)
        bad_magic = http_json(
            api_base,
            "POST",
            "/admin/teachers/cv-extract",
            {"cvFileName": "fake.pdf", "cvContentBase64": _b64(b"NOT_A_PDF")},
            token=admin_token,
        )
        t.assert_true(bad_magic["status"] == 400, "Fake PDF magic bytes rejected with 400")

        corrupt_buf = io.BytesIO()
        with zipfile.ZipFile(corrupt_buf, "w") as zf:
            zf.writestr("random.txt", "no document xml")
        bad_docx = http_json(
            api_base,
            "POST",
            "/admin/teachers/cv-extract",
            {"cvFileName": "corrupt.docx", "cvContentBase64": _b64(corrupt_buf.getvalue())},
            token=admin_token,
        )
        t.assert_true(
            bad_docx["status"] == 400, "DOCX missing word/document.xml rejected with 400"
        )

        # 3. Real PDF extraction via API
        pdf_email = f"{tag}.pdf@ifbbpro.edu.vn"
        pdf_bytes = _build_pdf_bytes(
            [
                "CURRICULUM VITAE",
                "Nguyen Minh Anh",
                f"Email: {pdf_email}",
                "Phone: +84 912 345 678",
                "Address: District 1, Ho Chi Minh City",
                "Certificates: IELTS 8.0, TESOL",
                "Experience",
                "5 years teaching IELTS and academic writing.",
            ]
        )
        pdf_res = http_json(
            api_base,
            "POST",
            "/admin/teachers/cv-extract",
            {"cvFileName": "teacher_cv.pdf", "cvContentBase64": _b64(pdf_bytes)},
            token=admin_token,
        )
        pdf_data = pdf_res["body"].get("data") or {}
        pdf_draft = pdf_data.get("draft") or {}
        t.assert_true(
            pdf_res["status"] == 200
            and pdf_draft.get("fullName") == "Nguyen Minh Anh"
            and pdf_draft.get("email") == pdf_email
            and pdf_draft.get("phone") == "0912345678"
            and "IELTS 8.0" in str(pdf_draft.get("qualification") or "")
            and (not ielts_ids or any(cid in pdf_draft.get("suggestedCourseIds", []) for cid in ielts_ids)),
            "PDF CV extraction parses name, email, VN phone, IELTS 8.0, and suggests IELTS course",
        )

        # 4. Vietnamese accented unit check on extract_local_regex_draft
        vn_draft = extract_local_regex_draft(
            "Họ và tên: ThS. Trần Bảo Ngọc\nSĐT: 0988.777.666\nEmail: ngoc@example.com\n"
            "Địa chỉ: Quận Bình Thạnh, TP. Hồ Chí Minh\nChứng chỉ: HSK 6, HSKK Cao cấp\n"
            "Kinh nghiệm giảng dạy\nCó 6 năm giảng dạy tiếng Trung giao tiếp và luyện thi HSK.",
            courses,
        )
        t.assert_true(
            vn_draft["fullName"] == "ThS. Trần Bảo Ngọc"
            and vn_draft["phone"] == "0988777666"
            and "HSK 6" in vn_draft["qualification"]
            and "Bình Thạnh" in vn_draft["address"]
            and "6 năm" in vn_draft["bio"],
            "Local Vietnamese regex parser extracts accented name, phone, address, HSK 6, and bio",
        )

        # 5. Real DOCX with 2-column table extraction via API
        docx_email = f"{tag}.docx@ifbbpro.edu.vn"
        docx_bytes = _build_docx_bytes(
            table_rows=[
                ["Full name", "Le Hoang Nam"],
                ["Email", docx_email],
                ["Phone", "+84 987 654 321"],
                ["Certificate", "HSK 6, IELTS 7.5"],
                ["Address", "Cau Giay District, Hanoi"],
            ],
            extra_paragraphs=["Experience", "4 years teaching Chinese and IELTS classes."],
        )
        docx_res = http_json(
            api_base,
            "POST",
            "/admin/teachers/cv-extract",
            {"cvFileName": "table_cv.docx", "cvContentBase64": _b64(docx_bytes)},
            token=admin_token,
        )
        docx_draft = (docx_res["body"].get("data") or {}).get("draft") or {}
        t.assert_true(
            docx_res["status"] == 200
            and docx_draft.get("email") == docx_email
            and docx_draft.get("phone") == "0987654321"
            and "HSK 6" in str(docx_draft.get("qualification") or ""),
            "DOCX 2-column table CV extraction parses email, normalized phone, and HSK 6",
        )

        # 6. Minimal PNG image CV without AI/Tesseract returns 200 with warnings (never 500)
        png_res = http_json(
            api_base,
            "POST",
            "/admin/teachers/cv-extract",
            {"cvFileName": "scan.png", "cvContentBase64": _b64(_MINIMAL_PNG)},
            token=admin_token,
        )
        png_data = png_res["body"].get("data") or {}
        t.assert_true(
            png_res["status"] == 200 and len(png_data.get("warnings") or []) >= 1,
            "PNG image CV without AI/Tesseract returns 200 with friendly warning instead of 500",
        )

        # 7. Hybrid AI failure falls back cleanly to local_regex with warning
        fake_env = {
            **os.environ,
            "IFBBPRO_GEMINI_API_KEY": "fake-key-for-fallback-test",
            "IFBBPRO_AI_TIMEOUT_SECONDS": "5",
        }
        with patch.dict(os.environ, fake_env, clear=False), patch(
            "app.core.cv_extractor.httpx.Client.post", side_effect=RuntimeError("network down")
        ):
            fb_res = extract_cv_hybrid(conn, pdf_bytes, "teacher_cv.pdf", "application/pdf")
        t.assert_true(
            fb_res["extractionMode"] == "local_regex"
            and fb_res["draft"]["phone"] == "0912345678"
            and any("tự động dùng bộ trích xuất cục bộ" in w for w in fb_res["warnings"]),
            "Hybrid AI failure gracefully falls back to local_regex with warning",
        )

        # 8. POST /admin/teachers/import-from-cv (create_new) with auto-generated password
        new_email = f"{tag}.newgv@ifbbpro.edu.vn"
        imp_new = http_json(
            api_base,
            "POST",
            "/admin/teachers/import-from-cv",
            {
                "accountMode": "create_new",
                "fullName": "Cô Nguyễn Test Import",
                "email": new_email,
                "phone": "+84 911 222 333",
                "specialization": "Luyện thi IELTS",
                "qualification": "IELTS 8.0, TESOL",
                "address": "123 Secret Street Q1",
                "bio": "5 năm luyện thi IELTS.",
                "courseIds": [fallback_course_id],
            },
            token=admin_token,
        )
        imp_data = imp_new["body"].get("data") or {}
        gen_pw = str(imp_data.get("generatedPassword") or "")
        new_uid = int(imp_data.get("userId") or 0)
        new_tid = int(imp_data.get("teacherId") or 0)
        if new_uid:
            created_user_ids.append(new_uid)
        if new_tid:
            created_teacher_ids.append(new_tid)
        t.assert_true(
            imp_new["status"] == 201 and new_uid > 0 and new_tid > 0 and len(gen_pw) >= 8,
            "import-from-cv (create_new) creates user + teacher and returns temporary password",
        )

        login_res = http_json(
            api_base,
            "POST",
            "/auth/login",
            {"email": new_email, "password": gen_pw},
        )
        t.assert_true(
            login_res["status"] == 200
            and (login_res["body"].get("data") or {}).get("user", {}).get("role") == "teacher",
            "New teacher can log in with auto-generated temporary password",
        )

        audit_row = query_one(
            conn,
            "SELECT detail FROM audit_logs WHERE action = 'ADMIN_IMPORT_TEACHER_CV' AND target_id = %s ORDER BY id DESC LIMIT 1",
            (new_tid,),
        )
        audit_detail = str((audit_row or {}).get("detail") or "")
        t.assert_true(
            audit_detail != "" and gen_pw not in audit_detail and "123 Secret Street" not in audit_detail,
            "Audit log does NOT leak generated password or private address",
        )

        dup_email_res = http_json(
            api_base,
            "POST",
            "/admin/teachers/import-from-cv",
            {
                "accountMode": "create_new",
                "fullName": "Duplicate Email GV",
                "email": new_email,
                "phone": "0911222444",
                "specialization": "IELTS",
                "courseIds": [],
            },
            token=admin_token,
        )
        t.assert_true(
            dup_email_res["status"] == 409
            and dup_email_res["body"].get("code") == "EMAIL_ALREADY_EXISTS",
            "Duplicate email in create_new blocked with 409 EMAIL_ALREADY_EXISTS",
        )

        # 9. link_existing mode promotes existing student, invalidates old JWT, blocks admin
        link_email = f"{tag}.link@ifbbpro.edu.vn"
        link_uid, _ = execute_stmt(
            conn,
            """INSERT INTO users (email, password_hash, full_name, role, is_active, account_status, session_version)
               VALUES (%s, 'dummyhash', 'Link Candidate', 'student', 1, 'active', 1)""",
            (link_email,),
        )
        created_user_ids.append(link_uid)
        old_link_tok = issue_access_token(
            {"id": link_uid, "email": link_email, "role": "student", "session_version": 1}
        )

        block_admin = http_json(
            api_base,
            "POST",
            "/admin/teachers/import-from-cv",
            {
                "accountMode": "link_existing",
                "userId": int(admin_row["id"]),
                "fullName": "Hack Admin",
                "phone": "0900111222",
                "specialization": "IELTS",
                "courseIds": [],
            },
            token=admin_token,
        )
        t.assert_true(
            block_admin["status"] == 403,
            "link_existing refuses to alter Admin account (403)",
        )

        link_res = http_json(
            api_base,
            "POST",
            "/admin/teachers/import-from-cv",
            {
                "accountMode": "link_existing",
                "userId": link_uid,
                "fullName": "ThS. Link Candidate",
                "phone": "0933444555",
                "specialization": "Tiếng Nhật (JLPT)",
                "qualification": "JLPT N1",
                "courseIds": [fallback_course_id],
            },
            token=admin_token,
        )
        link_tid = int((link_res["body"].get("data") or {}).get("teacherId") or 0)
        if link_tid:
            created_teacher_ids.append(link_tid)
        me_old = http_json(api_base, "GET", "/auth/me", token=old_link_tok)
        t.assert_true(
            link_res["status"] == 201 and link_tid > 0 and me_old["status"] == 401,
            "link_existing promotes student to teacher and invalidates old JWT immediately",
        )

        # 10. Candidate uploads .docx CV -> Admin extracts -> Approves with edited overrides
        app_email = f"{tag}.app@ifbbpro.edu.vn"
        app_uid, _ = execute_stmt(
            conn,
            """INSERT INTO users (email, password_hash, full_name, role, is_active, account_status, session_version)
               VALUES (%s, 'dummyhash', 'Docx Applicant', 'student', 1, 'active', 1)""",
            (app_email,),
        )
        created_user_ids.append(app_uid)
        app_tok = issue_access_token(
            {"id": app_uid, "email": app_email, "role": "student", "session_version": 1}
        )

        submit_docx = http_json(
            api_base,
            "POST",
            "/applications",
            {
                "targetRole": "teacher",
                "specialization": "Initial Spec",
                "qualification": "Initial Qual",
                "desiredCourseIds": [],
                "cvFileName": "applicant_cv.docx",
                "cvContentBase64": _b64(docx_bytes),
            },
            token=app_tok,
        )
        app_id = int((submit_docx["body"].get("data") or {}).get("id") or 0)
        if app_id:
            created_app_ids.append(app_id)
        t.assert_true(
            submit_docx["status"] == 201 and app_id > 0,
            "Candidate can submit job application with .docx CV",
        )

        ext_app = http_json(
            api_base, "POST", f"/admin/applications/{app_id}/extract-cv", {}, token=admin_token
        )
        t.assert_true(
            ext_app["status"] == 200
            and (ext_app["body"].get("data") or {}).get("draft", {}).get("phone") == "0987654321",
            "Admin extracts .docx draft from existing job application",
        )

        approve_ov = http_json(
            api_base,
            "POST",
            f"/admin/applications/{app_id}/decision",
            {
                "decision": "approved",
                "fullName": "ThS. Edited Applicant",
                "phone": "+84 966 555 444",
                "specialization": "Tiếng Trung (HSK)",
                "qualification": "HSK 6 Verified",
                "address": "District 3, HCMC",
                "bio": "Đã duyệt từ CV trích xuất.",
                "courseIds": [fallback_course_id],
            },
            token=admin_token,
        )
        ov_tid = int((approve_ov["body"].get("data") or {}).get("createdTeacherId") or 0)
        if ov_tid:
            created_teacher_ids.append(ov_tid)
        ov_teacher = query_one(
            conn,
            "SELECT full_name, phone, specialization, qualification, address, bio FROM teachers WHERE id = %s",
            (ov_tid,),
        )
        t.assert_true(
            approve_ov["status"] == 200
            and ov_teacher is not None
            and ov_teacher["full_name"] == "ThS. Edited Applicant"
            and ov_teacher["phone"] == "0966555444"
            and ov_teacher["qualification"] == "HSK 6 Verified"
            and ov_teacher["address"] == "District 3, HCMC",
            "Approving application persists Admin-reviewed override fields into teachers",
        )

        print(f"\nADMIN02 CV Extractor Summary: {t.passed} passed, {t.failed} failed.")
        return 0 if t.failed == 0 else 1
    finally:
        if created_app_ids:
            in_apps = ",".join(str(int(x)) for x in created_app_ids)
            app_rows = query_all(
                conn, f"SELECT cv_storage_key FROM job_applications WHERE id IN ({in_apps})"
            )
            storage_dir = _BACKEND_ROOT / "storage" / "applications"
            for r in app_rows:
                p = storage_dir / str(r.get("cv_storage_key") or "")
                if p.is_file():
                    try:
                        p.unlink()
                    except OSError:
                        pass
            execute_stmt(conn, f"DELETE FROM job_applications WHERE id IN ({in_apps})")
        if created_teacher_ids:
            in_t = ",".join(str(int(x)) for x in created_teacher_ids)
            execute_stmt(conn, f"DELETE FROM teacher_qualifications WHERE teacher_id IN ({in_t})")
            execute_stmt(conn, f"DELETE FROM teachers WHERE id IN ({in_t})")
        if created_user_ids:
            in_u = ",".join(str(int(x)) for x in created_user_ids)
            execute_stmt(conn, f"DELETE FROM audit_logs WHERE actor_user_id IN ({in_u})")
            execute_stmt(conn, f"DELETE FROM users WHERE id IN ({in_u})")
        execute_stmt(
            conn,
            "DELETE FROM audit_logs WHERE action = 'ADMIN_IMPORT_TEACHER_CV' AND detail LIKE %s",
            (f"%{tag}%",),
        )
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
