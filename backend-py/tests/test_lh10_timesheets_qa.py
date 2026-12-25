from __future__ import annotations

import secrets
import sys
from datetime import datetime, timedelta
from pathlib import Path

_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_ROOT = _TESTS_DIR.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))
if str(_TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(_TESTS_DIR))

from app.core.auth import issue_access_token  # noqa: E402
from app.core.schedule_helpers import get_app_timezone  # noqa: E402
from app.db import create_connection, execute_stmt, query_one  # noqa: E402
from qa_helpers import TestTracker, enforce_isolated_qa_env, http_json  # noqa: E402


def main() -> int:
    api_base = enforce_isolated_qa_env("test_lh10_timesheets_qa.py")
    t = TestTracker()
    conn = create_connection()
    tag = "lh10_" + secrets.token_hex(3)

    try:
        def tok(sql: str) -> tuple[dict[str, object], str]:
            row = query_one(conn, sql)
            assert row is not None, f"Missing fixture for {sql}"
            return row, issue_access_token(row)

        _, admin_tok = tok("SELECT id, email, role, session_version FROM users WHERE role='admin' LIMIT 1")
        _, staff_tok = tok("SELECT id, email, role, session_version FROM users WHERE role='staff' LIMIT 1")
        _, t1_tok = tok(
            "SELECT u.id, u.email, u.role, u.session_version FROM users u JOIN teachers tc ON tc.user_id=u.id WHERE tc.id=1 LIMIT 1"
        )
        _, t2_tok = tok(
            "SELECT u.id, u.email, u.role, u.session_version FROM users u JOIN teachers tc ON tc.user_id=u.id WHERE tc.id=2 LIMIT 1"
        )
        _, stu_tok = tok(
            "SELECT u.id, u.email, u.role, u.session_version FROM users u JOIN students st ON st.user_id=u.id WHERE st.id=1 LIMIT 1"
        )

        now = datetime.now(get_app_timezone())
        def mk_session(class_id: int, suffix: str, start_dt: datetime, end_dt: datetime, status: str = "scheduled", locked: int = 0) -> int:
            s_str = start_dt.strftime("%Y-%m-%d %H:%M:%S")
            e_str = end_dt.strftime("%Y-%m-%d %H:%M:%S")
            slot = f"{start_dt.strftime('%H:%M')} - {end_dt.strftime('%H:%M')}"
            sid, _ = execute_stmt(
                conn,
                """INSERT INTO schedules
                   (class_id, schedule_type, schedule_code, title, event_date, time_slot, start_at, end_at,
                    location, registration_status, session_status, checkin_open, is_locked, summary)
                   VALUES (%s, 'class_session', %s, %s, %s, %s, %s, %s, 'P.204 - CS1', 'open', %s, 0, %s, %s)""",
                (class_id, f"SC-{tag}-{suffix}", f"Buổi {suffix} ({tag})", start_dt.strftime("%Y-%m-%d"), slot, s_str, e_str, status, locked, f"QA {tag}"),
            )
            return sid

        past_start = now - timedelta(hours=3)
        past_end = now - timedelta(hours=1, minutes=30)  # 90 minutes
        future_start = now + timedelta(days=3)
        future_end = future_start + timedelta(hours=2)

        s_main = mk_session(1, "MAIN", past_start, past_end)
        s_future = mk_session(1, "FUT", future_start, future_end)
        s_locked = mk_session(1, "LCK", past_start, past_end, locked=1)
        s_cancelled = mk_session(1, "CAN", past_start, past_end, status="cancelled")
        s_sub = mk_session(1, "SUB", past_start, past_end)

        # Assign teacher 2 as substitute on s_sub
        execute_stmt(
            conn,
            """INSERT INTO session_assignments (schedule_id, teacher_id, assignment_role, status, reason)
               VALUES (%s, 2, 'substitute', 'active', 'QA sub')""",
            (s_sub,),
        )

        # 1. RBAC guards
        t.assert_true(http_json(api_base, "GET", "/teacher/timesheets", token=stu_tok)["status"] == 403, "Student blocked from GET /teacher/timesheets")
        t.assert_true(http_json(api_base, "POST", f"/teacher/schedules/{s_main}/timesheet-checkin", {}, token=stu_tok)["status"] == 403, "Student blocked from teacher check-in")
        t.assert_true(http_json(api_base, "GET", "/staff/timesheets", token=t1_tok)["status"] == 403, "Teacher blocked from GET /staff/timesheets")
        t.assert_true(http_json(api_base, "POST", "/staff/timesheets", {"scheduleId": s_main, "attendanceStatus": "present"}, token=t1_tok)["status"] == 403, "Teacher blocked from POST /staff/timesheets")
        t.assert_true(http_json(api_base, "POST", "/staff/timesheets", {"scheduleId": s_main, "attendanceStatus": "present"}, token=admin_tok)["status"] == 403, "Admin blocked from POST /staff/timesheets (Maker-Checker)")
        t.assert_true(http_json(api_base, "GET", "/admin/timesheets", token=staff_tok)["status"] == 403, "Staff blocked from GET /admin/timesheets")

        # 2. Time, lock, cancelled, unrelated teacher guards
        r_early = http_json(api_base, "POST", f"/teacher/schedules/{s_future}/timesheet-checkin", {}, token=t1_tok)
        t.assert_true(r_early["status"] == 400 and r_early["body"].get("code") == "TIMESHEET_TOO_EARLY", "Too-early check-in blocked with 400 TIMESHEET_TOO_EARLY")

        r_lck = http_json(api_base, "POST", f"/teacher/schedules/{s_locked}/timesheet-checkin", {}, token=t1_tok)
        t.assert_true(r_lck["status"] == 403 and r_lck["body"].get("code") == "SESSION_LOCKED", "Locked session check-in blocked with 403 SESSION_LOCKED")

        r_can = http_json(api_base, "POST", f"/teacher/schedules/{s_cancelled}/timesheet-checkin", {}, token=t1_tok)
        t.assert_true(r_can["status"] == 400 and r_can["body"].get("code") == "SESSION_NOT_ACTIVE", "Cancelled session check-in blocked with 400 SESSION_NOT_ACTIVE")

        r_other = http_json(api_base, "POST", f"/teacher/schedules/{s_main}/timesheet-checkin", {}, token=t2_tok)
        t.assert_true(r_other["status"] == 403, "Unrelated teacher blocked from checking in class 1")

        # 3. Normal lifecycle: submit -> idempotent -> reject(no reason) -> reject -> resubmit -> confirm -> approve -> lock
        r_ci = http_json(api_base, "POST", f"/teacher/schedules/{s_main}/timesheet-checkin", {"note": "Đã vào lớp"}, token=t1_tok)
        t.assert_true(
            r_ci["status"] == 201 and r_ci["body"]["data"]["status"] == "submitted" and r_ci["body"]["data"]["taughtMinutes"] == 90,
            "Teacher check-in creates submitted 90-minute timesheet",
        )
        ts_id = int(r_ci["body"]["data"]["id"])

        r_ci_dup = http_json(api_base, "POST", f"/teacher/schedules/{s_main}/timesheet-checkin", {}, token=t1_tok)
        t.assert_true(
            r_ci_dup["status"] == 200 and r_ci_dup["body"]["data"]["idempotent"] is True,
            "Duplicate teacher check-in returns 200 idempotent",
        )

        # Admin cannot approve before Staff confirms
        r_skip = http_json(api_base, "POST", f"/admin/timesheets/{ts_id}/decision", {"decision": "approved"}, token=admin_tok)
        t.assert_true(
            r_skip["status"] == 409 and r_skip["body"].get("code") == "TIMESHEET_INVALID_STATE",
            "Admin cannot approve submitted timesheet before Staff confirms",
        )

        r_cf = http_json(
            api_base, "POST", "/staff/timesheets",
            {"scheduleId": s_main, "attendanceStatus": "late", "taughtMinutes": 80, "note": "Vào trễ 10 phút"},
            token=staff_tok,
        )
        t.assert_true(
            r_cf["status"] == 200 and r_cf["body"]["data"]["status"] == "confirmed" and r_cf["body"]["data"]["taughtMinutes"] == 80,
            "Staff confirms timesheet as late/80m",
        )

        r_ci_after_cf = http_json(api_base, "POST", f"/teacher/schedules/{s_main}/timesheet-checkin", {}, token=t1_tok)
        t.assert_true(
            r_ci_after_cf["status"] == 409 and r_ci_after_cf["body"].get("code") == "TIMESHEET_ALREADY_PROCESSED",
            "Teacher cannot overwrite confirmed timesheet",
        )

        r_rej_no_reason = http_json(api_base, "POST", f"/admin/timesheets/{ts_id}/decision", {"decision": "rejected"}, token=admin_tok)
        t.assert_true(r_rej_no_reason["status"] == 400, "Admin reject requires reason")

        r_rej = http_json(api_base, "POST", f"/admin/timesheets/{ts_id}/decision", {"decision": "rejected", "reason": "Cần đối chiếu lại"}, token=admin_tok)
        t.assert_true(r_rej["status"] == 200 and r_rej["body"]["data"]["status"] == "rejected", "Admin rejects timesheet with reason")

        r_resub = http_json(api_base, "POST", f"/teacher/schedules/{s_main}/timesheet-checkin", {"note": "Gửi lại"}, token=t1_tok)
        t.assert_true(r_resub["status"] == 201 and r_resub["body"]["data"]["status"] == "submitted", "Teacher resubmits rejected timesheet")

        http_json(api_base, "POST", "/staff/timesheets", {"scheduleId": s_main, "attendanceStatus": "present", "taughtMinutes": 90}, token=staff_tok)
        r_app = http_json(api_base, "POST", f"/admin/timesheets/{ts_id}/decision", {"decision": "approved"}, token=admin_tok)
        t.assert_true(r_app["status"] == 200 and r_app["body"]["data"]["status"] == "approved", "Admin approves confirmed timesheet")

        r_app_dup = http_json(api_base, "POST", f"/admin/timesheets/{ts_id}/decision", {"decision": "approved"}, token=admin_tok)
        t.assert_true(r_app_dup["status"] == 200 and r_app_dup["body"]["data"]["idempotent"] is True, "Duplicate approve returns 200 idempotent")

        r_edit_app = http_json(api_base, "POST", "/staff/timesheets", {"scheduleId": s_main, "attendanceStatus": "absent", "taughtMinutes": 0}, token=staff_tok)
        t.assert_true(
            r_edit_app["status"] == 409 and r_edit_app["body"].get("code") == "TIMESHEET_ALREADY_APPROVED",
            "Staff cannot edit already approved timesheet",
        )

        # 4. Cancelled session rule (0 minutes only)
        r_can_bad = http_json(api_base, "POST", "/staff/timesheets", {"scheduleId": s_cancelled, "attendanceStatus": "present", "taughtMinutes": 90}, token=staff_tok)
        t.assert_true(
            r_can_bad["status"] == 409 and r_can_bad["body"].get("code") == "SESSION_NOT_MODIFIABLE",
            "Staff blocked from crediting minutes on cancelled session",
        )
        r_can_ok = http_json(api_base, "POST", "/staff/timesheets", {"scheduleId": s_cancelled, "attendanceStatus": "absent", "taughtMinutes": 0}, token=staff_tok)
        t.assert_true(
            r_can_ok["status"] == 200 and r_can_ok["body"]["data"]["taughtMinutes"] == 0,
            "Staff can record cancelled session as absent/0m",
        )

        # 5. Substitute teacher gets minutes; replaced primary teacher blocked
        r_pri_sub = http_json(api_base, "POST", f"/teacher/schedules/{s_sub}/timesheet-checkin", {}, token=t1_tok)
        t.assert_true(
            r_pri_sub["status"] == 403 and r_pri_sub["body"].get("code") == "SESSION_ACCESS_DENIED",
            "Replaced primary teacher blocked from checking in substitute session",
        )
        r_staff_pri = http_json(
            api_base, "POST", "/staff/timesheets",
            {"scheduleId": s_sub, "teacherId": 1, "attendanceStatus": "present", "taughtMinutes": 90},
            token=staff_tok,
        )
        t.assert_true(
            r_staff_pri["status"] == 409 and r_staff_pri["body"].get("code") == "NOT_EFFECTIVE_TEACHER",
            "Staff blocked from crediting replaced primary teacher",
        )
        r_sub_ci = http_json(api_base, "POST", f"/teacher/schedules/{s_sub}/timesheet-checkin", {}, token=t2_tok)
        t.assert_true(r_sub_ci["status"] == 201 and r_sub_ci["body"]["data"]["teacherId"] == 2, "Substitute teacher checks in own session")

        # 6. Teacher/Staff/Admin list views
        r_t_list = http_json(api_base, "GET", "/teacher/timesheets", token=t1_tok)
        t.assert_true(r_t_list["status"] == 200 and int(r_t_list["body"]["data"]["summary"]["totalApprovedMinutes"]) >= 90, "GET /teacher/timesheets aggregates approved minutes")

        r_s_list = http_json(api_base, "GET", "/staff/timesheets", token=staff_tok)
        t.assert_true(r_s_list["status"] == 200 and len(r_s_list["body"]["data"]["rows"]) >= 5, "GET /staff/timesheets returns session rows")

        r_a_list = http_json(api_base, "GET", "/admin/timesheets", token=admin_tok)
        t.assert_true(
            r_a_list["status"] == 200 and any(int(x["teacherId"]) == 1 and int(x["approvedMinutes"]) >= 90 for x in r_a_list["body"]["data"]["teacherTotals"]),
            "GET /admin/timesheets aggregates approved minutes per teacher",
        )

        # Audit log check
        audit_cnt = query_one(
            conn,
            "SELECT COUNT(*) AS cnt FROM audit_logs WHERE target_table = 'teacher_timesheets' AND target_id = %s",
            (ts_id,),
        )
        t.assert_true(int((audit_cnt or {}).get("cnt") or 0) >= 4, "Audit logs recorded across full timesheet lifecycle")

        print(f"\nLH10 Timesheets Summary: {t.passed} passed, {t.failed} failed.")
        return 0 if t.failed == 0 else 1
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
