"""QA suite for KQ02: Nội dung buổi học (sổ đầu bài) và hạn sửa theo quy định trung tâm.

Covers:
  1. RBAC matrix (anon -> 401; student write -> 403; teacher/student policy -> 403)
  2. Student visibility isolation (confirmed class allowed; unenrolled/pending -> 403; internal teacherNotes & overrideReason stripped)
  3. Validation rules (short topic/summary, invalid policy hours)
  4. Normal in-window create (201) & update (200) by primary teacher + audit_logs
  5. Substitute teacher isolation (Rule 12: sub can only read/write assigned session; primary cannot write sub's session)
  6. Session status & timing guards (future -> 400 SESSION_NOT_STARTED; cancelled/rescheduled -> 400 SESSION_NOT_ACTIVE)
  7. Edit deadline enforcement (past 48h -> teacher 409 SESSION_LOG_EDIT_EXPIRED; staff requires overrideReason -> 400/200 + OVERRIDE_SESSION_LOG)
  8. Configurable course policy (PATCH /staff/courses/{id}/session-log-policy extends/tightens live deadline & syncs stored edit_deadline_at)
  9. Locked session rules (teacher & staff -> 403 SESSION_LOCKED; admin requires overrideReason -> 400/200)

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
    token = role_or_token if is_raw_token else (t.tokens.get(role_or_token or "") if role_or_token else None)
    resp = http_json(t.api, method, path, body, token)
    payload = resp["body"]
    ok = resp["status"] == expected_status and (
        expected_code is None or payload.get("code") == expected_code
    )
    who = "custom_token" if is_raw_token else (role_or_token or "anon")
    label = f"{who} {method} {path} -> {expected_status} {expected_code or ''}"
    t.assert_true(
        ok,
        label if ok else f"{label} (got {resp['status']} {payload.get('code')} {payload.get('message')})",
    )
    return payload.get("data", {})


def main() -> int:
    t = ScheduleQA("test_kq02_session_logs_qa.py")
    tag = secrets.token_hex(3).upper()
    created_schedule_ids: list[int] = []
    extra_user_ids: list[int] = []
    extra_teacher_ids: list[int] = []
    extra_student_ids: list[int] = []

    try:
        # Locate seeded class owned by seeded teacher (id=1) and its course
        cls = query_one(
            t.conn,
            """SELECT c.id, c.course_id, c.teacher_id
               FROM classes c
               WHERE c.teacher_id = %s
               ORDER BY c.id ASC LIMIT 1""",
            (t.teacher_id,),
        )
        assert cls is not None
        class_id = int(cls["id"])
        course_id = int(cls["course_id"])
        orig_hours_row = query_one(
            t.conn,
            "SELECT session_log_edit_hours FROM courses WHERE id = %s",
            (course_id,),
        )
        orig_edit_hours = int((orig_hours_row or {}).get("session_log_edit_hours") or 48)

        # Ensure seeded student is confirmed in class_id
        seeded_student = query_one(
            t.conn,
            "SELECT id, user_id FROM students ORDER BY id ASC LIMIT 1",
        )
        assert seeded_student is not None
        enr_check = query_one(
            t.conn,
            "SELECT id FROM enrollments WHERE student_id = %s AND class_id = %s AND status = 'confirmed'",
            (seeded_student["id"], class_id),
        )
        assert enr_check is not None, "Seeded student must be confirmed in teacher's class"

        # Create an UNENROLLED student account to test 403 CLASS_ACCESS_DENIED
        unenr_uid, _ = execute_stmt(
            t.conn,
            """INSERT INTO users (email, password_hash, full_name, role, is_active, account_status)
               VALUES (%s, %s, 'KQ02 Unenrolled Student', 'student', 1, 'active')""",
            (f"kq02.unenr.{tag}@example.com", hash_user_password("Strong@1234")),
        )
        extra_user_ids.append(unenr_uid)
        unenr_sid, _ = execute_stmt(
            t.conn,
            """INSERT INTO students (user_id, student_code, full_name, phone, email, status)
               VALUES (%s, %s, 'KQ02 Unenrolled Student', '0917000111', %s, 'active')""",
            (unenr_uid, f"HV-U{tag}", f"kq02.unenr.{tag}@example.com"),
        )
        extra_student_ids.append(unenr_sid)
        unenr_user_row = query_one(
            t.conn,
            "SELECT id, email, role, session_version FROM users WHERE id = %s",
            (unenr_uid,),
        )
        assert unenr_user_row is not None
        unenr_student_token = issue_access_token(unenr_user_row)

        # Create a SUBSTITUTE teacher account (Teacher B)
        sub_uid, _ = execute_stmt(
            t.conn,
            """INSERT INTO users (email, password_hash, full_name, role, is_active, account_status)
               VALUES (%s, %s, 'KQ02 Substitute Teacher B', 'teacher', 1, 'active')""",
            (f"kq02.sub.{tag}@example.com", hash_user_password("Strong@1234")),
        )
        extra_user_ids.append(sub_uid)
        sub_tid, _ = execute_stmt(
            t.conn,
            """INSERT INTO teachers (user_id, teacher_code, full_name, phone, email, specialization, is_active)
               VALUES (%s, %s, 'KQ02 Substitute Teacher B', '0917000222', %s, 'IELTS', 1)""",
            (sub_uid, f"GV-S{tag}", f"kq02.sub.{tag}@example.com"),
        )
        extra_teacher_ids.append(sub_tid)
        sub_user_row = query_one(
            t.conn,
            "SELECT id, email, role, session_version FROM users WHERE id = %s",
            (sub_uid,),
        )
        assert sub_user_row is not None
        sub_teacher_token = issue_access_token(sub_user_row)

        # Insert 5 deterministic test sessions relative to DB NOW() (+07:00):
        # S_ACTIVE: ended 2 hours ago (inside 48h window)
        # S_SUB: ended 3 hours ago, actively substituted by Teacher B
        # S_EXPIRED: ended 60 hours ago (outside 48h window)
        # S_FUTURE: starts 6 hours in the future
        # S_CANCELLED: ended 1 hour ago, session_status='cancelled'
        def _insert_session(
            suffix: str,
            start_expr: str,
            end_expr: str,
            status: str = "scheduled",
            locked: int = 0,
        ) -> int:
            sid, _ = execute_stmt(
                t.conn,
                f"""INSERT INTO schedules
                    (class_id, schedule_type, schedule_code, title, event_date, time_slot,
                     start_at, end_at, location, session_status, is_locked, summary)
                    VALUES (%s, 'class_session', %s, %s, DATE({start_expr}),
                            CONCAT(DATE_FORMAT({start_expr}, '%%H:%%i'), ' - ', DATE_FORMAT({end_expr}, '%%H:%%i')),
                            {start_expr}, {end_expr}, 'P.201 - CS1', %s, %s, 'KQ02 test session')""",
                (class_id, f"KQ02-{tag}-{suffix}", f"Buoi {suffix}", status, locked),
            )
            created_schedule_ids.append(sid)
            return sid

        s_active = _insert_session("ACT", "NOW() - INTERVAL 4 HOUR", "NOW() - INTERVAL 2 HOUR")
        s_sub = _insert_session("SUB", "NOW() - INTERVAL 5 HOUR", "NOW() - INTERVAL 3 HOUR")
        s_expired = _insert_session("EXP", "NOW() - INTERVAL 62 HOUR", "NOW() - INTERVAL 60 HOUR")
        s_future = _insert_session("FUT", "NOW() + INTERVAL 6 HOUR", "NOW() + INTERVAL 8 HOUR")
        s_cancelled = _insert_session(
            "CAN", "NOW() - INTERVAL 3 HOUR", "NOW() - INTERVAL 1 HOUR", status="cancelled"
        )

        # Assign Teacher B as active substitute for S_SUB
        execute_stmt(
            t.conn,
            """INSERT INTO session_assignments (schedule_id, teacher_id, assignment_role, status, reason)
               VALUES (%s, %s, 'substitute', 'active', 'KQ02 QA substitute')""",
            (s_sub, sub_tid),
        )

        # ------------------------------------------------------------------
        # 1. RBAC & Validation Checks
        # ------------------------------------------------------------------
        call_api(t, None, "GET", f"/classes/{class_id}/session-logs", 401)
        call_api(t, None, "GET", f"/schedules/{s_active}/session-log", 401)
        call_api(
            t,
            None,
            "PUT",
            f"/schedules/{s_active}/session-log",
            401,
            {"lessonTopic": "Topic", "lessonSummary": "Summary content"},
        )
        call_api(
            t,
            "student",
            "PUT",
            f"/schedules/{s_active}/session-log",
            403,
            {"lessonTopic": "Topic", "lessonSummary": "Summary content"},
        )
        call_api(
            t,
            "teacher",
            "PATCH",
            f"/staff/courses/{course_id}/session-log-policy",
            403,
            {"sessionLogEditHours": 72},
        )
        call_api(
            t,
            "student",
            "PATCH",
            f"/staff/courses/{course_id}/session-log-policy",
            403,
            {"sessionLogEditHours": 72},
        )

        # Validation errors
        call_api(
            t,
            "teacher",
            "PUT",
            f"/schedules/{s_active}/session-log",
            400,
            {"lessonTopic": "Hi", "lessonSummary": "Valid summary content"},
            "VALIDATION_ERROR",
        )
        call_api(
            t,
            "teacher",
            "PUT",
            f"/schedules/{s_active}/session-log",
            400,
            {"lessonTopic": "Valid Topic", "lessonSummary": "1234"},
            "VALIDATION_ERROR",
        )
        call_api(
            t,
            "staff",
            "PATCH",
            f"/staff/courses/{course_id}/session-log-policy",
            400,
            {"sessionLogEditHours": 0},
            "VALIDATION_ERROR",
        )
        call_api(
            t,
            "staff",
            "PATCH",
            f"/staff/courses/{course_id}/session-log-policy",
            400,
            {"sessionLogEditHours": 999},
            "VALIDATION_ERROR",
        )

        # ------------------------------------------------------------------
        # 2. Normal In-Window Create (201) & Update (200) + Student Redaction
        # ------------------------------------------------------------------
        create_res = call_api(
            t,
            "teacher",
            "PUT",
            f"/schedules/{s_active}/session-log",
            201,
            {
                "lessonTopic": "Unit 5: IELTS Listening Section 3",
                "lessonSummary": "Luyện kỹ năng nghe thảo luận học thuật và bắt từ khóa đồng nghĩa.",
                "homework": "Làm bài tập Cambridge 18 Test 2 Section 3.",
                "teacherNotes": "Học viên Minh cần kèm thêm phát âm âm cuối (nội bộ).",
            },
        )
        t.assert_true(
            create_res.get("session", {}).get("log", {}).get("lessonTopic")
            == "Unit 5: IELTS Listening Section 3"
            and create_res.get("session", {}).get("canEdit") is True
            and create_res.get("session", {}).get("isEditExpired") is False,
            "Primary teacher creates in-window session log (201) with canEdit=True",
        )

        update_res = call_api(
            t,
            "teacher",
            "PUT",
            f"/schedules/{s_active}/session-log",
            200,
            {
                "lessonTopic": "Unit 5: IELTS Listening Section 3 (Updated)",
                "lessonSummary": "Đã bổ sung phần chữa đề chi tiết và kỹ năng loại trừ phương án nhiễu.",
                "homework": "Làm Cambridge 18 Test 2 Section 3 + 4.",
                "teacherNotes": "Cả lớp nắm chắc dạng Multiple Choice (nội bộ).",
            },
        )
        t.assert_true(
            update_res.get("session", {}).get("log", {}).get("lessonTopic")
            == "Unit 5: IELTS Listening Section 3 (Updated)",
            "Primary teacher updates in-window session log (200)",
        )

        # Verify audit logs for CREATE & UPDATE
        audit_create = query_one(
            t.conn,
            "SELECT id FROM audit_logs WHERE action = 'CREATE_SESSION_LOG' AND target_table = 'session_logs' ORDER BY id DESC LIMIT 1",
        )
        audit_update = query_one(
            t.conn,
            "SELECT id FROM audit_logs WHERE action = 'UPDATE_SESSION_LOG' AND target_table = 'session_logs' ORDER BY id DESC LIMIT 1",
        )
        t.assert_true(
            audit_create is not None and audit_update is not None,
            "CREATE_SESSION_LOG and UPDATE_SESSION_LOG written strictly to audit_logs",
        )

        # Confirmed student can read topic/summary/homework, NEVER teacherNotes/overrideReason
        st_cls_logs = call_api(t, "student", "GET", f"/classes/{class_id}/session-logs", 200)
        st_s_active = next(
            (it for it in st_cls_logs.get("items", []) if it["scheduleId"] == s_active),
            None,
        )
        t.assert_true(
            st_s_active is not None
            and st_s_active.get("log") is not None
            and st_s_active["log"].get("homework") == "Làm Cambridge 18 Test 2 Section 3 + 4."
            and "teacherNotes" not in st_s_active["log"]
            and "overrideReason" not in st_s_active["log"],
            "Confirmed student reads homework/summary and internal teacherNotes/overrideReason are stripped",
        )
        st_single = call_api(t, "student", "GET", f"/schedules/{s_active}/session-log", 200)
        t.assert_true(
            "teacherNotes" not in (st_single.get("session", {}).get("log") or {}),
            "GET /schedules/{id}/session-log strips teacherNotes for student",
        )

        # Unenrolled student gets 403 CLASS_ACCESS_DENIED
        call_api(
            t,
            unenr_student_token,
            "GET",
            f"/classes/{class_id}/session-logs",
            403,
            expected_code="CLASS_ACCESS_DENIED",
            is_raw_token=True,
        )
        call_api(
            t,
            unenr_student_token,
            "GET",
            f"/schedules/{s_active}/session-log",
            403,
            expected_code="CLASS_ACCESS_DENIED",
            is_raw_token=True,
        )

        # ------------------------------------------------------------------
        # 3. Substitute Teacher Isolation (Rule 12)
        # ------------------------------------------------------------------
        # Primary teacher CANNOT write session assigned to substitute Teacher B
        call_api(
            t,
            "teacher",
            "PUT",
            f"/schedules/{s_sub}/session-log",
            403,
            {"lessonTopic": "Primary hijack", "lessonSummary": "Should be blocked"},
        )
        # Substitute Teacher B CANNOT read or write S_ACTIVE (not assigned to B)
        call_api(
            t,
            sub_teacher_token,
            "GET",
            f"/schedules/{s_active}/session-log",
            403,
            expected_code="SESSION_ACCESS_DENIED",
            is_raw_token=True,
        )
        call_api(
            t,
            sub_teacher_token,
            "PUT",
            f"/schedules/{s_active}/session-log",
            403,
            {"lessonTopic": "Sub hijack", "lessonSummary": "Should be blocked"},
            is_raw_token=True,
        )
        # Substitute Teacher B listing class logs sees ONLY s_sub
        sub_list = call_api(
            t,
            sub_teacher_token,
            "GET",
            f"/classes/{class_id}/session-logs",
            200,
            is_raw_token=True,
        )
        sub_ids = [it["scheduleId"] for it in sub_list.get("items", [])]
        t.assert_true(
            sub_ids == [s_sub],
            f"Substitute teacher only sees assigned session in class list (got {sub_ids})",
        )
        # Substitute Teacher B CAN write log for S_SUB and teacher_id records sub_tid
        sub_write = call_api(
            t,
            sub_teacher_token,
            "PUT",
            f"/schedules/{s_sub}/session-log",
            201,
            {
                "lessonTopic": "Buổi dạy thay Speaking Part 2",
                "lessonSummary": "Giáo viên dạy thay hướng dẫn cấu trúc triển khai ý 2 phút.",
                "homework": "Ghi âm 2 chủ đề Speaking Part 2.",
            },
            is_raw_token=True,
        )
        t.assert_true(
            sub_write.get("session", {}).get("log", {}).get("teacherId") == sub_tid,
            "Substitute teacher writes log for substituted session with teacherId=sub_tid",
        )

        # ------------------------------------------------------------------
        # 4. Future & Cancelled Session Guards
        # ------------------------------------------------------------------
        call_api(
            t,
            "teacher",
            "PUT",
            f"/schedules/{s_future}/session-log",
            400,
            {"lessonTopic": "Future topic", "lessonSummary": "Too early to write"},
            "SESSION_NOT_STARTED",
        )
        for role_chk in ("teacher", "staff", "admin"):
            call_api(
                t,
                role_chk,
                "PUT",
                f"/schedules/{s_cancelled}/session-log",
                400,
                {
                    "lessonTopic": "Cancelled topic",
                    "lessonSummary": "Should be rejected",
                    "overrideReason": "Attempt override on cancelled",
                },
                "SESSION_NOT_ACTIVE",
            )

        # ------------------------------------------------------------------
        # 5. Edit Deadline Enforcement (60h ago > 48h default) & Dynamic Policy
        # ------------------------------------------------------------------
        exp_view = call_api(t, "teacher", "GET", f"/schedules/{s_expired}/session-log", 200)
        t.assert_true(
            exp_view.get("session", {}).get("isEditExpired") is True
            and exp_view.get("session", {}).get("canEdit") is False,
            "60h-old session reports isEditExpired=True, canEdit=False for teacher under 48h policy",
        )
        call_api(
            t,
            "teacher",
            "PUT",
            f"/schedules/{s_expired}/session-log",
            409,
            {"lessonTopic": "Late entry", "lessonSummary": "Teacher trying after 48h"},
            "SESSION_LOG_EDIT_EXPIRED",
        )

        # Staff without overrideReason -> 400 OVERRIDE_REASON_REQUIRED
        call_api(
            t,
            "staff",
            "PUT",
            f"/schedules/{s_expired}/session-log",
            400,
            {"lessonTopic": "Staff late entry", "lessonSummary": "Missing reason"},
            "OVERRIDE_REASON_REQUIRED",
        )
        # Staff WITH overrideReason -> 201 + OVERRIDE_SESSION_LOG audit
        staff_override = call_api(
            t,
            "staff",
            "PUT",
            f"/schedules/{s_expired}/session-log",
            201,
            {
                "lessonTopic": "Bổ sung sổ buổi cũ (Staff)",
                "lessonSummary": "Giáo vụ bổ sung nội dung theo biên bản xác nhận của GV.",
                "overrideReason": "GV gặp sự cố mạng, đã xác minh sổ tay giấy",
            },
        )
        t.assert_true(
            staff_override.get("session", {}).get("log", {}).get("overrideReason")
            == "GV gặp sự cố mạng, đã xác minh sổ tay giấy",
            "Staff overrides expired deadline with valid overrideReason (201)",
        )
        audit_ovr = query_one(
            t.conn,
            "SELECT id, detail FROM audit_logs WHERE action = 'OVERRIDE_SESSION_LOG' ORDER BY id DESC LIMIT 1",
        )
        t.assert_true(
            audit_ovr is not None and "sự cố mạng" in str(audit_ovr["detail"]),
            "OVERRIDE_SESSION_LOG recorded with reason in audit_logs",
        )

        # Extend course policy from 48h -> 96h -> 60h-old session becomes editable by teacher!
        pol_res = call_api(
            t,
            "staff",
            "PATCH",
            f"/staff/courses/{course_id}/session-log-policy",
            200,
            {"sessionLogEditHours": 96},
        )
        t.assert_true(
            pol_res.get("sessionLogEditHours") == 96,
            "Staff updates course sessionLogEditHours to 96h",
        )
        teacher_after_extend = call_api(
            t,
            "teacher",
            "PUT",
            f"/schedules/{s_expired}/session-log",
            200,
            {
                "lessonTopic": "GV cập nhật sau khi nới hạn 96h",
                "lessonSummary": "Nội dung đã được giáo viên hoàn thiện đầy đủ trong hạn 96 giờ.",
            },
        )
        t.assert_true(
            teacher_after_extend.get("session", {}).get("isEditExpired") is False
            and teacher_after_extend.get("session", {}).get("editWindowHours") == 96,
            "Extending course policy to 96h unlocks 60h-old session for teacher editing",
        )

        # Tighten course policy to 24h -> teacher blocked again (409)
        call_api(
            t,
            "staff",
            "PATCH",
            f"/staff/courses/{course_id}/session-log-policy",
            200,
            {"sessionLogEditHours": 24},
        )
        call_api(
            t,
            "teacher",
            "PUT",
            f"/schedules/{s_expired}/session-log",
            409,
            {"lessonTopic": "Blocked again", "lessonSummary": "Outside tightened 24h policy"},
            "SESSION_LOG_EDIT_EXPIRED",
        )

        # ------------------------------------------------------------------
        # 6. Locked Session Rules (LH07 integration)
        # ------------------------------------------------------------------
        execute_stmt(t.conn, "UPDATE schedules SET is_locked = 1 WHERE id = %s", (s_active,))
        call_api(
            t,
            "teacher",
            "PUT",
            f"/schedules/{s_active}/session-log",
            403,
            {"lessonTopic": "Locked try", "lessonSummary": "Teacher blocked on locked"},
            "SESSION_LOCKED",
        )
        call_api(
            t,
            "staff",
            "PUT",
            f"/schedules/{s_active}/session-log",
            403,
            {
                "lessonTopic": "Locked staff try",
                "lessonSummary": "Staff blocked on locked",
                "overrideReason": "Staff cannot override locked session",
            },
            "SESSION_LOCKED",
        )
        call_api(
            t,
            "admin",
            "PUT",
            f"/schedules/{s_active}/session-log",
            400,
            {"lessonTopic": "Locked admin no reason", "lessonSummary": "Missing reason"},
            "OVERRIDE_REASON_REQUIRED",
        )
        admin_locked = call_api(
            t,
            "admin",
            "PUT",
            f"/schedules/{s_active}/session-log",
            200,
            {
                "lessonTopic": "Admin hiệu chỉnh buổi đã khóa",
                "lessonSummary": "Quản trị viên cập nhật lại giáo trình theo quyết định học vụ.",
                "overrideReason": "Hiệu chỉnh giáo trình theo quyết định BGH số 12",
            },
        )
        t.assert_true(
            admin_locked.get("session", {}).get("log", {}).get("overrideReason")
            == "Hiệu chỉnh giáo trình theo quyết định BGH số 12",
            "Admin overrides locked session log with mandatory overrideReason (200)",
        )

    finally:
        # Restore course edit policy & clean test data
        try:
            execute_stmt(
                t.conn,
                "UPDATE courses SET session_log_edit_hours = %s WHERE id = %s",
                (orig_edit_hours, course_id),
            )
        except Exception:
            pass
        for sid in created_schedule_ids:
            execute_stmt(t.conn, "DELETE FROM session_logs WHERE schedule_id = %s", (sid,))
            execute_stmt(t.conn, "DELETE FROM session_assignments WHERE schedule_id = %s", (sid,))
            execute_stmt(t.conn, "DELETE FROM schedules WHERE id = %s", (sid,))
        for st_id in extra_student_ids:
            execute_stmt(t.conn, "DELETE FROM students WHERE id = %s", (st_id,))
        for t_id in extra_teacher_ids:
            execute_stmt(t.conn, "DELETE FROM teachers WHERE id = %s", (t_id,))
        for u_id in extra_user_ids:
            execute_stmt(t.conn, "DELETE FROM users WHERE id = %s", (u_id,))
        execute_stmt(
            t.conn,
            "DELETE FROM audit_logs WHERE target_table = 'session_logs' OR action = 'UPDATE_SESSION_LOG_POLICY'",
        )
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
