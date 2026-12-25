"""QA suite for TS01: Kiểm tra đầu vào theo kỹ năng và gợi ý trình độ / lớp học.

Covers:
  1. RBAC & Anti-IDOR (anon -> 401; student cannot POST -> 403; student only lists own tests & blocked 403 on another student's recommendations)
  2. Validation (missing student -> 404; 0 skills -> 400; out-of-range score -> 400; bad date -> 400; invalid courseId -> 404)
  3. All 4 level classification tiers (<4.0 Sơ cấp, 4.0-5.99 Cơ bản, 6.0-7.49 Trung cấp, >=7.5 Nâng cao) + partial skills + weakest/strongest insights
  4. Live open-class recommendation filtering:
     - Includes open/ongoing class with remaining seats
     - Excludes full class (0 seats remaining)
     - Excludes class where student is already enrolled
     - Dynamically drops class from GET /placement-tests/{id}/recommendations once class fills up
  5. Teacher & Staff creation + CREATE_PLACEMENT_TEST audit_logs verification

Only runs against isolated *_qa/*_test databases.
"""
from __future__ import annotations

import secrets
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TESTS_DIR.parent
for path_str in (str(TESTS_DIR), str(BACKEND_DIR)):
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

from qa_helpers import http_json  # noqa: E402
from schedule_qa import ScheduleQA  # noqa: E402

from app.core.auth import hash_user_password, issue_access_token  # noqa: E402
from app.db import execute_stmt, query_one  # noqa: E402


def call_api(
    t: ScheduleQA,
    role_or_token: str | None,
    method: str,
    path: str,
    expected_status: int,
    body: dict | None = None,
    expected_code: str | None = None,
    *,
    is_raw_token: bool = False,
) -> dict:
    token = (
        role_or_token
        if is_raw_token
        else (t.tokens.get(role_or_token or "") if role_or_token else None)
    )
    resp = http_json(t.api, method, path, body, token)
    payload = resp["body"]
    ok = resp["status"] == expected_status and (
        expected_code is None or payload.get("code") == expected_code
    )
    who = "custom_token" if is_raw_token else (role_or_token or "anon")
    label = f"{who} {method} {path} -> {expected_status} {expected_code or ''}"
    t.assert_true(
        ok,
        label
        if ok
        else f"{label} (got {resp['status']} {payload.get('code')} {payload.get('message')})",
    )
    return payload.get("data", {})


def main() -> int:
    t = ScheduleQA("test_ts01_placement_tests_qa.py")
    tag = secrets.token_hex(3).upper()

    created_test_ids: list[int] = []
    created_class_ids: list[int] = []
    created_student_ids: list[int] = []
    created_user_ids: list[int] = []

    try:
        # Locate seeded student (Student A) & IELTS Trung cấp course (id=1)
        st_a = query_one(t.conn, "SELECT id FROM students ORDER BY id ASC LIMIT 1")
        assert st_a is not None
        st_a_id = int(st_a["id"])

        ielts_course = query_one(
            t.conn, "SELECT id FROM courses WHERE language_group = 'IELTS' ORDER BY id ASC LIMIT 1"
        )
        assert ielts_course is not None
        ielts_course_id = int(ielts_course["id"])

        # Create Student B (with linked user account for anti-IDOR testing)
        sb_uid, _ = execute_stmt(
            t.conn,
            """INSERT INTO users (email, password_hash, full_name, role, is_active, account_status)
               VALUES (%s, %s, 'TS01 Student B', 'student', 1, 'active')""",
            (f"ts01.sb.{tag}@example.com", hash_user_password("Strong@1234")),
        )
        created_user_ids.append(sb_uid)
        st_b_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO students (user_id, student_code, full_name, phone, email, status)
               VALUES (%s, %s, 'TS01 Student B', '0913000111', %s, 'active')""",
            (sb_uid, f"HV-T1{tag}", f"ts01.sb.{tag}@example.com"),
        )
        created_student_ids.append(st_b_id)
        sb_user = query_one(
            t.conn, "SELECT id, email, role, session_version FROM users WHERE id = %s", (sb_uid,)
        )
        assert sb_user is not None
        sb_token = issue_access_token(sb_user)

        # Create 3 IELTS classes:
        # 1. CLS_OK (max_students=1, 0 occupied -> 1 seat remaining!)
        # 2. CLS_FULL (max_students=1, occupied by Student A -> 0 seats remaining!)
        # 3. CLS_ALREADY (max_students=10, Student B already confirmed -> excluded for B!)
        cls_ok_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, start_date, max_students, status)
               VALUES (%s, %s, %s, 'CS1', 'P.501', '2027-02-01', 1, 'open')""",
            (ielts_course_id, t.teacher_id, f"T1OK-{tag}"),
        )
        created_class_ids.append(cls_ok_id)

        cls_full_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, start_date, max_students, status)
               VALUES (%s, %s, %s, 'CS1', 'P.502', '2027-02-02', 1, 'open')""",
            (ielts_course_id, t.teacher_id, f"T1FL-{tag}"),
        )
        created_class_ids.append(cls_full_id)
        execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status) VALUES (%s, %s, 'confirmed')",
            (st_a_id, cls_full_id),
        )

        cls_already_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, start_date, max_students, status)
               VALUES (%s, %s, %s, 'CS1', 'P.503', '2027-02-03', 10, 'open')""",
            (ielts_course_id, t.teacher_id, f"T1AL-{tag}"),
        )
        created_class_ids.append(cls_already_id)
        execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status) VALUES (%s, %s, 'confirmed')",
            (st_b_id, cls_already_id),
        )

        # ------------------------------------------------------------------
        # 1. RBAC & Validation Checks
        # ------------------------------------------------------------------
        call_api(t, None, "GET", "/placement-tests", 401)
        call_api(t, None, "POST", "/placement-tests", 401, {})
        call_api(
            t,
            "student",
            "POST",
            "/placement-tests",
            403,
            {"studentId": st_a_id, "languageGroup": "IELTS", "listeningScore": 6.0},
        )
        call_api(
            t,
            "staff",
            "POST",
            "/placement-tests",
            404,
            {"studentId": 999999, "languageGroup": "IELTS", "listeningScore": 6.0},
            "STUDENT_NOT_FOUND",
        )
        call_api(
            t,
            "staff",
            "POST",
            "/placement-tests",
            400,
            {"studentId": st_b_id, "languageGroup": "IELTS"},
            "VALIDATION_ERROR",
        )
        call_api(
            t,
            "staff",
            "POST",
            "/placement-tests",
            400,
            {"studentId": st_b_id, "languageGroup": "IELTS", "listeningScore": 10.5},
            "VALIDATION_ERROR",
        )
        call_api(
            t,
            "staff",
            "POST",
            "/placement-tests",
            400,
            {"studentId": st_b_id, "languageGroup": "IELTS", "readingScore": -1},
            "VALIDATION_ERROR",
        )
        call_api(
            t,
            "staff",
            "POST",
            "/placement-tests",
            400,
            {
                "studentId": st_b_id,
                "languageGroup": "IELTS",
                "listeningScore": 6.0,
                "testDate": "2026-99-99",
            },
            "VALIDATION_ERROR",
        )
        call_api(
            t,
            "staff",
            "POST",
            "/placement-tests",
            404,
            {
                "studentId": st_b_id,
                "languageGroup": "IELTS",
                "listeningScore": 6.0,
                "recommendedCourseId": 999999,
            },
            "COURSE_NOT_FOUND",
        )

        # ------------------------------------------------------------------
        # 2. All 4 Level Classification Tiers + Partial Skills + Open Class Filtering
        # ------------------------------------------------------------------
        # Tier 3 (Trung cấp B1-B2): 6.5, 7.5, 6.0, 7.0 -> avg = 6.75
        t_mid = call_api(
            t,
            "staff",
            "POST",
            "/placement-tests",
            201,
            {
                "studentId": st_b_id,
                "languageGroup": "IELTS",
                "listeningScore": 6.5,
                "readingScore": 7.5,
                "writingScore": 6.0,
                "speakingScore": 7.0,
                "notes": "Cần tăng cường kỹ năng Writing Task 2",
            },
        )
        t_mid_id = int(t_mid["id"])
        created_test_ids.append(t_mid_id)

        rec_cls_ids = [int(c["classId"]) for c in t_mid.get("recommendedClasses", [])]
        t.assert_true(
            t_mid["test"]["overallScore"] == 6.75
            and t_mid["recommendedTier"] == 3
            and t_mid["recommendedLevel"] == "Trung cấp (B1-B2)"
            and t_mid["test"]["weakestSkill"] == "Viết (Writing)"
            and t_mid["test"]["strongestSkill"] == "Đọc (Reading)",
            f"Tier 3 placement test computes exact avg=6.75 & weakest/strongest: {t_mid['test']}",
        )
        t.assert_true(
            cls_ok_id in rec_cls_ids
            and cls_full_id not in rec_cls_ids
            and cls_already_id not in rec_cls_ids,
            f"Recommendations include open seat class ({cls_ok_id}), exclude full ({cls_full_id}) & already-enrolled ({cls_already_id}): {rec_cls_ids}",
        )

        # Tier 1 (Sơ cấp A1-A2) submitted by Teacher role with partial skills (only 2 skills)
        t_beg = call_api(
            t,
            "teacher",
            "POST",
            "/placement-tests",
            201,
            {
                "studentId": st_b_id,
                "languageGroup": "Tiếng Nhật",
                "listeningScore": 3.0,
                "readingScore": 3.5,
            },
        )
        created_test_ids.append(int(t_beg["id"]))
        t.assert_true(
            t_beg["test"]["overallScore"] == 3.25
            and t_beg["recommendedTier"] == 1
            and t_beg["recommendedLevel"] == "Sơ cấp (A1-A2)",
            f"Tier 1 partial skills (3.0 & 3.5 -> 3.25 Sơ cấp) by teacher: {t_beg['test']}",
        )

        # Tier 2 (Cơ bản A2-B1)
        t_bas = call_api(
            t,
            "staff",
            "POST",
            "/placement-tests",
            201,
            {"studentId": st_a_id, "languageGroup": "TOEIC", "listeningScore": 5.0, "readingScore": 5.0},
        )
        t_bas_id = int(t_bas["id"])
        created_test_ids.append(t_bas_id)
        t.assert_true(
            t_bas["recommendedTier"] == 2 and t_bas["recommendedLevel"] == "Cơ bản (A2-B1)",
            "Tier 2 classified as Cơ bản (A2-B1)",
        )

        # Tier 4 (Nâng cao B2-C1)
        t_adv = call_api(
            t,
            "admin",
            "POST",
            "/placement-tests",
            201,
            {"studentId": st_b_id, "languageGroup": "IELTS", "speakingScore": 8.5, "writingScore": 7.5},
        )
        created_test_ids.append(int(t_adv["id"]))
        t.assert_true(
            t_adv["test"]["overallScore"] == 8.0
            and t_adv["recommendedTier"] == 4
            and t_adv["recommendedLevel"] == "Nâng cao (B2-C1)",
            "Tier 4 classified as Nâng cao (B2-C1)",
        )

        # ------------------------------------------------------------------
        # 3. Live Recommendation Re-Evaluation & Anti-IDOR
        # ------------------------------------------------------------------
        # Fill CLS_OK to max_students=1 -> live recommendations must drop CLS_OK immediately!
        execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status) VALUES (%s, %s, 'confirmed')",
            (st_a_id, cls_ok_id),
        )
        live_rec = call_api(
            t, sb_token, "GET", f"/placement-tests/{t_mid_id}/recommendations", 200, is_raw_token=True
        )
        live_cls_ids = [int(c["classId"]) for c in live_rec.get("recommendedClasses", [])]
        t.assert_true(
            cls_ok_id not in live_cls_ids,
            f"Once CLS_OK fills up, live recommendations exclude it immediately (got {live_cls_ids})",
        )

        # Anti-IDOR: Student B cannot view Student A's placement test recommendations (403)
        call_api(
            t, sb_token, "GET", f"/placement-tests/{t_bas_id}/recommendations", 403, is_raw_token=True
        )
        # Anti-IDOR: Student B passing ?studentId=st_a_id STILL only gets Student B's own tests
        sb_list = call_api(
            t, sb_token, "GET", f"/placement-tests?studentId={st_a_id}", 200, is_raw_token=True
        )
        t.assert_true(
            len(sb_list["items"]) == 3
            and all(int(it["studentId"]) == st_b_id for it in sb_list["items"]),
            "Anti-IDOR: Student B list ignores ?studentId=A and returns only own 3 tests",
        )

        # Audit log check
        a_log = query_one(
            t.conn,
            "SELECT id FROM audit_logs WHERE action = 'CREATE_PLACEMENT_TEST' AND target_table = 'placement_tests' ORDER BY id DESC LIMIT 1",
        )
        t.assert_true(a_log is not None, "CREATE_PLACEMENT_TEST recorded strictly in audit_logs")

    finally:
        for tid in created_test_ids:
            execute_stmt(t.conn, "DELETE FROM placement_tests WHERE id = %s", (tid,))
        for cid in created_class_ids:
            execute_stmt(t.conn, "DELETE FROM enrollments WHERE class_id = %s", (cid,))
            execute_stmt(t.conn, "DELETE FROM classes WHERE id = %s", (cid,))
        for sid in created_student_ids:
            execute_stmt(t.conn, "DELETE FROM students WHERE id = %s", (sid,))
        for uid in created_user_ids:
            execute_stmt(t.conn, "DELETE FROM users WHERE id = %s", (uid,))
        execute_stmt(
            t.conn, "DELETE FROM audit_logs WHERE target_table = 'placement_tests'"
        )
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
