"""QA suite for QT02: Báo cáo tuyển sinh, chuyển lớp, bảo lưu và tỷ lệ lấp đầy lớp.

Covers:
  1. RBAC (anon -> 401; teacher -> 403; student -> 403; staff & admin -> 200)
  2. Filter validation (bad fromDate -> 400; fromDate > toDate -> 400; invalid status -> 400)
  3. Exact source-data reconciliation on a dedicated isolated course:
     - 2 classes: CLS1 (max=4: 2 confirmed + 1 pending = 3/4 = 75.0% moderate, 1 reserved)
                  CLS2 (max=2: 2 confirmed = 2/2 = 100.0% full)
     - 1 class_transfer (CLS1 -> CLS2)
     - 1 enrollment_reserve (on CLS1, active)
     - 2 active waitlist entries (1 waiting + 1 notified) + 1 cancelled waitlist (excluded!)
     - Verify exact KPI totals: totalClasses=2, fullClassesCount=1, totalCapacity=6, totalOccupiedSeats=5,
       overallFillRatePercent=83.33%, transfersCount=1, reservesCount=1, activeWaitlistCount=2
     - Verify byCourse exact counts & fillRatePercent=83.33%
     - Verify byClass capacityBand ('moderate' vs 'full') & seatsRemaining (1 vs 0)
  4. Date-window filtering (fromDate/toDate isolates events accurately) & status filtering ('open' vs 'completed')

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

from app.db import execute_stmt  # noqa: E402


def call_api(
    t: ScheduleQA,
    role: str | None,
    method: str,
    path: str,
    expected_status: int,
    expected_code: str | None = None,
) -> dict:
    token = t.tokens.get(role or "") if role else None
    resp = http_json(t.api, method, path, None, token)
    payload = resp["body"]
    ok = resp["status"] == expected_status and (
        expected_code is None or payload.get("code") == expected_code
    )
    label = f"{role or 'anon'} {method} {path} -> {expected_status} {expected_code or ''}"
    t.assert_true(
        ok,
        label
        if ok
        else f"{label} (got {resp['status']} {payload.get('code')} {payload.get('message')})",
    )
    return payload.get("data", {})


def main() -> int:
    t = ScheduleQA("test_qt02_enrollment_reports_qa.py")
    tag = secrets.token_hex(3).upper()

    created_course_ids: list[int] = []
    created_class_ids: list[int] = []
    created_student_ids: list[int] = []

    try:
        # Dedicated course so assertions are 100% isolated from seeded data
        course_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label,
                duration_weeks, sessions_count, original_fee, promo_fee, enrollment_status, thumbnail_url)
               VALUES (%s, 'IELTS', %s, 'QT02 QA Course', 'Trung cấp', 12, 24, 6000000, 5000000, 'open', '/images/qt02.jpg')""",
            (f"QT2-{tag}", f"QT02 Report Course {tag}"),
        )
        created_course_ids.append(course_id)

        # Create 6 dedicated students
        for i in range(1, 7):
            sid, _ = execute_stmt(
                t.conn,
                """INSERT INTO students (student_code, full_name, phone, email, status)
                   VALUES (%s, %s, %s, %s, 'active')""",
                (
                    f"HV-Q2{i}{tag}",
                    f"QT02 Student {i} {tag}",
                    f"0919{i}{secrets.randbelow(89999) + 10000}",
                    f"qt02.{i}.{tag.lower()}@example.com",
                ),
            )
            created_student_ids.append(sid)

        # CLS1: max=4, status='open'
        cls1_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, start_date, max_students, status)
               VALUES (%s, %s, %s, 'CS1', 'P.801', '2026-10-01', 4, 'open')""",
            (course_id, t.teacher_id, f"Q2C1-{tag}"),
        )
        # CLS2: max=2, status='ongoing'
        cls2_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, start_date, max_students, status)
               VALUES (%s, %s, %s, 'CS1', 'P.802', '2026-10-15', 2, 'ongoing')""",
            (course_id, t.teacher_id, f"Q2C2-{tag}"),
        )
        created_class_ids.extend([cls1_id, cls2_id])

        # Enrollments on CLS1 (in Oct 2026):
        # S1 confirmed, S2 confirmed, S3 pending -> 3/4 = 75.0% (moderate)
        # S4 reserved -> does NOT occupy seat; tracked in enrollment_reserves
        # S5 transferred -> moved to CLS2; tracked in class_transfers
        execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status, enrolled_at) VALUES (%s, %s, 'confirmed', '2026-10-02 09:00:00')",
            (created_student_ids[0], cls1_id),
        )
        execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status, enrolled_at) VALUES (%s, %s, 'confirmed', '2026-10-03 09:00:00')",
            (created_student_ids[1], cls1_id),
        )
        execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status, enrolled_at) VALUES (%s, %s, 'pending', '2026-10-04 09:00:00')",
            (created_student_ids[2], cls1_id),
        )
        enr_res_id, _ = execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status, enrolled_at) VALUES (%s, %s, 'reserved', '2026-10-05 09:00:00')",
            (created_student_ids[3], cls1_id),
        )
        enr_tr_from_id, _ = execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status, enrolled_at) VALUES (%s, %s, 'transferred', '2026-10-06 09:00:00')",
            (created_student_ids[4], cls1_id),
        )

        # Enrollments on CLS2: S5 confirmed (transferred in), S6 confirmed -> 2/2 = 100.0% (full)
        enr_tr_to_id, _ = execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status, enrolled_at) VALUES (%s, %s, 'confirmed', '2026-10-16 10:00:00')",
            (created_student_ids[4], cls2_id),
        )
        execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status, enrolled_at) VALUES (%s, %s, 'confirmed', '2026-10-17 10:00:00')",
            (created_student_ids[5], cls2_id),
        )

        # 1 class transfer (Oct 16)
        execute_stmt(
            t.conn,
            """INSERT INTO class_transfers
               (student_id, from_enrollment_id, to_enrollment_id, from_class_id, to_class_id,
                from_fee, to_fee, fee_delta, settlement_type, reason, created_at)
               VALUES (%s, %s, %s, %s, %s, 5000000, 5000000, 0, 'even', 'QT02 transfer', '2026-10-16 10:00:00')""",
            (created_student_ids[4], enr_tr_from_id, enr_tr_to_id, cls1_id, cls2_id),
        )

        # 1 enrollment reserve (Oct 12)
        execute_stmt(
            t.conn,
            """INSERT INTO enrollment_reserves
               (student_id, source_enrollment_id, source_class_id, reserved_at, expires_at,
                preserved_balance, status, reason)
               VALUES (%s, %s, %s, '2026-10-12 10:00:00', '2027-06-01', 2500000, 'active', 'QT02 reserve')""",
            (created_student_ids[3], enr_res_id, cls1_id),
        )

        # Waitlist: 1 waiting + 1 notified (active=2), plus 1 cancelled (must NOT count as active!)
        execute_stmt(
            t.conn,
            "INSERT INTO waitlist_entries (student_id, course_id, preferred_shift, status) VALUES (%s, %s, 'evening', 'waiting')",
            (created_student_ids[0], course_id),
        )
        execute_stmt(
            t.conn,
            "INSERT INTO waitlist_entries (student_id, course_id, preferred_shift, status) VALUES (%s, %s, 'morning', 'notified')",
            (created_student_ids[1], course_id),
        )
        execute_stmt(
            t.conn,
            "INSERT INTO waitlist_entries (student_id, course_id, preferred_shift, status) VALUES (%s, %s, 'weekend', 'cancelled')",
            (created_student_ids[2], course_id),
        )
        t.conn.commit()

        # ── 1. RBAC & Validation ──────────────────────────────────────────────────
        call_api(t, None, "GET", "/reports/enrollments", 401)
        call_api(t, "teacher", "GET", "/reports/enrollments", 403)
        call_api(t, "student", "GET", "/reports/enrollments", 403)
        call_api(t, "staff", "GET", "/reports/enrollments?fromDate=2026-99-99", 400, "VALIDATION_ERROR")
        call_api(
            t,
            "staff",
            "GET",
            "/reports/enrollments?fromDate=2026-11-01&toDate=2026-10-01",
            400,
            "VALIDATION_ERROR",
        )
        call_api(t, "staff", "GET", "/reports/enrollments?status=invalid", 400, "VALIDATION_ERROR")

        # ── 2. Exact Source-Data Reconciliation on Dedicated Course ───────────────
        rep = call_api(t, "admin", "GET", f"/reports/enrollments?courseId={course_id}", 200)
        kpis = rep.get("kpis", {})
        t.assert_true(
            kpis.get("totalClasses") == 2
            and kpis.get("openOrOngoingClasses") == 2
            and kpis.get("fullClassesCount") == 1
            and kpis.get("totalCapacity") == 6
            and kpis.get("totalOccupiedSeats") == 5
            and kpis.get("totalConfirmedSeats") == 4
            and kpis.get("overallFillRatePercent") == 83.33
            and kpis.get("newEnrollments") == 7
            and kpis.get("transfersCount") == 1
            and kpis.get("reservesCount") == 1
            and kpis.get("activeWaitlistCount") == 2
            and kpis.get("activeStudentsCount") == 4,
            f"QT02 KPIs match source tables exactly (got {kpis})",
        )

        by_course = rep.get("byCourse", [])
        t.assert_true(
            len(by_course) == 1
            and by_course[0]["courseId"] == course_id
            and by_course[0]["classesCount"] == 2
            and by_course[0]["totalCapacity"] == 6
            and by_course[0]["occupiedSeats"] == 5
            and by_course[0]["fillRatePercent"] == 83.33
            and by_course[0]["transfersIn"] == 1
            and by_course[0]["transfersOut"] == 1
            and by_course[0]["reservesCount"] == 1
            and by_course[0]["activeWaitlist"] == 2,
            f"QT02 byCourse matches source tables exactly (got {by_course})",
        )

        cls_map = {int(c["classId"]): c for c in rep.get("byClass", [])}
        t.assert_true(
            cls_map[cls1_id]["occupiedSeats"] == 3
            and cls_map[cls1_id]["seatsRemaining"] == 1
            and cls_map[cls1_id]["fillRatePercent"] == 75.0
            and cls_map[cls1_id]["capacityBand"] == "moderate"
            and cls_map[cls2_id]["occupiedSeats"] == 2
            and cls_map[cls2_id]["seatsRemaining"] == 0
            and cls_map[cls2_id]["fillRatePercent"] == 100.0
            and cls_map[cls2_id]["capacityBand"] == "full",
            "QT02 byClass computes exact seatsRemaining, fillRatePercent & capacityBand (moderate vs full)",
        )

        # ── 3. Date-Window & Status Filtering ─────────────────────────────────────
        # Window 2026-10-15..2026-10-31: only 2 enrollments (Oct 16, Oct 17), 1 transfer (Oct 16), 0 reserves (reserve was Oct 12)
        rep_win = call_api(
            t,
            "staff",
            "GET",
            f"/reports/enrollments?courseId={course_id}&fromDate=2026-10-15&toDate=2026-10-31",
            200,
        )
        t.assert_true(
            rep_win["kpis"]["newEnrollments"] == 2
            and rep_win["kpis"]["transfersCount"] == 1
            and rep_win["kpis"]["reservesCount"] == 0,
            f"Date window filters enrollments/transfers/reserves accurately (got {rep_win['kpis']})",
        )

        # Status filter 'ongoing' isolates CLS2 (1 class, 100% fill)
        rep_ongoing = call_api(
            t,
            "staff",
            "GET",
            f"/reports/enrollments?courseId={course_id}&status=ongoing",
            200,
        )
        t.assert_true(
            rep_ongoing["kpis"]["totalClasses"] == 1
            and rep_ongoing["kpis"]["overallFillRatePercent"] == 100.0,
            "Status filter 'ongoing' isolates CLS2 cleanly with 100% fill rate",
        )
    finally:
        if created_student_ids:
            execute_stmt(
                t.conn, "DELETE FROM waitlist_entries WHERE student_id IN %s", (tuple(created_student_ids),)
            )
            execute_stmt(
                t.conn, "DELETE FROM enrollment_reserves WHERE student_id IN %s", (tuple(created_student_ids),)
            )
            execute_stmt(
                t.conn, "DELETE FROM class_transfers WHERE student_id IN %s", (tuple(created_student_ids),)
            )
            execute_stmt(
                t.conn, "DELETE FROM enrollments WHERE student_id IN %s", (tuple(created_student_ids),)
            )
        if created_class_ids:
            execute_stmt(t.conn, "DELETE FROM classes WHERE id IN %s", (tuple(created_class_ids),))
        if created_course_ids:
            execute_stmt(t.conn, "DELETE FROM courses WHERE id IN %s", (tuple(created_course_ids),))
        if created_student_ids:
            execute_stmt(t.conn, "DELETE FROM students WHERE id IN %s", (tuple(created_student_ids),))
        t.conn.commit()
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
