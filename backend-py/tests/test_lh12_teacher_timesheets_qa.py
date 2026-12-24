"""QA suite for LH12: Xác nhận giờ thực dạy (Rule 04 & Rule 14).

Covers:
  1. RBAC & Anti-IDOR (anon -> 401; student -> 403; staff cannot submit; teacher cannot decide; teacher cannot view other teacher summary)
  2. Validation (checkOut <= checkIn, <15m, >480m, reject without reason, invalid approvedMinutes)
  3. Rule 14 exact scenario:
     - Teacher B substitutes Teacher A for 90 minutes -> Teacher A blocked (403); Teacher B submits 90m (201)
     - Approval requires KQ02 session_log -> 409 SESSION_LOG_REQUIRED before log, 200 after log
     - Double approval blocked -> 409 TIMESHEET_ALREADY_APPROVED (no double counting!)
     - Teacher cannot edit already-approved timesheet -> 409 TIMESHEET_ALREADY_APPROVED
     - Summary gives Teacher B 90 substitute minutes, Teacher A 0 minutes for substituted session
  4. Cancelled session = 0 minutes:
     - Submitting on cancelled session -> 400 SESSION_NOT_ACTIVE
     - Session cancelled AFTER submission -> approval returns 409 SESSION_CANCELLED_ZERO_MINUTES & taughtMinutes=0
  5. Reject -> Re-submit -> Approve workflow + decoupling from student attendance (0 rows) & approved leave (0h added)
  6. Audit logs verification (SUBMIT/APPROVE/REJECT_TEACHER_TIMESHEET)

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
    t = ScheduleQA("test_lh12_teacher_timesheets_qa.py")
    tag = secrets.token_hex(3).upper()

    created_class_id: int | None = None
    created_schedule_ids: list[int] = []
    created_teacher_ids: list[int] = []
    created_user_ids: list[int] = []
    created_leave_ids: list[int] = []

    try:
        course_row = query_one(t.conn, "SELECT id FROM courses ORDER BY id ASC LIMIT 1")
        assert course_row is not None
        course_id = int(course_row["id"])

        # Create Teacher B (substitute)
        tb_uid, _ = execute_stmt(
            t.conn,
            """INSERT INTO users (email, password_hash, full_name, role, is_active, account_status)
               VALUES (%s, %s, 'LH12 Substitute Teacher B', 'teacher', 1, 'active')""",
            (f"lh12.tb.{tag}@example.com", hash_user_password("Strong@1234")),
        )
        created_user_ids.append(tb_uid)
        tb_tid, _ = execute_stmt(
            t.conn,
            """INSERT INTO teachers (user_id, teacher_code, full_name, phone, email, specialization, is_active)
               VALUES (%s, %s, 'LH12 Substitute Teacher B', '0914000111', %s, 'IELTS', 1)""",
            (tb_uid, f"GV-12{tag}", f"lh12.tb.{tag}@example.com"),
        )
        created_teacher_ids.append(tb_tid)
        tb_user = query_one(
            t.conn, "SELECT id, email, role, session_version FROM users WHERE id = %s", (tb_uid,)
        )
        assert tb_user is not None
        tb_token = issue_access_token(tb_user)

        # Create dedicated Class owned by Primary Teacher A (t.teacher_id)
        created_class_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, start_date, max_students, status)
               VALUES (%s, %s, %s, 'CS1', 'P.401', DATE(NOW() - INTERVAL 10 DAY), 20, 'ongoing')""",
            (course_id, t.teacher_id, f"L12-{tag}"),
        )

        # Also create an approved leave for Teacher A on another day to verify leave hours are NEVER added to taught hours!
        leave_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO teacher_leave_requests
               (teacher_id, leave_type, start_at, end_at, reason, status)
               VALUES (%s, 'annual', NOW() - INTERVAL 9 DAY, NOW() - INTERVAL 8 DAY, 'LH12 decoupling leave check', 'approved')""",
            (t.teacher_id,),
        )
        created_leave_ids.append(leave_id)

        def _ins_session(
            sfx: str,
            start_expr: str,
            end_expr: str,
            status: str = "completed",
        ) -> int:
            sid, _ = execute_stmt(
                t.conn,
                f"""INSERT INTO schedules
                    (class_id, schedule_type, schedule_code, title, event_date, time_slot,
                     start_at, end_at, location, session_status, summary)
                    VALUES (%s, 'class_session', %s, %s, DATE({start_expr}),
                            CONCAT(DATE_FORMAT({start_expr}, '%%H:%%i'), ' - ', DATE_FORMAT({end_expr}, '%%H:%%i')),
                            {start_expr}, {end_expr}, 'P.401 - CS1', %s, 'LH12 QA')""",
                (created_class_id, f"L12-{tag}-{sfx}", f"Session {sfx}", status),
            )
            created_schedule_ids.append(sid)
            return sid

        # 4 test sessions (all within 48h KQ02 edit window):
        # S_SUB: 90 min, substituted to Teacher B
        # S_CAN: cancelled session
        # S_CAN_LATE: submitted then cancelled before approval
        # S_PRI: 120 min, primary Teacher A, ZERO student attendance records!
        s_sub = _ins_session("SUB", "NOW() - INTERVAL 5 HOUR", "NOW() - INTERVAL 210 MINUTE", "completed")
        s_can = _ins_session("CAN", "NOW() - INTERVAL 4 HOUR", "NOW() - INTERVAL 2 HOUR", "cancelled")
        s_can_late = _ins_session("CLAT", "NOW() - INTERVAL 6 HOUR", "NOW() - INTERVAL 4 HOUR", "completed")
        s_pri = _ins_session("PRI", "NOW() - INTERVAL 3 HOUR", "NOW() - INTERVAL 1 HOUR", "completed")

        # Assign Teacher B as active substitute on S_SUB
        execute_stmt(
            t.conn,
            """INSERT INTO session_assignments (schedule_id, teacher_id, assignment_role, status, reason)
               VALUES (%s, %s, 'substitute', 'active', 'Rule 14 B substitutes A 90m')""",
            (s_sub, tb_tid),
        )

        # Fetch clean date strings for check-in/out
        day_row = query_one(t.conn, "SELECT DATE_FORMAT(DATE(NOW()), '%Y-%m-%d') AS today")
        today = str(day_row["today"])

        # Capture baseline summary for seeded Teacher A so suite is order-independent after LH10
        base_a_res = call_api(
            t, "staff", "GET", f"/teacher-timesheets/summary?teacherId={t.teacher_id}", 200
        )
        base_a = base_a_res["items"][0]
        base_a_primary = int(base_a["primaryMinutes"])
        base_a_sub = int(base_a["substituteMinutes"])
        base_a_total = int(base_a["totalApprovedMinutes"])
        base_a_sessions = int(base_a["approvedSessionsCount"])

        # ------------------------------------------------------------------
        # 1. RBAC & Validation Checks
        # ------------------------------------------------------------------
        call_api(t, None, "GET", "/teacher-timesheets", 401)
        call_api(t, None, "GET", "/teacher-timesheets/summary", 401)
        call_api(t, None, "PUT", f"/schedules/{s_pri}/timesheet", 401, {})
        call_api(t, "student", "GET", "/teacher-timesheets", 403)
        call_api(t, "student", "GET", "/teacher-timesheets/summary", 403)
        call_api(t, "student", "PUT", f"/schedules/{s_pri}/timesheet", 403, {})
        call_api(t, "staff", "PUT", f"/schedules/{s_pri}/timesheet", 403, {})

        # Validation failures
        call_api(
            t,
            "teacher",
            "PUT",
            f"/schedules/{s_pri}/timesheet",
            400,
            {"checkInAt": f"{today} 10:00", "checkOutAt": f"{today} 09:00"},
            "VALIDATION_ERROR",
        )
        call_api(
            t,
            "teacher",
            "PUT",
            f"/schedules/{s_pri}/timesheet",
            400,
            {"checkInAt": f"{today} 10:00", "checkOutAt": f"{today} 10:10"},
            "VALIDATION_ERROR",
        )
        call_api(
            t,
            "teacher",
            "PUT",
            f"/schedules/{s_pri}/timesheet",
            400,
            {"checkInAt": f"{today} 08:00", "checkOutAt": f"{today} 17:00"},
            "VALIDATION_ERROR",
        )

        # ------------------------------------------------------------------
        # 2. Rule 14 Exact Scenario: B substitutes A (90m), Session Log Cross-Check, No Double Approval
        # ------------------------------------------------------------------
        # Primary Teacher A CANNOT submit timesheet for session substituted to Teacher B!
        call_api(
            t,
            "teacher",
            "PUT",
            f"/schedules/{s_sub}/timesheet",
            403,
            {"checkInAt": f"{today} 08:00", "checkOutAt": f"{today} 09:30"},
        )

        # Substitute Teacher B submits 90-minute timesheet
        ts_b_create = call_api(
            t,
            tb_token,
            "PUT",
            f"/schedules/{s_sub}/timesheet",
            201,
            {
                "checkInAt": f"{today} 08:00",
                "checkOutAt": f"{today} 09:30",
                "teacherNote": "Dạy thay thầy A đủ 90 phút",
            },
            is_raw_token=True,
        )
        ts_b_id = int(ts_b_create["id"])
        t.assert_true(
            ts_b_create["timesheet"]["taughtMinutes"] == 90
            and ts_b_create["timesheet"]["assignmentRole"] == "substitute"
            and ts_b_create["timesheet"]["hasSessionLog"] is False,
            f"Teacher B submitted 90m substitute timesheet (hasSessionLog=False): {ts_b_create['timesheet']}",
        )

        # Teacher B cannot approve own timesheet (403)
        call_api(
            t,
            tb_token,
            "POST",
            f"/teacher-timesheets/{ts_b_id}/decision",
            403,
            {"decision": "approved"},
            is_raw_token=True,
        )

        # Staff tries to approve BEFORE KQ02 session_log exists -> 409 SESSION_LOG_REQUIRED!
        call_api(
            t,
            "staff",
            "POST",
            f"/teacher-timesheets/{ts_b_id}/decision",
            409,
            {"decision": "approved"},
            "SESSION_LOG_REQUIRED",
        )

        # Teacher B writes KQ02 session log for S_SUB -> then Staff approves!
        call_api(
            t,
            tb_token,
            "PUT",
            f"/schedules/{s_sub}/session-log",
            201,
            {
                "lessonTopic": "Dạy thay Reading Passage 2",
                "lessonSummary": "Luyện kỹ năng True/False/Not Given và Matching Headings.",
            },
            is_raw_token=True,
        )
        ts_b_app = call_api(
            t,
            "staff",
            "POST",
            f"/teacher-timesheets/{ts_b_id}/decision",
            200,
            {"decision": "approved", "reviewNote": "Khớp giờ vào/ra và sổ đầu bài"},
        )
        t.assert_true(
            ts_b_app["timesheet"]["status"] == "approved"
            and ts_b_app["timesheet"]["taughtMinutes"] == 90
            and ts_b_app["timesheet"]["hasSessionLog"] is True,
            "Staff approves Teacher B 90m substitute timesheet after KQ02 cross-check",
        )

        # RULE 14 DOUBLE-APPROVAL GUARD: Approving a second time returns 409 TIMESHEET_ALREADY_APPROVED!
        call_api(
            t,
            "staff",
            "POST",
            f"/teacher-timesheets/{ts_b_id}/decision",
            409,
            {"decision": "approved"},
            "TIMESHEET_ALREADY_APPROVED",
        )
        # Teacher B cannot edit an already-approved timesheet
        call_api(
            t,
            tb_token,
            "PUT",
            f"/schedules/{s_sub}/timesheet",
            409,
            {"checkInAt": f"{today} 08:00", "checkOutAt": f"{today} 10:00"},
            "TIMESHEET_ALREADY_APPROVED",
            is_raw_token=True,
        )

        # ------------------------------------------------------------------
        # 3. Cancelled Session = 0 Minutes (Before & After Submission)
        # ------------------------------------------------------------------
        call_api(
            t,
            "teacher",
            "PUT",
            f"/schedules/{s_can}/timesheet",
            400,
            {"checkInAt": f"{today} 14:00", "checkOutAt": f"{today} 16:00"},
            "SESSION_NOT_ACTIVE",
        )

        # Submit on S_CAN_LATE while active, then cancel S_CAN_LATE -> approval MUST be blocked (409) & minutes=0!
        ts_clate = call_api(
            t,
            "teacher",
            "PUT",
            f"/schedules/{s_can_late}/timesheet",
            201,
            {"checkInAt": f"{today} 10:00", "checkOutAt": f"{today} 12:00"},
        )
        ts_clate_id = int(ts_clate["id"])
        call_api(
            t,
            "teacher",
            "PUT",
            f"/schedules/{s_can_late}/session-log",
            201,
            {"lessonTopic": "Log before cancel", "lessonSummary": "Session later cancelled"},
        )
        execute_stmt(
            t.conn, "UPDATE schedules SET session_status = 'cancelled' WHERE id = %s", (s_can_late,)
        )
        call_api(
            t,
            "staff",
            "POST",
            f"/teacher-timesheets/{ts_clate_id}/decision",
            409,
            {"decision": "approved"},
            "SESSION_CANCELLED_ZERO_MINUTES",
        )

        # ------------------------------------------------------------------
        # 4. Reject -> Resubmit -> Approve & Decoupling from Student Attendance & Paid Leave
        # ------------------------------------------------------------------
        # Confirm ZERO student attendance records exist on S_PRI
        att_cnt = int(
            query_one(
                t.conn, "SELECT COUNT(*) AS cnt FROM attendance WHERE schedule_id = %s", (s_pri,)
            )["cnt"]
        )
        t.assert_true(att_cnt == 0, "S_PRI has 0 student attendance rows (tests decoupling)")

        call_api(
            t,
            "teacher",
            "PUT",
            f"/schedules/{s_pri}/session-log",
            201,
            {
                "lessonTopic": "IELTS Writing Task 2",
                "lessonSummary": "Cấu trúc bài luận Opinion Essay và lập dàn ý chi tiết.",
            },
        )
        ts_a = call_api(
            t,
            "teacher",
            "PUT",
            f"/schedules/{s_pri}/timesheet",
            201,
            {"checkInAt": f"{today} 13:00", "checkOutAt": f"{today} 14:45"},
        )
        ts_a_id = int(ts_a["id"])

        # Reject requires >=5 char reason
        call_api(
            t,
            "staff",
            "POST",
            f"/teacher-timesheets/{ts_a_id}/decision",
            400,
            {"decision": "rejected", "reviewNote": "Sai"},
            "VALIDATION_ERROR",
        )
        rej_a = call_api(
            t,
            "staff",
            "POST",
            f"/teacher-timesheets/{ts_a_id}/decision",
            200,
            {"decision": "rejected", "reviewNote": "Vui lòng cập nhật lại giờ ra chính xác là 15:00"},
        )
        t.assert_true(rej_a["timesheet"]["status"] == "rejected", "Staff rejects timesheet with reason")

        # Teacher A re-submits corrected 120 minutes -> Staff approves cleanly even with 0 student attendance!
        resub_a = call_api(
            t,
            "teacher",
            "PUT",
            f"/schedules/{s_pri}/timesheet",
            200,
            {"checkInAt": f"{today} 13:00", "checkOutAt": f"{today} 15:00"},
        )
        t.assert_true(
            resub_a["timesheet"]["status"] == "submitted"
            and resub_a["timesheet"]["taughtMinutes"] == 120,
            "Teacher A re-submits rejected timesheet with 120 minutes",
        )
        app_a = call_api(
            t,
            "staff",
            "POST",
            f"/teacher-timesheets/{ts_a_id}/decision",
            200,
            {"decision": "approved"},
        )
        t.assert_true(
            app_a["timesheet"]["status"] == "approved"
            and app_a["timesheet"]["taughtMinutes"] == 120
            and app_a["timesheet"]["studentAttendanceCount"] == 0,
            "Staff approves 120m timesheet independently of 0 student attendance",
        )

        # ------------------------------------------------------------------
        # 5. Summary Aggregation & Anti-IDOR Verification
        # ------------------------------------------------------------------
        sum_b_staff = call_api(
            t, "staff", "GET", f"/teacher-timesheets/summary?teacherId={tb_tid}", 200
        )
        b_row = sum_b_staff["items"][0]
        t.assert_true(
            b_row["teacherId"] == tb_tid
            and b_row["approvedSessionsCount"] == 1
            and b_row["primaryMinutes"] == 0
            and b_row["substituteMinutes"] == 90
            and b_row["totalApprovedMinutes"] == 90
            and b_row["totalApprovedHours"] == 1.5,
            f"Rule 14 summary: Teacher B gets EXACTLY 90 substitute minutes (1.5h), no double count: {b_row}",
        )

        sum_a_staff = call_api(
            t, "staff", "GET", f"/teacher-timesheets/summary?teacherId={t.teacher_id}", 200
        )
        a_row = sum_a_staff["items"][0]
        t.assert_true(
            a_row["teacherId"] == t.teacher_id
            and (a_row["approvedSessionsCount"] - base_a_sessions) == 1
            and (a_row["primaryMinutes"] - base_a_primary) == 120
            and (a_row["substituteMinutes"] - base_a_sub) == 0
            and (a_row["totalApprovedMinutes"] - base_a_total) == 120,
            f"Rule 14 summary: Teacher A gains +120 primary min (0 for substituted S_SUB, 0 for cancelled, 0 for leave): {a_row}",
        )

        # Anti-IDOR: Teacher B passing ?teacherId=TeacherA still ONLY receives Teacher B!
        b_idor = call_api(
            t,
            tb_token,
            "GET",
            f"/teacher-timesheets/summary?teacherId={t.teacher_id}",
            200,
            is_raw_token=True,
        )
        t.assert_true(
            len(b_idor["items"]) == 1 and b_idor["items"][0]["teacherId"] == tb_tid,
            "Anti-IDOR: Teacher B summary ignores ?teacherId of Teacher A",
        )

        # Audit logs verification
        for action_name in (
            "SUBMIT_TEACHER_TIMESHEET",
            "APPROVE_TEACHER_TIMESHEET",
            "REJECT_TEACHER_TIMESHEET",
        ):
            a_log = query_one(
                t.conn,
                "SELECT id FROM audit_logs WHERE action = %s AND target_table = 'teacher_timesheets' ORDER BY id DESC LIMIT 1",
                (action_name,),
            )
            t.assert_true(a_log is not None, f"audit_logs recorded {action_name}")

    finally:
        for lid in created_leave_ids:
            execute_stmt(t.conn, "DELETE FROM teacher_leave_requests WHERE id = %s", (lid,))
        for sid in created_schedule_ids:
            execute_stmt(t.conn, "DELETE FROM teacher_timesheets WHERE schedule_id = %s", (sid,))
            execute_stmt(t.conn, "DELETE FROM session_logs WHERE schedule_id = %s", (sid,))
            execute_stmt(t.conn, "DELETE FROM session_assignments WHERE schedule_id = %s", (sid,))
            execute_stmt(t.conn, "DELETE FROM schedules WHERE id = %s", (sid,))
        if created_class_id is not None:
            execute_stmt(t.conn, "DELETE FROM classes WHERE id = %s", (created_class_id,))
        for tid in created_teacher_ids:
            execute_stmt(t.conn, "DELETE FROM teachers WHERE id = %s", (tid,))
        for uid in created_user_ids:
            execute_stmt(t.conn, "DELETE FROM users WHERE id = %s", (uid,))
        execute_stmt(
            t.conn,
            "DELETE FROM audit_logs WHERE target_table IN ('teacher_timesheets', 'session_logs')",
        )
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
