from __future__ import annotations

import os
import secrets
import sys
from pathlib import Path

import bcrypt

_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_ROOT = _TESTS_DIR.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))
if str(_TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(_TESTS_DIR))

from fastapi.testclient import TestClient

from app.config import (
    DEFAULT_DEV_JWT_SECRET,
    can_auto_activate_registration,
    validate_runtime_config,
)
from app.core.audit import record_audit_log_strict
from app.core.auth import (
    cleanup_inactive_pending_registrations,
    hash_user_password,
    is_local_dev_host,
    issue_access_token,
    normalize_vn_phone,
    reject_pending_link_request,
    verify_user_password,
)
from app.main import app
from app.db import (
    begin_tx,
    commit_tx,
    create_connection,
    execute_stmt,
    in_transaction,
    query_one,
    query_scalar,
    rollback_tx,
)
from qa_helpers import TestTracker, enforce_isolated_qa_env, http_json, parallel_post


def main() -> int:
    api_base = enforce_isolated_qa_env("test_auth03_backend.py")
    t = TestTracker()
    conn = create_connection()
    run_tag = "auth03_" + secrets.token_hex(3)
    created_emails: list[str] = []
    created_student_ids: list[int] = []

    def cleanup() -> None:
        if created_emails:
            placeholders = ",".join(["%s"] * len(created_emails))
            execute_stmt(
                conn,
                f"DELETE FROM student_link_requests WHERE requested_email IN ({placeholders})",
                created_emails,
            )
            execute_stmt(
                conn,
                f"DELETE FROM students WHERE email IN ({placeholders})",
                created_emails,
            )
            execute_stmt(
                conn,
                "DELETE FROM audit_logs WHERE detail LIKE %s",
                (f"%{run_tag}%",),
            )
            execute_stmt(
                conn,
                f"DELETE FROM users WHERE email IN ({placeholders})",
                created_emails,
            )
        if created_student_ids:
            in_ids = ",".join(str(int(x)) for x in created_student_ids)
            execute_stmt(conn, f"DELETE FROM students WHERE id IN ({in_ids})")
        execute_stmt(conn, "DELETE FROM auth_rate_limits")

    try:
        execute_stmt(conn, "DELETE FROM auth_rate_limits")

        # 1. Unit checks: helper functions exist (phone normalization, Argon2id hashing, strict audit rollback)
        t.assert_true(
            callable(normalize_vn_phone), "Helper normalize_vn_phone() exists"
        )
        t.assert_true(
            callable(hash_user_password), "Helper hash_user_password() exists"
        )
        t.assert_true(
            callable(record_audit_log_strict),
            "Helper record_audit_log_strict() exists",
        )
        t.assert_true(
            callable(cleanup_inactive_pending_registrations),
            "Helper cleanup_inactive_pending_registrations() exists",
        )

        t.assert_true(
            normalize_vn_phone("+84 912-345-678") == "0912345678",
            "Normalizes +84 with spaces/hyphens to 0912345678",
        )
        t.assert_true(
            normalize_vn_phone("0912 345 678") == "0912345678",
            "Normalizes 0xxx with spaces to 0912345678",
        )
        t.assert_true(
            normalize_vn_phone("12345") is None, "Rejects invalid short phone"
        )

        long_pass = "Ifbbpro_Secure_Passphrase_2026_Long_" + ("X" * 60)  # > 72 bytes
        pw_hash = hash_user_password(long_pass)
        t.assert_true(
            pw_hash.startswith("$argon2id$"),
            "Uses Argon2id hashing",
        )
        t.assert_true(
            verify_user_password(long_pass, pw_hash),
            "Verifies >72-byte password accurately",
        )
        t.assert_true(
            not verify_user_password(long_pass + "Y", pw_hash),
            "Does NOT truncate password at 72 bytes",
        )

        # 2. Strict audit log transaction rollback test
        rollback_email = f"{run_tag}_rollback@ifbbpro.edu.vn"
        created_emails.append(rollback_email)
        rolled_back = False
        begin_tx(conn)
        try:
            tmp_uid, _ = execute_stmt(
                conn,
                "INSERT INTO users (email, password_hash, full_name, role, is_active, account_status) VALUES (%s, 'x', 'Rollback Test', 'student', 1, 'active')",
                (rollback_email,),
            )
            record_audit_log_strict(
                conn,
                {"id": 999999999, "fullName": "Ghost", "role": "student"},
                "TEST_FAIL",
                "users",
                tmp_uid,
                "Should fail FK",
            )
            commit_tx(conn)
        except Exception:
            if in_transaction(conn):
                rollback_tx(conn)
            rolled_back = True

        chk_cnt = int(
            query_scalar(
                conn, "SELECT COUNT(*) FROM users WHERE email = %s", (rollback_email,)
            )
            or 0
        )
        t.assert_true(
            rolled_back and chk_cnt == 0,
            "Transaction rolls back user creation when record_audit_log_strict fails",
        )

        # 3. Case A: Brand new student registration + privilege escalation block
        email_a = f"{run_tag}_casea@ifbbpro.edu.vn"
        created_emails.append(email_a)
        pass_a = "HocVienMoi_Ifbbpro_2026!@#"
        res_a = http_json(
            api_base,
            "POST",
            "/auth/register",
            {
                "fullName": "Học Viên Mới Case A",
                "email": email_a.upper(),
                "phone": "+84 918-222-333",
                "password": pass_a,
                "passwordConfirm": pass_a,
                "role": "admin",
                "isActive": 1,
            },
        )
        t.assert_true(
            res_a["status"] == 201,
            f"Case A returns HTTP 201 Created (got {res_a['status']})",
        )
        t.assert_true(
            res_a["body"].get("data", {}).get("status") == "ACTIVE",
            "Case A status is ACTIVE",
        )
        token_a = res_a["body"].get("data", {}).get("token") or ""
        t.assert_true(bool(token_a), "Case A issues JWT after commit")
        t.assert_true(
            res_a["body"].get("data", {}).get("user", {}).get("role") == "student",
            "Privilege escalation blocked: role forced to student",
        )

        if token_a:
            me_res = http_json(api_base, "GET", "/auth/me", token=token_a)
            t.assert_true(
                me_res["status"] == 200
                and me_res["body"].get("data", {}).get("user", {}).get("email")
                == email_a,
                "GET /auth/me succeeds with Case A JWT",
            )

        stu_row = query_one(
            conn,
            "SELECT user_id, phone, student_code FROM students WHERE email = %s",
            (email_a,),
        )
        t.assert_true(
            stu_row is not None
            and stu_row["phone"] == "0918222333"
            and stu_row["user_id"] is not None,
            "Case A creates linked student with normalized phone 0918222333",
        )

        aud_detail = str(
            query_scalar(
                conn,
                "SELECT detail FROM audit_logs WHERE action = 'REGISTER_STUDENT_ACTIVE' ORDER BY id DESC LIMIT 1",
            )
            or ""
        )
        t.assert_true(
            aud_detail != "" and pass_a not in aud_detail,
            "Audit log recorded for Case A and contains NO plaintext password",
        )

        # 4. Duplicate email registration -> 409 EMAIL_ALREADY_EXISTS
        res_dup = http_json(
            api_base,
            "POST",
            "/auth/register",
            {
                "fullName": "Trùng Email",
                "email": email_a,
                "phone": "0918222444",
                "password": pass_a,
                "passwordConfirm": pass_a,
            },
        )
        t.assert_true(
            res_dup["status"] == 409
            and res_dup["body"].get("code") == "EMAIL_ALREADY_EXISTS",
            "Duplicate email returns 409 EMAIL_ALREADY_EXISTS",
        )

        # 5. Validation errors
        execute_stmt(conn, "DELETE FROM auth_rate_limits")
        res_invalid = http_json(
            api_base,
            "POST",
            "/auth/register",
            {
                "fullName": "A",
                "email": "not-an-email",
                "phone": "123",
                "password": "Abc!12",
                "passwordConfirm": "Different123!",
            },
        )
        err_details = res_invalid["body"].get("details", {})
        t.assert_true(
            res_invalid["status"] == 400
            and all(
                k in err_details
                for k in ("fullName", "email", "phone", "password", "passwordConfirm")
            ),
            "Validation returns 400 with field-level details for fullName, email, phone, password (<8), passwordConfirm",
        )

        execute_stmt(conn, "DELETE FROM auth_rate_limits")
        res_no_upper = http_json(
            api_base,
            "POST",
            "/auth/register",
            {
                "fullName": "Học Viên Test",
                "email": f"{run_tag}_noupper@ifbbpro.edu.vn",
                "phone": "0918222333",
                "password": "matkhau!123",
                "passwordConfirm": "matkhau!123",
            },
        )
        t.assert_true(
            res_no_upper["status"] == 400
            and "password" in res_no_upper["body"].get("details", {}),
            "Validation rejects password without uppercase letter (400)",
        )

        execute_stmt(conn, "DELETE FROM auth_rate_limits")
        res_no_special = http_json(
            api_base,
            "POST",
            "/auth/register",
            {
                "fullName": "Học Viên Test",
                "email": f"{run_tag}_nospecial@ifbbpro.edu.vn",
                "phone": "0918222333",
                "password": "MatKhau1234",
                "passwordConfirm": "MatKhau1234",
            },
        )
        t.assert_true(
            res_no_special["status"] == 400
            and "password" in res_no_special["body"].get("details", {}),
            "Validation rejects password without special character (400)",
        )

        # 6. Case B: Existing unlinked student record -> 202 PENDING_VERIFICATION
        execute_stmt(conn, "DELETE FROM auth_rate_limits")
        email_b = f"{run_tag}_caseb@ifbbpro.edu.vn"
        created_emails.append(email_b)
        pre_stu_id, _ = execute_stmt(
            conn,
            "INSERT INTO students (user_id, student_code, full_name, phone, email, status) VALUES (NULL, %s, 'Hồ Sơ Cũ Giáo Vụ Tạo', '0909111222', %s, 'active')",
            ("HV-B" + secrets.token_hex(2).upper(), email_b),
        )
        created_student_ids.append(pre_stu_id)

        attacker_pass = "Unverified_Requester_Pass_2026!"
        res_b = http_json(
            api_base,
            "POST",
            "/auth/register",
            {
                "fullName": "Người Đăng Ký Chưa Xác Minh",
                "email": email_b,
                "phone": "0909111222",
                "password": attacker_pass,
                "passwordConfirm": attacker_pass,
            },
        )
        t.assert_true(
            res_b["status"] == 202
            and res_b["body"].get("data", {}).get("status") == "PENDING_VERIFICATION",
            f"Case B returns 202 PENDING_VERIFICATION (got {res_b['status']} {res_b['raw']})",
        )
        t.assert_true(
            not res_b["body"].get("data", {}).get("token"), "Case B issues NO JWT"
        )

        row_stu_b = query_one(
            conn,
            "SELECT COUNT(*) AS cnt, MAX(user_id) AS uid FROM students WHERE email = %s",
            (email_b,),
        )
        t.assert_true(
            row_stu_b is not None
            and int(row_stu_b["cnt"]) == 1
            and row_stu_b["uid"] is None,
            "Case B does NOT auto-link user_id and creates NO duplicate student row",
        )

        user_row_b = query_one(
            conn,
            "SELECT id, password_hash, is_active, account_status, verification_expires_at FROM users WHERE email = %s",
            (email_b,),
        )
        t.assert_true(
            user_row_b is not None
            and int(user_row_b["is_active"]) == 0
            and user_row_b["account_status"] == "pending_verification"
            and user_row_b["verification_expires_at"] is not None
            and not verify_user_password(
                attacker_pass, str(user_row_b["password_hash"])
            ),
            "Case B sets account_status=pending_verification, sets expiry, and NEVER stores unverified requester password",
        )

        login_b = http_json(
            api_base,
            "POST",
            "/auth/login",
            {"email": email_b, "password": attacker_pass},
        )
        t.assert_true(
            login_b["status"] == 403
            and login_b["body"].get("code") == "ACCOUNT_PENDING_VERIFICATION",
            "Login to pending_verification account is blocked with 403 ACCOUNT_PENDING_VERIFICATION",
        )

        execute_stmt(conn, "DELETE FROM auth_rate_limits")
        admin_row = query_one(
            conn, "SELECT id, email, role FROM users WHERE role = 'admin' LIMIT 1"
        )
        assert admin_row is not None
        admin_token = issue_access_token(admin_row)
        if user_row_b is not None:
            adm_activate = http_json(
                api_base,
                "PATCH",
                f"/admin/users/{int(user_row_b['id'])}/role",
                {"role": "student", "isActive": True},
                token=admin_token,
            )
            t.assert_true(
                adm_activate["status"] == 403
                and adm_activate["body"].get("code") == "PENDING_VERIFICATION_LOCKED",
                "Admin normal user management CANNOT activate pending_verification account (403 PENDING_VERIFICATION_LOCKED)",
            )

        # 7. Pending verification expiration releases email while preserving history
        if user_row_b is not None:
            execute_stmt(
                conn,
                "UPDATE users SET verification_expires_at = DATE_SUB(NOW(), INTERVAL 1 HOUR) WHERE id = %s",
                (int(user_row_b["id"]),),
            )
            execute_stmt(
                conn,
                "UPDATE student_link_requests SET expires_at = DATE_SUB(NOW(), INTERVAL 1 HOUR) WHERE requested_email = %s",
                (email_b,),
            )
            cleanup_inactive_pending_registrations(conn, email_b)

            after_exp_user = int(
                query_scalar(
                    conn, "SELECT COUNT(*) FROM users WHERE email = %s", (email_b,)
                )
                or 0
            )
            req_history = query_one(
                conn,
                "SELECT status, user_id FROM student_link_requests WHERE requested_email = %s ORDER BY id DESC LIMIT 1",
                (email_b,),
            )
            t.assert_true(
                after_exp_user == 0
                and req_history is not None
                and req_history["status"] == "expired"
                and req_history["user_id"] is None,
                "Expired pending verification releases users.email while preserving student_link_requests history (status=expired)",
            )

        # 8. Case C: Multiple student records with same email
        execute_stmt(conn, "DELETE FROM auth_rate_limits")
        email_c = f"{run_tag}_casec@ifbbpro.edu.vn"
        created_emails.append(email_c)
        for idx in (1, 2):
            sid, _ = execute_stmt(
                conn,
                "INSERT INTO students (user_id, student_code, full_name, phone, email, status) VALUES (NULL, %s, %s, '0909333444', %s, 'active')",
                (
                    f"HV-C{idx}" + secrets.token_hex(2).upper()[:3],
                    f"Học Viên Trùng {idx}",
                    email_c,
                ),
            )
            created_student_ids.append(sid)

        res_c = http_json(
            api_base,
            "POST",
            "/auth/register",
            {
                "fullName": "Đăng Ký Trùng Nhiều Hồ Sơ",
                "email": email_c,
                "phone": "0909333444",
                "password": pass_a,
                "passwordConfirm": pass_a,
            },
        )
        req_c_row = query_one(
            conn,
            "SELECT id, match_case, candidate_student_id FROM student_link_requests WHERE requested_email = %s ORDER BY id DESC LIMIT 1",
            (email_c,),
        )
        t.assert_true(
            res_c["status"] == 202
            and req_c_row is not None
            and req_c_row["match_case"] == "multiple_or_linked"
            and req_c_row["candidate_student_id"] is None,
            "Case C (multiple matching students) queues multiple_or_linked with NULL candidate_student_id",
        )

        # 8b. Rejecting pending verification request releases email
        if req_c_row is not None:
            reject_pending_link_request(
                conn,
                int(req_c_row["id"]),
                int(admin_row["id"]),
                "Không khớp thông tin xác minh",
            )
            after_rej_u = int(
                query_scalar(
                    conn, "SELECT COUNT(*) FROM users WHERE email = %s", (email_c,)
                )
                or 0
            )
            rej_history = query_one(
                conn,
                "SELECT status, user_id FROM student_link_requests WHERE id = %s",
                (int(req_c_row["id"]),),
            )
            t.assert_true(
                after_rej_u == 0
                and rej_history is not None
                and rej_history["status"] == "rejected"
                and rej_history["user_id"] is None,
                "Rejected pending verification releases users.email while preserving student_link_requests history (status=rejected)",
            )

        # 8c. Distinguish Admin-disabled account from pending_verification
        uid_a = int(
            query_scalar(conn, "SELECT id FROM users WHERE email = %s", (email_a,))
            or 0
        )
        if uid_a > 0:
            disable_res = http_json(
                api_base,
                "PATCH",
                f"/admin/users/{uid_a}/role",
                {"role": "student", "isActive": False},
                token=admin_token,
            )
            disabled_login = http_json(
                api_base,
                "POST",
                "/auth/login",
                {"email": email_a, "password": pass_a},
            )
            t.assert_true(
                disable_res["status"] == 200
                and disabled_login["status"] == 403
                and disabled_login["body"].get("code") == "ACCOUNT_DISABLED",
                "Admin-disabled account returns 403 ACCOUNT_DISABLED (distinct from ACCOUNT_PENDING_VERIFICATION)",
            )

        # 8d. BUG-12: Server-side environment, JWT secret validation & closed production registration
        prev_app_env = os.environ.get("IFBBPRO_APP_ENV")
        prev_jwt_secret = os.environ.get("IFBBPRO_JWT_SECRET")
        prev_email_ver = os.environ.get("IFBBPRO_EMAIL_VERIFICATION_ENABLED")
        prev_sim = os.environ.get("IFBBPRO_SIMULATE_NON_LOCALHOST")
        try:
            os.environ.pop("IFBBPRO_APP_ENV", None)
            os.environ.pop("IFBBPRO_SIMULATE_NON_LOCALHOST", None)
            unset_validate_rejected = False
            try:
                validate_runtime_config()
            except ValueError:
                unset_validate_rejected = True
            unset_reg_rejected = False
            try:
                can_auto_activate_registration()
            except ValueError:
                unset_reg_rejected = True
            unset_startup_failed = False
            try:
                with TestClient(app):
                    pass
            except ValueError:
                unset_startup_failed = True
            t.assert_true(
                unset_validate_rejected and unset_reg_rejected and unset_startup_failed,
                "BUG-12: Startup, config check, and registration gate fail closed when IFBBPRO_APP_ENV is unset",
            )

            os.environ["IFBBPRO_APP_ENV"] = "staging"
            invalid_env_rejected = False
            try:
                validate_runtime_config()
            except ValueError:
                invalid_env_rejected = True
            t.assert_true(
                invalid_env_rejected,
                "BUG-12: Rejects unknown IFBBPRO_APP_ENV values (fail-closed)",
            )

            os.environ["IFBBPRO_APP_ENV"] = "production"
            os.environ["IFBBPRO_JWT_SECRET"] = DEFAULT_DEV_JWT_SECRET
            default_prod_secret_rejected = False
            try:
                validate_runtime_config()
            except ValueError:
                default_prod_secret_rejected = True
            t.assert_true(
                default_prod_secret_rejected,
                "BUG-12: Rejects default dev JWT secret when IFBBPRO_APP_ENV=production",
            )

            # Startup lifespan must also fail fast when production uses default JWT secret
            startup_failed = False
            try:
                with TestClient(app):
                    pass
            except ValueError:
                startup_failed = True
            t.assert_true(
                startup_failed,
                "BUG-12: FastAPI startup fails fast in production when JWT secret is default/weak",
            )

            os.environ["IFBBPRO_JWT_SECRET"] = "ProdStrongSecretKey_AtLeast_32Bytes_2026!"
            os.environ["IFBBPRO_EMAIL_VERIFICATION_ENABLED"] = "true"
            t.assert_true(
                can_auto_activate_registration() is False
                and is_local_dev_host("localhost") is False,
                "BUG-12: Production ignores Host=localhost and single email_verification_enabled flag until real OTP/Link exists",
            )

            execute_stmt(conn, "DELETE FROM auth_rate_limits")
            prod_email = f"{run_tag}_prod@ifbbpro.edu.vn"
            created_emails.append(prod_email)
            with TestClient(app) as prod_client:
                prod_reg = prod_client.post(
                    "/auth/register",
                    json={
                        "fullName": "Production Blocked User",
                        "email": prod_email,
                        "phone": "0912333444",
                        "password": pass_a,
                        "passwordConfirm": pass_a,
                    },
                    headers={"Host": "localhost:8000"},
                )
            prod_user_cnt = int(
                query_scalar(
                    conn, "SELECT COUNT(*) FROM users WHERE email = %s", (prod_email,)
                )
                or 0
            )
            t.assert_true(
                prod_reg.status_code == 503
                and prod_reg.json().get("code") == "EMAIL_VERIFICATION_REQUIRED"
                and prod_user_cnt == 0,
                "BUG-12: Production blocks self-registration with 503 EMAIL_VERIFICATION_REQUIRED even with Host=localhost & flag=true, creating 0 users",
            )
        finally:
            for key, prev_val in (
                ("IFBBPRO_APP_ENV", prev_app_env),
                ("IFBBPRO_JWT_SECRET", prev_jwt_secret),
                ("IFBBPRO_EMAIL_VERIFICATION_ENABLED", prev_email_ver),
                ("IFBBPRO_SIMULATE_NON_LOCALHOST", prev_sim),
            ):
                if prev_val is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = prev_val

        # Tampered JWT rejected with 401 INVALID_TOKEN
        tampered_me = http_json(
            api_base, "GET", "/auth/me", token=admin_token + "tampered"
        )
        t.assert_true(
            tampered_me["status"] == 401
            and tampered_me["body"].get("code") == "INVALID_TOKEN",
            "BUG-12: Tampered JWT signature rejected with 401 INVALID_TOKEN",
        )

        # 9. Concurrent registration test (2 parallel HTTP requests for same brand-new email)
        execute_stmt(conn, "DELETE FROM auth_rate_limits")
        email_conc = f"{run_tag}_concurrent@ifbbpro.edu.vn"
        created_emails.append(email_conc)
        conc_results = parallel_post(
            api_base,
            "/auth/register",
            {
                "fullName": "Học Viên Đồng Thời",
                "email": email_conc,
                "phone": "0915666777",
                "password": pass_a,
                "passwordConfirm": pass_a,
            },
            workers=2,
        )
        codes = sorted(r["status"] for r in conc_results)
        cnt_u = int(
            query_scalar(
                conn, "SELECT COUNT(*) FROM users WHERE email = %s", (email_conc,)
            )
            or 0
        )
        cnt_s = int(
            query_scalar(
                conn, "SELECT COUNT(*) FROM students WHERE email = %s", (email_conc,)
            )
            or 0
        )
        t.assert_true(
            codes == [201, 409] and cnt_u == 1 and cnt_s == 1,
            f"Concurrent registrations: exactly 1 succeeds (201) and 1 fails (409), creating 1 user and 1 student (got codes={codes})",
        )

        # 10. Rate limit check on repeated failed logins -> 429 TOO_MANY_ATTEMPTS
        execute_stmt(conn, "DELETE FROM auth_rate_limits")
        last_login_code = 0
        for attempt in range(1, 7):
            r = http_json(
                api_base,
                "POST",
                "/auth/login",
                {
                    "email": "hv.an@ifbbpro.edu.vn",
                    "password": f"WrongPasswordAttempt_{attempt}",
                },
            )
            last_login_code = r["status"]
        t.assert_true(
            last_login_code == 429,
            "Repeated failed logins trigger HTTP 429 rate limiting",
        )
        execute_stmt(conn, "DELETE FROM auth_rate_limits")

        # 11. Regression AUTH01: dynamic legacy PHP $2y$ bcrypt account logs in cleanly
        legacy_email = f"{run_tag}_legacy@ifbbpro.edu.vn"
        created_emails.append(legacy_email)
        legacy_pass = "Legacy_" + secrets.token_hex(3)
        legacy_hash_2b = bcrypt.hashpw(
            legacy_pass.encode("utf-8"), bcrypt.gensalt()
        ).decode("ascii")
        legacy_hash_2y = "$2y$" + legacy_hash_2b[4:]
        execute_stmt(
            conn,
            "INSERT INTO users (email, password_hash, full_name, role, is_active, account_status) VALUES (%s, %s, 'Legacy Bcrypt Student', 'student', 1, 'active')",
            (legacy_email, legacy_hash_2y),
        )
        legacy_login = http_json(
            api_base,
            "POST",
            "/auth/login",
            {"email": legacy_email, "password": legacy_pass},
        )
        t.assert_true(
            legacy_login["status"] == 200
            and bool(legacy_login["body"].get("data", {}).get("token")),
            "AUTH01 regression: legacy $2y$ bcrypt account (<15-char password) logs in cleanly",
        )

        # 12. Regression AUTH02: Admin blocked from creating refund request (maker-checker)
        adm_refund = http_json(
            api_base,
            "POST",
            "/staff/refunds",
            {"invoiceId": 1, "amount": 50000, "reason": "Test"},
            token=admin_token,
        )
        t.assert_true(
            adm_refund["status"] == 403,
            "AUTH02 regression: Admin remains blocked from creating refund requests (403 Maker-Checker)",
        )
    finally:
        cleanup()
        conn.close()

    print(f"\nSummary: {t.passed} passed, {t.failed} failed.")
    return 1 if t.failed > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
