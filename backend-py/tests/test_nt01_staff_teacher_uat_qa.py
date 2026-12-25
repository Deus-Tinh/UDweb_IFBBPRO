"""NT01 · Nghiệm thu luồng giáo vụ và giáo viên (End-to-End UAT).

Chạy thử khép kín toàn bộ luồng nghiệp vụ thực tế từ đầu tới cuối qua HTTP API:
  1. Hồ sơ & Đầu vào: Giáo vụ tạo học viên mới + lưu bài test đầu vào & gợi ý khóa học (TS01).
  2. Mở lớp & Lịch học: Giáo vụ mở lớp -> tạo bản nháp lịch (LH07) -> duyệt -> công bố;
     tạo thêm buổi 2 -> hủy buổi 2 -> tạo buổi học bù liên kết (Rule 13) -> phân công GV dạy thay B (Rule 12).
  3. Ghi danh & Thu học phí: Học viên đăng ký -> Giáo vụ duyệt xếp lớp (Rule 03: giữ chỗ + tạo 1 phiếu thu) ->
     thu học phí 2 đợt + chặn thu vượt (Rule 06: công nợ về 0, trạng thái paid).
  4. Điểm danh, Sổ đầu bài & Quyền dạy thay:
     - GV chính A điểm danh & ghi sổ đầu bài (KQ02) buổi 1.
     - GV dạy thay B điểm danh & ghi sổ đầu bài buổi học bù được giao; BỊ CHẶN 403 khi thử điểm danh
       buổi 1 hoặc nhập điểm tổng kết toàn lớp (Rule 12).
     - KQ03: buổi bị hủy không làm giảm chuyên cần (đạt 100%).
  5. Chấm công thực dạy (LH12 & Rule 14):
     - GV A chấm công buổi 1 (120 phút), GV B chấm công buổi học bù (90 phút), buổi hủy bị chặn chấm công.
     - Giáo vụ duyệt công cho GV A & GV B; thử duyệt lại lần 2 bị chặn 409 (không cộng trùng).
     - Đối chiếu QT03: GV A có giờ chính, GV B có giờ dạy thay, buổi hủy = 0.
  6. Nhập điểm, Chốt kết quả & Cấp chứng nhận (KQ01, Rule 07, T18, CC01):
     - Thử cấp chứng nhận trước khi có điểm -> bị chặn 409.
     - GV A nhập đủ điểm đạt chuẩn -> tính điểm tổng kết trọng số chính xác.
     - Giáo vụ cấp chứng nhận -> tra cứu xác thực công khai không lộ PII.
  7. Báo cáo & Truy vết (QT02, QT05, audit_logs):
     - Báo cáo tuyển sinh & xuất báo cáo Excel thành công; xác minh đủ dấu vết kiểm toán.

Only runs against isolated *_qa/*_test databases.
"""
from __future__ import annotations

import secrets
import sys
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

TESTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TESTS_DIR.parent
for path_str in (str(TESTS_DIR), str(BACKEND_DIR)):
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

from qa_helpers import http_json  # noqa: E402
from schedule_qa import ScheduleQA  # noqa: E402

from app.core.auth import hash_user_password  # noqa: E402
from app.core.schedule_helpers import get_app_timezone  # noqa: E402
from app.db import execute_stmt, query_one, query_scalar  # noqa: E402


def call_api(
    t: ScheduleQA,
    token: str | None,
    actor_label: str,
    method: str,
    path: str,
    expected_status: int | tuple[int, ...],
    body: dict[str, Any] | None = None,
    expected_code: str | None = None,
) -> dict[str, Any]:
    resp = http_json(t.api, method, path, body, token)
    payload = resp["body"]
    allowed = (expected_status,) if isinstance(expected_status, int) else expected_status
    ok = resp["status"] in allowed and (
        expected_code is None or payload.get("code") == expected_code
    )
    label = f"{actor_label} {method} {path} -> {expected_status} {expected_code or ''}".strip()
    t.assert_true(
        ok,
        label
        if ok
        else f"{label} (got {resp['status']} {payload.get('code')} {payload.get('message')})",
    )
    return payload.get("data", {})


def main() -> int:
    t = ScheduleQA("test_nt01_staff_teacher_uat_qa.py")
    tag = secrets.token_hex(3).upper()

    # Recent timestamps (yesterday, safely already started & well within 48h KQ02 edit window!)
    tz = get_app_timezone()
    now_local = datetime.now(tz)
    d1 = (now_local - timedelta(days=1)).strftime("%Y-%m-%d")
    d2 = now_local.strftime("%Y-%m-%d")
    # Pick a past slot on d1 (08:00-10:00) and a past/recent slot on d1 (14:00-15:30)
    # so both Session 1 and Makeup Session are started & within 48h!
    s1_date, s1_slot = d1, "08:00 - 10:00"
    s2_date, s2_slot = d1, "10:30 - 12:30"
    mk_date, mk_slot = d1, "14:00 - 15:30"

    created_campus_id: int | None = None
    created_room_id: int | None = None
    created_slot_ids: list[int] = []
    created_course_id: int | None = None
    created_teacher_a_id: int | None = None
    created_teacher_b_id: int | None = None
    created_user_ids: list[int] = []
    created_student_id: int | None = None
    created_class_id: int | None = None
    created_placement_id: int | None = None
    created_enrollment_id: int | None = None
    created_invoice_id: int | None = None
    created_cert_id: int | None = None

    try:
        # ── 0. Prepare isolated Campus, Room, TimeSlots, Course, Teacher A & Teacher B accounts ──
        created_campus_id, _ = execute_stmt(
            t.conn,
            "INSERT INTO campuses (campus_code, name, study_days, travel_minutes, is_active) VALUES (%s, %s, 127, 15, 1)",
            (f"CPNT1-{tag}", f"Cơ sở UAT NT01 {tag}"),
        )
        created_room_id, _ = execute_stmt(
            t.conn,
            "INSERT INTO rooms (campus_id, room_code, capacity, equipment, is_active) VALUES (%s, %s, 15, 'projector', 1)",
            (created_campus_id, f"RNT1-{tag}"),
        )
        for scode, st, en in (
            (f"SN1A-{tag}", "08:00:00", "10:00:00"),
            (f"SN1B-{tag}", "10:30:00", "12:30:00"),
            (f"SN1C-{tag}", "14:00:00", "15:30:00"),
        ):
            sid, _ = execute_stmt(
                t.conn,
                "INSERT INTO time_slots (campus_id, slot_code, start_time, end_time, is_active) VALUES (%s, %s, %s, %s, 1)",
                (created_campus_id, scode, st, en),
            )
            created_slot_ids.append(sid)

        created_course_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label,
                duration_weeks, sessions_count, original_fee, promo_fee, enrollment_status,
                thumbnail_url, required_equipment)
               VALUES (%s, 'IELTS', %s, 'Khóa UAT NT01', 'Trung cấp', 4, 2, 4000000, 3000000,
                       'open', '/images/nt01.jpg', 'projector')""",
            (f"CNT1-{tag}", f"IELTS UAT NT01 {tag}"),
        )

        # Create dedicated Teacher A (primary) & Teacher B (substitute) user accounts first, then link teachers.user_id
        pw_hash = hash_user_password("UatPass123!")
        ta_email = f"nt01.ta.{tag.lower()}@example.com"
        tb_email = f"nt01.tb.{tag.lower()}@example.com"
        ua_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO users (full_name, email, password_hash, role, is_active, account_status)
               VALUES (%s, %s, %s, 'teacher', 1, 'active')""",
            (f"GV Chính NT01 {tag}", ta_email, pw_hash),
        )
        ub_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO users (full_name, email, password_hash, role, is_active, account_status)
               VALUES (%s, %s, %s, 'teacher', 1, 'active')""",
            (f"GV Thay NT01 {tag}", tb_email, pw_hash),
        )
        created_user_ids.extend([ua_id, ub_id])

        created_teacher_a_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO teachers (user_id, teacher_code, full_name, phone, email, specialization, is_active)
               VALUES (%s, %s, %s, %s, %s, 'IELTS', 1)""",
            (
                ua_id,
                f"GVNT1A-{tag}",
                f"GV Chính NT01 {tag}",
                f"0951{secrets.randbelow(899999) + 100000}",
                ta_email,
            ),
        )
        created_teacher_b_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO teachers (user_id, teacher_code, full_name, phone, email, specialization, is_active)
               VALUES (%s, %s, %s, %s, %s, 'IELTS', 1)""",
            (
                ub_id,
                f"GVNT1B-{tag}",
                f"GV Thay NT01 {tag}",
                f"0952{secrets.randbelow(899999) + 100000}",
                tb_email,
            ),
        )
        for tid in (created_teacher_a_id, created_teacher_b_id):
            execute_stmt(
                t.conn,
                "INSERT INTO teacher_qualifications (teacher_id, course_id) VALUES (%s, %s)",
                (tid, created_course_id),
            )
        t.conn.commit()

        tok_staff = t.tokens["staff"]
        tok_ta = call_api(
            t, None, "anon", "POST", "/auth/login", 200, {"email": ta_email, "password": "UatPass123!"}
        )["token"]
        tok_tb = call_api(
            t, None, "anon", "POST", "/auth/login", 200, {"email": tb_email, "password": "UatPass123!"}
        )["token"]

        # ── STAGE 1: Hồ sơ học viên & Kiểm tra đầu vào (Staff) ────────────────────
        stu_phone = f"0953{secrets.randbelow(899999) + 100000}"
        stu_email = f"nt01.hv.{tag.lower()}@example.com"
        stu_res = call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            "/staff/students",
            201,
            {
                "fullName": f"Học Viên UAT NT01 {tag}",
                "phone": stu_phone,
                "email": stu_email,
                "parentPhone": "0909111222",
                "note": "Hồ sơ UAT NT01",
            },
        )
        created_student_id = int(stu_res["id"])

        # Create student login linked via students.user_id so student can submit enrollment
        us_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO users (full_name, email, password_hash, role, is_active, account_status)
               VALUES (%s, %s, %s, 'student', 1, 'active')""",
            (f"Học Viên UAT NT01 {tag}", stu_email, pw_hash),
        )
        execute_stmt(
            t.conn,
            "UPDATE students SET user_id = %s WHERE id = %s",
            (us_id, created_student_id),
        )
        created_user_ids.append(us_id)
        t.conn.commit()
        tok_stu = call_api(
            t, None, "anon", "POST", "/auth/login", 200, {"email": stu_email, "password": "UatPass123!"}
        )["token"]

        pt_res = call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            "/placement-tests",
            201,
            {
                "studentId": created_student_id,
                "languageGroup": "IELTS",
                "listeningScore": 6.0,
                "readingScore": 6.5,
                "writingScore": 5.5,
                "speakingScore": 6.0,
                "testDate": d1,
                "note": "Đầu vào UAT NT01",
            },
        )
        created_placement_id = int(pt_res["id"])
        rec_res = call_api(
            t, tok_staff, "staff", "GET", f"/placement-tests/{created_placement_id}/recommendations", 200
        )
        t.assert_true(
            isinstance(rec_res.get("recommendedCourses"), list) and len(rec_res["recommendedCourses"]) >= 1,
            "Stage 1 (TS01): Placement test produces level classification & course recommendations",
        )

        # ── STAGE 2: Mở lớp & Quy trình xếp/duyệt/điều chỉnh lịch (Staff) ────────
        cls_res = call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            "/staff/classes",
            201,
            {
                "courseId": created_course_id,
                "teacherId": created_teacher_a_id,
                "classCode": f"LNT1-{tag}",
                "roomId": created_room_id,
                "startDate": d1,
                "maxStudents": 10,
            },
        )
        created_class_id = int(cls_res["id"])

        # LH07: Draft Session 1 -> Approve -> Publish
        draft1 = call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            "/staff/schedules/drafts",
            201,
            {
                "classId": created_class_id,
                "title": "Buổi 1: Reading & Listening",
                "eventDate": s1_date,
                "timeSlot": s1_slot,
            },
        )
        v1 = int(draft1["version"])
        app1 = call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            f"/staff/classes/{created_class_id}/schedule-versions",
            200,
            {"action": "approve", "expectedVersion": v1, "reason": "UAT duyệt lịch buổi 1"},
        )
        call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            f"/staff/classes/{created_class_id}/schedule-versions",
            200,
            {
                "action": "publish",
                "expectedVersion": int(app1["version"]),
                "reason": "UAT công bố lịch buổi 1",
            },
        )
        s1_id = int(
            query_scalar(
                t.conn,
                "SELECT id FROM schedules WHERE class_id = %s AND event_date = %s AND time_slot = %s LIMIT 1",
                (created_class_id, s1_date, s1_slot),
            )
            or 0
        )
        t.assert_true(s1_id > 0, f"Stage 2 (LH07): Draft -> Approve -> Publish creates live Session 1 (id={s1_id})")

        # Add Session 2 -> Cancel Session 2 -> Create Makeup Session (Rule 13) -> Assign Substitute B (Rule 12)
        s2_res = call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            "/staff/schedules",
            201,
            {
                "classId": created_class_id,
                "title": "Buổi 2: Writing Task 2",
                "eventDate": s2_date,
                "timeSlot": s2_slot,
                "location": f"RNT1-{tag} - Cơ sở UAT NT01 {tag}",
            },
        )
        s2_id = int(s2_res["id"])
        call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            f"/staff/schedules/{s2_id}/cancel",
            200,
            {"reason": "GV chính bận họp chuyên môn"},
        )
        mk_res = call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            f"/staff/schedules/{s2_id}/makeup",
            201,
            {
                "eventDate": mk_date,
                "timeSlot": mk_slot,
                "roomId": created_room_id,
                "reason": "Học bù cho buổi 2 đã hủy",
            },
        )
        mk_id = int(mk_res["id"])
        sub_res = call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            f"/staff/schedules/{mk_id}/substitute",
            200,
            {"teacherId": created_teacher_b_id, "reason": "GV B dạy thay buổi học bù"},
        )
        t.assert_true(
            sub_res.get("isSubstitute") is True and int(sub_res.get("teacherId", 0)) == created_teacher_b_id,
            "Stage 2 (LH05/Rule 12-13): Cancelled session linked to makeup session with Substitute Teacher B",
        )

        # ── STAGE 3: Ghi danh, Xếp lớp & Thu học phí nhiều đợt (Rule 03 & 06) ────
        enr_req = call_api(
            t,
            tok_stu,
            "student",
            "POST",
            "/student/enrollments",
            201,
            {"classId": created_class_id, "note": "Đăng ký học lớp UAT NT01"},
        )
        created_enrollment_id = int(enr_req["id"])
        inv_before = query_scalar(
            t.conn, "SELECT COUNT(*) FROM tuition_invoices WHERE enrollment_id = %s", (created_enrollment_id,)
        )
        t.assert_true(int(inv_before or 0) == 0, "Stage 3 (Rule 03): Pending enrollment creates 0 invoices")

        call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            f"/staff/enrollments/{created_enrollment_id}/decision",
            200,
            {"decision": "confirmed"},
        )
        # Student enrolled prior to class start date d1 so all occurred sessions count in KQ03
        d0_ts = (now_local - timedelta(days=2)).strftime("%Y-%m-%d 08:00:00")
        execute_stmt(
            t.conn,
            "UPDATE enrollments SET enrolled_at = %s WHERE id = %s",
            (d0_ts, created_enrollment_id),
        )
        t.conn.commit()
        inv_row = query_one(
            t.conn,
            "SELECT id, amount_due, amount_paid, payment_status FROM tuition_invoices WHERE enrollment_id = %s LIMIT 1",
            (created_enrollment_id,),
        )
        t.assert_true(
            inv_row is not None and int(inv_row["amount_due"]) == 3000000 and inv_row["payment_status"] == "unpaid",
            f"Stage 3 (Rule 03): Confirmed enrollment creates exactly 1 invoice for promo_fee=3,000,000 ({inv_row})",
        )
        created_invoice_id = int(inv_row["id"])

        # Installment 1: 1,000,000 -> partial; Overpay 2,500,000 -> blocked; Installment 2: 2,000,000 -> paid
        call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            f"/staff/invoices/{created_invoice_id}/collect",
            200,
            {"amount": 1000000, "paymentMethod": "cash", "note": "Thu đợt 1 UAT"},
        )
        call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            f"/staff/invoices/{created_invoice_id}/collect",
            (400, 409),
            {"amount": 2500000, "paymentMethod": "bank_transfer", "note": "Thử thu vượt"},
        )
        call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            f"/staff/invoices/{created_invoice_id}/collect",
            200,
            {"amount": 2000000, "paymentMethod": "bank_transfer", "note": "Thu đợt 2 hoàn tất"},
        )
        inv_after = query_one(
            t.conn,
            "SELECT amount_due, amount_paid, payment_status FROM tuition_invoices WHERE id = %s",
            (created_invoice_id,),
        )
        t.assert_true(
            inv_after is not None
            and int(inv_after["amount_paid"]) == 3000000
            and inv_after["payment_status"] == "paid",
            f"Stage 3 (Rule 06): Multi-installment tuition reaches paid=3,000,000 with overpay blocked ({inv_after})",
        )

        # ── STAGE 4: Điểm danh, Sổ đầu bài (KQ02) & Giới hạn GV dạy thay (Rule 12) ─
        # Primary Teacher A: attendance + session log on Session 1
        call_api(
            t,
            tok_ta,
            "teacherA",
            "POST",
            f"/teacher/classes/{created_class_id}/attendance",
            200,
            {
                "scheduleId": s1_id,
                "studentId": created_student_id,
                "status": "present",
                "note": "Đi học đúng giờ",
            },
        )
        call_api(
            t,
            tok_ta,
            "teacherA",
            "PUT",
            f"/schedules/{s1_id}/session-log",
            (200, 201),
            {
                "lessonTopic": "IELTS Reading Skimming & Scanning",
                "lessonSummary": "Luyện 2 bài đọc mẫu và phân tích bẫy từ đồng nghĩa.",
                "homework": "Làm Test 1 Cambridge 18.",
            },
        )

        # Substitute Teacher B: ALLOWED on assigned makeup session, BLOCKED 403 on Session 1 & grades!
        call_api(
            t,
            tok_tb,
            "teacherB(sub)",
            "POST",
            f"/teacher/classes/{created_class_id}/attendance",
            200,
            {
                "scheduleId": mk_id,
                "studentId": created_student_id,
                "status": "present",
                "note": "GV thay điểm danh",
            },
        )
        call_api(
            t,
            tok_tb,
            "teacherB(sub)",
            "PUT",
            f"/schedules/{mk_id}/session-log",
            (200, 201),
            {
                "lessonTopic": "Writing Task 2 Opinion Essay (Học bù)",
                "lessonSummary": "Hoàn thành dàn ý và luyện viết thân bài.",
                "homework": "Viết bài luận 250 từ.",
            },
        )
        call_api(
            t,
            tok_tb,
            "teacherB(sub)",
            "POST",
            f"/teacher/classes/{created_class_id}/attendance",
            403,
            {
                "scheduleId": s1_id,
                "studentId": created_student_id,
                "status": "absent_unexcused",
            },
        )
        call_api(
            t,
            tok_tb,
            "teacherB(sub)",
            "POST",
            f"/teacher/classes/{created_class_id}/grades",
            403,
            {
                "enrollmentId": created_enrollment_id,
                "midtermScore": 8.0,
                "finalScore": 8.5,
            },
        )

        # KQ03: Attendance summary excludes cancelled session s2_id -> 2/2 = 100%!
        att_sum = call_api(
            t, tok_staff, "staff", "GET", f"/classes/{created_class_id}/attendance-summary", 200
        )
        stu_att = next(
            (s for s in att_sum.get("students", []) if int(s["studentId"]) == created_student_id),
            None,
        )
        t.assert_true(
            stu_att is not None
            and int(stu_att.get("eligibleOccurredSessions", 0)) == 2
            and int(stu_att.get("excludedCancelledSessions", 0)) == 1
            and float(stu_att.get("attendanceRate") or 0) == 100.0,
            f"Stage 4 (KQ03/Rule 07): Cancelled session excluded -> student has 2/2 occurred sessions = 100% attendance (excludedCancelled={stu_att.get('excludedCancelledSessions') if stu_att else None})",
        )

        # ── STAGE 5: Chấm công thực dạy & Đối chiếu (LH12 & Rule 14) ──────────────
        # Cancelled session cannot be logged for teaching hours
        call_api(
            t,
            tok_ta,
            "teacherA",
            "PUT",
            f"/schedules/{s2_id}/timesheet",
            400,
            {"checkInAt": f"{s2_date} 10:30", "checkOutAt": f"{s2_date} 12:30"},
        )
        ts_a = call_api(
            t,
            tok_ta,
            "teacherA",
            "PUT",
            f"/schedules/{s1_id}/timesheet",
            (200, 201),
            {
                "checkInAt": f"{s1_date} 08:00",
                "checkOutAt": f"{s1_date} 10:00",
                "teacherNote": "Hoàn thành 120 phút buổi 1",
            },
        )
        ts_b = call_api(
            t,
            tok_tb,
            "teacherB(sub)",
            "PUT",
            f"/schedules/{mk_id}/timesheet",
            (200, 201),
            {
                "checkInAt": f"{mk_date} 14:00",
                "checkOutAt": f"{mk_date} 15:30",
                "teacherNote": "Hoàn thành 90 phút dạy thay",
            },
        )
        ts_a_id = int(ts_a["id"])
        ts_b_id = int(ts_b["id"])

        call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            f"/teacher-timesheets/{ts_a_id}/decision",
            200,
            {"decision": "approved", "reviewNote": "Khớp sổ đầu bài buổi 1"},
        )
        call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            f"/teacher-timesheets/{ts_b_id}/decision",
            200,
            {"decision": "approved", "reviewNote": "Khớp sổ đầu bài dạy thay"},
        )
        # Double approval blocked (Rule 14: no duplicate hours!)
        call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            f"/teacher-timesheets/{ts_b_id}/decision",
            409,
            {"decision": "approved", "reviewNote": "Thử duyệt lần 2"},
        )

        # Verify QT03 Teaching Hours Report separates primary vs substitute hours cleanly
        qt03 = call_api(
            t,
            tok_staff,
            "staff",
            "GET",
            f"/reports/learning-teaching?fromDate={d1}&toDate={d2}&courseId={created_course_id}",
            200,
        )
        t_rows = {int(r["teacherId"]): r for r in qt03.get("teachingByTeacher", [])}
        row_ta = t_rows.get(created_teacher_a_id)
        row_tb = t_rows.get(created_teacher_b_id)
        t.assert_true(
            row_ta is not None
            and float(row_ta["primaryHours"]) == 2.0
            and float(row_ta["substituteHours"]) == 0.0
            and row_tb is not None
            and float(row_tb["primaryHours"]) == 0.0
            and float(row_tb["substituteHours"]) == 1.5,
            f"Stage 5 (LH12/QT03/Rule 14): Teacher A=2.0h primary, Teacher B=1.5h substitute, cancelled=0h (ta={row_ta}, tb={row_tb})",
        )

        # ── STAGE 6: Nhập điểm, Chốt kết quả & Cấp chứng nhận (Rule 07 / T18 / CC01) ─
        # Missing grades -> Certificate issuance blocked!
        call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            "/certificates",
            409,
            {"enrollmentId": created_enrollment_id, "note": "Thử cấp trước khi có điểm"},
        )

        # Primary Teacher A submits grades -> weighted overallScore = 0.4*8.0 + 0.6*9.0 = 8.6
        grade_res = call_api(
            t,
            tok_ta,
            "teacherA",
            "POST",
            f"/teacher/classes/{created_class_id}/grades",
            200,
            {
                "enrollmentId": created_enrollment_id,
                "midtermScore": 8.0,
                "finalScore": 9.0,
                "resultLabel": "Đạt xuất sắc",
            },
        )
        t.assert_true(
            abs(float(grade_res.get("overallScore", 0)) - 8.6) < 0.01,
            f"Stage 6 (KQ01): Weighted overallScore computed accurately (8.6, got {grade_res.get('overallScore')})",
        )

        # Staff issues certificate -> public verify succeeds without PII
        cert_res = call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            "/certificates",
            201,
            {"enrollmentId": created_enrollment_id, "note": "Hoàn thành khóa UAT NT01"},
        )
        created_cert_id = int(cert_res["id"])
        cert_code = str(cert_res["certificateCode"])
        verify_res = call_api(
            t, None, "public", "GET", f"/certificates/verify?code={cert_code}", 200
        )
        t.assert_true(
            verify_res.get("valid") is True
            and verify_res.get("certificateCode") == cert_code
            and "email" not in verify_res
            and stu_phone not in str(verify_res),
            f"Stage 6 (CC01/T18): Certificate {cert_code} issued after grades & publicly verified with zero PII",
        )

        # ── STAGE 7: Báo cáo QT02/QT05 & Kiểm tra Audit Logs ──────────────────────
        qt02 = call_api(
            t,
            tok_staff,
            "staff",
            "GET",
            f"/reports/enrollments?courseId={created_course_id}",
            200,
        )
        t.assert_true(
            int(qt02.get("kpis", {}).get("totalConfirmedSeats", 0)) >= 1
            and int(qt02.get("kpis", {}).get("confirmedNewEnrollments", 0)) >= 1,
            "Stage 7 (QT02): Enrollment & capacity report reflects confirmed UAT class & student",
        )

        # QT05 XLSX export returns valid ZIP/PK binary stream
        req = urllib.request.Request(
            f"{t.api}/reports/export?reportType=learning&format=xlsx&courseId={created_course_id}",
            headers={"Authorization": f"Bearer {tok_staff}"},
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=10) as r:
            body_bytes = r.read()
            t.assert_true(
                r.status == 200 and body_bytes[:2] == b"PK" and len(body_bytes) > 500,
                f"Stage 7 (QT05): Staff XLSX learning report exported cleanly ({len(body_bytes)} bytes)",
            )

        audit_actions = int(
            query_scalar(
                t.conn,
                """SELECT COUNT(DISTINCT action) FROM audit_logs
                   WHERE action IN (
                     'CREATE_STUDENT', 'CREATE_CLASS', 'COLLECT_TUITION',
                     'CANCEL_SESSION', 'CREATE_MAKEUP_SESSION', 'ASSIGN_SUBSTITUTE',
                     'APPROVE_TEACHER_TIMESHEET', 'ISSUE_CERTIFICATE', 'EXPORT_REPORT'
                   )""",
            )
            or 0
        )
        t.assert_true(
            audit_actions >= 7,
            f"Stage 7 (Audit): End-to-end UAT actions thoroughly logged in audit_logs (distinct={audit_actions})",
        )

    finally:
        # Clean up isolated UAT fixtures in strict FK order
        if created_cert_id:
            execute_stmt(t.conn, "DELETE FROM certificates WHERE id = %s", (created_cert_id,))
        if created_class_id:
            execute_stmt(
                t.conn,
                "DELETE FROM teacher_timesheets WHERE schedule_id IN (SELECT id FROM schedules WHERE class_id = %s)",
                (created_class_id,),
            )
            execute_stmt(
                t.conn,
                "DELETE FROM session_logs WHERE schedule_id IN (SELECT id FROM schedules WHERE class_id = %s)",
                (created_class_id,),
            )
            execute_stmt(t.conn, "DELETE FROM attendance WHERE class_id = %s", (created_class_id,))
            execute_stmt(
                t.conn,
                "DELETE FROM session_assignments WHERE schedule_id IN (SELECT id FROM schedules WHERE class_id = %s)",
                (created_class_id,),
            )
            execute_stmt(t.conn, "DELETE FROM schedule_versions WHERE class_id = %s", (created_class_id,))
            execute_stmt(t.conn, "DELETE FROM schedules WHERE class_id = %s AND makeup_for_schedule_id IS NOT NULL", (created_class_id,))
            execute_stmt(t.conn, "DELETE FROM schedules WHERE class_id = %s", (created_class_id,))
        if created_invoice_id:
            execute_stmt(t.conn, "DELETE FROM tuition_payments WHERE invoice_id = %s", (created_invoice_id,))
            execute_stmt(t.conn, "DELETE FROM tuition_invoices WHERE id = %s", (created_invoice_id,))
        if created_enrollment_id:
            execute_stmt(t.conn, "DELETE FROM grades WHERE enrollment_id = %s", (created_enrollment_id,))
            execute_stmt(t.conn, "DELETE FROM enrollments WHERE id = %s", (created_enrollment_id,))
        if created_placement_id:
            execute_stmt(t.conn, "DELETE FROM placement_tests WHERE id = %s", (created_placement_id,))
        if created_class_id:
            execute_stmt(t.conn, "DELETE FROM classes WHERE id = %s", (created_class_id,))
        if created_student_id:
            execute_stmt(t.conn, "DELETE FROM students WHERE id = %s", (created_student_id,))
        for tid in (created_teacher_a_id, created_teacher_b_id):
            if tid:
                execute_stmt(t.conn, "DELETE FROM teacher_qualifications WHERE teacher_id = %s", (tid,))
                execute_stmt(t.conn, "DELETE FROM teachers WHERE id = %s", (tid,))
        for uid in created_user_ids:
            execute_stmt(t.conn, "DELETE FROM audit_logs WHERE actor_user_id = %s", (uid,))
            execute_stmt(t.conn, "DELETE FROM users WHERE id = %s", (uid,))
        if created_course_id:
            execute_stmt(t.conn, "DELETE FROM courses WHERE id = %s", (created_course_id,))
        for sid in created_slot_ids:
            execute_stmt(t.conn, "DELETE FROM time_slots WHERE id = %s", (sid,))
        if created_room_id:
            execute_stmt(t.conn, "DELETE FROM rooms WHERE id = %s", (created_room_id,))
        if created_campus_id:
            execute_stmt(t.conn, "DELETE FROM campuses WHERE id = %s", (created_campus_id,))
        t.conn.commit()
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if t.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
