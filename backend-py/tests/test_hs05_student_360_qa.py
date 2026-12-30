"""QA suite for HS05: Hồ sơ học tập 360° theo học viên (GET /students/{student_id}/profile-360).

Covers:
  1. RBAC & Owner Privacy Matrix:
     - Anonymous -> 401 AUTH_REQUIRED
     - Teacher -> 403 FORBIDDEN
     - Student accessing another student's ID (or non-existent ID) -> 403 FORBIDDEN (no existence leak)
     - Unlinked student account -> 403 FORBIDDEN
     - Non-positive / non-existent student ID for Staff/Admin -> 400 VALIDATION_ERROR / 404 NOT_FOUND
     - Linked student viewing own profile -> 200 OK with internalNotesRedacted=True and internal notes stripped
     - Staff & Admin viewing same profile -> 200 OK with internalNotesRedacted=False and internal notes preserved
  2. Full 360° Cross-Module Aggregation:
     - Enrollments across lifecycle states ('transferred', 'confirmed', 'reserved')
     - KQ03 attendance metrics per enrollment & overall KPI (present + late vs absent, warning level)
     - Grades (midterm, final, overall, resultLabel) & CC01 certificates
     - Academic changes: TS05 class_transfers, TS07 enrollment_reserves (active reserve balance),
       TS01 placement_tests, TS03 waitlist_entries
     - Voucher-backed tuition accounting (tuition_invoices + tuition_payments + refund_requests)
     - Recent attendance logs & descending unified 360° timeline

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
from app.db import execute_stmt  # noqa: E402


def main() -> int:
    t = ScheduleQA("test_hs05_student_360_qa.py")
    tag = secrets.token_hex(3).upper()

    created_user_ids: list[int] = []
    created_student_id: int | None = None
    created_class_ids: list[int] = []
    created_schedule_ids: list[int] = []
    created_enrollment_ids: list[int] = []
    created_invoice_ids: list[int] = []
    created_refund_ids: list[int] = []
    created_payment_ids: list[int] = []
    created_transfer_id: int | None = None
    created_reserve_id: int | None = None
    created_cert_id: int | None = None
    created_pt_id: int | None = None
    created_wl_id: int | None = None

    try:
        # ------------------------------------------------------------------
        # 1. Seed isolated multi-module 360° fixture for a new student + user
        # ------------------------------------------------------------------
        pw_hash = hash_user_password("Hs05Student!2027")
        student_email = f"hs05.{tag.lower()}@ifbbpro.local"
        unlinked_email = f"hs05.unlinked.{tag.lower()}@ifbbpro.local"

        student_user_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO users (email, password_hash, full_name, role, is_active, account_status)
               VALUES (%s, %s, %s, 'student', 1, 'active')""",
            (student_email, pw_hash, f"Học viên 360 {tag}"),
        )
        created_user_ids.append(student_user_id)

        unlinked_user_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO users (email, password_hash, full_name, role, is_active, account_status)
               VALUES (%s, %s, %s, 'student', 1, 'active')""",
            (unlinked_email, pw_hash, f"Học viên Chưa Liên Kết {tag}"),
        )
        created_user_ids.append(unlinked_user_id)

        secret_staff_note = f"GHI_CHU_NOI_BO_MAT_{tag}: Học viên cần theo dõi sát học phí đợt 2."
        secret_pt_note = f"PT_NOI_BO_{tag}: Giám khảo lưu ý tâm lý phòng thi."
        secret_wl_note = f"WL_NOI_BO_{tag}: Ưu tiên gọi điện cho phụ huynh."
        secret_cert_note = f"CERT_NOI_BO_{tag}: Đã đối chiếu bản cứng."

        created_student_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO students
               (user_id, student_code, full_name, phone, email, date_of_birth,
                guardian_name, guardian_phone, notes, status)
               VALUES (%s, %s, %s, %s, %s, '2005-08-19', 'Phụ huynh 360', '0909888777', %s, 'active')""",
            (
                student_user_id,
                f"HV-360-{tag}",
                f"Học viên 360 {tag}",
                f"097{secrets.randbelow(9000000) + 1000000}",
                student_email,
                secret_staff_note,
            ),
        )

        # Create 3 isolated classes under course 1 & course 2
        cls_a_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, start_date, end_date, max_students, status)
               VALUES (1, 1, %s, 'Cơ sở 1', 'P.201', '2026-10-01', '2026-12-20', 16, 'ongoing')""",
            (f"HS05-A-{tag}",),
        )
        cls_b_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, start_date, end_date, max_students, status)
               VALUES (1, 1, %s, 'Cơ sở 1', 'P.204', '2026-10-15', '2027-01-30', 16, 'ongoing')""",
            (f"HS05-B-{tag}",),
        )
        cls_c_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, start_date, end_date, max_students, status)
               VALUES (2, 2, %s, 'Cơ sở 1', 'P.302', '2026-11-01', '2027-02-15', 18, 'ongoing')""",
            (f"HS05-C-{tag}",),
        )
        created_class_ids.extend([cls_a_id, cls_b_id, cls_c_id])

        # Placement test (TS01) & Waitlist (TS03)
        created_pt_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO placement_tests
               (student_id, language_group, test_date, listening_score, reading_score,
                writing_score, speaking_score, overall_score, recommended_level,
                recommended_course_id, evaluated_by_user_id, notes)
               VALUES (%s, 'IELTS', '2026-09-25', 6.00, 6.50, 5.50, 6.00, 6.00, 'Trung cấp', 1, 2, %s)""",
            (created_student_id, secret_pt_note),
        )

        # Enrollments: A (transferred), B (confirmed), C (reserved)
        enr_a_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO enrollments (student_id, class_id, enrolled_at, status, quoted_fee)
               VALUES (%s, %s, '2026-10-01 08:00:00', 'transferred', 4060000)""",
            (created_student_id, cls_a_id),
        )
        enr_b_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO enrollments (student_id, class_id, enrolled_at, status, quoted_fee)
               VALUES (%s, %s, '2026-10-10 09:00:00', 'confirmed', 4060000)""",
            (created_student_id, cls_b_id),
        )
        enr_c_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO enrollments (student_id, class_id, enrolled_at, status, quoted_fee)
               VALUES (%s, %s, '2026-11-02 10:00:00', 'reserved', 2925000)""",
            (created_student_id, cls_c_id),
        )
        created_enrollment_ids.extend([enr_a_id, enr_b_id, enr_c_id])

        created_wl_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO waitlist_entries
               (student_id, course_id, preferred_shift, preferred_days, status,
                priority_order, enrolled_class_id, enrollment_id, created_by_user_id, notes)
               VALUES (%s, 1, 'morning', 'T2-T4-T6', 'enrolled', 10, %s, %s, 2, %s)""",
            (created_student_id, cls_b_id, enr_b_id, secret_wl_note),
        )

        # Invoices + Payments + Refund Requests
        inv_b_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO tuition_invoices
               (enrollment_id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status, due_date, paid_at)
               VALUES (%s, %s, 4060000, 4060000, 500000, 'partially_refunded', '2026-10-20', '2026-10-11 09:30:00')""",
            (enr_b_id, f"PT-360B-{tag}"),
        )
        inv_c_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO tuition_invoices
               (enrollment_id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status, due_date, paid_at)
               VALUES (%s, %s, 2925000, 1500000, 0, 'partial', '2026-11-15', '2026-11-03 14:00:00')""",
            (enr_c_id, f"PT-360C-{tag}"),
        )
        created_invoice_ids.extend([inv_b_id, inv_c_id])

        rf_disbursed_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO refund_requests
               (invoice_id, requested_by_user_id, approved_by_user_id, amount, reason,
                refund_category, status, decided_at, disbursed_at)
               VALUES (%s, 2, 1, 500000, 'Hoàn ưu đãi học bổng đầu kỳ', 'overpayment',
                       'approved', '2026-10-15 10:00:00', '2026-10-15 15:00:00')""",
            (inv_b_id,),
        )
        rf_pending_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO refund_requests
               (invoice_id, requested_by_user_id, approved_by_user_id, amount, reason,
                refund_category, status)
               VALUES (%s, 2, NULL, 300000, 'Đề nghị hoàn phí tài liệu', 'other', 'pending')""",
            (inv_c_id,),
        )
        created_refund_ids.extend([rf_disbursed_id, rf_pending_id])

        pay_b_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO tuition_payments
               (invoice_id, refund_request_id, entry_type, amount, payment_method,
                disbursement_status, actor_user_id, reference_code, note, transacted_at)
               VALUES (%s, NULL, 'payment', 4060000, 'bank_transfer', 'recorded', 2, %s, 'Thu đủ lớp B', '2026-10-11 09:30:00')""",
            (inv_b_id, f"PAY-B-{tag}"),
        )
        ref_pay_b_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO tuition_payments
               (invoice_id, refund_request_id, entry_type, amount, payment_method,
                disbursement_status, actor_user_id, reference_code, note, transacted_at)
               VALUES (%s, %s, 'refund', 500000, 'bank_transfer', 'disbursed', 1, %s, 'Giải ngân hoàn 500k', '2026-10-15 15:00:00')""",
            (inv_b_id, rf_disbursed_id, f"REF-B-{tag}"),
        )
        pay_c_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO tuition_payments
               (invoice_id, refund_request_id, entry_type, amount, payment_method,
                disbursement_status, actor_user_id, reference_code, note, transacted_at)
               VALUES (%s, NULL, 'payment', 1500000, 'cash', 'recorded', 2, %s, 'Thu đợt 1 lớp C', '2026-11-03 14:00:00')""",
            (inv_c_id, f"PAY-C-{tag}"),
        )
        created_payment_ids.extend([pay_b_id, ref_pay_b_id, pay_c_id])

        # TS05 Class transfer A -> B & TS07 Active reserve on C
        created_transfer_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO class_transfers
               (student_id, from_enrollment_id, to_enrollment_id, from_class_id, to_class_id,
                target_invoice_id, from_fee, to_fee, fee_delta, transferable_credit,
                credit_applied, additional_due, excess_credit, settlement_type, reason, transferred_by_user_id)
               VALUES (%s, %s, %s, %s, %s, %s, 4060000, 4060000, 0, 4060000,
                       4060000, 0, 0, 'even', 'Đổi ca học phù hợp lịch trường ĐH', 2)""",
            (created_student_id, enr_a_id, enr_b_id, cls_a_id, cls_b_id, inv_b_id),
        )

        created_reserve_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO enrollment_reserves
               (student_id, source_enrollment_id, source_class_id, source_invoice_id,
                reserved_at, expires_at, preserved_balance, credit_consumed, status,
                reason, created_by_user_id)
               VALUES (%s, %s, %s, %s, '2026-11-20 11:00:00', '2027-05-20',
                       1500000, 0, 'active', 'Bảo lưu 6 tháng đi thực tập doanh nghiệp', 2)""",
            (created_student_id, enr_c_id, cls_c_id, inv_c_id),
        )

        # Schedules & Attendance on Class B: 3 past marked sessions (1 present, 1 late, 1 absent_unexcused -> 66.67%) + 1 future session
        sch1_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO schedules
               (class_id, schedule_type, schedule_code, title, event_date, time_slot, start_at, end_at, location, summary, session_status)
               VALUES (%s, 'class_session', %s, 'Buổi 1: Listening', '2026-10-16', '08:00 - 10:00', '2026-10-16 08:00:00', '2026-10-16 10:00:00', 'P.204', 'HS05 QA', 'completed')""",
            (cls_b_id, f"SCH-360-1-{tag}"),
        )
        sch2_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO schedules
               (class_id, schedule_type, schedule_code, title, event_date, time_slot, start_at, end_at, location, summary, session_status)
               VALUES (%s, 'class_session', %s, 'Buổi 2: Reading', '2026-10-18', '08:00 - 10:00', '2026-10-18 08:00:00', '2026-10-18 10:00:00', 'P.204', 'HS05 QA', 'completed')""",
            (cls_b_id, f"SCH-360-2-{tag}"),
        )
        sch3_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO schedules
               (class_id, schedule_type, schedule_code, title, event_date, time_slot, start_at, end_at, location, summary, session_status)
               VALUES (%s, 'class_session', %s, 'Buổi 3: Writing', '2026-10-20', '08:00 - 10:00', '2026-10-20 08:00:00', '2026-10-20 10:00:00', 'P.204', 'HS05 QA', 'completed')""",
            (cls_b_id, f"SCH-360-3-{tag}"),
        )
        sch4_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO schedules
               (class_id, schedule_type, schedule_code, title, event_date, time_slot, start_at, end_at, location, summary, session_status)
               VALUES (%s, 'class_session', %s, 'Buổi 4: Speaking Future', '2027-06-15', '08:00 - 10:00', '2027-06-15 08:00:00', '2027-06-15 10:00:00', 'P.204', 'HS05 QA', 'scheduled')""",
            (cls_b_id, f"SCH-360-4-{tag}"),
        )
        created_schedule_ids.extend([sch1_id, sch2_id, sch3_id, sch4_id])

        execute_stmt(
            t.conn,
            """INSERT INTO attendance (class_id, schedule_id, student_id, session_date, status, marked_by_role, checked_in_at, note)
               VALUES
               (%s, %s, %s, '2026-10-16', 'present', 'teacher', '2026-10-16 08:02:00', 'Đúng giờ'),
               (%s, %s, %s, '2026-10-18', 'late', 'student', '2026-10-18 08:12:00', 'Trễ 12 phút'),
               (%s, %s, %s, '2026-10-20', 'absent_unexcused', 'teacher', '2026-10-20 09:55:00', 'Vắng không báo')""",
            (
                cls_b_id, sch1_id, created_student_id,
                cls_b_id, sch2_id, created_student_id,
                cls_b_id, sch3_id, created_student_id,
            ),
        )

        # Grades & Certificate on Enrollment B
        execute_stmt(
            t.conn,
            """INSERT INTO grades (enrollment_id, midterm_score, final_score, overall_score, result_label)
               VALUES (%s, 7.00, 8.00, 7.60, 'Khá')""",
            (enr_b_id,),
        )
        created_cert_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO certificates
               (certificate_code, enrollment_id, student_id, class_id, course_id,
                attendance_rate, min_attendance_percent, midterm_score, final_score,
                overall_score, passing_score, grade_classification, status,
                issued_at, issued_by_user_id, notes)
               VALUES (%s, %s, %s, %s, 1, 85.00, 80, 7.00, 8.00, 7.60, 5.00,
                       'Khá', 'issued', '2026-12-01 16:00:00', 1, %s)""",
            (f"CERT-360-{tag}", enr_b_id, created_student_id, cls_b_id, secret_cert_note),
        )

        # Issue access tokens for the new linked student & unlinked student
        linked_token = issue_access_token(
            {
                "id": student_user_id,
                "email": student_email,
                "role": "student",
                "session_version": 1,
            }
        )
        unlinked_token = issue_access_token(
            {
                "id": unlinked_user_id,
                "email": unlinked_email,
                "role": "student",
                "session_version": 1,
            }
        )

        target_path = f"/students/{created_student_id}/profile-360"

        # ------------------------------------------------------------------
        # 2. RBAC & Owner Privacy Matrix
        # ------------------------------------------------------------------
        anon_res = http_json(t.api, "GET", target_path)
        t.assert_true(anon_res["status"] == 401, "Anonymous GET profile-360 -> 401")

        teacher_res = http_json(t.api, "GET", target_path, token=t.tokens["teacher"])
        t.assert_true(teacher_res["status"] == 403, "Teacher GET profile-360 -> 403")

        other_student_res = http_json(t.api, "GET", target_path, token=t.tokens["student"])
        t.assert_true(
            other_student_res["status"] == 403,
            "Seed student 1 cannot read created student's profile-360 -> 403",
        )

        student_probe_nonexistent = http_json(
            t.api, "GET", "/students/9999999/profile-360", token=linked_token
        )
        t.assert_true(
            student_probe_nonexistent["status"] == 403,
            "Student probing non-existent ID gets 403 FORBIDDEN (no ID enumeration)",
        )

        unlinked_res = http_json(t.api, "GET", target_path, token=unlinked_token)
        t.assert_true(
            unlinked_res["status"] == 403,
            "Unlinked student account cannot read profile-360 -> 403",
        )

        staff_invalid_id = http_json(
            t.api, "GET", "/students/0/profile-360", token=t.tokens["staff"]
        )
        t.assert_true(
            staff_invalid_id["status"] == 400,
            "Staff GET /students/0/profile-360 -> 400 VALIDATION_ERROR",
        )

        staff_missing_id = http_json(
            t.api, "GET", "/students/9999999/profile-360", token=t.tokens["staff"]
        )
        t.assert_true(
            staff_missing_id["status"] == 404
            and staff_missing_id["body"].get("code") == "NOT_FOUND",
            "Staff GET non-existent student profile-360 -> 404 NOT_FOUND",
        )

        # ------------------------------------------------------------------
        # 3. Staff & Admin Full 360° Verification
        # ------------------------------------------------------------------
        staff_res = http_json(t.api, "GET", target_path, token=t.tokens["staff"])
        t.assert_true(staff_res["status"] == 200, "Staff GET profile-360 -> 200 OK")
        s_data = staff_res["body"].get("data", {})

        admin_res = http_json(t.api, "GET", target_path, token=t.tokens["admin"])
        t.assert_true(admin_res["status"] == 200, "Admin GET profile-360 -> 200 OK")
        t.assert_true(
            admin_res["body"].get("data", {}).get("viewerRole") == "admin",
            "Admin response marks viewerRole='admin'",
        )

        t.assert_true(s_data.get("viewerRole") == "staff", "Staff viewerRole='staff'")
        t.assert_true(
            s_data.get("internalNotesRedacted") is False,
            "Staff internalNotesRedacted is False",
        )

        st_identity = s_data.get("student", {})
        t.assert_true(
            st_identity.get("studentCode") == f"HV-360-{tag}",
            "Identity returns matching studentCode",
        )
        t.assert_true(st_identity.get("hasAccount") is True, "Identity marks hasAccount=True")
        t.assert_true(
            st_identity.get("notes") == secret_staff_note,
            "Staff sees internal academic notes on student identity",
        )

        kpis = s_data.get("kpis", {})
        t.assert_true(kpis.get("totalEnrollments") == 3, "KPI totalEnrollments == 3")
        t.assert_true(kpis.get("activeEnrollmentsCount") == 1, "KPI activeEnrollmentsCount == 1")
        t.assert_true(
            kpis.get("transferredEnrollmentsCount") == 1,
            "KPI transferredEnrollmentsCount == 1",
        )
        t.assert_true(
            kpis.get("reservedEnrollmentsCount") == 1,
            "KPI reservedEnrollmentsCount == 1",
        )
        t.assert_true(
            kpis.get("totalAttendedSessions") == 2 and kpis.get("totalMarkedSessions") == 3,
            "KPI attendance session counts match 2/3",
        )
        t.assert_true(
            kpis.get("overallAttendanceRate") == 66.67,
            f"KPI overallAttendanceRate == 66.67 (got {kpis.get('overallAttendanceRate')})",
        )
        t.assert_true(
            kpis.get("attendanceWarningCount") == 1,
            "KPI attendanceWarningCount == 1 for critical class B",
        )
        t.assert_true(
            kpis.get("averageOverallScore") == 7.6,
            f"KPI averageOverallScore == 7.6 (got {kpis.get('averageOverallScore')})",
        )
        t.assert_true(
            kpis.get("issuedCertificatesCount") == 1,
            "KPI issuedCertificatesCount == 1",
        )
        # Finance KPIs:
        # Invoice B: due=4,060,000, paid=4,060,000, disbursed_refund=500,000 -> netPaid=3,560,000, debt=0
        # Invoice C: due=2,925,000, paid=1,500,000, refund=0 -> netPaid=1,500,000, debt=1,425,000
        t.assert_true(
            kpis.get("totalAmountDue") == 6985000,
            f"KPI totalAmountDue == 6985000 (got {kpis.get('totalAmountDue')})",
        )
        t.assert_true(
            kpis.get("totalNetPaid") == 5060000,
            f"KPI totalNetPaid == 5060000 (got {kpis.get('totalNetPaid')})",
        )
        t.assert_true(
            kpis.get("totalDisbursedRefund") == 500000,
            f"KPI totalDisbursedRefund == 500000 (got {kpis.get('totalDisbursedRefund')})",
        )
        t.assert_true(
            kpis.get("totalDebt") == 1425000,
            f"KPI totalDebt == 1425000 (got {kpis.get('totalDebt')})",
        )
        t.assert_true(
            kpis.get("activeReserveBalance") == 1500000,
            f"KPI activeReserveBalance == 1500000 (got {kpis.get('activeReserveBalance')})",
        )

        # Verify enrollments block
        enr_items = s_data.get("enrollments", [])
        t.assert_true(len(enr_items) == 3, "Returns all 3 historical enrollments")
        enr_b_item = next(
            (e for e in enr_items if e.get("enrollmentId") == enr_b_id), None
        )
        t.assert_true(enr_b_item is not None, "Enrollment B present in enrollments list")
        if enr_b_item:
            t.assert_true(
                enr_b_item["attendance"]["attendanceRate"] == 66.67
                and enr_b_item["attendance"]["warningLevel"] == "critical"
                and enr_b_item["attendance"]["upcomingSessions"] == 1,
                "Enrollment B attendance metrics match KQ03 engine",
            )
            t.assert_true(
                enr_b_item["grade"] is not None
                and enr_b_item["grade"]["overallScore"] == 7.6
                and enr_b_item["grade"]["resultLabel"] == "Khá",
                "Enrollment B grade info attached accurately",
            )
            t.assert_true(
                enr_b_item["certificate"] is not None
                and enr_b_item["certificate"]["certificateCode"] == f"CERT-360-{tag}"
                and enr_b_item["certificate"]["notes"] == secret_cert_note,
                "Enrollment B certificate & staff notes attached accurately",
            )

        # Verify academicChanges block
        changes = s_data.get("academicChanges", {})
        t.assert_true(
            len(changes.get("classTransfers", [])) == 1
            and changes["classTransfers"][0]["fromClassCode"] == f"HS05-A-{tag}"
            and changes["classTransfers"][0]["toClassCode"] == f"HS05-B-{tag}",
            "Academic changes include TS05 class transfer A -> B",
        )
        t.assert_true(
            len(changes.get("enrollmentReserves", [])) == 1
            and changes["enrollmentReserves"][0]["preservedBalance"] == 1500000
            and changes["enrollmentReserves"][0]["status"] == "active",
            "Academic changes include TS07 active enrollment reserve",
        )
        t.assert_true(
            len(changes.get("placementTests", [])) == 1
            and changes["placementTests"][0]["overallScore"] == 6.0
            and changes["placementTests"][0]["notes"] == secret_pt_note,
            "Academic changes include TS01 placement test with staff note",
        )
        t.assert_true(
            len(changes.get("waitlistEntries", [])) == 1
            and changes["waitlistEntries"][0]["status"] == "enrolled"
            and changes["waitlistEntries"][0]["notes"] == secret_wl_note,
            "Academic changes include TS03 waitlist entry with staff note",
        )

        # Verify tuition block
        tuition = s_data.get("tuition", {})
        t.assert_true(len(tuition.get("invoices", [])) == 2, "Tuition includes 2 invoices")
        t.assert_true(
            len(tuition.get("payments", [])) == 3,
            "Tuition includes 3 ledger payment/refund entries",
        )
        t.assert_true(
            len(tuition.get("refundRequests", [])) == 2,
            "Tuition includes 2 refund requests",
        )

        # Verify recentAttendance & timeline
        recent_att = s_data.get("recentAttendance", [])
        t.assert_true(len(recent_att) == 3, "Recent attendance includes 3 marked sessions")
        t.assert_true(
            len(recent_att) >= 2 and recent_att[0]["sessionDate"] >= recent_att[-1]["sessionDate"],
            "Recent attendance sorted newest first",
        )

        timeline = s_data.get("timeline", [])
        timeline_cats = {ev.get("category") for ev in timeline}
        expected_cats = {
            "placement_test",
            "waitlist",
            "enrollment",
            "transfer",
            "reserve",
            "payment",
            "refund",
            "certificate",
            "attendance",
        }
        t.assert_true(
            expected_cats.issubset(timeline_cats),
            f"Timeline covers all expected milestones (got {sorted(timeline_cats)})",
        )
        occurred_list = [str(ev.get("occurredAt") or "") for ev in timeline]
        t.assert_true(
            occurred_list == sorted(occurred_list, reverse=True),
            "Timeline sorted descending by occurredAt",
        )

        # ------------------------------------------------------------------
        # 4. Student Self-View & Internal Note Redaction Verification
        # ------------------------------------------------------------------
        own_res = http_json(t.api, "GET", target_path, token=linked_token)
        t.assert_true(own_res["status"] == 200, "Linked student GET own profile-360 -> 200 OK")
        own_data = own_res["body"].get("data", {})
        t.assert_true(
            own_data.get("viewerRole") == "student"
            and own_data.get("internalNotesRedacted") is True,
            "Student view sets viewerRole='student' and internalNotesRedacted=True",
        )
        t.assert_true(
            own_data.get("student", {}).get("notes") is None,
            "Student view redacts student.notes",
        )
        t.assert_true(
            own_data["academicChanges"]["placementTests"][0].get("notes") is None,
            "Student view redacts placementTest internal notes",
        )
        t.assert_true(
            own_data["academicChanges"]["waitlistEntries"][0].get("notes") is None,
            "Student view redacts waitlist internal notes",
        )
        own_enr_b = next(
            (e for e in own_data.get("enrollments", []) if e.get("enrollmentId") == enr_b_id),
            None,
        )
        t.assert_true(
            own_enr_b is not None and own_enr_b["certificate"].get("notes") is None,
            "Student view redacts certificate internal notes",
        )
        raw_student_dump = str(own_res["body"])
        t.assert_true(
            f"GHI_CHU_NOI_BO_MAT_{tag}" not in raw_student_dump
            and f"PT_NOI_BO_{tag}" not in raw_student_dump
            and f"WL_NOI_BO_{tag}" not in raw_student_dump
            and f"CERT_NOI_BO_{tag}" not in raw_student_dump,
            "Zero internal note substrings leak anywhere in Student JSON payload",
        )

        print(f"\n=== HS05 360 QA Summary: {t.passed} passed, {t.failed} failed ===")
        return 1 if t.failed > 0 else 0
    finally:
        # Clean up reverse FK order on isolated QA DB
        if created_cert_id:
            execute_stmt(t.conn, "DELETE FROM certificates WHERE id = %s", (created_cert_id,))
        if created_wl_id:
            execute_stmt(t.conn, "DELETE FROM waitlist_entries WHERE id = %s", (created_wl_id,))
        if created_pt_id:
            execute_stmt(t.conn, "DELETE FROM placement_tests WHERE id = %s", (created_pt_id,))
        if created_transfer_id:
            execute_stmt(t.conn, "DELETE FROM class_transfers WHERE id = %s", (created_transfer_id,))
        if created_reserve_id:
            execute_stmt(t.conn, "DELETE FROM enrollment_reserves WHERE id = %s", (created_reserve_id,))
        for pid in created_payment_ids:
            execute_stmt(t.conn, "DELETE FROM tuition_payments WHERE id = %s", (pid,))
        for rid in created_refund_ids:
            execute_stmt(t.conn, "DELETE FROM refund_requests WHERE id = %s", (rid,))
        for iid in created_invoice_ids:
            execute_stmt(t.conn, "DELETE FROM tuition_invoices WHERE id = %s", (iid,))
        if created_student_id:
            execute_stmt(t.conn, "DELETE FROM attendance WHERE student_id = %s", (created_student_id,))
        for eid in created_enrollment_ids:
            execute_stmt(t.conn, "DELETE FROM grades WHERE enrollment_id = %s", (eid,))
            execute_stmt(t.conn, "DELETE FROM enrollments WHERE id = %s", (eid,))
        for scid in created_schedule_ids:
            execute_stmt(t.conn, "DELETE FROM schedules WHERE id = %s", (scid,))
        for cid in created_class_ids:
            execute_stmt(t.conn, "DELETE FROM classes WHERE id = %s", (cid,))
        if created_student_id:
            execute_stmt(t.conn, "DELETE FROM students WHERE id = %s", (created_student_id,))
        for uid in created_user_ids:
            execute_stmt(t.conn, "DELETE FROM users WHERE id = %s", (uid,))
        t.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
