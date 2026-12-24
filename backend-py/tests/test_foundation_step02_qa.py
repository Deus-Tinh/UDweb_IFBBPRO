from __future__ import annotations

import secrets

from qa_helpers import http_json
from schedule_qa import ScheduleQA


def main() -> int:
    t = ScheduleQA("test_foundation_step02_qa.py")
    check = t.check
    tag = secrets.token_hex(4).upper()
    try:
        # 1. RBAC isolation on /students, /teachers, /courses, /classes, /staff/student-link-requests
        check("anon", "GET", "/students", 401)
        check("student", "GET", "/students", 403)
        check("teacher", "GET", "/students", 403)
        check("student", "GET", "/staff/student-link-requests", 403)
        check("student", "GET", "/teachers", 403)
        check("student", "POST", "/courses", 403, {})
        check("student", "GET", "/classes", 403)

        # Teacher sees only own profile on GET /teachers
        teacher_self = check("teacher", "GET", "/teachers", 200)
        t.assert_true(
            len(teacher_self["items"]) == 1 and teacher_self["items"][0]["id"] == t.teacher_id,
            "Teacher GET /teachers returns only own teacher row",
        )

        # 2. HS01-HS04: Create student with guardian/notes, check-duplicate warning, filter & patch
        uniq_phone = f"09{secrets.randbelow(89999999) + 10000000}"
        unlinked_email = f"legacy.hv.{tag.lower()}@ifbbpro.test"
        created_student = check(
            "staff",
            "POST",
            "/students",
            201,
            {
                "fullName": f"Học Viên Test {tag}",
                "phone": uniq_phone,
                "email": unlinked_email,
                "dateOfBirth": "2004-06-15",
                "guardianName": "Phụ Huynh Test",
                "guardianPhone": "0909111222",
                "notes": "Ghi chú đầu vào",
            },
        )
        sid = int(created_student["id"])
        t.assert_true(
            str(created_student["studentCode"]).startswith("HV-"),
            "HS01 auto-generates HV-xxxxx student code",
        )

        dup_phone = check(
            "staff",
            "POST",
            "/students/check-duplicate",
            200,
            {"phone": uniq_phone, "fullName": "Tên Khác", "dateOfBirth": "2000-01-01"},
        )
        t.assert_true(
            dup_phone["hasPotentialDuplicate"]
            and any(m["id"] == sid and "phone" in m["matchReasons"] for m in dup_phone["matches"]),
            "HS03 detects potential duplicate by normalized phone",
        )

        dup_name_dob = check(
            "staff",
            "POST",
            "/students/check-duplicate",
            200,
            {"phone": "0988777666", "fullName": f"Học Viên Test {tag}", "dateOfBirth": "2004-06-15"},
        )
        t.assert_true(
            dup_name_dob["hasPotentialDuplicate"]
            and any(
                m["id"] == sid and "name_dob" in m["matchReasons"]
                for m in dup_name_dob["matches"]
            ),
            "HS03 detects potential duplicate by fullName + dateOfBirth",
        )

        patched_st = check(
            "staff",
            "PATCH",
            f"/students/{sid}",
            200,
            {"guardianName": "Phụ Huynh Mới", "status": "paused"},
        )
        t.assert_true(
            patched_st["guardianName"] == "Phụ Huynh Mới" and patched_st["status"] == "paused",
            "HS02 updates guardianName and status",
        )

        filtered_st = check("staff", "GET", f"/students?q={tag}&status=paused", 200)
        t.assert_true(
            any(row["id"] == sid for row in filtered_st["items"]),
            "HS04 multi-criteria search & status filter finds updated student",
        )

        # 3. AUTH04 (KI-004): Trigger Case B pending_verification registration -> staff approve -> login with temp password
        reg_res = http_json(
            t.api,
            "POST",
            "/auth/register",
            {
                "fullName": f"Học Viên Test {tag}",
                "email": unlinked_email,
                "phone": uniq_phone,
                "password": "InitUser@123",
                "passwordConfirm": "InitUser@123",
            },
        )
        t.assert_true(
            reg_res["status"] == 202
            and reg_res["body"].get("data", {}).get("status") == "PENDING_VERIFICATION",
            "AUTH03 Case B queues pending_verification student_link_request",
        )

        queue = check("staff", "GET", "/staff/student-link-requests?status=pending", 200)
        matched_req = next(
            (r for r in queue["items"] if r["requestedEmail"] == unlinked_email), None
        )
        t.assert_true(matched_req is not None, "AUTH04 lists pending student_link_request")
        assert matched_req is not None
        req_id = int(matched_req["id"])

        approved = check(
            "staff",
            "POST",
            f"/staff/student-link-requests/{req_id}/approve",
            200,
            {"note": "Đã gọi xác minh trực tiếp"},
        )
        temp_pw = str(approved["temporaryPassword"])
        t.assert_true(
            approved["studentId"] == sid and len(temp_pw) >= 12,
            "AUTH04 approve links student and returns strong one-time temp password",
        )

        # Duplicate approve must return 409
        check(
            "staff",
            "POST",
            f"/staff/student-link-requests/{req_id}/approve",
            409,
            {},
            "LINK_REQUEST_NOT_PENDING",
        )

        # Login with temporary password must succeed
        login_res = http_json(
            t.api,
            "POST",
            "/auth/login",
            {"email": unlinked_email, "password": temp_pw},
        )
        t.assert_true(
            login_res["status"] == 200
            and login_res["body"].get("data", {}).get("user", {}).get("role") == "student",
            "AUTH04 student can log in with issued one-time temporary password",
        )

        # Test AUTH04 reject flow frees email for fresh signup
        rej_email = f"reject.hv.{tag.lower()}@ifbbpro.test"
        check(
            "staff",
            "POST",
            "/students",
            201,
            {"fullName": f"Học Viên Reject {tag}", "phone": "0911223344", "email": rej_email},
        )
        reg_rej = http_json(
            t.api,
            "POST",
            "/auth/register",
            {
                "fullName": f"Người Lạ {tag}",
                "email": rej_email,
                "phone": "0911223345",
                "password": "InitUser@123",
                "passwordConfirm": "InitUser@123",
            },
        )
        t.assert_true(reg_rej["status"] == 202, "AUTH03 queues second pending link request for reject test")
        q2 = check("staff", "GET", "/staff/student-link-requests?status=pending", 200)
        rej_req = next((r for r in q2["items"] if r["requestedEmail"] == rej_email), None)
        assert rej_req is not None
        check("staff", "POST", f"/staff/student-link-requests/{rej_req['id']}/reject", 400, {"note": ""})
        check(
            "staff",
            "POST",
            f"/staff/student-link-requests/{rej_req['id']}/reject",
            200,
            {"note": "Không khớp thông tin xác minh"},
        )

        # 4. GV01: Create & update teacher
        t_email = f"gv.{tag.lower()}@ifbbpro.test"
        created_teacher = check(
            "staff",
            "POST",
            "/teachers",
            201,
            {
                "fullName": f"ThS. Giáo Viên {tag}",
                "phone": "0908999888",
                "email": t_email,
                "specialization": "IELTS Writing",
                "qualification": "TESOL",
                "maxDailyMinutes": 240,
                "maxWeeklyMinutes": 1200,
            },
        )
        tid = int(created_teacher["id"])
        check("staff", "POST", "/teachers", 409, {
            "fullName": "Trùng Email",
            "phone": "0908999777",
            "email": t_email,
            "specialization": "TOEIC",
        }, "DUPLICATE_TEACHER_EMAIL")
        upd_teacher = check("staff", "PATCH", f"/teachers/{tid}", 200, {"isActive": False})
        t.assert_true(upd_teacher["isActive"] is False, "GV01 toggles teacher isActive=False")
        check("staff", "PATCH", f"/teachers/{tid}", 200, {"isActive": True})

        # 5. DT01-DT03: Create course + validate weights sum to 100 & promo <= original
        c_code = f"PY-{tag}"
        check(
            "staff",
            "POST",
            "/courses",
            400,
            {
                "courseCode": c_code,
                "languageGroup": "IELTS",
                "title": "Bad Weights",
                "levelLabel": "B2",
                "originalFee": 4000000,
                "promoFee": 3500000,
                "midtermWeight": 50,
                "finalWeight": 60,
            },
        )
        check(
            "staff",
            "POST",
            "/courses",
            400,
            {
                "courseCode": c_code,
                "languageGroup": "IELTS",
                "title": "Bad Promo",
                "levelLabel": "B2",
                "originalFee": 4000000,
                "promoFee": 4500000,
            },
        )
        created_course = check(
            "staff",
            "POST",
            "/courses",
            201,
            {
                "courseCode": c_code,
                "languageGroup": "IELTS",
                "title": f"IELTS Python Test {tag}",
                "levelLabel": "Trung cấp",
                "durationWeeks": 10,
                "sessionsCount": 30,
                "originalFee": 5000000,
                "promoFee": 4000000,
                "minAttendancePercent": 85,
                "passingScore": 6.0,
                "midtermWeight": 30,
                "finalWeight": 70,
            },
        )
        cid = int(created_course["id"])
        t.assert_true(
            created_course["discountPercent"] == 20
            and created_course["midtermWeight"] == 30
            and created_course["finalWeight"] == 70,
            "DT01-03 creates course with computed discount and valid weights",
        )
        upd_course = check(
            "staff",
            "PATCH",
            f"/courses/{cid}",
            200,
            {"midtermWeight": 40, "finalWeight": 60, "enrollmentStatus": "upcoming"},
        )
        t.assert_true(
            upd_course["enrollmentStatus"] == "upcoming" and upd_course["midtermWeight"] == 40,
            "DT03 updates course weights and enrollmentStatus",
        )

        # 6. DT04-DT05: Create class & enforce lifecycle transitions
        cls_code = f"CLS-{tag}"
        created_cls = check(
            "staff",
            "POST",
            "/classes",
            201,
            {
                "courseId": cid,
                "teacherId": tid,
                "classCode": cls_code,
                "maxStudents": 16,
                "tuitionFee": 3900000,
                "startDate": "2027-01-10",
            },
        )
        cls_id = int(created_cls["id"])
        check(
            "staff",
            "PATCH",
            f"/classes/{cls_id}/status",
            409,
            {"status": "completed"},
            "INVALID_CLASS_STATUS_TRANSITION",
        )
        check("staff", "PATCH", f"/classes/{cls_id}/status", 200, {"status": "ongoing"})
        check("staff", "PATCH", f"/classes/{cls_id}/status", 200, {"status": "completed"})
        check(
            "staff",
            "PATCH",
            f"/classes/{cls_id}/status",
            409,
            {"status": "open"},
            "INVALID_CLASS_STATUS_TRANSITION",
        )
        cls_list = check("staff", "GET", f"/classes?status=completed&q={tag}", 200)
        t.assert_true(
            any(c["id"] == cls_id and c["tuitionFee"] == 3900000 for c in cls_list["items"]),
            "DT04-05 lists class with custom tuitionFee and completed status",
        )

    finally:
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
