"""QA suite for TS03: Danh sách chờ theo khóa và ca (Quy tắc 02, 03, 04, 08).

Covers:
  1. RBAC & Anti-IDOR (anon -> 401; teacher -> 403; student self-service & blocked 403 on foreign student / notify / promote)
  2. Validation & Rule 02 duplicate controls (bad shift -> 400, closed course -> 400, duplicate active waitlist -> 409,
     already actively enrolled in same course -> 409, PATCH status='enrolled' -> 400 USE_PROMOTE_ENDPOINT)
  3. Rule 03 zero seat hold & zero tuition invoice while waiting or notified + FIFO queue ordering (#1, #2)
  4. Rule 03 last-seat scenario: 1-seat class with 2 waitlisted students -> #1 promoted (confirmed + 1 invoice),
     #2 blocked with 409 CLASS_FULL, stays waiting (shifts up to #1) with ZERO enrollments & ZERO invoices
  5. Rule 04 / LH04 conflict check on promote: student with overlapping session in another class blocked (409),
     waitlist preserved with ZERO invoices
  6. Promote with confirmImmediately=False -> pending enrollment, ZERO invoice until confirmed
  7. Matching classes lookup, student self-cancel, re-queue after cancel, and audit_logs verification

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


def _make_student(t: ScheduleQA, suffix: str) -> tuple[int, int, str]:
    uid, _ = execute_stmt(
        t.conn,
        """INSERT INTO users (email, password_hash, full_name, role, is_active, account_status)
           VALUES (%s, %s, %s, 'student', 1, 'active')""",
        (
            f"ts03.{suffix.lower()}@example.com",
            hash_user_password("Strong@1234"),
            f"TS03 Student {suffix}",
        ),
    )
    sid, _ = execute_stmt(
        t.conn,
        """INSERT INTO students (user_id, student_code, full_name, phone, email, status)
           VALUES (%s, %s, %s, %s, %s, 'active')""",
        (
            uid,
            f"HV-W{suffix}",
            f"TS03 Student {suffix}",
            f"0914{secrets.randbelow(899999) + 100000}",
            f"ts03.{suffix.lower()}@example.com",
        ),
    )
    u_row = query_one(
        t.conn, "SELECT id, email, role, session_version FROM users WHERE id = %s", (uid,)
    )
    assert u_row is not None
    return uid, sid, issue_access_token(u_row)


def main() -> int:
    t = ScheduleQA("test_ts03_waitlist_qa.py")
    tag = secrets.token_hex(3).upper()

    created_waitlist_ids: list[int] = []
    created_schedule_ids: list[int] = []
    created_class_ids: list[int] = []
    created_course_ids: list[int] = []
    created_student_ids: list[int] = []
    created_user_ids: list[int] = []

    try:
        # Create dedicated test courses so FIFO queue positions start cleanly at #1
        course_open_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label,
                duration_weeks, sessions_count, original_fee, promo_fee, enrollment_status, thumbnail_url)
               VALUES (%s, 'IELTS', %s, 'TS03 QA open course', 'Trung cấp (B1-B2)',
                       12, 24, 6500000, 5200000, 'open', '/images/course-ielts.jpg')""",
            (f"WLO-{tag}", f"IELTS Waitlist QA {tag}"),
        )
        created_course_ids.append(course_open_id)

        course_closed_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label,
                duration_weeks, sessions_count, original_fee, promo_fee, enrollment_status, thumbnail_url)
               VALUES (%s, 'TOEIC', %s, 'TS03 QA closed course', 'Cơ bản (A2-B1)',
                       8, 16, 4000000, 3200000, 'closed', '/images/course-toeic.jpg')""",
            (f"WLC-{tag}", f"TOEIC Closed QA {tag}"),
        )
        created_course_ids.append(course_closed_id)

        course_other_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label,
                duration_weeks, sessions_count, original_fee, promo_fee, enrollment_status, thumbnail_url)
               VALUES (%s, 'Giao tiếp', %s, 'TS03 QA other course', 'Mọi trình độ',
                       10, 20, 4500000, 3900000, 'open', '/images/course-comm.jpg')""",
            (f"WLX-{tag}", f"Giao tiep QA {tag}"),
        )
        created_course_ids.append(course_other_id)

        # Create 3 dedicated students (B, C, D)
        uid_b, sid_b, tok_b = _make_student(t, f"B{tag}")
        uid_c, sid_c, tok_c = _make_student(t, f"C{tag}")
        uid_d, sid_d, tok_d = _make_student(t, f"D{tag}")
        created_user_ids.extend([uid_b, uid_c, uid_d])
        created_student_ids.extend([sid_b, sid_c, sid_d])

        # Create a 1-seat open class for course_open_id (Rule 03 last-seat scenario)
        cls_one_seat_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, start_date, max_students, tuition_fee, status)
               VALUES (%s, %s, %s, 'CS1', 'P.301', '2027-03-01', 1, 4900000, 'open')""",
            (course_open_id, t.teacher_id, f"WL1-{tag}"),
        )
        created_class_ids.append(cls_one_seat_id)

        # Create a 2nd open class with a session conflicting with Student C's existing class
        cls_conflict_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, start_date, max_students, tuition_fee, status)
               VALUES (%s, %s, %s, 'CS1', 'P.302', '2027-03-05', 10, 5000000, 'open')""",
            (course_open_id, t.teacher_id, f"WLCF-{tag}"),
        )
        created_class_ids.append(cls_conflict_id)

        # Create a 3rd open class (non-conflicting) for pending promote test
        cls_pending_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, start_date, max_students, tuition_fee, status)
               VALUES (%s, %s, %s, 'CS1', 'P.303', '2027-04-01', 10, 5100000, 'open')""",
            (course_open_id, t.teacher_id, f"WLPD-{tag}"),
        )
        created_class_ids.append(cls_pending_id)

        # Create another course's class + overlapping session for Student C to test LH04 conflict on promote
        cls_other_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, start_date, max_students, status)
               VALUES (%s, %s, %s, 'CS1', 'P.304', '2027-03-01', 15, 'open')""",
            (course_other_id, t.teacher_id, f"WLOT-{tag}"),
        )
        created_class_ids.append(cls_other_id)

        execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status, quoted_fee) VALUES (%s, %s, 'confirmed', 3900000)",
            (sid_c, cls_other_id),
        )
        # Overlapping session on 2027-03-10 18:30-20:30 in BOTH cls_other_id and cls_conflict_id
        sch_other_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO schedules
               (class_id, schedule_type, schedule_code, title, event_date, time_slot,
                start_at, end_at, location, session_status, summary)
               VALUES (%s, 'class_session', %s, 'Other class session', '2027-03-10', '18:30 - 20:30',
                       '2027-03-10 18:30:00', '2027-03-10 20:30:00', 'P.304', 'scheduled', 'QA')""",
            (cls_other_id, f"SCH-WO-{tag}"),
        )
        sch_conflict_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO schedules
               (class_id, schedule_type, schedule_code, title, event_date, time_slot,
                start_at, end_at, location, session_status, summary)
               VALUES (%s, 'class_session', %s, 'Conflict class session', '2027-03-10', '19:00 - 21:00',
                       '2027-03-10 19:00:00', '2027-03-10 21:00:00', 'P.302', 'scheduled', 'QA')""",
            (cls_conflict_id, f"SCH-WC-{tag}"),
        )
        created_schedule_ids.extend([sch_other_id, sch_conflict_id])
        t.conn.commit()

        # ── 1. RBAC & Validation ──────────────────────────────────────────────────
        call_api(t, None, "GET", "/waitlist", 401)
        call_api(t, "teacher", "GET", "/waitlist", 403)
        call_api(
            t,
            "teacher",
            "POST",
            "/waitlist",
            403,
            {"studentId": sid_b, "courseId": course_open_id, "preferredShift": "evening"},
        )
        call_api(
            t,
            "staff",
            "POST",
            "/waitlist",
            400,
            {"studentId": sid_b, "courseId": course_open_id, "preferredShift": "midnight"},
            "VALIDATION_ERROR",
        )
        call_api(
            t,
            "staff",
            "POST",
            "/waitlist",
            400,
            {"studentId": sid_b, "courseId": course_closed_id, "preferredShift": "evening"},
            "COURSE_CLOSED",
        )
        call_api(
            t,
            "staff",
            "POST",
            "/waitlist",
            404,
            {"studentId": sid_b, "courseId": 999999, "preferredShift": "evening"},
            "NOT_FOUND",
        )

        # Rule 02: Student C is already confirmed in course_other_id -> cannot waitlist for course_other_id
        call_api(
            t,
            tok_c,
            "POST",
            "/waitlist",
            409,
            {"courseId": course_other_id, "preferredShift": "evening"},
            "ALREADY_ENROLLED_IN_COURSE",
            is_raw_token=True,
        )

        # Anti-IDOR: Student B cannot register waitlist for Student C
        call_api(
            t,
            tok_b,
            "POST",
            "/waitlist",
            403,
            {"studentId": sid_c, "courseId": course_open_id, "preferredShift": "evening"},
            "FORBIDDEN",
            is_raw_token=True,
        )

        # ── 2. FIFO Queue + Rule 03 Zero Seat Hold / Zero Invoice ─────────────────
        wl_b = call_api(
            t,
            tok_b,
            "POST",
            "/waitlist",
            201,
            {
                "courseId": course_open_id,
                "preferredShift": "evening",
                "preferredDays": "T2-T4-T6",
                "notes": "Muốn học ca tối 18:30",
            },
            is_raw_token=True,
        )
        wl_b_id = int(wl_b["id"])
        created_waitlist_ids.append(wl_b_id)
        t.assert_true(
            wl_b.get("queuePosition") == 1
            and wl_b.get("status") == "waiting"
            and wl_b.get("seatHeld") is False
            and wl_b.get("invoiceCreated") is False,
            f"Student B waitlist created at FIFO #1 with seatHeld=False, invoiceCreated=False (got pos={wl_b.get('queuePosition')})",
        )

        # Duplicate active waitlist on same (student, course, shift) blocked 409
        call_api(
            t,
            tok_b,
            "POST",
            "/waitlist",
            409,
            {"courseId": course_open_id, "preferredShift": "evening"},
            "WAITLIST_DUPLICATE",
            is_raw_token=True,
        )

        # Staff adds Student C as #2 in same (course_open_id, evening) queue
        wl_c = call_api(
            t,
            "staff",
            "POST",
            "/waitlist",
            201,
            {
                "studentId": sid_c,
                "courseId": course_open_id,
                "preferredShift": "evening",
                "preferredDays": "T2-T4-T6",
            },
        )
        wl_c_id = int(wl_c["id"])
        created_waitlist_ids.append(wl_c_id)
        t.assert_true(
            wl_c.get("queuePosition") == 2
            and wl_c.get("seatHeld") is False
            and wl_c.get("invoiceCreated") is False,
            f"Student C waitlist created at FIFO #2 with zero seat/invoice (got pos={wl_c.get('queuePosition')})",
        )

        # Verify directly in DB: 0 enrollments in cls_one_seat_id and 0 invoices for B and C
        t.conn.commit()
        occ_before = query_one(
            t.conn, "SELECT COUNT(*) AS cnt FROM enrollments WHERE class_id = %s", (cls_one_seat_id,)
        )
        inv_before = query_one(
            t.conn,
            """SELECT COUNT(*) AS cnt
               FROM tuition_invoices ti
               JOIN enrollments e ON e.id = ti.enrollment_id
               WHERE e.student_id IN (%s, %s)""",
            (sid_b, sid_c),
        )
        t.assert_true(
            int((occ_before or {}).get("cnt") or 0) == 0
            and int((inv_before or {}).get("cnt") or 0) == 0,
            "Rule 03 DB check: 0 class seats occupied and 0 tuition invoices while waiting",
        )

        # Anti-IDOR GET / PATCH / promote for students
        call_api(t, tok_b, "GET", f"/waitlist?studentId={sid_c}", 403, expected_code="FORBIDDEN", is_raw_token=True)
        own_list = call_api(t, tok_b, "GET", "/waitlist", 200, is_raw_token=True)
        t.assert_true(
            len(own_list.get("items", [])) == 1
            and int(own_list["items"][0]["id"]) == wl_b_id,
            "Student B GET /waitlist returns strictly own waitlist entry",
        )
        call_api(
            t,
            tok_b,
            "PATCH",
            f"/waitlist/{wl_c_id}",
            403,
            {"status": "cancelled"},
            "FORBIDDEN",
            is_raw_token=True,
        )
        call_api(
            t,
            tok_b,
            "PATCH",
            f"/waitlist/{wl_b_id}",
            403,
            {"status": "notified"},
            "FORBIDDEN",
            is_raw_token=True,
        )
        call_api(
            t,
            tok_b,
            "POST",
            f"/waitlist/{wl_b_id}/promote",
            403,
            {"classId": cls_one_seat_id},
            is_raw_token=True,
        )
        call_api(
            t,
            "staff",
            "PATCH",
            f"/waitlist/{wl_b_id}",
            400,
            {"status": "enrolled"},
            "USE_PROMOTE_ENDPOINT",
        )

        # ── 3. Notify Student B (STILL zero seat hold, zero invoice) ──────────────
        notified_b = call_api(
            t,
            "staff",
            "PATCH",
            f"/waitlist/{wl_b_id}",
            200,
            {"status": "notified", "notifiedClassId": cls_one_seat_id},
        )
        t.assert_true(
            notified_b.get("status") == "notified"
            and notified_b.get("notifiedAt") is not None
            and int(notified_b.get("notifiedClassId") or 0) == cls_one_seat_id
            and notified_b.get("seatHeld") is False
            and notified_b.get("invoiceCreated") is False,
            "Notified waitlist entry records notifiedAt & notifiedClassId without holding seat or invoicing",
        )

        # Matching classes lookup
        matches = call_api(t, "staff", "GET", f"/waitlist/{wl_b_id}/matching-classes", 200)
        match_ids = {int(c["classId"]) for c in matches.get("classes", [])}
        t.assert_true(
            {cls_one_seat_id, cls_conflict_id, cls_pending_id}.issubset(match_ids),
            "GET /waitlist/{id}/matching-classes lists all open classes of the same course",
        )

        # ── 4. Rule 03 Last-Seat Competition on Promote ───────────────────────────
        # Promote Student B into 1-seat class -> 201 confirmed + 1 invoice created
        prom_b = call_api(
            t,
            "staff",
            "POST",
            f"/waitlist/{wl_b_id}/promote",
            201,
            {"classId": cls_one_seat_id, "confirmImmediately": True},
        )
        t.assert_true(
            prom_b.get("enrollmentStatus") == "confirmed"
            and prom_b.get("seatHeld") is True
            and prom_b.get("invoiceCreated") is True
            and int(prom_b.get("amountDue") or 0) == 4900000
            and str(prom_b.get("invoiceCode") or "").startswith("PT-ENR-")
            and prom_b.get("entry", {}).get("status") == "enrolled",
            "Promote Student B into 1-seat class confirms enrollment & creates single tuition invoice",
        )

        # Promote Student C into the SAME now-full 1-seat class -> 409 CLASS_FULL, zero invoice!
        call_api(
            t,
            "staff",
            "POST",
            f"/waitlist/{wl_c_id}/promote",
            409,
            {"classId": cls_one_seat_id, "confirmImmediately": True},
            "CLASS_FULL",
        )

        # Verify Student C is STILL waiting, shifted up to FIFO #1, and has ZERO invoices!
        list_after_full = call_api(
            t, "staff", "GET", f"/waitlist?courseId={course_open_id}&preferredShift=evening&status=active", 200
        )
        active_items = list_after_full.get("items", [])
        t.assert_true(
            len(active_items) == 1
            and int(active_items[0]["id"]) == wl_c_id
            and active_items[0]["status"] == "waiting"
            and active_items[0]["queuePosition"] == 1
            and active_items[0]["invoiceCreated"] is False,
            "Rule 03: after #1 takes last seat, #2 shifts to FIFO #1 and stays waiting with 0 debt",
        )
        t.conn.commit()
        inv_c = query_one(
            t.conn,
            """SELECT COUNT(*) AS cnt FROM tuition_invoices ti
               JOIN enrollments e ON e.id = ti.enrollment_id
               WHERE e.student_id = %s""",
            (sid_c,),
        )
        t.assert_true(
            int((inv_c or {}).get("cnt") or 0) == 0,
            "Rule 03 DB check: blocked Student C has strictly 0 tuition invoices",
        )

        # ── 5. Rule 04 / LH04 Schedule Conflict Guard on Promote ──────────────────
        # Promote Student C into cls_conflict_id (overlaps Student C's cls_other_id on 2027-03-10) -> 409!
        call_api(
            t,
            "staff",
            "POST",
            f"/waitlist/{wl_c_id}/promote",
            409,
            {"classId": cls_conflict_id, "confirmImmediately": True},
        )
        # Wrong course class -> 400 COURSE_MISMATCH
        call_api(
            t,
            "staff",
            "POST",
            f"/waitlist/{wl_c_id}/promote",
            400,
            {"classId": cls_other_id, "confirmImmediately": True},
            "COURSE_MISMATCH",
        )

        # ── 6. Promote with confirmImmediately=False (Pending, Zero Invoice) ──────
        prom_c = call_api(
            t,
            "staff",
            "POST",
            f"/waitlist/{wl_c_id}/promote",
            201,
            {"classId": cls_pending_id, "confirmImmediately": False},
        )
        t.assert_true(
            prom_c.get("enrollmentStatus") == "pending"
            and prom_c.get("invoiceId") is None
            and prom_c.get("invoiceCreated") is False
            and prom_c.get("entry", {}).get("status") == "enrolled",
            "Promote with confirmImmediately=False creates pending enrollment without invoice",
        )

        # Already enrolled entry cannot be promoted or patched again -> 409 WAITLIST_ALREADY_CLOSED
        call_api(
            t,
            "staff",
            "POST",
            f"/waitlist/{wl_c_id}/promote",
            409,
            {"classId": cls_pending_id, "confirmImmediately": True},
            "WAITLIST_ALREADY_CLOSED",
        )
        call_api(
            t,
            "staff",
            "PATCH",
            f"/waitlist/{wl_c_id}",
            409,
            {"status": "cancelled"},
            "WAITLIST_ALREADY_CLOSED",
        )

        # ── 7. Student Self-Cancel & Re-queue + Audit Logs ────────────────────────
        wl_d = call_api(
            t,
            tok_d,
            "POST",
            "/waitlist",
            201,
            {"courseId": course_open_id, "preferredShift": "weekend"},
            is_raw_token=True,
        )
        wl_d_id = int(wl_d["id"])
        created_waitlist_ids.append(wl_d_id)

        cancelled_d = call_api(
            t,
            tok_d,
            "PATCH",
            f"/waitlist/{wl_d_id}",
            200,
            {"status": "cancelled", "notes": "Đổi kế hoạch học"},
            is_raw_token=True,
        )
        t.assert_true(
            cancelled_d.get("status") == "cancelled"
            and cancelled_d.get("queuePosition") is None,
            "Student D self-cancels own waitlist entry cleanly",
        )

        # Student D can re-queue on the same course & shift after cancelling
        wl_d2 = call_api(
            t,
            tok_d,
            "POST",
            "/waitlist",
            201,
            {"courseId": course_open_id, "preferredShift": "weekend"},
            is_raw_token=True,
        )
        created_waitlist_ids.append(int(wl_d2["id"]))
        t.assert_true(
            wl_d2.get("status") == "waiting" and wl_d2.get("queuePosition") == 1,
            "Student D can re-join waitlist after cancelling previous entry",
        )

        # Verify audit_logs entries
        t.conn.commit()
        audit_row = query_one(
            t.conn,
            """SELECT COUNT(DISTINCT action) AS cnt
               FROM audit_logs
               WHERE target_table = 'waitlist_entries'
                 AND target_id IN %s
                 AND action IN ('CREATE_WAITLIST_ENTRY', 'NOTIFY_WAITLIST_ENTRY', 'PROMOTE_WAITLIST_TO_CLASS', 'CANCEL_WAITLIST_ENTRY')""",
            (tuple(created_waitlist_ids),),
        )
        t.assert_true(
            int((audit_row or {}).get("cnt") or 0) == 4,
            f"All 4 waitlist audit actions recorded in audit_logs (got {(audit_row or {}).get('cnt')})",
        )
    finally:
        # Clean up QA fixtures in FK-safe order
        if created_waitlist_ids:
            execute_stmt(
                t.conn,
                "DELETE FROM waitlist_entries WHERE id IN %s",
                (tuple(created_waitlist_ids),),
            )
        if created_class_ids:
            execute_stmt(
                t.conn,
                """DELETE tp FROM tuition_payments tp
                   JOIN tuition_invoices ti ON ti.id = tp.invoice_id
                   JOIN enrollments e ON e.id = ti.enrollment_id
                   WHERE e.class_id IN %s""",
                (tuple(created_class_ids),),
            )
            execute_stmt(
                t.conn,
                """DELETE ti FROM tuition_invoices ti
                   JOIN enrollments e ON e.id = ti.enrollment_id
                   WHERE e.class_id IN %s""",
                (tuple(created_class_ids),),
            )
            execute_stmt(
                t.conn,
                "DELETE FROM enrollments WHERE class_id IN %s",
                (tuple(created_class_ids),),
            )
        if created_schedule_ids:
            execute_stmt(
                t.conn,
                "DELETE FROM schedules WHERE id IN %s",
                (tuple(created_schedule_ids),),
            )
        if created_class_ids:
            execute_stmt(
                t.conn,
                "DELETE FROM classes WHERE id IN %s",
                (tuple(created_class_ids),),
            )
        if created_course_ids:
            execute_stmt(
                t.conn,
                "DELETE FROM courses WHERE id IN %s",
                (tuple(created_course_ids),),
            )
        if created_student_ids:
            execute_stmt(
                t.conn,
                "DELETE FROM students WHERE id IN %s",
                (tuple(created_student_ids),),
            )
        if created_user_ids:
            execute_stmt(
                t.conn,
                "DELETE FROM users WHERE id IN %s",
                (tuple(created_user_ids),),
            )
        execute_stmt(
            t.conn, "DELETE FROM audit_logs WHERE target_table = 'waitlist_entries'"
        )
        t.conn.commit()
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
