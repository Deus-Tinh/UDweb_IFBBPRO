from __future__ import annotations

import os
import secrets
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import httpx

_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_ROOT = _TESTS_DIR.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))
if str(_TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(_TESTS_DIR))

from app.core.auth import issue_access_token
from app.db import create_connection, execute_stmt, query_all, query_one
from qa_helpers import TestTracker, enforce_isolated_qa_env, http_json


def main() -> int:
    api_base = enforce_isolated_qa_env("test_endpoints_smoke.py")
    t = TestTracker()
    conn = create_connection()
    run_tag = "smoke_" + secrets.token_hex(3)

    created_student_ids: list[int] = []
    created_class_ids: list[int] = []
    created_schedule_ids: list[int] = []
    graded_enrollment_backup: dict[str, object] | None = None

    def cleanup() -> None:
        if graded_enrollment_backup is not None:
            enr_id = graded_enrollment_backup["enrollment_id"]
            if graded_enrollment_backup["existed"]:
                execute_stmt(
                    conn,
                    "UPDATE grades SET midterm_score = %s, final_score = %s, overall_score = %s, result_label = %s WHERE enrollment_id = %s",
                    (
                        graded_enrollment_backup["midterm_score"],
                        graded_enrollment_backup["final_score"],
                        graded_enrollment_backup["overall_score"],
                        graded_enrollment_backup["result_label"],
                        enr_id,
                    ),
                )
            else:
                execute_stmt(
                    conn, "DELETE FROM grades WHERE enrollment_id = %s", (enr_id,)
                )
        if created_schedule_ids:
            in_sch = ",".join(str(int(x)) for x in created_schedule_ids)
            execute_stmt(conn, f"DELETE FROM schedules WHERE id IN ({in_sch})")
        if created_class_ids:
            in_cls = ",".join(str(int(x)) for x in created_class_ids)
            execute_stmt(conn, f"DELETE FROM classes WHERE id IN ({in_cls})")
        if created_student_ids:
            in_stu = ",".join(str(int(x)) for x in created_student_ids)
            execute_stmt(conn, f"DELETE FROM students WHERE id IN ({in_stu})")
        execute_stmt(
            conn, "DELETE FROM audit_logs WHERE detail LIKE %s", (f"%{run_tag}%",)
        )

    try:
        admin_row = query_one(
            conn,
            "SELECT id, email, role, session_version FROM users WHERE role = 'admin' LIMIT 1",
        )
        staff_row = query_one(
            conn,
            "SELECT id, email, role, session_version FROM users WHERE role = 'staff' LIMIT 1",
        )
        teacher1_row = query_one(
            conn,
            "SELECT u.id, u.email, u.role, u.session_version FROM users u JOIN teachers t ON t.user_id = u.id WHERE t.id = 1 LIMIT 1",
        )
        student1_row = query_one(
            conn,
            "SELECT u.id, u.email, u.role, u.session_version FROM users u JOIN students s ON s.user_id = u.id WHERE s.id = 1 LIMIT 1",
        )
        assert (
            admin_row is not None
            and staff_row is not None
            and teacher1_row is not None
            and student1_row is not None
        )

        admin_token = issue_access_token(admin_row)
        staff_token = issue_access_token(staff_row)
        teacher1_token = issue_access_token(teacher1_row)
        student1_token = issue_access_token(student1_row)

        # 1. Health & error format checks
        health_res = http_json(api_base, "GET", "/health")
        t.assert_true(
            health_res["status"] == 200
            and health_res["body"].get("success") is True
            and health_res["body"].get("data", {}).get("database") == "connected",
            "GET /health returns 200 with database=connected",
        )

        not_found = http_json(api_base, "GET", "/non-existent-route")
        t.assert_true(
            not_found["status"] == 404
            and not_found["body"].get("code") == "ROUTE_NOT_FOUND",
            "Unknown route returns 404 ROUTE_NOT_FOUND",
        )

        with httpx.Client(trust_env=False, timeout=10.0) as client:
            bad_json_resp = client.post(
                f"{api_base}/auth/login",
                content=b"{not-valid-json",
                headers={"Content-Type": "application/json"},
            )
            cors_resp = client.options(
                f"{api_base}/auth/login",
                headers={
                    "Origin": "http://localhost:5173",
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "Content-Type, Authorization",
                },
            )
        t.assert_true(
            bad_json_resp.status_code == 400
            and bad_json_resp.json().get("code") == "INVALID_JSON",
            "Malformed JSON body returns 400 INVALID_JSON",
        )
        t.assert_true(
            cors_resp.status_code in {200, 204}
            and cors_resp.headers.get("access-control-allow-origin")
            == "http://localhost:5173",
            "CORS OPTIONS preflight allows http://localhost:5173",
        )

        # 2. Admin overview
        adm_ov = http_json(api_base, "GET", "/admin/overview", token=admin_token)
        t.assert_true(
            adm_ov["status"] == 200
            and all(
                k in adm_ov["body"].get("data", {})
                for k in (
                    "summary",
                    "users",
                    "classes",
                    "teachers",
                    "students",
                    "schedules",
                    "refundRequests",
                    "auditLogs",
                )
            ),
            "GET /admin/overview returns all expected keys",
        )
        adm_teachers = adm_ov["body"].get("data", {}).get("teachers", [])
        t.assert_true(
            bool(adm_teachers)
            and all(
                k in adm_teachers[0]
                for k in ("qualification", "address", "bio", "email", "phone", "courseIds", "courseCodes")
            ),
            "GET /admin/overview exposes full teacher profile fields to admin",
        )

        adm_ov_forbidden = http_json(
            api_base, "GET", "/admin/overview", token=staff_token
        )
        t.assert_true(
            adm_ov_forbidden["status"] == 403,
            "GET /admin/overview blocks staff with 403",
        )

        # 3. Staff overview + create student/class/schedule
        staff_ov = http_json(api_base, "GET", "/staff/overview", token=staff_token)
        t.assert_true(
            staff_ov["status"] == 200
            and all(
                k in staff_ov["body"].get("data", {})
                for k in (
                    "courses",
                    "teachers",
                    "students",
                    "classes",
                    "schedules",
                    "invoices",
                    "refundRequests",
                    "tuitionPayments",
                )
            ),
            "GET /staff/overview returns all expected keys",
        )
        staff_teachers = staff_ov["body"].get("data", {}).get("teachers", [])
        t.assert_true(
            bool(staff_teachers)
            and all(
                k in staff_teachers[0]
                for k in ("teacherCode", "fullName", "specialization", "isActive", "courseIds", "courseCodes")
            )
            and all(
                k not in staff_teachers[0]
                for k in ("qualification", "address", "bio", "email", "phone")
            ),
            "GET /staff/overview exposes only operational teacher fields and hides sensitive profile data",
        )

        st_res = http_json(
            api_base,
            "POST",
            "/staff/students",
            {
                "fullName": f"Smoke Student {run_tag}",
                "phone": "0912345679",
                "email": f"{run_tag}_st@ifbbpro.edu.vn",
            },
            token=staff_token,
        )
        st_id = int(st_res["body"].get("data", {}).get("id") or 0)
        if st_id > 0:
            created_student_ids.append(st_id)
        t.assert_true(
            st_res["status"] == 201 and st_id > 0,
            "POST /staff/students creates student (201)",
        )

        holiday_dates = {
            str(r["holiday_date"])
            for r in query_all(conn, "SELECT holiday_date FROM holidays")
        }
        future_days: list[str] = []
        cursor_day = date.today() + timedelta(days=5)
        while len(future_days) < 2:
            iso = cursor_day.isoformat()
            if iso not in holiday_dates:
                future_days.append(iso)
            cursor_day += timedelta(days=1)
        smoke_day_1, smoke_day_2 = future_days[0], future_days[1]

        cls_code = "QA-" + run_tag[-5:].upper()
        cls_res = http_json(
            api_base,
            "POST",
            "/staff/classes",
            {
                "courseId": 1,
                "teacherId": 1,
                "classCode": cls_code,
                "room": "P.999",
                "startDate": smoke_day_1,
            },
            token=staff_token,
        )
        cls_id = int(cls_res["body"].get("data", {}).get("id") or 0)
        if cls_id > 0:
            created_class_ids.append(cls_id)
        t.assert_true(
            cls_res["status"] == 201 and cls_id > 0,
            "POST /staff/classes creates class (201)",
        )

        sch_res = http_json(
            api_base,
            "POST",
            "/staff/schedules",
            {
                "classId": cls_id,
                "title": f"Smoke Staff Session {run_tag}",
                "eventDate": smoke_day_1,
                "timeSlot": "18:30 - 20:30",
                "location": "P.999",
            },
            token=staff_token,
        )
        sch_id = int(sch_res["body"].get("data", {}).get("id") or 0)
        if sch_id > 0:
            created_schedule_ids.append(sch_id)
        t.assert_true(
            sch_res["status"] == 201 and sch_id > 0,
            "POST /staff/schedules creates schedule (201)",
        )

        # 4. Teacher classes, detail, schedule, grades
        tea_cls = http_json(api_base, "GET", "/teacher/classes", token=teacher1_token)
        t.assert_true(
            tea_cls["status"] == 200
            and tea_cls["body"].get("data", {}).get("canWrite") is True,
            "GET /teacher/classes returns teacher classes with canWrite=True",
        )

        staff_tea_cls = http_json(
            api_base, "GET", "/teacher/classes", token=staff_token
        )
        t.assert_true(
            staff_tea_cls["status"] == 200
            and staff_tea_cls["body"].get("data", {}).get("canWrite") is False,
            "GET /teacher/classes returns read-only canWrite=False for staff",
        )

        tea_det = http_json(
            api_base, "GET", "/teacher/classes/1", token=teacher1_token
        )
        t.assert_true(
            tea_det["status"] == 200
            and all(
                k in tea_det["body"].get("data", {})
                for k in ("classInfo", "schedules", "students", "attendance", "canWrite")
            ),
            "GET /teacher/classes/1 returns expected structure",
        )

        tea_sch = http_json(
            api_base,
            "POST",
            f"/teacher/classes/{cls_id}/schedules",
            {
                "title": f"Smoke Teacher Session {run_tag}",
                "eventDate": smoke_day_2,
                "timeSlot": "09:00 - 11:00",
                "location": "P.999",
                "checkinOpen": False,
            },
            token=teacher1_token,
        )
        tea_sch_id = int(tea_sch["body"].get("data", {}).get("id") or 0)
        if tea_sch_id > 0:
            created_schedule_ids.append(tea_sch_id)
        t.assert_true(
            tea_sch["status"] == 201 and tea_sch_id > 0,
            "POST /teacher/classes/{id}/schedules creates schedule (201)",
        )

        invalid_checkin = http_json(
            api_base,
            "POST",
            f"/teacher/classes/{cls_id}/schedules",
            {
                "title": f"Smoke Invalid Check-in {run_tag}",
                "eventDate": smoke_day_2,
                "timeSlot": "09:00 - 11:00",
                "checkinOpen": "invalid",
            },
            token=teacher1_token,
        )
        t.assert_true(
            invalid_checkin["status"] == 400
            and invalid_checkin["body"].get("code") == "VALIDATION_ERROR",
            "POST /teacher/classes/{id}/schedules rejects malformed checkinOpen",
        )

        # Save grade & restore
        enr_row = query_one(
            conn,
            "SELECT id FROM enrollments WHERE class_id = 1 AND status IN ('confirmed', 'pending') ORDER BY id ASC LIMIT 1",
        )
        assert enr_row is not None
        enr_id = int(enr_row["id"])
        existing_grade = query_one(
            conn,
            "SELECT midterm_score, final_score, overall_score, result_label FROM grades WHERE enrollment_id = %s LIMIT 1",
            (enr_id,),
        )
        graded_enrollment_backup = {
            "enrollment_id": enr_id,
            "existed": existing_grade is not None,
            **(existing_grade or {}),
        }
        grade_res = http_json(
            api_base,
            "POST",
            "/teacher/classes/1/grades",
            {
                "enrollmentId": enr_id,
                "midtermScore": 8.5,
                "finalScore": 9.0,
                "resultLabel": f"Đạt {run_tag}",
            },
            token=teacher1_token,
        )
        t.assert_true(
            grade_res["status"] == 200
            and float(grade_res["body"].get("data", {}).get("overallScore") or 0) == 8.8,
            "POST /teacher/classes/1/grades computes weighted overallScore=8.8",
        )

        long_result = http_json(
            api_base,
            "POST",
            "/teacher/classes/1/grades",
            {"enrollmentId": enr_id, "resultLabel": "A" * 33},
            token=teacher1_token,
        )
        t.assert_true(
            long_result["status"] == 400
            and long_result["body"].get("code") == "VALIDATION_ERROR",
            "POST /teacher/classes/1/grades rejects result labels over 32 characters",
        )

        # 5. Student dashboard (student & admin) + logout
        stu_dash = http_json(
            api_base, "GET", "/student/dashboard", token=student1_token
        )
        t.assert_true(
            stu_dash["status"] == 200
            and int(stu_dash["body"].get("data", {}).get("activeStudentId") or 0) == 1,
            "GET /student/dashboard works for student",
        )
        stu_open_classes = (
            stu_dash["body"].get("data", {}).get("catalog", {}).get("openClasses", [])
        )
        t.assert_true(
            bool(stu_open_classes)
            and "teacherSpecialization" in stu_open_classes[0]
            and all(
                k not in stu_open_classes[0]
                for k in ("teacherQualification", "qualification", "address", "bio", "email", "phone")
            ),
            "GET /student/dashboard openClasses exposes teacherSpecialization and hides sensitive teacher data",
        )

        adm_dash = http_json(
            api_base, "GET", "/student/dashboard?studentId=2", token=admin_token
        )
        t.assert_true(
            adm_dash["status"] == 200
            and int(adm_dash["body"].get("data", {}).get("activeStudentId") or 0) == 2,
            "GET /student/dashboard?studentId=2 works for admin",
        )

        logout_res = http_json(
            api_base, "POST", "/auth/logout", token=student1_token
        )
        t.assert_true(
            logout_res["status"] == 200
            and logout_res["body"].get("data", {}).get("loggedOut") is True,
            "POST /auth/logout returns 200 loggedOut=True",
        )

        # 6. CLI bootstrap_admin.py refuses to overwrite existing admin
        boot_proc = subprocess.run(
            [
                sys.executable,
                str(_BACKEND_ROOT / "scripts" / "bootstrap_admin.py"),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        t.assert_true(
            boot_proc.returncode == 0
            and "already exists" in boot_proc.stdout.lower(),
            "bootstrap_admin.py detects existing admin and refuses overwrite",
        )
    finally:
        cleanup()
        conn.close()

    print(f"\nEndpoints Smoke Summary: {t.passed} passed, {t.failed} failed.")
    return 1 if t.failed > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
