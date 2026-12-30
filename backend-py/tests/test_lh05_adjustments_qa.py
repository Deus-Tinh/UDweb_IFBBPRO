from __future__ import annotations

import json
import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier

from qa_helpers import http_json
from schedule_qa import ScheduleQA

from app.core.auth import issue_access_token
from app.core.schedule_helpers import get_app_timezone
from app.db import execute_stmt, query_one, query_scalar


def main() -> int:
    t = ScheduleQA("test_lh05_adjustments_qa.py")
    check, conn = t.check, t.conn
    tag = "LH05-" + secrets.token_hex(4).upper()
    private_reason = f"PRIVATE-LEAVE-{tag}"

    extra_user_ids: list[int] = []
    extra_enrollment_ids: list[int] = []
    extra_attendance_ids: list[int] = []

    def make_teacher_with_user(suffix: str, active: int = 1) -> tuple[int, int, str, str]:
        name = f"GV {tag} {suffix}"
        email = f"{tag.lower()}-{suffix.lower()}@qa.local"
        uid, _ = execute_stmt(
            conn,
            """INSERT INTO users (email, password_hash, full_name, role, is_active, account_status, session_version)
               VALUES (%s, 'qa-hash', %s, 'teacher', %s, 'active', 1)""",
            (email, name, active),
        )
        extra_user_ids.append(uid)
        tid, _ = execute_stmt(
            conn,
            """INSERT INTO teachers (user_id, teacher_code, full_name, phone, email, specialization, is_active)
               VALUES (%s, %s, %s, '', %s, 'IELTS', %s)""",
            (uid, f"{tag}{suffix}", name, email, active),
        )
        t.created.add(("teachers", tid))
        user_row = query_one(conn, "SELECT id, email, role, session_version FROM users WHERE id = %s", (uid,))
        assert user_row
        return tid, uid, name, issue_access_token(user_row)

    def create_class(suffix: str, teacher_id: int, room_id: int, course_id: int) -> int:
        return check("staff", "POST", "/staff/classes", 201, {
            "classCode": f"{tag}{suffix}",
            "teacherId": teacher_id,
            "courseId": course_id,
            "startDate": "2043-01-05",
            "roomId": room_id,
            "room": "LEGACY",
        })["id"]

    def book(class_id: int, day: str, hours: str, title: str | None = None) -> int:
        return check("staff", "POST", "/staff/schedules", 201, {
            "classId": class_id, "eventDate": day, "timeSlot": hours, "title": title or tag,
        })["id"]

    try:
        t_a = t.teacher_id
        t_b, _, t_b_name, tok_b = make_teacher_with_user("B", active=1)
        t_c, _, _, tok_c = make_teacher_with_user("C", active=1)
        t_off, _, _, _ = make_teacher_with_user("X", active=0)
        t_p, _, t_p_name, tok_p = make_teacher_with_user("P", active=1)
        t.tokens["teacher_b"] = tok_b
        t.tokens["teacher_c"] = tok_c
        t.tokens["teacher_p"] = tok_p

        course_id, _ = execute_stmt(
            conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label, original_fee, promo_fee,
                thumbnail_url, required_equipment)
               VALUES (%s, 'IELTS', %s, 'QA', 'QA', 1000000, 900000, '/images/hero-campus.jpg', 'Loa')""",
            (tag, tag),
        )
        t.created.add(("courses", course_id))

        student_id = query_scalar(
            conn,
            "SELECT s.id FROM students s JOIN users u ON u.id = s.user_id WHERE u.role = 'student' AND u.is_active = 1 ORDER BY u.id LIMIT 1",
        )
        assert student_id

        campus_a = check("admin", "POST", "/admin/campuses", 201, {
            "campusCode": tag + "A", "name": tag + "A", "active": True,
        })["id"]
        campus_b = check("admin", "POST", "/admin/campuses", 201, {
            "campusCode": tag + "B", "name": tag + "B", "active": True,
        })["id"]
        execute_stmt(conn, "UPDATE campuses SET travel_minutes = 15 WHERE id = %s", (campus_a,))
        execute_stmt(conn, "UPDATE campuses SET travel_minutes = 30 WHERE id = %s", (campus_b,))

        r_a1 = check("admin", "POST", "/admin/rooms", 201, {
            "campusId": campus_a, "roomCode": "P01", "capacity": 20, "active": True, "equipment": "Loa, Máy chiếu",
        })["id"]
        r_a2 = check("admin", "POST", "/admin/rooms", 201, {
            "campusId": campus_a, "roomCode": "P02", "capacity": 20, "active": True, "equipment": "Loa",
        })["id"]
        r_a_noeq = check("admin", "POST", "/admin/rooms", 201, {
            "campusId": campus_a, "roomCode": "P03", "capacity": 20, "active": True, "equipment": "",
        })["id"]
        r_b1 = check("admin", "POST", "/admin/rooms", 201, {
            "campusId": campus_b, "roomCode": "P01", "capacity": 20, "active": True, "equipment": "Loa",
        })["id"]

        check("admin", "POST", "/admin/holidays", 201, {
            "campusId": campus_a, "holidayDate": "2043-01-20", "title": "Nghỉ QA " + tag,
        })
        check("admin", "POST", "/admin/room-closures", 201, {
            "roomId": r_a1, "startAt": "2043-01-21T08:00", "endAt": "2043-01-21T12:00", "reason": "Bảo trì QA",
        })

        cls_main = create_class("MAIN", t_a, r_a1, course_id)
        cls_other = create_class("OTH", t_c, r_a2, course_id)
        cls_stu = create_class("STU", t_c, r_b1, course_id)

        enr_main, _ = execute_stmt(
            conn, "INSERT INTO enrollments (student_id, class_id, status) VALUES (%s, %s, 'confirmed')",
            (student_id, cls_main),
        )
        enr_stu, _ = execute_stmt(
            conn, "INSERT INTO enrollments (student_id, class_id, status) VALUES (%s, %s, 'confirmed')",
            (student_id, cls_stu),
        )
        extra_enrollment_ids.extend([enr_main, enr_stu])

        s1 = book(cls_main, "2043-01-05", "08:00 - 09:30", "Buổi 1")
        s_blocker_room = book(cls_other, "2043-01-06", "08:00 - 09:30", "Chặn phòng")
        execute_stmt(conn, "UPDATE schedules SET room_id = %s WHERE id = %s", (r_a1, s_blocker_room))
        book(cls_other, "2043-01-07", "08:00 - 09:30", "Chặn GV C")
        book(cls_stu, "2043-01-08", "08:00 - 09:30", "Chặn HV")

        # 1. RBAC on all 5 /staff/schedules/... endpoints
        for role in ("teacher", "student"):
            check(role, "POST", f"/staff/schedules/{s1}/reschedule", 403, {
                "eventDate": "2043-01-12", "timeSlot": "08:00 - 09:30", "reason": "RBAC",
            })
            check(role, "POST", f"/staff/schedules/{s1}/substitute", 403, {
                "teacherId": t_b, "reason": "RBAC",
            })
            check(role, "POST", f"/staff/schedules/{s1}/cancel", 403, {"reason": "RBAC"})
            check(role, "POST", f"/staff/schedules/{s1}/makeup", 403, {
                "eventDate": "2043-01-12", "timeSlot": "08:00 - 09:30", "reason": "RBAC",
            })
            check(role, "GET", f"/staff/schedules/{s1}/history", 403)

        # 2. Reschedule validations & happy path
        check("staff", "POST", f"/staff/schedules/{s1}/reschedule", 409, {
            "eventDate": "2043-01-20", "timeSlot": "08:00 - 09:30", "reason": "Trùng ngày nghỉ",
        }, "HOLIDAY")
        check("staff", "POST", f"/staff/schedules/{s1}/reschedule", 409, {
            "eventDate": "2043-01-21", "timeSlot": "08:30 - 10:00", "reason": "Phòng bảo trì",
        }, "ROOM_CLOSED")
        check("staff", "POST", f"/staff/schedules/{s1}/reschedule", 409, {
            "eventDate": "2043-01-06", "timeSlot": "08:30 - 10:00", "reason": "Trùng phòng",
        }, "ROOM_CONFLICT")
        check("staff", "POST", f"/staff/schedules/{s1}/reschedule", 409, {
            "eventDate": "2043-01-07", "timeSlot": "08:30 - 10:00", "teacherId": t_c, "reason": "Trùng GV",
        }, "TEACHER_CONFLICT")
        check("staff", "POST", f"/staff/schedules/{s1}/reschedule", 409, {
            "eventDate": "2043-01-08", "timeSlot": "08:30 - 10:00", "reason": "Trùng HV",
        }, "STUDENT_CONFLICT")
        check("staff", "POST", f"/staff/schedules/{s1}/reschedule", 409, {
            "eventDate": "2043-01-12", "timeSlot": "08:00 - 09:30", "roomId": r_a_noeq, "reason": "Thiếu thiết bị",
        }, "EQUIPMENT_MISSING")

        # Locked & has attendance blocks
        s_lock = book(cls_main, "2043-01-09", "08:00 - 09:30", "Buổi khóa")
        execute_stmt(conn, "UPDATE schedules SET is_locked = 1 WHERE id = %s", (s_lock,))
        check("staff", "POST", f"/staff/schedules/{s_lock}/reschedule", 403, {
            "eventDate": "2043-01-19", "timeSlot": "08:00 - 09:30", "reason": "Thử dời khóa",
        }, "SESSION_LOCKED")
        check("staff", "POST", f"/staff/schedules/{s_lock}/cancel", 403, {"reason": "Thử hủy khóa"}, "SESSION_LOCKED")
        check("staff", "POST", f"/staff/schedules/{s_lock}/substitute", 403, {
            "teacherId": t_b, "reason": "Thử thay khóa",
        }, "SESSION_LOCKED")

        s_att = book(cls_main, "2043-01-10", "08:00 - 09:30", "Buổi đã điểm danh")
        att_id, _ = execute_stmt(
            conn,
            """INSERT INTO attendance (class_id, schedule_id, student_id, session_date, status, marked_by_role)
               VALUES (%s, %s, %s, '2043-01-10', 'present', 'teacher')""",
            (cls_main, s_att, student_id),
        )
        extra_attendance_ids.append(att_id)
        check("staff", "POST", f"/staff/schedules/{s_att}/reschedule", 409, {
            "eventDate": "2043-01-19", "timeSlot": "08:00 - 09:30", "reason": "Đã điểm danh",
        }, "SESSION_HAS_ATTENDANCE")
        check("staff", "POST", f"/staff/schedules/{s_att}/cancel", 409, {
            "reason": "Đã điểm danh",
        }, "SESSION_HAS_ATTENDANCE")

        # Concurrent double-reschedule
        s_race = book(cls_main, "2043-01-11", "08:00 - 09:30", "Đua dời buổi")
        barrier_r = Barrier(2)

        def send_reschedule(day: str):
            barrier_r.wait()
            return http_json(t.api, "POST", f"/staff/schedules/{s_race}/reschedule", {
                "eventDate": day, "timeSlot": "14:00 - 15:30", "reason": "Đua đồng thời",
            }, t.tokens["staff"])

        with ThreadPoolExecutor(max_workers=2) as pool:
            race_res = list(pool.map(send_reschedule, ("2043-01-24", "2043-01-25")))
        for r in race_res:
            if r["status"] == 201:
                t.created.add(("schedules", r["body"]["data"]["id"]))
                t.assert_true(query_scalar(conn,
                    "SELECT COUNT(*) FROM schedule_notifications WHERE schedule_id=%s AND teacher_id=%s",
                    (r["body"]["data"]["id"], r["body"]["data"]["teacherId"])) == 1,
                    "TB01: one teacher notification for concurrent rescheduling")
        t.assert_true(
            sorted(r["status"] for r in race_res) == [201, 409],
            "Concurrent double reschedule allows strictly one success",
        )

        # Reschedule happy path (same room, new date) & verify original rescheduled + makeup link + end_date
        execute_stmt(conn, "UPDATE schedules SET checkin_open = 1 WHERE id = %s", (s1,))
        r_s1 = check("staff", "POST", f"/staff/schedules/{s1}/reschedule", 201, {
            "eventDate": "2043-02-02", "timeSlot": "10:00 - 11:30", "reason": "Đổi lịch hợp lệ",
        })
        s1_new = r_s1["id"]
        t.created.add(("schedules", s1_new))
        orig_state = query_one(conn, "SELECT session_status, checkin_open FROM schedules WHERE id = %s", (s1,))
        linked = query_scalar(conn, "SELECT makeup_for_schedule_id FROM schedules WHERE id = %s", (s1_new,))
        t.assert_true(
            orig_state == {"session_status": "rescheduled", "checkin_open": 0} and linked == s1,
            "Reschedule marks original rescheduled, closes checkin, and links makeup_for_schedule_id",
        )
        check("staff", "POST", f"/staff/schedules/{s1}/reschedule", 409, {
            "eventDate": "2043-02-03", "timeSlot": "10:00 - 11:30", "reason": "Dời lại gốc cũ",
        }, "SESSION_NOT_MODIFIABLE")

        # Reschedule to different room and substitute teacher B
        r_s1_sub = check("admin", "POST", f"/staff/schedules/{s1_new}/reschedule", 201, {
            "eventDate": "2043-02-05", "timeSlot": "15:00 - 16:30", "roomId": r_b1, "teacherId": t_b,
            "reason": "Đổi phòng và GV B",
        })
        t.created.add(("schedules", r_s1_sub["id"]))
        t.assert_true(
            r_s1_sub["isSubstitute"] is True and r_s1_sub["teacherId"] == t_b,
            "Reschedule with different room & teacher assigns active substitute",
        )

        # 3. Substitute checks & conflict transfer (A freed, B charged)
        cls_b_other = create_class("BOTH", t_b, r_a2, course_id)
        cls_a_other = create_class("AOTH", t_a, r_a2, course_id)
        s_sub = book(cls_main, "2043-03-02", "09:00 - 10:30", "Buổi dạy thay")
        check("staff", "POST", f"/staff/schedules/{s_sub}/substitute", 409, {
            "teacherId": t_off, "reason": "GV nghỉ",
        }, "TEACHER_INACTIVE")
        check("staff", "POST", f"/staff/schedules/{s_sub}/substitute", 409, {
            "teacherId": t_a, "reason": "Trùng chính mình",
        }, "SAME_TEACHER_ASSIGNED")

        # Qualification & availability & daily/weekly & travel checks for t_b
        other_course, _ = execute_stmt(
            conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label, original_fee, promo_fee, thumbnail_url)
               VALUES (%s, 'TOEIC', %s, 'QA', 'QA', 1000000, 900000, '/images/hero-campus.jpg')""",
            (tag + "Q", tag + "Q"),
        )
        t.created.add(("courses", other_course))
        execute_stmt(conn, "INSERT INTO teacher_qualifications (teacher_id, course_id) VALUES (%s, %s)", (t_b, other_course))
        check("staff", "POST", f"/staff/schedules/{s_sub}/substitute", 409, {
            "teacherId": t_b, "reason": "Sai chuyên môn",
        }, "TEACHER_UNQUALIFIED")
        execute_stmt(conn, "DELETE FROM teacher_qualifications WHERE teacher_id = %s", (t_b,))

        # Legacy TBD session cannot be substituted or overlap a substitute teacher without resolving time
        s_tbd = book(cls_main, "2043-03-09", "09:00 - 10:30", "Buổi TBD")
        s_b_tbd = book(cls_b_other, "2043-03-02", "14:00 - 15:00", "Buổi TBD của B")
        execute_stmt(conn, "UPDATE schedules SET start_at = NULL, end_at = NULL, time_slot = 'TBD' WHERE id IN (%s, %s)", (s_tbd, s_b_tbd))
        check("staff", "POST", f"/staff/schedules/{s_sub}/substitute", 409, {
            "teacherId": t_b, "reason": "Vướng TBD cùng ngày của GV B",
        }, "SCHEDULE_TIME_UNRESOLVED")
        check("staff", "POST", f"/staff/schedules/{s_tbd}/substitute", 409, {
            "teacherId": t_b, "reason": "Chính nó TBD",
        }, "SCHEDULE_TIME_UNRESOLVED")
        execute_stmt(conn, "UPDATE schedules SET session_status = 'cancelled' WHERE id IN (%s, %s)", (s_tbd, s_b_tbd))

        # Travel time check for t_b
        s_b_travel = book(cls_b_other, "2043-03-02", "10:40 - 12:00", "Sát giờ cơ sở B")
        execute_stmt(conn, "UPDATE schedules SET room_id = %s WHERE id = %s", (r_b1, s_b_travel))
        check("staff", "POST", f"/staff/schedules/{s_sub}/substitute", 409, {
            "teacherId": t_b, "reason": "Không kịp di chuyển",
        }, "TEACHER_TRAVEL_TIME")
        execute_stmt(conn, "UPDATE schedules SET session_status = 'cancelled' WHERE id = %s", (s_b_travel,))

        # Weekly/daily limit check for t_b
        execute_stmt(conn, "UPDATE teachers SET max_daily_minutes = 60 WHERE id = %s", (t_b,))
        check("staff", "POST", f"/staff/schedules/{s_sub}/substitute", 409, {
            "teacherId": t_b, "reason": "Quá giờ ngày",
        }, "TEACHER_DAILY_LIMIT")
        execute_stmt(conn, "UPDATE teachers SET max_daily_minutes = 180 WHERE id = %s", (t_b,))

        # Availability check for t_b
        execute_stmt(
            conn,
            "INSERT INTO teacher_availability (teacher_id, day_of_week, start_time, end_time, availability_type) VALUES (%s, 1, '09:00', '10:00', 'unavailable')",
            (t_b,),
        )
        check("staff", "POST", f"/staff/schedules/{s_sub}/substitute", 409, {
            "teacherId": t_b, "reason": "Bận thứ Hai",
        }, "TEACHER_UNAVAILABLE")
        execute_stmt(conn, "DELETE FROM teacher_availability WHERE teacher_id = %s", (t_b,))

        # Happy substitute B -> check B blocked & daily charged, A freed!
        sub_res = check("staff", "POST", f"/staff/schedules/{s_sub}/substitute", 200, {
            "teacherId": t_b, "reason": "B dạy thay A",
        })
        t.assert_true(
            sub_res["isSubstitute"] is True and sub_res["assignmentRole"] == "substitute",
            "Assign substitute succeeds and marks substitute role",
        )
        check("staff", "POST", "/staff/schedules", 409, {
            "classId": cls_b_other, "eventDate": "2043-03-02", "timeSlot": "09:30 - 11:00", "title": "Trùng B",
        }, "TEACHER_CONFLICT")
        check("staff", "POST", "/staff/schedules", 409, {
            "classId": cls_b_other, "eventDate": "2043-03-02", "timeSlot": "14:00 - 16:00", "title": "Vượt 180p B",
        }, "TEACHER_DAILY_LIMIT")
        execute_stmt(conn, "UPDATE teachers SET max_daily_minutes = NULL WHERE id = %s", (t_b,))
        # Primary A is now free during 2043-03-02 09:00 - 10:30!
        s_a_free = book(cls_a_other, "2043-03-02", "09:00 - 10:30", "GV A được rảnh")
        execute_stmt(conn, "UPDATE schedules SET session_status = 'cancelled' WHERE id = %s", (s_a_free,))

        # Transition B -> C -> primary A keeps history and exactly 1 active row
        check("staff", "POST", f"/staff/schedules/{s_sub}/substitute", 200, {
            "teacherId": t_c, "reason": "Đổi sang GV C",
        })
        back_a = check("staff", "POST", f"/staff/schedules/{s_sub}/substitute", 200, {
            "teacherId": t_a, "reason": "Trả lại GV chính A",
        })
        active_cnt = query_scalar(
            conn, "SELECT COUNT(*) FROM session_assignments WHERE schedule_id = %s AND status = 'active'", (s_sub,)
        )
        total_cnt = query_scalar(
            conn, "SELECT COUNT(*) FROM session_assignments WHERE schedule_id = %s", (s_sub,)
        )
        t.assert_true(
            back_a["assignmentRole"] == "primary" and back_a["isSubstitute"] is False
            and active_cnt == 1 and total_cnt == 3,
            "Substitute transitions B -> C -> primary A keep 3 history rows with 1 active",
        )

        # 4. Rule #12: Teacher session-scoped permissions & Student privacy
        tz = get_app_timezone()
        now_dt = datetime.now(tz)
        win_start = (now_dt - timedelta(minutes=10)).strftime("%H:%M")
        win_end = (now_dt + timedelta(minutes=50)).strftime("%H:%M")
        if win_start < win_end:
            today_str = now_dt.strftime("%Y-%m-%d")
        else:
            today_str = (now_dt + timedelta(days=1)).strftime("%Y-%m-%d")
            win_start, win_end = "08:00", "09:30"
        cls_perm = create_class("PERM", t_p, r_a1, course_id)
        enr_perm, _ = execute_stmt(
            conn, "INSERT INTO enrollments (student_id, class_id, status) VALUES (%s, %s, 'confirmed')",
            (student_id, cls_perm),
        )
        extra_enrollment_ids.append(enr_perm)
        execute_stmt(
            conn, "INSERT INTO grades (enrollment_id, midterm_score, final_score, overall_score, result_label) VALUES (%s, 8.0, 9.0, 8.6, 'Đạt')",
            (enr_perm,),
        )
        p1 = book(cls_perm, today_str, f"{win_start} - {win_end}", "Buổi giao B")
        p2 = book(cls_perm, "2043-04-02", "18:00 - 19:30", "Buổi giữ P")
        check("staff", "POST", f"/staff/schedules/{p1}/substitute", 200, {
            "teacherId": t_b, "reason": private_reason,
        })

        # B sees cls_perm as substitute
        b_classes = check("teacher_b", "GET", "/teacher/classes", 200)["classes"]
        perm_row = next((c for c in b_classes if c["id"] == cls_perm), None)
        t.assert_true(
            perm_row is not None and perm_row.get("accessScope") == "substitute",
            "Substitute teacher B sees assigned class with accessScope=substitute",
        )
        # B detail hides P2, strips grades, omits private_reason
        b_detail_raw = http_json(t.api, "GET", f"/teacher/classes/{cls_perm}", None, tok_b)
        b_detail = b_detail_raw["body"]["data"]
        t.assert_true(
            b_detail_raw["status"] == 200
            and b_detail["accessScope"] == "substitute"
            and b_detail["canManageGrades"] is False
            and b_detail["canAddSchedules"] is False
            and [s["id"] for s in b_detail["schedules"]] == [p1]
            and all(st["overallScore"] is None and st["midtermScore"] is None for st in b_detail["students"])
            and private_reason not in json.dumps(b_detail_raw["body"], ensure_ascii=False),
            "Substitute teacher detail scopes sessions, hides grades, and omits private reason",
        )
        # B can toggle checkin & mark attendance on P1 (when inside window)
        if win_start < win_end and today_str == now_dt.strftime("%Y-%m-%d"):
            check("teacher_b", "PATCH", f"/teacher/schedules/{p1}/checkin-toggle", 200)
            check("teacher_b", "POST", f"/teacher/classes/{cls_perm}/attendance", 200, {
                "scheduleId": p1, "studentId": student_id, "status": "present",
            })
        # B blocked on P2, grades, and add schedule
        check("teacher_b", "PATCH", f"/teacher/schedules/{p2}/checkin-toggle", 403, None, "SESSION_ACCESS_DENIED")
        check("teacher_b", "POST", f"/teacher/classes/{cls_perm}/attendance", 403, {
            "scheduleId": p2, "studentId": student_id, "status": "present",
        }, "SESSION_ACCESS_DENIED")
        check("teacher_b", "POST", f"/teacher/classes/{cls_perm}/grades", 403, {
            "enrollmentId": enr_perm, "midtermScore": 5, "finalScore": 5,
        }, "CLASS_ACCESS_DENIED")
        check("teacher_b", "POST", f"/teacher/classes/{cls_perm}/schedules", 403, {
            "eventDate": "2043-04-05", "timeSlot": "18:00 - 19:30", "title": "B thêm lậu",
        }, "CLASS_ACCESS_DENIED")

        # Primary P blocked on substituted P1, allowed on grades
        check("teacher_p", "PATCH", f"/teacher/schedules/{p1}/checkin-toggle", 403, None, "SESSION_ACCESS_DENIED")
        check("teacher_p", "POST", f"/teacher/classes/{cls_perm}/attendance", 403, {
            "scheduleId": p1, "studentId": student_id, "status": "present",
        }, "SESSION_ACCESS_DENIED")
        check("teacher_p", "POST", f"/teacher/classes/{cls_perm}/grades", 200, {
            "enrollmentId": enr_perm, "midtermScore": 8.5, "finalScore": 9.5,
        })
        # Unrelated C blocked on cls_perm
        check("teacher_c", "GET", f"/teacher/classes/{cls_perm}", 403, None, "CLASS_ACCESS_DENIED")

        # Student dashboard shows B substituting P, omits private reason
        stu_raw = http_json(t.api, "GET", "/student/dashboard", None, t.tokens["student"])
        stu_schedules = stu_raw["body"]["data"]["schedules"]
        stu_p1 = next((s for s in stu_schedules if s["id"] == p1), None)
        t.assert_true(
            stu_raw["status"] == 200
            and stu_p1 is not None
            and stu_p1["isSubstitute"] is True
            and stu_p1["teacherName"] == t_b_name
            and stu_p1["primaryTeacherName"] == t_p_name
            and private_reason not in json.dumps(stu_raw["body"], ensure_ascii=False),
            "Student dashboard shows substitute teacher B replacing P without leaking private reason",
        )

        # 5. Rule #13: Cancel -> Makeup -> Double Makeup blocked -> Reschedule x2 -> History chain
        cls_chain = create_class("CHN", t_a, r_a1, course_id)
        m1 = book(cls_chain, "2043-05-04", "08:00 - 09:30", "Buổi gốc M1")
        check("staff", "POST", f"/staff/schedules/{m1}/substitute", 200, {
            "teacherId": t_b, "reason": "B tạm nhận M1",
        })
        execute_stmt(conn, "UPDATE schedules SET checkin_open = 1 WHERE id = %s", (m1,))
        check("staff", "POST", f"/staff/schedules/{m1}/cancel", 200, {"reason": "Cúp điện"})
        m1_row = query_one(conn, "SELECT session_status, checkin_open FROM schedules WHERE id = %s", (m1,))
        m1_sa_status = query_scalar(conn, "SELECT status FROM session_assignments WHERE schedule_id = %s ORDER BY id DESC LIMIT 1", (m1,))
        t.assert_true(
            m1_row == {"session_status": "cancelled", "checkin_open": 0} and m1_sa_status == "cancelled",
            "Cancel closes checkin and cancels active assignment on session",
        )

        m2 = check("staff", "POST", f"/staff/schedules/{m1}/makeup", 201, {
            "eventDate": "2043-05-11", "timeSlot": "08:00 - 09:30", "reason": "Học bù lần 1",
        })["id"]
        t.created.add(("schedules", m2))
        check("staff", "POST", f"/staff/schedules/{m1}/makeup", 409, {
            "eventDate": "2043-05-12", "timeSlot": "08:00 - 09:30", "reason": "Bù trùng",
        }, "MAKEUP_ALREADY_EXISTS")

        # Concurrent double makeup
        mc = book(cls_chain, "2043-05-05", "08:00 - 09:30", "Đua bù")
        check("staff", "POST", f"/staff/schedules/{mc}/cancel", 200, {"reason": "Hủy để đua bù"})
        barrier_m = Barrier(2)

        def send_makeup(day: str):
            barrier_m.wait()
            return http_json(t.api, "POST", f"/staff/schedules/{mc}/makeup", {
                "eventDate": day, "timeSlot": "10:00 - 11:30", "reason": "Đua bù",
            }, t.tokens["staff"])

        with ThreadPoolExecutor(max_workers=2) as pool:
            m_race = list(pool.map(send_makeup, ("2043-05-18", "2043-05-19")))
        for r in m_race:
            if r["status"] == 201:
                t.created.add(("schedules", r["body"]["data"]["id"]))
        t.assert_true(
            sorted(r["status"] for r in m_race) == [201, 409],
            "Concurrent double makeup allows strictly one success",
        )

        m3 = check("staff", "POST", f"/staff/schedules/{m2}/reschedule", 201, {
            "eventDate": "2043-05-25", "timeSlot": "08:00 - 09:30", "reason": "Dời bù lần 1",
        })["id"]
        t.created.add(("schedules", m3))
        m4 = check("staff", "POST", f"/staff/schedules/{m3}/reschedule", 201, {
            "eventDate": "2043-06-01", "timeSlot": "08:00 - 09:30", "reason": "Dời bù lần 2",
        })["id"]
        t.created.add(("schedules", m4))

        history = check("staff", "GET", f"/staff/schedules/{m4}/history", 200)
        chain_ids = [n["id"] for n in history["chain"]]
        end_date = str(query_scalar(conn, "SELECT end_date FROM classes WHERE id = %s", (cls_chain,)))
        t.assert_true(
            chain_ids == [m1, m2, m3, m4]
            and any(a["scheduleId"] == m1 and a["status"] == "cancelled" and a["reason"] == "B tạm nhận M1" for a in history["assignments"])
            and len(history["auditLogs"]) >= 4
            and end_date == "2043-06-01",
            "History returns ordered 4-node chain [M1, M2, M3, M4], assignment reasons, audit logs, and synced end_date",
        )
    finally:
        for aid in extra_attendance_ids:
            execute_stmt(conn, "DELETE FROM attendance WHERE id = %s", (aid,))
        for eid in extra_enrollment_ids:
            execute_stmt(conn, "DELETE FROM grades WHERE enrollment_id = %s", (eid,))
            execute_stmt(conn, "DELETE FROM enrollments WHERE id = %s", (eid,))
        # Clean class-linked attendance created by rule 12 test
        for target, tid in list(t.created):
            if target == "classes":
                execute_stmt(conn, "DELETE FROM attendance WHERE class_id = %s", (tid,))
        for uid in extra_user_ids:
            execute_stmt(conn, "DELETE FROM users WHERE id = %s", (uid,))
        t.cleanup()
    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
