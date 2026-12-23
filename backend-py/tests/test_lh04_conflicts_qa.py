from __future__ import annotations

import secrets
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from qa_helpers import http_json
from schedule_qa import ScheduleQA

from app.db import execute_stmt, query_scalar


def main() -> int:
    t = ScheduleQA("test_lh04_conflicts_qa.py")
    check, conn = t.check, t.conn
    tag = "LH04-" + secrets.token_hex(5).upper()
    post = "/staff/schedules"
    course = teacher = student = None
    monday = "2041-12-30"  # Same ISO week as 2042-01-01.
    enrollment_ids = []

    def new_class(suffix, teacher_id, room_id):
        return check("staff", "POST", "/staff/classes", 201, {
            "classCode": tag + suffix, "teacherId": teacher_id, "courseId": course,
            "startDate": "2041-01-01", "roomId": room_id, "room": "P.LEGACY",
        })["id"]

    def book(class_id, day, hours, code=None):
        return check("staff", "POST", post, 409 if code else 201, {
            "classId": class_id, "eventDate": day, "timeSlot": hours, "title": tag,
        }, code)

    def race(first, second, day, code):
        barrier = Barrier(2)

        def send(class_id):
            barrier.wait()
            return http_json(t.api, "POST", post, {
                "classId": class_id, "eventDate": day, "timeSlot": "08:00 - 09:00", "title": tag,
            }, t.tokens["staff"])

        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(send, (first, second)))
        for result in results:
            if result["status"] == 201:
                t.created.add(("schedules", result["body"]["data"]["id"]))
        t.assert_true(
            sorted(r["status"] for r in results) == [201, 409]
            and next(r["body"]["code"] for r in results if r["status"] == 409) == code,
            f"Only one concurrent booking succeeds in different rooms ({code})",
        )

    try:
        course, _ = execute_stmt(
            conn, """INSERT INTO courses
                     (course_code,language_group,title,summary,level_label,original_fee,promo_fee,thumbnail_url)
                     VALUES (%s,'IELTS',%s,'QA','QA',1000000,900000,'/images/hero-campus.jpg')""", (tag, tag),
        )
        t.created.add(("courses", course))
        teacher, _ = execute_stmt(
            conn, """INSERT INTO teachers (teacher_code,full_name,phone,email,specialization)
                     VALUES (%s,%s,'',%s,'QA')""", (tag, tag, tag+"@qa.local"),
        )
        t.created.add(("teachers", teacher))
        student, _ = execute_stmt(
            conn, "INSERT INTO students (student_code,full_name,phone) VALUES (%s,%s,'')", (tag, tag),
        )
        t.created.add(("students", student))
        rooms = []
        for suffix, minutes in (("A", 15), ("B", 30)):
            campus = check("admin", "POST", "/admin/campuses", 201, {
                "campusCode": tag+suffix, "name": tag+suffix, "active": True,
            })["id"]
            execute_stmt(conn, "UPDATE campuses SET travel_minutes=%s WHERE id=%s", (minutes, campus))
            for name in ("P01", "P02"):
                rooms.append(check("admin", "POST", "/admin/rooms", 201, {
                    "campusId": campus, "roomCode": name, "capacity": 18,
                    "active": True, "equipment": "Loa, Máy chiếu",
                })["id"])
        a = new_class("A", t.teacher_id, rooms[0])
        b = new_class("B", t.teacher_id, rooms[2])
        c = new_class("C", teacher, rooms[3])
        d = new_class("D", teacher, rooms[0])
        legacy = book(new_class("L1", teacher, None), "2041-03-04", "08:00 - 09:00")["id"]
        other_legacy = new_class("L2", t.teacher_id, None)
        execute_stmt(conn, "UPDATE schedules SET start_at=NULL, end_at=NULL WHERE id=%s", (legacy,))
        book(other_legacy, "2041-03-04", "08:30 - 09:30", "ROOM_CONFLICT")
        execute_stmt(conn, "UPDATE schedules SET time_slot='TBD' WHERE id=%s", (legacy,))
        book(other_legacy, "2041-03-04", "10:00 - 11:00", "SCHEDULE_TIME_UNRESOLVED")
        book(d, "2041-03-04", "11:00 - 12:00", "SCHEDULE_TIME_UNRESOLVED")
        # An unreadable time should not block unrelated rooms and teachers.
        book(a, "2041-03-04", "08:30 - 09:30")
        execute_stmt(conn, "UPDATE teachers SET max_weekly_minutes=600 WHERE id=%s", (teacher,))
        book(d, "2041-03-05", "11:00 - 12:00", "SCHEDULE_TIME_UNRESOLVED")
        execute_stmt(conn, "UPDATE teachers SET max_weekly_minutes=NULL WHERE id=%s", (teacher,))
        book(new_class("N", None, rooms[0]), "2041-03-05", "08:00 - 09:00", "CLASS_NOT_READY")
        day = "2041-03-11"
        initial = book(a, day, "09:00 - 10:00")["id"]
        execute_stmt(conn, "UPDATE schedules SET is_locked=1 WHERE id=%s", (initial,))
        check("teacher", "POST", f"/teacher/classes/{a}/schedules", 409, {
            "eventDate": day, "timeSlot": "09:59 - 10:30", "title": tag,
        }, "CLASS_CONFLICT")
        book(d, day, "08:30 - 09:01", "ROOM_CONFLICT")
        book(b, day, "08:30 - 10:30", "TEACHER_CONFLICT")
        book(b, day, "08:00 - 08:31", "TEACHER_TRAVEL_TIME")
        book(b, day, "10:29 - 11:00", "TEACHER_TRAVEL_TIME")
        book(b, day, "10:30 - 11:00")
        book(a, "2041-03-12", "23:00 - 23:50")
        book(b, "2041-03-13", "00:19 - 01:00", "TEACHER_TRAVEL_TIME")
        book(a, "2041-03-12", "23:50 - 23:59")
        for cls, state in ((a, "confirmed"), (c, "pending")):
            enrollment, _ = execute_stmt(
                conn, "INSERT INTO enrollments (student_id,class_id,status) VALUES (%s,%s,%s)",
                (student, cls, state),
            )
            enrollment_ids.append(enrollment)
        decision = f"/staff/enrollments/{enrollment}/decision"
        for hours, conflict, state in (
            ("09:00 - 09:30", "STUDENT_CONFLICT", "cancelled"),
            ("10:01 - 10:30", "STUDENT_TRAVEL_TIME", "rescheduled"),
        ):
            pending_session = book(c, day, hours)["id"]
            check("staff", "POST", decision, 409, {"decision": "confirmed"}, conflict)
            if conflict == "STUDENT_CONFLICT":
                execute_stmt(conn, """UPDATE schedules SET start_at=NULL, end_at=NULL, time_slot='TBD'
                                      WHERE id=%s""", (pending_session,))
                check("staff", "POST", decision, 409, {"decision": "confirmed"}, "SCHEDULE_TIME_UNRESOLVED")
            execute_stmt(conn, "UPDATE schedules SET session_status=%s WHERE id=%s", (state, pending_session))
        t.assert_true(
            query_scalar(conn, "SELECT status FROM enrollments WHERE id=%s", (enrollment,)) == "pending"
            and not query_scalar(conn, "SELECT COUNT(*) FROM tuition_invoices WHERE enrollment_id=%s", (enrollment,)),
            "Conflicting approval leaves enrollment pending without invoices",
        )
        book(c, day, "10:30 - 11:00")
        check("staff", "POST", decision, 200, {"decision": "confirmed"})
        book(c, day, "09:00 - 09:30", "STUDENT_CONFLICT")
        book(c, day, "08:15 - 08:45", "STUDENT_TRAVEL_TIME")
        book(c, day, "08:00 - 08:30")
        race(a, b, "2041-05-01", "TEACHER_CONFLICT")
        race(a, c, "2041-05-02", "STUDENT_CONFLICT")
        for state in ("completed", "rescheduled", "cancelled"):
            sid = book(d, "2041-06-01", "10:00 - 11:00")["id"]
            execute_stmt(conn, "UPDATE schedules SET session_status=%s WHERE id=%s", (state, sid))
        book(d, "2041-06-01", "10:00 - 11:00")

        execute_stmt(conn, "UPDATE courses SET required_equipment='LOA, Bảng' WHERE id=%s", (course,))
        book(d, monday, "09:00 - 10:00", "EQUIPMENT_MISSING")
        book(new_class("L3", teacher, None), monday, "09:00 - 10:00", "EQUIPMENT_MISSING")
        execute_stmt(conn, "UPDATE courses SET required_equipment=' LOA, máy CHIẾU ' WHERE id=%s", (course,))
        execute_stmt(conn, "INSERT INTO teacher_qualifications (teacher_id,course_id) VALUES (%s,1)", (teacher,))
        book(d, monday, "09:00 - 10:00", "TEACHER_UNQUALIFIED")
        execute_stmt(conn, "INSERT INTO teacher_qualifications (teacher_id,course_id) VALUES (%s,%s)", (teacher, course))
        execute_stmt(
            conn, """INSERT INTO teacher_availability
                     (teacher_id, day_of_week, start_time, end_time, availability_type) VALUES
                     (%s,1,'08:00','12:00','available'),(%s,1,'10:00','11:00','unavailable')""",
            (teacher, teacher),
        )
        book(d, monday, "07:59 - 08:15", "TEACHER_UNAVAILABLE")
        book(d, monday, "09:00 - 10:01", "TEACHER_UNAVAILABLE")
        book(d, "2041-12-31", "08:00 - 09:00", "TEACHER_UNAVAILABLE")
        book(d, monday, "09:00 - 10:00")
        execute_stmt(conn, "DELETE FROM teacher_availability WHERE teacher_id=%s", (teacher,))
        execute_stmt(conn, "UPDATE teachers SET max_daily_minutes=90, max_weekly_minutes=120 WHERE id=%s", (teacher,))
        book(d, monday, "10:00 - 10:31", "TEACHER_DAILY_LIMIT")
        book(d, monday, "10:00 - 10:30")
        book(d, "2042-01-01", "10:00 - 10:31", "TEACHER_WEEKLY_LIMIT")
        book(d, "2042-01-01", "10:00 - 10:30")
        book(d, "2042-01-06", "09:00 - 10:00")

        target = new_class("AUTO", teacher, rooms[1])
        slot = check("admin", "POST", "/admin/time-slots", 201, {
            "campusId": query_scalar(conn, "SELECT campus_id FROM rooms WHERE id=%s", (rooms[1],)),
            "slotCode": tag, "startTime": "09:00", "endTime": "10:30", "active": True,
        })["id"]
        spec = {"classId": target, "timeSlotId": slot, "startDate": "2042-01-13",
                "sessionCount": 3, "durationMinutes": 60, "weekdays": [1, 3, 5]}
        preview = "/staff/schedules/preview"
        check("staff", "POST", preview, 409, spec, "TEACHER_WEEKLY_LIMIT")
        execute_stmt(conn, "UPDATE teachers SET max_weekly_minutes=NULL WHERE id=%s", (teacher,))
        plan = check("staff", "POST", preview, 200, spec)
        dates = [s["eventDate"] for s in plan["sessions"]]
        book(d, dates[-1], "09:30 - 10:00")
        check("staff", "POST", preview, 409, spec, "TEACHER_CONFLICT")
        check("staff", "POST", "/staff/schedules/generate", 409, {
            **spec, "expectedDates": dates, "expectedTimeSlot": plan["timeSlot"],
        }, "TEACHER_CONFLICT")
        t.assert_true(
            not query_scalar(conn, "SELECT COUNT(*) FROM schedules WHERE class_id=%s", (target,)),
            "The final session conflicts, so the entire generated batch is rejected",
        )
    finally:
        for enrollment in enrollment_ids:
            execute_stmt(conn, "DELETE FROM tuition_invoices WHERE enrollment_id=%s", (enrollment,))
            execute_stmt(conn, "DELETE FROM audit_logs WHERE target_table='enrollments' AND target_id=%s", (enrollment,))
            execute_stmt(conn, "DELETE FROM enrollments WHERE id=%s", (enrollment,))
        t.cleanup()
    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
