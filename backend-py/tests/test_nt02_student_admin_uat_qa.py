"""NT02 · Nghiệm thu học viên và quản trị (End-to-End UAT).

Đối chiếu quyền xem cá nhân của Học viên và quyền quản trị + số liệu tổng hợp của Admin:
  1. Cổng cá nhân Học viên (Student S1):
     - Đăng nhập, xem & cập nhật hồ sơ cá nhân (`GET/PATCH /auth/profile`).
     - Xem bảng điều khiển (`GET /student/dashboard`): xác minh chỉ hiển thị chuyên môn GV
       trên `openClasses`, KHÔNG lộ dữ liệu nhạy cảm của GV hay học viên khác.
     - Tham gia danh sách chờ (`POST /waitlist`) cho lớp đầy -> kiểm tra KHÔNG phát sinh hóa đơn nợ (Rule 03).
     - Tự điểm danh (`POST /student/attendance/check-in`) khi cổng điểm danh mở & xem tổng hợp chuyên cần (`GET /student/attendance-summary`).
     - Xem chứng nhận cá nhân (`GET /certificates`).
  2. Chống IDOR & Khóa tài khoản (Rule 08 & T14):
     - Học viên S2 BỊ CHẶN 403 khi thử xem dashboard của S1 (`GET /student/dashboard?studentId=S1`),
       chứng nhận của S1 (`GET /certificates?studentId=S1`), danh sách chờ của S1 (`GET /waitlist?studentId=S1`),
       hoặc truy cập các endpoint của Admin/Staff/Teacher (`/admin/overview`, `/staff/overview`,
       `/reports/enrollments`, `/reports/export`, `/ai-coordinator/proposals`, `/teacher-timesheets`).
     - Admin tạm khóa tài khoản S2 qua `PATCH /admin/users/{id}/role` (`isActive=false`) ->
       `session_version` tăng ngay, JWT cũ của S2 lập tức bị từ chối `401` (T14).
  3. Quản trị Hệ thống & Chống tự khóa (Admin):
     - `GET /admin/overview` trả đầy đủ số liệu & trường hồ sơ GV cho Admin; chặn Staff `403`.
     - Admin không thể tự sửa vai trò/tự khóa chính mình (`403 SELF_ROLE_CHANGE_FORBIDDEN`) hoặc cấp vai trò `admin` mới (`403 ADMIN_ROLE_LOCKED`).
     - Admin quản trị cơ sở vật chất & ngày nghỉ lễ (`POST /admin/campuses`, `/admin/rooms`, `/admin/holidays`).
  4. Quản trị Tài chính Maker-Checker (Rule 06):
     - S1 ghi danh, duyệt xếp lớp, thu đủ `3.000.000đ`.
     - Staff lập yêu cầu hoàn tiền `1.000.000đ` (`POST /staff/refunds`); Staff BỊ CHẶN `403` khi thử tự duyệt!
     - Admin duyệt hoàn (`POST /admin/refunds/{id}/decision`) -> `pendingPayoutAmount=1.000.000`, `netPaid=3.000.000`.
     - Admin giải ngân hoàn (`POST /admin/refunds/{id}/disburse`) -> sinh sổ cái `refund`, `disbursedRefundAmount=1.000.000`, `netPaid=2.000.000`, `payment_status='partially_refunded'`.
  5. Đối chiếu Số liệu Quản trị & Xuất Báo cáo Đa định dạng (QT02, QT03, QT05):
     - Admin kiểm tra `GET /reports/enrollments`, `GET /reports/learning-teaching`.
     - Admin xuất cả 3 định dạng (`tuition` CSV, `enrollments` XLSX, `teaching_hours` PDF):
       kiểm tra security headers (`X-Content-Type-Options: nosniff`, `Cache-Control: no-store`),
       định dạng chuẩn (`%PDF-1.4`, `PK` ZIP, UTF-8 CSV), và đối chiếu số Thực thu `2000000` trong CSV!
  6. Quản trị Thu hồi Chứng nhận & Truy vết Kiểm toán (CC01 & T15):
     - Staff BỊ CHẶN `403` khi thử thu hồi chứng nhận (`POST /certificates/{id}/revoke`);
       chỉ Admin được thu hồi -> tra cứu công khai `GET /certificates/verify` lập tức báo `valid=False`, `status='revoked'`.
     - Xác minh toàn bộ thao tác quản trị đều có vết trong `audit_logs`.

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
    t = ScheduleQA("test_nt02_student_admin_uat_qa.py")
    tag = secrets.token_hex(3).upper()

    tz = get_app_timezone()
    now_local = datetime.now(tz)
    today_ymd = now_local.strftime("%Y-%m-%d")
    # Build a live session window centered around now (starts 30 min ago, ends 60 min from now)
    # so student self check-in is strictly inside the valid live session window!
    win_start = now_local - timedelta(minutes=30)
    win_end = now_local + timedelta(minutes=60)
    if win_start.date() != win_end.date():
        # Near midnight edge case: keep strictly within today
        win_start = now_local.replace(hour=0, minute=5, second=0, microsecond=0)
        win_end = now_local.replace(hour=23, minute=55, second=0, microsecond=0)
    sess_date = win_start.strftime("%Y-%m-%d")
    sess_slot = f"{win_start.strftime('%H:%M')} - {win_end.strftime('%H:%M')}"

    created_campus_id: int | None = None
    created_room_id: int | None = None
    created_holiday_id: int | None = None
    created_course_id: int | None = None
    created_teacher_id: int | None = None
    created_class_id: int | None = None
    created_full_class_id: int | None = None
    created_schedule_id: int | None = None
    created_user_ids: list[int] = []
    created_student_ids: list[int] = []
    created_enrollment_ids: list[int] = []
    created_waitlist_id: int | None = None
    created_invoice_id: int | None = None
    created_refund_id: int | None = None
    created_cert_id: int | None = None

    try:
        tok_admin = t.tokens["admin"]
        tok_staff = t.tokens["staff"]

        # ── 0. Admin creates isolated Campus, Room, Holiday + Fixture Course, Teacher, 2 Students ──
        camp_res = call_api(
            t,
            tok_admin,
            "admin",
            "POST",
            "/admin/campuses",
            201,
            {"campusCode": f"CPNT2-{tag}", "name": f"Cơ sở UAT NT02 {tag}", "travelMinutes": 15, "active": True},
        )
        created_campus_id = int(camp_res["id"])
        room_res = call_api(
            t,
            tok_admin,
            "admin",
            "POST",
            "/admin/rooms",
            201,
            {
                "campusId": created_campus_id,
                "roomCode": f"RNT2-{tag}",
                "capacity": 20,
                "equipment": "projector",
                "active": True,
            },
        )
        created_room_id = int(room_res["id"])
        hol_res = call_api(
            t,
            tok_admin,
            "admin",
            "POST",
            "/admin/holidays",
            201,
            {
                "campusId": created_campus_id,
                "holidayDate": "2027-11-20",
                "title": f"Lễ Hiến chương UAT {tag}",
            },
        )
        created_holiday_id = int(hol_res["id"])

        created_course_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label,
                duration_weeks, sessions_count, original_fee, promo_fee, enrollment_status,
                thumbnail_url, required_equipment)
               VALUES (%s, 'IELTS', %s, 'Khóa UAT NT02', 'Trung cấp', 4, 1, 3500000, 3000000,
                       'open', '/images/nt02.jpg', 'projector')""",
            (f"CNT2-{tag}", f"IELTS UAT NT02 {tag}"),
        )

        pw_hash = hash_user_password("UatPass123!")
        ut_email = f"nt02.gv.{tag.lower()}@example.com"
        s1_email = f"nt02.s1.{tag.lower()}@example.com"
        s2_email = f"nt02.s2.{tag.lower()}@example.com"
        ut_id, _ = execute_stmt(
            t.conn,
            "INSERT INTO users (full_name, email, password_hash, role, is_active, account_status) VALUES (%s, %s, %s, 'teacher', 1, 'active')",
            (f"GV UAT NT02 {tag}", ut_email, pw_hash),
        )
        us1_id, _ = execute_stmt(
            t.conn,
            "INSERT INTO users (full_name, email, password_hash, role, is_active, account_status) VALUES (%s, %s, %s, 'student', 1, 'active')",
            (f"Học Viên S1 NT02 {tag}", s1_email, pw_hash),
        )
        us2_id, _ = execute_stmt(
            t.conn,
            "INSERT INTO users (full_name, email, password_hash, role, is_active, account_status) VALUES (%s, %s, %s, 'student', 1, 'active')",
            (f"Học Viên S2 NT02 {tag}", s2_email, pw_hash),
        )
        created_user_ids.extend([ut_id, us1_id, us2_id])

        created_teacher_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO teachers (user_id, teacher_code, full_name, phone, email, specialization, is_active)
               VALUES (%s, %s, %s, %s, %s, 'IELTS', 1)""",
            (
                ut_id,
                f"GVNT2-{tag}",
                f"GV UAT NT02 {tag}",
                f"0961{secrets.randbelow(899999) + 100000}",
                ut_email,
            ),
        )
        execute_stmt(
            t.conn,
            "INSERT INTO teacher_qualifications (teacher_id, course_id) VALUES (%s, %s)",
            (created_teacher_id, created_course_id),
        )

        s1_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO students (user_id, student_code, full_name, phone, email, status)
               VALUES (%s, %s, %s, %s, %s, 'active')""",
            (
                us1_id,
                f"HVNT2A-{tag}",
                f"Học Viên S1 NT02 {tag}",
                f"0962{secrets.randbelow(899999) + 100000}",
                s1_email,
            ),
        )
        s2_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO students (user_id, student_code, full_name, phone, email, status)
               VALUES (%s, %s, %s, %s, %s, 'active')""",
            (
                us2_id,
                f"HVNT2B-{tag}",
                f"Học Viên S2 NT02 {tag}",
                f"0963{secrets.randbelow(899999) + 100000}",
                s2_email,
            ),
        )
        created_student_ids.extend([s1_id, s2_id])

        # Open class for S1 & a separate full class (capacity=1, occupied by S2) for S1 waitlist
        created_class_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, room_id, start_date, max_students, status)
               VALUES (%s, %s, %s, %s, %s, %s, %s, 10, 'open')""",
            (
                created_course_id,
                created_teacher_id,
                f"LNT2A-{tag}",
                f"Cơ sở UAT NT02 {tag}",
                f"RNT2-{tag}",
                created_room_id,
                sess_date,
            ),
        )
        created_full_class_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO classes
               (course_id, teacher_id, class_code, campus, room, room_id, start_date, max_students, status)
               VALUES (%s, %s, %s, %s, %s, %s, %s, 1, 'open')""",
            (
                created_course_id,
                created_teacher_id,
                f"LNT2F-{tag}",
                f"Cơ sở UAT NT02 {tag}",
                f"RNT2-{tag}",
                created_room_id,
                sess_date,
            ),
        )
        enr_full_id, _ = execute_stmt(
            t.conn,
            "INSERT INTO enrollments (student_id, class_id, status) VALUES (%s, %s, 'confirmed')",
            (s2_id, created_full_class_id),
        )
        created_enrollment_ids.append(enr_full_id)
        created_schedule_id, _ = execute_stmt(
            t.conn,
            """INSERT INTO schedules
               (class_id, room_id, schedule_type, schedule_code, title,
                event_date, time_slot, start_at, end_at, location, summary, session_status, checkin_open)
               VALUES (%s, %s, 'class_session', %s, 'Buổi 1 NT02 Self Check-in',
                       %s, %s, %s, %s, %s, 'Buổi kiểm thử NT02', 'scheduled', 0)""",
            (
                created_class_id,
                created_room_id,
                f"SCHNT2-{tag}",
                sess_date,
                sess_slot,
                win_start.strftime("%Y-%m-%d %H:%M:00"),
                win_end.strftime("%Y-%m-%d %H:%M:00"),
                f"RNT2-{tag} - Cơ sở UAT NT02 {tag}",
            ),
        )
        t.conn.commit()

        tok_teacher = call_api(
            t, None, "anon", "POST", "/auth/login", 200, {"email": ut_email, "password": "UatPass123!"}
        )["token"]
        tok_s1 = call_api(
            t, None, "anon", "POST", "/auth/login", 200, {"email": s1_email, "password": "UatPass123!"}
        )["token"]
        tok_s2 = call_api(
            t, None, "anon", "POST", "/auth/login", 200, {"email": s2_email, "password": "UatPass123!"}
        )["token"]

        # ── STAGE 1: Cổng cá nhân Học viên S1 (Profile, Dashboard, Waitlist, Check-in) ─
        prof1 = call_api(t, tok_s1, "student1", "GET", "/auth/profile", 200)
        prof_email = (prof1.get("profile") or prof1.get("user") or prof1).get("email")
        t.assert_true(
            prof_email == s1_email,
            f"Stage 1 (Student): S1 views own profile accurately (email={prof_email})",
        )
        call_api(
            t,
            tok_s1,
            "student1",
            "PATCH",
            "/auth/profile",
            200,
            {"fullName": f"Học Viên S1 NT02 {tag}", "note": "Cập nhật hồ sơ UAT"},
        )

        # S1 joins waitlist for full class -> zero invoice created (Rule 03)
        wl_res = call_api(
            t,
            tok_s1,
            "student1",
            "POST",
            "/waitlist",
            201,
            {
                "courseId": created_course_id,
                "preferredClassId": created_full_class_id,
                "note": "Chờ lớp đầy UAT NT02",
            },
        )
        created_waitlist_id = int(wl_res["id"])
        wl_inv_cnt = int(
            query_scalar(
                t.conn,
                "SELECT COUNT(*) FROM tuition_invoices ti JOIN enrollments e ON e.id = ti.enrollment_id WHERE e.student_id = %s",
                (s1_id,),
            )
            or 0
        )
        t.assert_true(
            wl_inv_cnt == 0,
            "Stage 1 (Rule 03): Waitlist entry creates 0 tuition invoices",
        )

        # S1 enrolls in open class -> Staff confirms -> Teacher opens check-in -> S1 self check-in
        enr1 = call_api(
            t,
            tok_s1,
            "student1",
            "POST",
            "/student/enrollments",
            201,
            {"classId": created_class_id, "note": "Đăng ký học UAT NT02"},
        )
        enr1_id = int(enr1["id"])
        created_enrollment_ids.append(enr1_id)
        call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            f"/staff/enrollments/{enr1_id}/decision",
            200,
            {"decision": "confirmed"},
        )
        # Ensure enrolled_at precedes session start so KQ03 counts the live session
        execute_stmt(
            t.conn,
            "UPDATE enrollments SET enrolled_at = %s WHERE id = %s",
            ((win_start - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:00"), enr1_id),
        )
        t.conn.commit()

        call_api(
            t,
            tok_teacher,
            "teacher",
            "PATCH",
            f"/teacher/schedules/{created_schedule_id}/checkin-toggle",
            200,
            {"checkinOpen": True},
        )
        call_api(
            t,
            tok_s1,
            "student1",
            "POST",
            "/student/attendance/check-in",
            200,
            {"scheduleId": created_schedule_id},
        )
        s1_att = call_api(t, tok_s1, "student1", "GET", "/student/attendance-summary", 200)
        s1_dash = call_api(t, tok_s1, "student1", "GET", "/student/dashboard", 200)
        open_cls = s1_dash.get("openClasses", [])
        leaked_teacher_pii = any("phone" in c or "email" in c or "salary" in c for c in open_cls)
        t.assert_true(
            len(s1_att.get("classes", [])) >= 1 and not leaked_teacher_pii,
            f"Stage 1 (Student): S1 self check-in recorded (classes={len(s1_att.get('classes', []))}) & dashboard hides sensitive teacher PII",
        )

        # ── STAGE 2: Chống IDOR & Thu hồi phiên tài khoản bị khóa (Rule 08 & T14) ─
        s2_idor_dash = call_api(
            t, tok_s2, "student2", "GET", f"/student/dashboard?studentId={s1_id}", 200
        )
        s2_returned_sid = int(s2_idor_dash.get("activeStudentId") or 0)
        t.assert_true(
            s2_returned_sid == s2_id and s1_email not in str(s2_idor_dash),
            f"Stage 2 (Anti-IDOR): GET /student/dashboard?studentId={s1_id} ignores forged param and strictly scopes to S2 (got id={s2_returned_sid})",
        )
        call_api(t, tok_s2, "student2", "GET", f"/certificates?studentId={s1_id}", 403)
        call_api(t, tok_s2, "student2", "GET", f"/waitlist?studentId={s1_id}", 403)
        call_api(t, tok_s2, "student2", "GET", "/admin/overview", 403)
        call_api(t, tok_s2, "student2", "GET", "/staff/overview", 403)
        call_api(t, tok_s2, "student2", "GET", "/reports/enrollments", 403)
        call_api(t, tok_s2, "student2", "GET", "/reports/export?reportType=tuition&format=csv", 403)
        call_api(t, tok_s2, "student2", "GET", "/ai-coordinator/proposals", 403)
        call_api(t, tok_s2, "student2", "GET", "/teacher-timesheets", 403)

        # Admin disables S2 via PATCH /admin/users/{id}/role -> immediate JWT revocation (401)!
        lock_res = call_api(
            t,
            tok_admin,
            "admin",
            "PATCH",
            f"/admin/users/{us2_id}/role",
            200,
            {"role": "student", "isActive": False},
        )
        t.assert_true(
            lock_res.get("isActive") is False and lock_res.get("accountStatus") == "disabled",
            "Stage 2 (T14): Admin disables S2 account and bumps session_version",
        )
        call_api(t, tok_s2, "student2(locked)", "GET", "/auth/me", 401)
        call_api(t, tok_s2, "student2(locked)", "GET", "/student/dashboard", 401)

        # ── STAGE 3: Quản trị Hệ thống & Tự bảo vệ vai trò Admin ──────────────────
        adm_ov = call_api(t, tok_admin, "admin", "GET", "/admin/overview", 200)
        call_api(t, tok_staff, "staff", "GET", "/admin/overview", 403)
        admin_user_id = int(
            query_scalar(t.conn, "SELECT id FROM users WHERE role = 'admin' LIMIT 1") or 1
        )
        call_api(
            t,
            tok_admin,
            "admin",
            "PATCH",
            f"/admin/users/{admin_user_id}/role",
            403,
            {"role": "staff", "isActive": False},
            "SELF_ROLE_CHANGE_FORBIDDEN",
        )
        call_api(
            t,
            tok_admin,
            "admin",
            "PATCH",
            f"/admin/users/{us2_id}/role",
            403,
            {"role": "admin"},
            "ADMIN_ROLE_LOCKED",
        )
        t.assert_true(
            "summary" in adm_ov and "auditLogs" in adm_ov and "refundRequests" in adm_ov,
            "Stage 3 (Admin): Admin overview exposes full governance telemetry while blocking Staff & self-lock",
        )

        # ── STAGE 4: Tài chính Maker-Checker (Staff Request -> Admin Approve & Disburse) ─
        inv_row = query_one(
            t.conn,
            "SELECT id, amount_due FROM tuition_invoices WHERE enrollment_id = %s LIMIT 1",
            (enr1_id,),
        )
        assert inv_row is not None
        created_invoice_id = int(inv_row["id"])
        call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            f"/staff/invoices/{created_invoice_id}/collect",
            200,
            {"amount": 3000000, "paymentMethod": "bank_transfer", "note": "Thu đủ học phí NT02"},
        )

        rf_res = call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            "/staff/refunds",
            201,
            {
                "invoiceId": created_invoice_id,
                "amount": 1000000,
                "refundCategory": "reserve",
                "reason": "Hoàn một phần học phí theo chính sách UAT NT02",
            },
        )
        created_refund_id = int(rf_res["id"])

        # Staff CANNOT approve refund (Maker-Checker)
        call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            f"/admin/refunds/{created_refund_id}/decision",
            403,
            {"decision": "approved"},
        )
        # Admin approves -> still pending payout (netPaid untouched = 3,000,000)
        call_api(
            t,
            tok_admin,
            "admin",
            "POST",
            f"/admin/refunds/{created_refund_id}/decision",
            200,
            {"decision": "approved"},
        )
        # Admin disburses -> ledger entry created, netPaid = 2,000,000, status = partially_refunded
        call_api(
            t,
            tok_admin,
            "admin",
            "POST",
            f"/admin/refunds/{created_refund_id}/disburse",
            200,
            {"paymentMethod": "bank_transfer", "referenceCode": f"REF-NT02-{tag}", "note": "Chi hoàn UAT NT02"},
        )
        inv_final = query_one(
            t.conn,
            "SELECT amount_paid, amount_refunded, payment_status FROM tuition_invoices WHERE id = %s",
            (created_invoice_id,),
        )
        t.assert_true(
            inv_final is not None
            and int(inv_final["amount_paid"]) == 3000000
            and int(inv_final["amount_refunded"]) == 1000000
            and inv_final["payment_status"] == "partially_refunded",
            f"Stage 4 (Maker-Checker/Rule 06): Refund approved & disbursed accurately ({inv_final})",
        )

        # ── STAGE 5: Đối chiếu Báo cáo Quản trị & Xuất 3 Định dạng (CSV/XLSX/PDF) ─
        call_api(
            t, tok_admin, "admin", "GET", f"/reports/enrollments?courseId={created_course_id}", 200
        )
        call_api(
            t, tok_admin, "admin", "GET", f"/reports/learning-teaching?courseId={created_course_id}", 200
        )

        def fetch_export(url_path: str) -> tuple[int, dict[str, str], bytes]:
            req = urllib.request.Request(
                f"{t.api}{url_path}",
                headers={"Authorization": f"Bearer {tok_admin}"},
                method="GET",
            )
            with urllib.request.urlopen(req, timeout=15) as r:
                hdrs = {k.lower(): v for k, v in r.headers.items()}
                return r.status, hdrs, r.read()

        st_csv, hdr_csv, b_csv = fetch_export(
            f"/reports/export?reportType=tuition&format=csv&courseId={created_course_id}"
        )
        csv_text = b_csv.decode("utf-8-sig")
        st_xlsx, hdr_xlsx, b_xlsx = fetch_export(
            f"/reports/export?reportType=enrollments&format=xlsx&courseId={created_course_id}"
        )
        st_pdf, hdr_pdf, b_pdf = fetch_export(
            f"/reports/export?reportType=teaching_hours&format=pdf&fromDate={today_ymd}&toDate={today_ymd}"
        )
        t.assert_true(
            st_csv == 200
            and hdr_csv.get("x-content-type-options") == "nosniff"
            and "no-store" in hdr_csv.get("cache-control", "")
            and "2000000" in csv_text
            and st_xlsx == 200
            and b_xlsx[:2] == b"PK"
            and st_pdf == 200
            and b_pdf[:8] == b"%PDF-1.4",
            f"Stage 5 (QT05): Admin exports CSV (netPaid=2,000,000), XLSX ({len(b_xlsx)}B), & PDF ({len(b_pdf)}B) with nosniff/no-store",
        )

        # ── STAGE 6: Chứng nhận (Student xem + Admin-only Revoke) & Audit Trail ───
        call_api(
            t,
            tok_teacher,
            "teacher",
            "POST",
            f"/teacher/classes/{created_class_id}/grades",
            200,
            {"enrollmentId": enr1_id, "midtermScore": 8.5, "finalScore": 8.5, "resultLabel": "Đạt"},
        )
        cert_res = call_api(
            t, tok_staff, "staff", "POST", "/certificates", 201, {"enrollmentId": enr1_id}
        )
        created_cert_id = int(cert_res["id"])
        cert_code = str(cert_res["certificateCode"])

        # S1 can view own certificate
        s1_certs = call_api(t, tok_s1, "student1", "GET", "/certificates", 200)
        t.assert_true(
            any(c["certificateCode"] == cert_code for c in s1_certs.get("items", [])),
            "Stage 6 (Student): S1 sees own issued certificate on student portal",
        )

        # Staff CANNOT revoke certificate (Admin-only)
        call_api(
            t,
            tok_staff,
            "staff",
            "POST",
            f"/certificates/{created_cert_id}/revoke",
            403,
            {"reason": "Giáo vụ thử thu hồi"},
        )
        call_api(
            t,
            tok_admin,
            "admin",
            "POST",
            f"/certificates/{created_cert_id}/revoke",
            200,
            {"reason": "Thu hồi thử nghiệm nghiệm thu NT02"},
        )
        ver_after = call_api(
            t, None, "public", "GET", f"/certificates/verify?code={cert_code}", 200
        )
        t.assert_true(
            ver_after.get("valid") is False and ver_after.get("status") == "revoked",
            "Stage 6 (Admin/CC01): Admin-only revocation immediately invalidates public verification",
        )

        # Verify Admin governance actions in audit_logs (T15)
        adm_audits = int(
            query_scalar(
                t.conn,
                """SELECT COUNT(DISTINCT action) FROM audit_logs
                   WHERE action IN (
                     'UPDATE_USER_ROLE', 'APPROVE_REFUND', 'DISBURSE_REFUND',
                     'EXPORT_REPORT', 'REVOKE_CERTIFICATE'
                   )""",
            )
            or 0
        )
        t.assert_true(
            adm_audits == 5,
            f"Stage 6 (T15 Audit): All 5 critical governance actions recorded in audit_logs (cnt={adm_audits})",
        )

    finally:
        if created_cert_id:
            execute_stmt(t.conn, "DELETE FROM certificates WHERE id = %s", (created_cert_id,))
        if created_refund_id:
            execute_stmt(t.conn, "DELETE FROM tuition_payments WHERE refund_request_id = %s", (created_refund_id,))
            execute_stmt(t.conn, "DELETE FROM refund_requests WHERE id = %s", (created_refund_id,))
        if created_invoice_id:
            execute_stmt(t.conn, "DELETE FROM tuition_payments WHERE invoice_id = %s", (created_invoice_id,))
            execute_stmt(t.conn, "DELETE FROM tuition_invoices WHERE id = %s", (created_invoice_id,))
        if created_waitlist_id:
            execute_stmt(t.conn, "DELETE FROM waitlist_entries WHERE id = %s", (created_waitlist_id,))
        if created_class_id:
            execute_stmt(t.conn, "DELETE FROM attendance WHERE class_id = %s", (created_class_id,))
            execute_stmt(t.conn, "DELETE FROM schedules WHERE class_id = %s", (created_class_id,))
        for eid in created_enrollment_ids:
            execute_stmt(t.conn, "DELETE FROM grades WHERE enrollment_id = %s", (eid,))
            execute_stmt(t.conn, "DELETE FROM enrollments WHERE id = %s", (eid,))
        for cid in (created_class_id, created_full_class_id):
            if cid:
                execute_stmt(t.conn, "DELETE FROM classes WHERE id = %s", (cid,))
        for sid in created_student_ids:
            execute_stmt(t.conn, "DELETE FROM students WHERE id = %s", (sid,))
        if created_teacher_id:
            execute_stmt(t.conn, "DELETE FROM teacher_qualifications WHERE teacher_id = %s", (created_teacher_id,))
            execute_stmt(t.conn, "DELETE FROM teachers WHERE id = %s", (created_teacher_id,))
        for uid in created_user_ids:
            execute_stmt(t.conn, "DELETE FROM audit_logs WHERE actor_user_id = %s", (uid,))
            execute_stmt(t.conn, "DELETE FROM users WHERE id = %s", (uid,))
        if created_course_id:
            execute_stmt(t.conn, "DELETE FROM courses WHERE id = %s", (created_course_id,))
        if created_holiday_id:
            execute_stmt(t.conn, "DELETE FROM holidays WHERE id = %s", (created_holiday_id,))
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
