from __future__ import annotations

import secrets
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pymysql

_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_ROOT = _TESTS_DIR.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))
if str(_TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(_TESTS_DIR))

from app.config import load_app_config  # noqa: E402
from app.core.auth import issue_access_token  # noqa: E402
from app.core.schedule_helpers import get_app_timezone  # noqa: E402
from qa_helpers import TestTracker, enforce_isolated_qa_env, http_json  # noqa: E402


def _connect_qa_db() -> pymysql.connections.Connection:
    cfg = load_app_config()["db"]
    return pymysql.connect(
        host=cfg["host"],
        port=int(cfg["port"]),
        user=cfg["user"],
        password=cfg["pass"],
        database=cfg["name"],
        charset="utf8mb4",
        autocommit=True,
        cursorclass=pymysql.cursors.DictCursor,
        init_command="SET time_zone = '+07:00'",
    )


def _register_student(api_base: str, label: str, phone: str) -> dict[str, Any]:
    email = f"{label}.{secrets.token_hex(4)}@qa.local"
    pw = "QaPass!123"
    res = http_json(
        api_base,
        "POST",
        "/auth/register",
        {
            "fullName": f"Học viên {label}",
            "email": email,
            "phone": phone,
            "password": pw,
            "passwordConfirm": pw,
        },
    )
    assert res["status"] == 201, f"Register {label} failed: {res}"
    return {
        "email": email,
        "password": pw,
        "token": res["body"]["data"]["token"],
        "user": res["body"]["data"]["user"],
    }


def _token_for_role(conn: pymysql.connections.Connection, email: str) -> str:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, email, role, session_version FROM users WHERE email = %s LIMIT 1",
            (email,),
        )
        row = cur.fetchone()
    assert row is not None, f"Seeded user not found: {email}"
    return issue_access_token(row)


def _parallel_requests(
    calls: list[tuple[str, str, str, dict[str, Any] | None, str | None]]
) -> list[dict[str, Any]]:
    barrier = threading.Barrier(len(calls))

    def _run(spec: tuple[str, str, str, dict[str, Any] | None, str | None]) -> dict[str, Any]:
        api_base, method, path, payload, token = spec
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        with httpx.Client(trust_env=False, timeout=15.0) as client:
            barrier.wait()
            resp = client.request(method, f"{api_base}{path}", json=payload, headers=headers)
        try:
            body = resp.json()
        except Exception:
            body = {}
        return {"status": resp.status_code, "body": body if isinstance(body, dict) else {}}

    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        return list(pool.map(_run, calls))


def main() -> int:
    api_base = enforce_isolated_qa_env("test_auth05_profiles_and_enrollment_qa.py")
    t = TestTracker()
    conn = _connect_qa_db()

    try:
        # 1. Mint tokens for seeded staff & teacher accounts (matching test_endpoints_smoke.py)
        staff_token = _token_for_role(conn, "giaovu@ifbbpro.edu.vn")
        teacher_token = _token_for_role(conn, "gv.anh@ifbbpro.edu.vn")

        # 2. Create 3 fresh students for concurrency, pending gating, exam & profile tests
        st_a = _register_student(api_base, "RaceA", "0911111222")
        st_b = _register_student(api_base, "RaceB", "0911111333")
        st_c = _register_student(api_base, "FlowC", "0911111444")

        # 3. Create a class with max_students = 1 to test last-seat race condition
        course_code = f"QA-CRS-{secrets.token_hex(3).upper()}"
        class_code = f"QA-ONE-{secrets.token_hex(3).upper()}"
        today = datetime.now(get_app_timezone())
        today_ymd = today.strftime("%Y-%m-%d")
        past_ymd = (today - timedelta(days=3)).strftime("%Y-%m-%d")
        future_ymd = (today + timedelta(days=5)).strftime("%Y-%m-%d")

        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO courses
                   (course_code, language_group, title, summary, level_label,
                    original_fee, promo_fee, discount_percent, enrollment_status, thumbnail_url)
                   VALUES (%s, 'IELTS', 'QA Course Fee Snapshot', 'Summary', 'Mid',
                           5000000, 3500000, 30, 'open', '/images/course-academic.jpg')""",
                (course_code,),
            )
            course_id = int(cur.lastrowid)

            cur.execute(
                """INSERT INTO classes
                   (course_id, teacher_id, class_code, campus, room, start_date, max_students, status)
                   VALUES (%s, 1, %s, 'Cơ sở 1', 'P.901', %s, 1, 'open')""",
                (course_id, class_code, today_ymd),
            )
            race_class_id = int(cur.lastrowid)

            # Active check-in session inside the race class
            start_now = (today - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")
            end_now = (today + timedelta(minutes=90)).strftime("%Y-%m-%d %H:%M:%S")
            cur.execute(
                """INSERT INTO schedules
                   (class_id, schedule_type, schedule_code, title, event_date, time_slot,
                    start_at, end_at, location, registration_status, session_status, checkin_open, summary)
                   VALUES (%s, 'class_session', %s, 'QA Active Session', %s, '08:00 - 23:00',
                           %s, %s, 'P.901', 'open', 'scheduled', 1, 'Test session')""",
                (race_class_id, f"SCH-{secrets.token_hex(3).upper()}", today_ymd, start_now, end_now),
            )
            race_schedule_id = int(cur.lastrowid)

        # ---- Scenario 1: Last-seat concurrency race ----
        race_results = _parallel_requests(
            [
                (api_base, "POST", "/student/enrollments", {"classId": race_class_id}, st_a["token"]),
                (api_base, "POST", "/student/enrollments", {"classId": race_class_id}, st_b["token"]),
            ]
        )
        statuses = sorted(r["status"] for r in race_results)
        t.assert_true(
            statuses == [201, 409],
            f"Last-seat race allows strictly 1 success (got statuses={statuses})",
        )
        winner_idx = 0 if race_results[0]["status"] == 201 else 1
        loser_idx = 1 - winner_idx
        winner = st_a if winner_idx == 0 else st_b
        loser = st_b if winner_idx == 0 else st_a
        winner_enr_id = int(race_results[winner_idx]["body"]["data"]["id"])
        t.assert_true(
            race_results[loser_idx]["body"].get("code") == "CLASS_FULL",
            f"Loser of last-seat race receives CLASS_FULL (got {race_results[loser_idx]['body'].get('code')})",
        )

        # ---- Scenario 2: pending reserves seat, blocks learning/attendance/grading ----
        dash_w = http_json(api_base, "GET", "/student/dashboard", token=winner["token"])
        dash_classes = dash_w["body"]["data"]["classes"]
        dash_schedules = dash_w["body"]["data"]["schedules"]
        dash_grades = dash_w["body"]["data"]["grades"]
        t.assert_true(
            dash_w["status"] == 200
            and any(c["id"] == race_class_id and c["enrollmentStatus"] == "pending" for c in dash_classes)
            and all(s["classId"] != race_class_id for s in dash_schedules)
            and all(g["classCode"] != class_code for g in dash_grades),
            "Pending enrollment visible in dashboard classes, excluded from schedules and grades",
        )

        checkin_pending = http_json(
            api_base,
            "POST",
            "/student/attendance/check-in",
            {"scheduleId": race_schedule_id},
            token=winner["token"],
        )
        t.assert_true(
            checkin_pending["status"] == 403
            and checkin_pending["body"].get("code") == "CLASS_ACCESS_DENIED",
            f"Pending enrollment blocked from self check-in (got {checkin_pending['status']} {checkin_pending['body'].get('code')})",
        )

        tc_detail_before = http_json(
            api_base, "GET", f"/teacher/classes/{race_class_id}", token=teacher_token
        )
        t.assert_true(
            tc_detail_before["status"] == 200
            and len(tc_detail_before["body"]["data"]["students"]) == 0,
            "Teacher class roster excludes pending enrollments",
        )

        tc_mark_pending = http_json(
            api_base,
            "POST",
            f"/teacher/classes/{race_class_id}/attendance",
            {
                "studentId": winner["user"]["studentId"],
                "scheduleId": race_schedule_id,
                "status": "present",
            },
            token=teacher_token,
        )
        t.assert_true(
            tc_mark_pending["status"] == 403,
            f"Teacher attendance mark blocked for pending enrollment (got {tc_mark_pending['status']})",
        )

        tc_grade_pending = http_json(
            api_base,
            "POST",
            f"/teacher/classes/{race_class_id}/grades",
            {"enrollmentId": winner_enr_id, "midtermScore": 8.0, "finalScore": 8.0},
            token=teacher_token,
        )
        t.assert_true(
            tc_grade_pending["status"] == 403,
            f"Teacher grade save blocked for pending enrollment (got {tc_grade_pending['status']})",
        )

        # ---- Scenario 3: cancelled -> pending reuse; reserved/transferred blocked ----
        cancel_res = http_json(
            api_base,
            "POST",
            f"/staff/enrollments/{winner_enr_id}/decision",
            {"decision": "cancelled"},
            token=staff_token,
        )
        t.assert_true(
            cancel_res["status"] == 200 and cancel_res["body"]["data"]["status"] == "cancelled",
            "Staff cancels pending enrollment and frees seat",
        )

        # Re-enroll same student -> should reuse same enrollment row!
        re_enroll = http_json(
            api_base,
            "POST",
            "/student/enrollments",
            {"classId": race_class_id},
            token=winner["token"],
        )
        t.assert_true(
            re_enroll["status"] == 201
            and int(re_enroll["body"]["data"]["id"]) == winner_enr_id
            and re_enroll["body"]["data"]["status"] == "pending",
            "Re-enrolling after cancelled reuses existing enrollment row (cancelled -> pending)",
        )

        # Put loser into reserved state -> enrolling should be blocked with ENROLLMENT_STATUS_LOCKED
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO enrollments (student_id, class_id, status) VALUES (%s, %s, 'reserved')",
                (loser["user"]["studentId"], race_class_id),
            )
        locked_enr = http_json(
            api_base,
            "POST",
            "/student/enrollments",
            {"classId": race_class_id},
            token=loser["token"],
        )
        t.assert_true(
            locked_enr["status"] == 409
            and locked_enr["body"].get("code") == "ENROLLMENT_STATUS_LOCKED",
            "Reserved enrollment blocks self-enrollment overwrite",
        )

        # ---- Scenario 5: Fee snapshot, idempotent approval, opposite 409, RBAC 403 ----
        # Change course promo_fee AFTER student submitted enrollment at 3,500,000
        with conn.cursor() as cur:
            cur.execute("UPDATE courses SET promo_fee = 4200000 WHERE id = %s", (course_id,))

        # RBAC: teacher & student forbidden from approving enrollments
        t_forb = http_json(
            api_base,
            "POST",
            f"/staff/enrollments/{winner_enr_id}/decision",
            {"decision": "confirmed"},
            token=teacher_token,
        )
        s_forb = http_json(
            api_base,
            "POST",
            f"/staff/enrollments/{winner_enr_id}/decision",
            {"decision": "confirmed"},
            token=winner["token"],
        )
        t.assert_true(
            t_forb["status"] == 403 and s_forb["status"] == 403,
            "Teacher and Student receive 403 on staff enrollment approval endpoint",
        )

        # Approve twice (idempotent retry)
        approve_1 = http_json(
            api_base,
            "POST",
            f"/staff/enrollments/{winner_enr_id}/decision",
            {"decision": "confirmed"},
            token=staff_token,
        )
        approve_2 = http_json(
            api_base,
            "POST",
            f"/staff/enrollments/{winner_enr_id}/decision",
            {"decision": "confirmed"},
            token=staff_token,
        )
        expected_code = f"PT-ENR-{winner_enr_id:06d}"
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM tuition_invoices WHERE enrollment_id = %s",
                (winner_enr_id,),
            )
            inv_count = int((cur.fetchone() or {}).get("cnt") or 0)

        t.assert_true(
            approve_1["status"] == 200
            and approve_1["body"]["data"]["invoiceCode"] == expected_code
            and int(approve_1["body"]["data"]["amountDue"]) == 3500000
            and approve_2["status"] == 200
            and approve_2["body"]["data"]["idempotent"] is True
            and inv_count == 1,
            f"Approval freezes quoted_fee (3.5M != 4.2M), uses stable invoice code {expected_code}, and idempotent retry keeps 1 invoice",
        )

        # Opposite decision on confirmed enrollment -> 409
        opp_res = http_json(
            api_base,
            "POST",
            f"/staff/enrollments/{winner_enr_id}/decision",
            {"decision": "cancelled"},
            token=staff_token,
        )
        t.assert_true(
            opp_res["status"] == 409
            and opp_res["body"].get("code") == "ENROLLMENT_ALREADY_DECIDED",
            "Opposite decision after confirmation returns 409 ENROLLMENT_ALREADY_DECIDED",
        )

        # ---- Scenario 4: Exam registration (concurrent, closing_soon, closed/past) ----
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO schedules
                   (class_id, schedule_type, schedule_code, title, event_date, time_slot,
                    start_at, end_at, location, registration_status, session_status, checkin_open, summary)
                   VALUES
                   (NULL, 'exam', %s, 'QA Future Exam Closing Soon', %s, '08:30 - 11:30',
                    %s, %s, 'Lab 1', 'closing_soon', 'scheduled', 0, 'Open exam'),
                   (NULL, 'exam', %s, 'QA Closed Exam', %s, '08:30 - 11:30',
                    %s, %s, 'Lab 1', 'closed', 'scheduled', 0, 'Closed exam'),
                   (NULL, 'exam', %s, 'QA Past Exam', %s, '08:30 - 11:30',
                    %s, %s, 'Lab 1', 'open', 'scheduled', 0, 'Past exam')""",
                (
                    f"EX-QA-{secrets.token_hex(2).upper()}",
                    future_ymd,
                    f"{future_ymd} 08:30:00",
                    f"{future_ymd} 11:30:00",
                    f"EX-CL-{secrets.token_hex(2).upper()}",
                    future_ymd,
                    f"{future_ymd} 08:30:00",
                    f"{future_ymd} 11:30:00",
                    f"EX-PA-{secrets.token_hex(2).upper()}",
                    past_ymd,
                    f"{past_ymd} 08:30:00",
                    f"{past_ymd} 11:30:00",
                ),
            )
            first_exam_id = int(cur.lastrowid)
            closed_exam_id = first_exam_id + 1
            past_exam_id = first_exam_id + 2

        exam_race = _parallel_requests(
            [
                (api_base, "POST", "/student/exam-registrations", {"scheduleId": first_exam_id}, st_c["token"]),
                (api_base, "POST", "/student/exam-registrations", {"scheduleId": first_exam_id}, st_c["token"]),
            ]
        )
        exam_statuses = sorted(r["status"] for r in exam_race)
        t.assert_true(
            exam_statuses == [201, 409],
            f"Concurrent closing_soon exam registration allows strictly 1 row (got {exam_statuses})",
        )

        closed_ex_res = http_json(
            api_base,
            "POST",
            "/student/exam-registrations",
            {"scheduleId": closed_exam_id},
            token=st_c["token"],
        )
        past_ex_res = http_json(
            api_base,
            "POST",
            "/student/exam-registrations",
            {"scheduleId": past_exam_id},
            token=st_c["token"],
        )
        t.assert_true(
            closed_ex_res["status"] == 400 and past_ex_res["status"] == 400,
            "Closed and past exams are rejected (400)",
        )

        # ---- Scenario 6: AUTH05 profile fallback, partial PATCH, null rules, CCCD & PII-safe audit ----
        # Verify phone fallback when users.phone IS NULL (fresh registered student has users.phone NULL, students.phone set)
        prof_get = http_json(api_base, "GET", "/auth/profile", token=st_c["token"])
        t.assert_true(
            prof_get["status"] == 200
            and prof_get["body"]["data"]["profile"]["phone"] == "0911111444"
            and prof_get["body"]["data"]["profile"]["completionPercent"] == 50,
            f"Student profile falls back to students.phone and computes 50% (2/4 required, excluding CCCD): {prof_get['body']['data']['profile']['completionPercent']}",
        )

        # Sending phone: null for student MUST fail 400
        bad_null_phone = http_json(
            api_base, "PATCH", "/auth/profile", {"phone": None}, token=st_c["token"]
        )
        t.assert_true(
            bad_null_phone["status"] == 400,
            "Student PATCH phone=null is rejected with 400",
        )

        # Partial PATCH with CCCD only should keep completionPercent at 50% and NOT leak CCCD into audit_logs
        secret_cccd = "079205009988"
        secret_addr = "999 Đường Kiểm Thử Bảo Mật"
        patch_st = http_json(
            api_base,
            "PATCH",
            "/auth/profile",
            {"idCardNumber": secret_cccd, "address": secret_addr},
            token=st_c["token"],
        )
        t.assert_true(
            patch_st["status"] == 200
            and patch_st["body"]["data"]["profile"]["phone"] == "0911111444"
            and patch_st["body"]["data"]["profile"]["completionPercent"] == 75,
            "Partial PATCH preserves omitted phone and reaches 75% (3/4 required, CCCD excluded from denominator)",
        )

        with conn.cursor() as cur:
            cur.execute(
                """SELECT detail FROM audit_logs
                   WHERE actor_user_id = %s AND action = 'UPDATE_PROFILE'
                   ORDER BY id DESC LIMIT 1""",
                (st_c["user"]["id"],),
            )
            audit_detail = str((cur.fetchone() or {}).get("detail") or "")
        t.assert_true(
            "idCardNumber" in audit_detail
            and "address" in audit_detail
            and secret_cccd not in audit_detail
            and secret_addr not in audit_detail,
            "Profile audit log records field names only without leaking plaintext CCCD or address",
        )

        # Staff PATCH phone: null IS allowed
        staff_clear_phone = http_json(
            api_base, "PATCH", "/auth/profile", {"phone": None}, token=staff_token
        )
        t.assert_true(
            staff_clear_phone["status"] == 200
            and staff_clear_phone["body"]["data"]["profile"]["phone"] is None,
            "Staff PATCH phone=null is allowed",
        )

        # ---- Scenario 7: AUTH05 change-password concurrency & JWT invalidation ----
        old_token = st_c["token"]
        weak_pw = http_json(
            api_base,
            "POST",
            "/auth/change-password",
            {
                "currentPassword": st_c["password"],
                "newPassword": "weakpassword",
                "newPasswordConfirm": "weakpassword",
            },
            token=old_token,
        )
        t.assert_true(
            weak_pw["status"] == 400,
            "Change-password rejects weak passwords matching AUTH03 policy",
        )

        pw_race = _parallel_requests(
            [
                (
                    api_base,
                    "POST",
                    "/auth/change-password",
                    {
                        "currentPassword": st_c["password"],
                        "newPassword": "NewStrong!456",
                        "newPasswordConfirm": "NewStrong!456",
                    },
                    old_token,
                ),
                (
                    api_base,
                    "POST",
                    "/auth/change-password",
                    {
                        "currentPassword": st_c["password"],
                        "newPassword": "NewStrong!789",
                        "newPasswordConfirm": "NewStrong!789",
                    },
                    old_token,
                ),
            ]
        )
        pw_statuses = sorted(r["status"] for r in pw_race)
        t.assert_true(
            pw_statuses in ([200, 409], [200, 401]),
            f"Concurrent change-password with same old JWT lets strictly 1 succeed (got {pw_statuses})",
        )
        ok_pw = next(r for r in pw_race if r["status"] == 200)
        new_token = str(ok_pw["body"]["data"]["token"])

        old_me = http_json(api_base, "GET", "/auth/me", token=old_token)
        new_me = http_json(api_base, "GET", "/auth/me", token=new_token)
        t.assert_true(
            old_me["status"] == 401
            and old_me["body"].get("code") == "SESSION_INVALIDATED"
            and new_me["status"] == 200,
            "Old JWT rejected with 401 SESSION_INVALIDATED while returned new JWT works on /auth/me",
        )
    finally:
        conn.close()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if t.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
