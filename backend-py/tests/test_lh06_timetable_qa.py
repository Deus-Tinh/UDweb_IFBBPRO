from __future__ import annotations

import json
import secrets

from qa_helpers import http_json
from schedule_qa import ScheduleQA

from app.core.auth import issue_access_token
from app.db import execute_stmt, query_one, query_scalar


def main() -> int:
    t = ScheduleQA("test_lh06_timetable_qa.py")
    check, conn = t.check, t.conn
    tag = "LH06-" + secrets.token_hex(4).upper()
    private_reason = f"PRIVATE-TT-{tag}"

    extra_user_ids: list[int] = []
    extra_enrollment_ids: list[int] = []

    def make_teacher(suffix: str) -> tuple[int, str, str]:
        name = f"GV {tag} {suffix}"
        email = f"{tag.lower()}-{suffix.lower()}@qa.local"
        uid, _ = execute_stmt(
            conn,
            """INSERT INTO users (email, password_hash, full_name, role, is_active, account_status, session_version)
               VALUES (%s, 'qa-hash', %s, 'teacher', 1, 'active', 1)""",
            (email, name),
        )
        extra_user_ids.append(uid)
        tid, _ = execute_stmt(
            conn,
            """INSERT INTO teachers (user_id, teacher_code, full_name, phone, email, specialization, is_active)
               VALUES (%s, %s, %s, '', %s, 'IELTS', 1)""",
            (uid, f"{tag}{suffix}", name, email),
        )
        t.created.add(("teachers", tid))
        user_row = query_one(conn, "SELECT id, email, role, session_version FROM users WHERE id = %s", (uid,))
        assert user_row
        return tid, name, issue_access_token(user_row)

    try:
        t1, t1_name, tok1 = make_teacher("T1")
        t2, t2_name, tok2 = make_teacher("T2")
        t.tokens["tt_t1"] = tok1
        t.tokens["tt_t2"] = tok2

        student_id = query_scalar(
            conn,
            """SELECT s.id FROM students s JOIN users u ON u.id = s.user_id
               WHERE u.role = 'student' AND u.is_active = 1 ORDER BY u.id LIMIT 1""",
        )
        assert student_id

        course_id, _ = execute_stmt(
            conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label, original_fee, promo_fee, thumbnail_url)
               VALUES (%s, 'IELTS', %s, 'QA', 'QA', 1000000, 900000, '/images/hero-campus.jpg')""",
            (tag, tag),
        )
        t.created.add(("courses", course_id))

        campus_a = check("admin", "POST", "/admin/campuses", 201, {
            "campusCode": tag + "A", "name": tag + "A", "active": True,
        })["id"]
        campus_b = check("admin", "POST", "/admin/campuses", 201, {
            "campusCode": tag + "B", "name": tag + "B", "active": True,
        })["id"]
        r_a = check("admin", "POST", "/admin/rooms", 201, {
            "campusId": campus_a, "roomCode": "P01", "capacity": 20, "active": True, "equipment": "",
        })["id"]
        r_b = check("admin", "POST", "/admin/rooms", 201, {
            "campusId": campus_b, "roomCode": "P01", "capacity": 20, "active": True, "equipment": "",
        })["id"]

        check("admin", "POST", "/admin/holidays", 201, {
            "campusId": campus_a, "holidayDate": "2045-01-12", "title": "Nghỉ riêng A",
        })
        check("admin", "POST", "/admin/holidays", 201, {
            "campusId": None, "holidayDate": "2045-01-15", "title": "Nghỉ chung",
        })

        def new_class(suffix: str, teacher_id: int, room_id: int) -> int:
            return check("staff", "POST", "/staff/classes", 201, {
                "classCode": f"{tag}{suffix}", "teacherId": teacher_id, "courseId": course_id,
                "startDate": "2045-01-02", "roomId": room_id, "room": "LEGACY",
            })["id"]

        def book(class_id: int, day: str, hours: str, title: str) -> int:
            return check("staff", "POST", "/staff/schedules", 201, {
                "classId": class_id, "eventDate": day, "timeSlot": hours, "title": title,
            })["id"]

        cls_confirmed = new_class("C1", t1, r_a)
        cls_pending = new_class("P1", t2, r_b)
        cls_other = new_class("O1", t2, r_b)

        e1, _ = execute_stmt(
            conn, "INSERT INTO enrollments (student_id, class_id, status) VALUES (%s, %s, 'confirmed')",
            (student_id, cls_confirmed),
        )
        e2, _ = execute_stmt(
            conn, "INSERT INTO enrollments (student_id, class_id, status) VALUES (%s, %s, 'pending')",
            (student_id, cls_pending),
        )
        extra_enrollment_ids.extend([e1, e2])

        # Week 2045-01-02..2045-01-08 (Q1/2045)
        s_day = book(cls_confirmed, "2045-01-02", "08:00 - 09:30", "Buổi thường T1")
        s_sub = book(cls_confirmed, "2045-01-04", "08:00 - 09:30", "Buổi dạy thay T2")
        check("staff", "POST", f"/staff/schedules/{s_sub}/substitute", 200, {
            "teacherId": t2, "reason": private_reason,
        })
        s_cancel = book(cls_confirmed, "2045-01-06", "08:00 - 09:30", "Buổi hủy")
        check("staff", "POST", f"/staff/schedules/{s_cancel}/cancel", 200, {"reason": "Hủy QA"})
        s_makeup = check("staff", "POST", f"/staff/schedules/{s_cancel}/makeup", 201, {
            "eventDate": "2045-01-20", "timeSlot": "08:00 - 09:30", "reason": "Bù trong tháng 1",
        })["id"]
        t.created.add(("schedules", s_makeup))
        s_next_month = book(cls_pending, "2045-02-10", "10:00 - 11:30", "Buổi tháng 2")
        s_other_term = book(cls_other, "2045-04-05", "10:00 - 11:30", "Buổi Q2")

        # 1. Unauthenticated -> 401
        unauth = http_json(t.api, "GET", "/schedules/timetable?view=week&date=2045-01-02", None, None)
        t.assert_true(unauth["status"] == 401, "Unauthenticated timetable returns 401")

        # 2. Validation errors
        check("staff", "GET", "/schedules/timetable?view=year&date=2045-01-02", 400, None, "VALIDATION_ERROR")
        check("staff", "GET", "/schedules/timetable?fromDate=2045-01-02", 400, None, "VALIDATION_ERROR")
        check("staff", "GET", "/schedules/timetable?fromDate=2045-01-10&toDate=2045-01-02", 400, None, "VALIDATION_ERROR")
        check("staff", "GET", "/schedules/timetable?fromDate=2045-01-01&toDate=2047-01-01", 400, None, "VALIDATION_ERROR")

        # 3. Four views: day, week, month, term
        v_day = check("staff", "GET", "/schedules/timetable?view=day&date=2045-01-02", 200)
        t.assert_true(
            v_day["fromDate"] == "2045-01-02" and v_day["toDate"] == "2045-01-02"
            and [s["id"] for s in v_day["sessions"]] == [s_day],
            "Day view returns exact anchor date and sessions",
        )
        v_week = check("staff", "GET", "/schedules/timetable?view=week&date=2045-01-04", 200)
        t.assert_true(
            v_week["fromDate"] == "2045-01-02" and v_week["toDate"] == "2045-01-08"
            and {s["id"] for s in v_week["sessions"]} == {s_day, s_sub, s_cancel}
            and v_week["summary"]["totalSessions"] == 3
            and v_week["summary"]["activeSessions"] == 2
            and v_week["summary"]["substituteSessions"] == 1
            and v_week["summary"]["cancelledOrRescheduled"] == 1,
            "Week view computes ISO Mon-Sun bounds and exact summary counts",
        )
        v_month = check("admin", "GET", f"/schedules/timetable?view=month&date=2045-01-15&campusId={campus_a}", 200)
        t.assert_true(
            v_month["fromDate"] == "2045-01-01" and v_month["toDate"] == "2045-01-31"
            and {s["id"] for s in v_month["sessions"]} == {s_day, s_sub, s_cancel, s_makeup}
            and v_month["summary"]["makeupSessions"] == 1
            and {h["holidayDate"] for h in v_month["holidays"]} == {"2045-01-12", "2045-01-15"},
            "Month view with campusId includes makeup session and matching holidays",
        )
        v_month_b = check("admin", "GET", f"/schedules/timetable?view=month&date=2045-01-15&campusId={campus_b}", 200)
        t.assert_true(
            {h["holidayDate"] for h in v_month_b["holidays"]} == {"2045-01-15"},
            "Campus B sees global holiday only, not Campus A holiday",
        )
        v_term = check("staff", "GET", "/schedules/timetable?view=term&date=2045-02-01", 200)
        t.assert_true(
            v_term["fromDate"] == "2045-01-01" and v_term["toDate"] == "2045-03-31"
            and s_next_month in {s["id"] for s in v_term["sessions"]}
            and s_other_term not in {s["id"] for s in v_term["sessions"]},
            "Term view covers Q1 2045 and excludes Q2 session",
        )

        # 4. Filters: roomId, classId, teacherId, status
        v_active = check("staff", "GET", f"/schedules/timetable?view=month&date=2045-01-01&classId={cls_confirmed}&status=active", 200)
        t.assert_true(
            {s["id"] for s in v_active["sessions"]} == {s_day, s_sub, s_makeup},
            "status=active excludes cancelled session",
        )
        v_room = check("staff", "GET", f"/schedules/timetable?view=term&date=2045-01-01&roomId={r_b}", 200)
        t.assert_true(
            [s["id"] for s in v_room["sessions"]] == [s_next_month],
            "roomId filter scopes sessions to room B",
        )
        v_t2 = check("staff", "GET", f"/schedules/timetable?view=term&date=2045-01-01&teacherId={t2}", 200)
        t.assert_true(
            {s["id"] for s in v_t2["sessions"]} == {s_sub, s_next_month},
            "teacherId filter matches effective teacher (including substitute session)",
        )

        # 5. Teacher isolation & spoofing block
        check("tt_t1", "GET", f"/schedules/timetable?view=term&date=2045-01-01&teacherId={t2}", 403)
        t1_view = check("tt_t1", "GET", "/schedules/timetable?view=term&date=2045-01-01", 200)
        t1_ids = {s["id"] for s in t1_view["sessions"]}
        t.assert_true(
            t1_view["scope"] == "teacher"
            and s_day in t1_ids
            and s_makeup in t1_ids
            and s_sub not in t1_ids
            and s_next_month not in t1_ids
            and [x["id"] for x in t1_view["options"]["teachers"]] == [t1],
            "Teacher T1 sees own sessions only, excludes session handed off to T2",
        )
        t2_view = check("tt_t2", "GET", "/schedules/timetable?view=term&date=2045-01-01", 200)
        t.assert_true(
            {s["id"] for s in t2_view["sessions"]} == {s_sub, s_next_month},
            "Substitute teacher T2 sees assigned substitute session plus own class session",
        )

        # 6. Student auto-enrollment scoping & privacy
        stu_raw = http_json(t.api, "GET", "/schedules/timetable?view=term&date=2045-01-01", None, t.tokens["student"])
        stu_data = stu_raw["body"]["data"]
        stu_ids = {s["id"] for s in stu_data["sessions"]}
        stu_sub = next((s for s in stu_data["sessions"] if s["id"] == s_sub), None)
        t.assert_true(
            stu_raw["status"] == 200
            and stu_data["scope"] == "student"
            and stu_ids == {s_day, s_sub, s_cancel, s_makeup}
            and s_next_month not in stu_ids
            and s_other_term not in stu_ids
            and stu_sub is not None
            and stu_sub["isSubstitute"] is True
            and stu_sub["teacherName"] == t2_name
            and stu_sub["primaryTeacherName"] == t1_name
            and stu_data["options"]["teachers"] == []
            and private_reason not in json.dumps(stu_raw["body"], ensure_ascii=False),
            "Student receives only confirmed class sessions, sees substitute B replacing A, and never leaks private reason",
        )
    finally:
        for eid in extra_enrollment_ids:
            execute_stmt(conn, "DELETE FROM enrollments WHERE id = %s", (eid,))
        for uid in extra_user_ids:
            execute_stmt(conn, "DELETE FROM users WHERE id = %s", (uid,))
        t.cleanup()
    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
