"""QA suite for LH09: Xin nghỉ dạy, duyệt đơn, buổi ảnh hưởng (Quy tắc 11) & chặn phân công mới.

Covers:
  1. RBAC & Anti-IDOR (anon -> 401; student -> 403; teacher cannot decide or read/cancel/create for another teacher)
  2. Validation & Overlap guards (bad range, >90d, bad leaveType, short reason, reject missing note, overlapping pending/approved -> 409)
  3. Rule 11 exact scenario: 3-day leave affecting 6 sessions (4 unlocked + 2 locked) while excluding outside-window & already-substituted sessions, preserving locked sessions untouched
  4. Approved leave blocks ALL new schedule assignments via LH04 central engine (409 TEACHER_ON_APPROVED_LEAVE):
     - POST /staff/schedules (direct creation)
     - POST /staff/schedules/drafts (LH07 draft creation)
     - POST /staff/schedules/{id}/substitute (LH05 substitute assignment)
     while sessions outside leave window still succeed
  5. Lifecycle & cancellation:
     - Double decision blocked (409 LEAVE_ALREADY_DECIDED)
     - Teacher cannot cancel approved leave (409 LEAVE_CANNOT_BE_CANCELLED_BY_TEACHER)
     - Staff revoking approved leave unblocks scheduling immediately
     - Teacher cancelling own pending leave & Staff rejecting leave both free the time window for re-submission
  6. Audit logs verification (CREATE/APPROVE/REJECT/CANCEL_TEACHER_LEAVE)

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
    t = ScheduleQA("test_lh09_teacher_leaves_qa.py")
    tag = secrets.token_hex(3).upper()

    created_class_ids: list[int] = []
    created_schedule_ids: list[int] = []
    created_leave_ids: list[int] = []
    created_teacher_ids: list[int] = []
    created_user_ids: list[int] = []

    try:
        # Setup: Dedicated Class A (Teacher A = seeded t.teacher_id) and Class B (Teacher B)
        # Pick a clean future date window in 2028-07-10 .. 2028-07-12 to avoid any seeded holidays/conflicts
        course_row = query_one(t.conn, "SELECT id FROM courses ORDER BY id ASC LIMIT 1")
        assert course_row is not None
        course_id = int(course_row["id"])
        room_row = query_one(
            t.conn,
            "SELECT id, room_code, campus_id FROM rooms WHERE is_active = 1 ORDER BY id ASC LIMIT 1",
        )
        room_id = int(room_row["id"]) if room_row else None

        # Create Teacher B
        tb_uid, _ = execute_stmt(
            t.conn,
            """INSERT INTO users (email, password_hash, full_name, role, is_active, account_status)
               VALUES (%s, %s, 'LH09 Teacher B', 'teacher', 1, 'active')""",
            (f"lh09.tb.{tag}@example.com", hash_user_password("Strong@1234")),
        )
        created_user_ids.append(tb_uid)
        tb_tid, _ = execute_stmt(
            t.conn,
            """INSERT INTO teachers (user_id, teacher_code, full_name, phone, email, specialization, is_active)
               VALUES (%s, %s, 'LH09 Teacher B', '0915000111', %s, 'IELTS', 1)""",
            (tb_uid, f"GV-L9{tag}", f"lh09.tb.{tag}@example.com"),
        )
        created_teacher_ids.append(tb_tid)
        tb_user = query_one(
            t.conn, "SELECT id, email, role, session_version FROM users WHERE id = %s", (tb_uid,)
        )
        assert tb_user is not None
        tb_token = issue_access_token(tb_user)

        # Class A owned by Teacher A (t.teacher_id), Class B owned by Teacher B
        cls_a_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, room_id, class_code, campus, room, start_date, max_students, status)
               VALUES (%s, %s, %s, %s, 'CS1', 'P.201', '2028-07-01', 20, 'ongoing')""",
            (course_id, t.teacher_id, room_id, f"L9A-{tag}"),
        )
        created_class_ids.append(cls_a_id)

        cls_b_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, room_id, class_code, campus, room, start_date, max_students, status)
               VALUES (%s, %s, %s, %s, 'CS1', 'P.202', '2028-07-01', 20, 'ongoing')""",
            (course_id, tb_tid, room_id, f"L9B-{tag}"),
        )
        created_class_ids.append(cls_b_id)

        def _add_session(
            cid: int,
            code_sfx: str,
            ev_date: str,
            start_hm: str,
            end_hm: str,
            locked: int = 0,
        ) -> int:
            sid, _ = execute_stmt(
                t.conn,
                """INSERT INTO schedules
                   (class_id, room_id, schedule_type, schedule_code, title, event_date, time_slot,
                    start_at, end_at, location, session_status, is_locked, summary)
                   VALUES (%s, %s, 'class_session', %s, %s, %s, %s, %s, %s, 'P.201 - CS1', 'scheduled', %s, 'LH09 QA')""",
                (
                    cid,
                    room_id,
                    f"L9-{tag}-{code_sfx}",
                    f"Buoi {code_sfx}",
                    ev_date,
                    f"{start_hm} - {end_hm}",
                    f"{ev_date} {start_hm}:00",
                    f"{ev_date} {end_hm}:00",
                    locked,
                ),
            )
            created_schedule_ids.append(sid)
            return sid

        # Rule 11: 6 sessions for Teacher A inside 2028-07-10 .. 2028-07-12 (2 locked, 4 unlocked)
        _add_session(cls_a_id, "D1M", "2028-07-10", "08:00", "10:00", locked=1)
        _add_session(cls_a_id, "D1E", "2028-07-10", "18:00", "20:00", locked=0)
        _add_session(cls_a_id, "D2M", "2028-07-11", "08:00", "10:00", locked=1)
        _add_session(cls_a_id, "D2E", "2028-07-11", "18:00", "20:00", locked=0)
        _add_session(cls_a_id, "D3M", "2028-07-12", "08:00", "10:00", locked=0)
        _add_session(cls_a_id, "D3E", "2028-07-12", "18:00", "20:00", locked=0)

        # 7th session on 2028-07-11 ALREADY substituted to Teacher B -> must NOT be counted as Teacher A's affected session!
        s_already_sub = _add_session(cls_a_id, "SUBB", "2028-07-11", "14:00", "16:00", locked=0)
        execute_stmt(
            t.conn,
            """INSERT INTO session_assignments (schedule_id, teacher_id, assignment_role, status, reason)
               VALUES (%s, %s, 'substitute', 'active', 'Already handed to B')""",
            (s_already_sub, tb_tid),
        )

        # 8th session OUTSIDE leave window (2028-07-15) -> must NOT be affected
        _add_session(cls_a_id, "OUT", "2028-07-15", "08:00", "10:00", locked=0)

        # Session owned by Teacher B on 2028-07-12 13:00-15:00 (used to test blocking substituting Teacher A during leave!)
        s_b_in_window = _add_session(cls_b_id, "BINW", "2028-07-12", "13:00", "15:00", locked=0)

        # ------------------------------------------------------------------
        # 1. RBAC & Validation Checks
        # ------------------------------------------------------------------
        call_api(t, None, "GET", "/teacher-leaves", 401)
        call_api(t, None, "POST", "/teacher-leaves", 401, {})
        call_api(t, "student", "GET", "/teacher-leaves", 403)
        call_api(
            t,
            "student",
            "POST",
            "/teacher-leaves",
            403,
            {"startAt": "2028-07-10 00:00", "endAt": "2028-07-12 23:59", "reason": "Student try"},
        )
        # Teacher A cannot submit leave for Teacher B
        call_api(
            t,
            "teacher",
            "POST",
            "/teacher-leaves",
            403,
            {
                "teacherId": tb_tid,
                "startAt": "2028-07-10 00:00",
                "endAt": "2028-07-12 23:59",
                "reason": "Cross teacher try",
            },
        )
        # Validation failures
        call_api(
            t,
            "teacher",
            "POST",
            "/teacher-leaves",
            400,
            {"startAt": "2028-07-12 10:00", "endAt": "2028-07-10 10:00", "reason": "Reversed range"},
            "VALIDATION_ERROR",
        )
        call_api(
            t,
            "teacher",
            "POST",
            "/teacher-leaves",
            400,
            {"startAt": "2028-07-10", "endAt": "2028-11-20", "reason": "Over 90 days span"},
            "VALIDATION_ERROR",
        )
        call_api(
            t,
            "teacher",
            "POST",
            "/teacher-leaves",
            400,
            {
                "startAt": "2028-07-10",
                "endAt": "2028-07-12",
                "leaveType": "vacation_unknown",
                "reason": "Bad leave type",
            },
            "VALIDATION_ERROR",
        )
        call_api(
            t,
            "teacher",
            "POST",
            "/teacher-leaves",
            400,
            {"startAt": "2028-07-10", "endAt": "2028-07-12", "reason": "Hi"},
            "VALIDATION_ERROR",
        )

        # ------------------------------------------------------------------
        # 2. Submit 3-Day Emergency Leave -> Rule 11 Exact Impact Detection
        # ------------------------------------------------------------------
        create_res = call_api(
            t,
            "teacher",
            "POST",
            "/teacher-leaves",
            201,
            {
                "leaveType": "emergency",
                "startAt": "2028-07-10",
                "endAt": "2028-07-12",
                "reason": "Nghỉ đột xuất 3 ngày do việc gia đình khẩn cấp",
            },
        )
        leave_id = int(create_res["id"])
        created_leave_ids.append(leave_id)

        impact = create_res.get("impactSummary", {})
        affected = create_res.get("affectedSessions", [])
        t.assert_true(
            impact == {
                "totalAffected": 6,
                "lockedCount": 2,
                "unlockedCount": 4,
                "requiresAdminAttention": True,
            },
            f"Rule 11 detects exact 6 affected sessions (2 locked, 4 unlocked, excludes sub & outside): {impact}",
        )
        locked_actions = [s["actionRequired"] for s in affected if s["isLocked"]]
        t.assert_true(
            locked_actions == ["requires_admin_unlock", "requires_admin_unlock"],
            "Locked affected sessions flagged as requires_admin_unlock",
        )

        # Anti-IDOR: Teacher B cannot read or cancel Teacher A's leave; Teacher A cannot approve own leave
        call_api(t, tb_token, "GET", f"/teacher-leaves/{leave_id}", 403, is_raw_token=True)
        call_api(t, tb_token, "POST", f"/teacher-leaves/{leave_id}/cancel", 403, {}, is_raw_token=True)
        call_api(
            t,
            "teacher",
            "POST",
            f"/teacher-leaves/{leave_id}/decision",
            403,
            {"decision": "approved"},
        )

        # Overlapping leave submission blocked (409 OVERLAPPING_LEAVE_REQUEST)
        call_api(
            t,
            "teacher",
            "POST",
            "/teacher-leaves",
            409,
            {
                "startAt": "2028-07-11 08:00",
                "endAt": "2028-07-13 18:00",
                "reason": "Trùng ngày nghỉ đã gửi",
            },
            "OVERLAPPING_LEAVE_REQUEST",
        )

        # ------------------------------------------------------------------
        # 3. Staff Approves Leave -> Blocks ALL New Assignments During Leave
        # ------------------------------------------------------------------
        approve_res = call_api(
            t,
            "staff",
            "POST",
            f"/teacher-leaves/{leave_id}/decision",
            200,
            {"decision": "approved", "reviewNote": "Đã duyệt nghỉ khẩn cấp, tiến hành sắp xếp dạy thay"},
        )
        t.assert_true(
            approve_res.get("leave", {}).get("status") == "approved"
            and approve_res.get("impactSummary", {}).get("totalAffected") == 6
            and approve_res.get("impactSummary", {}).get("lockedCount") == 2,
            "Staff approves leave and receives full Rule 11 impact summary",
        )

        # Verify Rule 11: locked & unlocked sessions remain intact (not mutated/cancelled silently!)
        still_scheduled = query_one(
            t.conn,
            """SELECT COUNT(*) AS cnt FROM schedules
               WHERE class_id = %s AND session_status = 'scheduled'""",
            (cls_a_id,),
        )
        t.assert_true(
            still_scheduled is not None and int(still_scheduled["cnt"]) == 8,
            "Approving leave does NOT mutate or cancel existing sessions silently",
        )

        # Double decision blocked (409 LEAVE_ALREADY_DECIDED)
        call_api(
            t,
            "staff",
            "POST",
            f"/teacher-leaves/{leave_id}/decision",
            409,
            {"decision": "rejected", "reviewNote": "Trying to reverse decision"},
            "LEAVE_ALREADY_DECIDED",
        )

        # BLOCKING CHECK 1: Direct manual schedule creation inside leave window -> 409 TEACHER_ON_APPROVED_LEAVE
        call_api(
            t,
            "staff",
            "POST",
            "/staff/schedules",
            409,
            {
                "classId": cls_a_id,
                "title": "Blocked Direct Session",
                "eventDate": "2028-07-10",
                "timeSlot": "13:00 - 15:00",
            },
            "TEACHER_ON_APPROVED_LEAVE",
        )

        # BLOCKING CHECK 2: LH07 Draft creation inside leave window -> 409 TEACHER_ON_APPROVED_LEAVE
        call_api(
            t,
            "staff",
            "POST",
            "/staff/schedules/drafts",
            409,
            {
                "classId": cls_a_id,
                "title": "Blocked Draft Session",
                "eventDate": "2028-07-12",
                "timeSlot": "13:00 - 15:00",
            },
            "TEACHER_ON_APPROVED_LEAVE",
        )

        # BLOCKING CHECK 3: LH05 Substitute assignment of Teacher A during approved leave -> 409 TEACHER_ON_APPROVED_LEAVE
        call_api(
            t,
            "staff",
            "POST",
            f"/staff/schedules/{s_b_in_window}/substitute",
            409,
            {
                "teacherId": t.teacher_id,
                "reason": "Thử gán GV A đang nghỉ dạy làm dạy thay",
            },
            "TEACHER_ON_APPROVED_LEAVE",
        )

        # ALLOWED OUTSIDE WINDOW: Creating a schedule on 2028-07-16 succeeds (201)
        out_sch = call_api(
            t,
            "staff",
            "POST",
            "/staff/schedules",
            201,
            {
                "classId": cls_a_id,
                "title": "Allowed Outside Leave",
                "eventDate": "2028-07-16",
                "timeSlot": "13:00 - 15:00",
            },
        )
        created_schedule_ids.append(int(out_sch["id"]))

        # ------------------------------------------------------------------
        # 4. Cancellation & Unblocking + Reject Flow + Audit Logs
        # ------------------------------------------------------------------
        # Teacher A cannot cancel already approved leave
        call_api(
            t,
            "teacher",
            "POST",
            f"/teacher-leaves/{leave_id}/cancel",
            409,
            {},
            "LEAVE_CANNOT_BE_CANCELLED_BY_TEACHER",
        )

        # Staff revokes approved leave -> scheduling inside 2028-07-10 is unblocked!
        cancel_res = call_api(
            t,
            "staff",
            "POST",
            f"/teacher-leaves/{leave_id}/cancel",
            200,
            {"note": "Giáo viên thu xếp được công việc, quay lại giảng dạy"},
        )
        t.assert_true(
            cancel_res.get("leave", {}).get("status") == "cancelled",
            "Staff revokes approved leave cleanly",
        )

        unblocked_sch = call_api(
            t,
            "staff",
            "POST",
            "/staff/schedules",
            201,
            {
                "classId": cls_a_id,
                "title": "Unblocked After Leave Cancelled",
                "eventDate": "2028-07-10",
                "timeSlot": "13:00 - 15:00",
            },
        )
        created_schedule_ids.append(int(unblocked_sch["id"]))

        # Teacher self-cancels own pending leave
        pend1 = call_api(
            t,
            "teacher",
            "POST",
            "/teacher-leaves",
            201,
            {"startAt": "2028-07-20", "endAt": "2028-07-21", "reason": "Đơn nháp tự hủy"},
        )
        created_leave_ids.append(int(pend1["id"]))
        self_cancel = call_api(
            t, "teacher", "POST", f"/teacher-leaves/{pend1['id']}/cancel", 200, {}
        )
        t.assert_true(
            self_cancel.get("leave", {}).get("status") == "cancelled",
            "Teacher cancels own pending leave request",
        )

        # Reject flow requires reviewNote and frees window for re-submission
        pend2 = call_api(
            t,
            "teacher",
            "POST",
            "/teacher-leaves",
            201,
            {"startAt": "2028-07-20", "endAt": "2028-07-21", "reason": "Xin nghỉ đợt thi cuối kỳ"},
        )
        created_leave_ids.append(int(pend2["id"]))
        call_api(
            t,
            "staff",
            "POST",
            f"/teacher-leaves/{pend2['id']}/decision",
            400,
            {"decision": "rejected", "reviewNote": "No"},
            "VALIDATION_ERROR",
        )
        rej_res = call_api(
            t,
            "staff",
            "POST",
            f"/teacher-leaves/{pend2['id']}/decision",
            200,
            {"decision": "rejected", "reviewNote": "Trùng lịch coi thi bắt buộc của trung tâm"},
        )
        t.assert_true(
            rej_res.get("leave", {}).get("status") == "rejected",
            "Staff rejects pending leave with mandatory reason",
        )

        # Verify all 4 audit actions were strictly recorded
        for action_name in (
            "CREATE_TEACHER_LEAVE",
            "APPROVE_TEACHER_LEAVE",
            "CANCEL_TEACHER_LEAVE",
            "REJECT_TEACHER_LEAVE",
        ):
            a_row = query_one(
                t.conn,
                "SELECT id FROM audit_logs WHERE action = %s AND target_table = 'teacher_leave_requests' ORDER BY id DESC LIMIT 1",
                (action_name,),
            )
            t.assert_true(a_row is not None, f"audit_logs recorded {action_name}")

    finally:
        for lid in created_leave_ids:
            execute_stmt(t.conn, "DELETE FROM teacher_leave_requests WHERE id = %s", (lid,))
        for sid in created_schedule_ids:
            execute_stmt(t.conn, "DELETE FROM session_assignments WHERE schedule_id = %s", (sid,))
            execute_stmt(t.conn, "DELETE FROM schedules WHERE id = %s", (sid,))
        for cid in created_class_ids:
            execute_stmt(t.conn, "DELETE FROM schedules WHERE class_id = %s", (cid,))
            execute_stmt(t.conn, "DELETE FROM classes WHERE id = %s", (cid,))
        for tid in created_teacher_ids:
            execute_stmt(t.conn, "DELETE FROM teachers WHERE id = %s", (tid,))
        for uid in created_user_ids:
            execute_stmt(t.conn, "DELETE FROM users WHERE id = %s", (uid,))
        execute_stmt(
            t.conn,
            "DELETE FROM audit_logs WHERE target_table = 'teacher_leave_requests'",
        )
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
