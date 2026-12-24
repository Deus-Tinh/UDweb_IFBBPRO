from __future__ import annotations

import base64
import secrets
import sys
from pathlib import Path

import httpx

_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_ROOT = _TESTS_DIR.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))
if str(_TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(_TESTS_DIR))

from app.core.applications import STORAGE_DIR  # noqa: E402
from app.core.auth import issue_access_token  # noqa: E402
from app.db import create_connection, execute_stmt, query_one  # noqa: E402
from qa_helpers import TestTracker, enforce_isolated_qa_env, http_json  # noqa: E402


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def main() -> int:
    api_base = enforce_isolated_qa_env("test_admin01_applications_qa.py")
    t = TestTracker()
    conn = create_connection()
    tag = "adm01_" + secrets.token_hex(3)

    valid_pdf = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"
    fake_pdf = b"NOT-A-REAL-PDF-CONTENT"
    created_storage_keys: list[str] = []

    try:
        def register_user(prefix: str, phone: str) -> dict[str, object]:
            email = f"{prefix}.{tag}@qa.local"
            pw = "QaPass!123"
            res = http_json(
                api_base,
                "POST",
                "/auth/register",
                {
                    "fullName": f"Ứng viên {prefix}",
                    "email": email,
                    "phone": phone,
                    "password": pw,
                    "passwordConfirm": pw,
                },
            )
            assert res["status"] == 201, f"Register failed: {res}"
            return {"token": res["body"]["data"]["token"], "user": res["body"]["data"]["user"]}

        admin_row = query_one(conn, "SELECT id, email, role, session_version FROM users WHERE role='admin' LIMIT 1")
        staff_row = query_one(conn, "SELECT id, email, role, session_version FROM users WHERE role='staff' LIMIT 1")
        assert admin_row is not None and staff_row is not None
        admin_tok = issue_access_token(admin_row)
        staff_tok = issue_access_token(staff_row)

        cand_teacher = register_user("gv", "0917000111")
        cand_staff = register_user("gvu", "0917000222")

        # 1. Admin overview exposes full staff (department/phone/address/bio) & teacher profiles (qualification/courseCodes)
        adm_ov = http_json(api_base, "GET", "/admin/overview", token=admin_tok)
        ov_data = adm_ov["body"].get("data", {})
        t.assert_true(
            adm_ov["status"] == 200
            and "pendingApplicationsCount" in ov_data.get("summary", {})
            and all(k in ov_data["users"][0] for k in ("phone", "department", "address", "bio"))
            and all(k in ov_data["teachers"][0] for k in ("qualification", "address", "bio", "courseIds", "courseCodes")),
            "GET /admin/overview exposes full teacher & staff profile details to admin",
        )

        # 2. Inactive teacher profile cannot be linked via PATCH /admin/users/:id/role
        inactive_tid, _ = execute_stmt(
            conn,
            """INSERT INTO teachers (user_id, teacher_code, full_name, phone, email, specialization, is_active)
               VALUES (NULL, %s, 'GV Ngung QA', '0917999888', %s, 'IELTS', 0)""",
            (f"GV-{tag[:5].upper()}", f"inact.{tag}@qa.local"),
        )
        r_inact = http_json(
            api_base,
            "PATCH",
            f"/admin/users/{cand_teacher['user']['id']}/role",
            {"role": "teacher", "teacherProfileId": inactive_tid},
            token=admin_tok,
        )
        t.assert_true(
            r_inact["status"] == 409 and r_inact["body"].get("code") == "TEACHER_INACTIVE",
            "PATCH /admin/users/:id/role blocks linking inactive teacher profile",
        )

        # 3. CV validation: fake magic bytes, disallowed extension, oversized, admin blocked
        t.assert_true(
            http_json(
                api_base,
                "POST",
                "/applications",
                {
                    "targetRole": "teacher",
                    "specialization": "IELTS",
                    "cvFileName": "cv.pdf",
                    "cvContentBase64": _b64(fake_pdf),
                },
                token=cand_teacher["token"],
            )["status"]
            == 400,
            "Fake PDF magic bytes rejected with 400",
        )
        t.assert_true(
            http_json(
                api_base,
                "POST",
                "/applications",
                {
                    "targetRole": "teacher",
                    "specialization": "IELTS",
                    "cvFileName": "cv.exe",
                    "cvContentBase64": _b64(valid_pdf),
                },
                token=cand_teacher["token"],
            )["status"]
            == 400,
            "Disallowed CV extension rejected with 400",
        )
        t.assert_true(
            http_json(
                api_base,
                "POST",
                "/applications",
                {
                    "targetRole": "teacher",
                    "specialization": "IELTS",
                    "cvFileName": "cv.pdf",
                    "cvContentBase64": _b64(valid_pdf),
                },
                token=admin_tok,
            )["status"]
            == 403,
            "Admin blocked from submitting job application",
        )

        # 4. Teacher applicant submits valid PDF CV; duplicate pending blocked
        r_sub_gv = http_json(
            api_base,
            "POST",
            "/applications",
            {
                "targetRole": "teacher",
                "specialization": "IELTS Academic 7.5+",
                "qualification": "IELTS 8.5",
                "desiredCourseIds": [1],
                "experienceNote": "4 năm luyện thi IELTS",
                "cvFileName": "cv-ielts.pdf",
                "cvContentBase64": _b64(valid_pdf),
            },
            token=cand_teacher["token"],
        )
        t.assert_true(
            r_sub_gv["status"] == 201 and r_sub_gv["body"]["data"]["status"] == "pending",
            "Valid teacher application with PDF CV returns 201 pending",
        )
        app_gv_id = int(r_sub_gv["body"]["data"]["id"])
        row_gv = query_one(conn, "SELECT cv_storage_key FROM job_applications WHERE id=%s", (app_gv_id,))
        assert row_gv is not None
        created_storage_keys.append(str(row_gv["cv_storage_key"]))

        r_dup = http_json(
            api_base,
            "POST",
            "/applications",
            {
                "targetRole": "staff",
                "cvFileName": "cv2.pdf",
                "cvContentBase64": _b64(valid_pdf),
            },
            token=cand_teacher["token"],
        )
        t.assert_true(
            r_dup["status"] == 409 and r_dup["body"].get("code") == "APPLICATION_ALREADY_PENDING",
            "Duplicate pending application blocked with 409",
        )

        # 5. Privacy: staff & student blocked from viewing admin applications list and CV file
        t.assert_true(http_json(api_base, "GET", "/admin/applications", token=staff_tok)["status"] == 403, "Staff blocked from GET /admin/applications")
        t.assert_true(http_json(api_base, "GET", f"/admin/applications/{app_gv_id}/cv", token=staff_tok)["status"] == 403, "Staff blocked from downloading CV")
        t.assert_true(http_json(api_base, "GET", f"/admin/applications/{app_gv_id}/cv", token=cand_teacher["token"])["status"] == 403, "Student applicant blocked from /admin/applications/:id/cv")

        # Admin downloads real binary CV cleanly with nosniff header
        with httpx.Client(trust_env=False, timeout=10.0) as client:
            cv_resp = client.get(
                f"{api_base}/admin/applications/{app_gv_id}/cv",
                headers={"Authorization": f"Bearer {admin_tok}"},
            )
        t.assert_true(
            cv_resp.status_code == 200
            and cv_resp.content == valid_pdf
            and cv_resp.headers.get("x-content-type-options") == "nosniff",
            "Admin downloads exact private CV bytes with X-Content-Type-Options: nosniff",
        )

        # 6. Admin approves teacher application -> auto-creates teacher row, qualifications, promotes role & invalidates old JWT
        r_app_gv = http_json(
            api_base,
            "POST",
            f"/admin/applications/{app_gv_id}/decision",
            {"decision": "approved", "courseIds": [1, 2], "reason": "Đạt yêu cầu"},
            token=admin_tok,
        )
        t.assert_true(
            r_app_gv["status"] == 200
            and r_app_gv["body"]["data"]["status"] == "approved"
            and int(r_app_gv["body"]["data"]["createdTeacherId"] or 0) > 0,
            "Approving teacher application auto-creates teacher profile and promotes user",
        )
        new_teacher_id = int(r_app_gv["body"]["data"]["createdTeacherId"])
        qual_cnt = query_one(conn, "SELECT COUNT(*) AS cnt FROM teacher_qualifications WHERE teacher_id=%s", (new_teacher_id,))
        t.assert_true(int((qual_cnt or {}).get("cnt") or 0) == 2, "Auto-assigned teacher_qualifications saved (2 courses)")
        old_tok_check = http_json(api_base, "GET", "/auth/me", token=cand_teacher["token"])
        t.assert_true(
            old_tok_check["status"] == 401 and old_tok_check["body"].get("code") == "SESSION_INVALIDATED",
            "Old JWT invalidated immediately after promotion to teacher",
        )
        r_app_dup = http_json(
            api_base, "POST", f"/admin/applications/{app_gv_id}/decision", {"decision": "approved"}, token=admin_tok
        )
        t.assert_true(
            r_app_dup["status"] == 200 and r_app_dup["body"]["data"]["idempotent"] is True,
            "Duplicate approve returns 200 idempotent",
        )

        # 7. Staff application: reject requires reason -> reject -> resubmit -> approve promotes role + department
        r_sub_gvu = http_json(
            api_base,
            "POST",
            "/applications",
            {
                "targetRole": "staff",
                "department": "Phòng Tuyển sinh",
                "cvFileName": "cv-staff.pdf",
                "cvContentBase64": _b64(valid_pdf),
            },
            token=cand_staff["token"],
        )
        app_gvu_id = int(r_sub_gvu["body"]["data"]["id"])
        row_gvu = query_one(conn, "SELECT cv_storage_key FROM job_applications WHERE id=%s", (app_gvu_id,))
        assert row_gvu is not None
        created_storage_keys.append(str(row_gvu["cv_storage_key"]))

        t.assert_true(
            http_json(api_base, "POST", f"/admin/applications/{app_gvu_id}/decision", {"decision": "rejected"}, token=admin_tok)["status"] == 400,
            "Rejecting application requires reason",
        )
        t.assert_true(
            http_json(api_base, "POST", f"/admin/applications/{app_gvu_id}/decision", {"decision": "rejected", "reason": "Thiếu thông tin"}, token=admin_tok)["status"] == 200,
            "Admin rejects staff application with reason",
        )
        r_sub_gvu2 = http_json(
            api_base,
            "POST",
            "/applications",
            {
                "targetRole": "staff",
                "department": "Phòng Học vụ",
                "cvFileName": "cv-staff-v2.pdf",
                "cvContentBase64": _b64(valid_pdf),
            },
            token=cand_staff["token"],
        )
        app_gvu2_id = int(r_sub_gvu2["body"]["data"]["id"])
        row_gvu2 = query_one(conn, "SELECT cv_storage_key FROM job_applications WHERE id=%s", (app_gvu2_id,))
        assert row_gvu2 is not None
        created_storage_keys.append(str(row_gvu2["cv_storage_key"]))

        r_app_gvu = http_json(
            api_base,
            "POST",
            f"/admin/applications/{app_gvu2_id}/decision",
            {"decision": "approved", "department": "Phòng Học vụ & Đào tạo"},
            token=admin_tok,
        )
        t.assert_true(
            r_app_gvu["status"] == 200 and r_app_gvu["body"]["data"]["targetRole"] == "staff",
            "Admin approves resubmitted staff application",
        )
        staff_user_row = query_one(conn, "SELECT role, department FROM users WHERE id=%s", (cand_staff["user"]["id"],))
        t.assert_true(
            staff_user_row is not None
            and staff_user_row["role"] == "staff"
            and staff_user_row["department"] == "Phòng Học vụ & Đào tạo",
            "Approved staff user promoted with updated department",
        )

        print(f"\nADMIN01 Applications Summary: {t.passed} passed, {t.failed} failed.")
        return 0 if t.failed == 0 else 1
    finally:
        for key in created_storage_keys:
            p = STORAGE_DIR / key
            if p.exists():
                try:
                    p.unlink()
                except OSError:
                    pass
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
