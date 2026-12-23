from __future__ import annotations

import json
import secrets
from unittest.mock import patch

from qa_helpers import parallel_post
from schedule_qa import ScheduleQA

from app.core.schedule_approval import review_schedule
from app.db import execute_stmt, query_all, query_one, query_scalar


def main() -> int:
    t = ScheduleQA("test_lh07_approval_qa.py")
    check, conn = t.check, t.conn
    tag = "LH07-" + secrets.token_hex(4).upper()
    private = f"INTERNAL-{tag}"
    class_id = enrollment = None
    try:
        campus = check("admin", "POST", "/admin/campuses", 201, {
            "campusCode": tag, "name": tag, "active": True,
        })["id"]
        room = check("admin", "POST", "/admin/rooms", 201, {
            "campusId": campus, "roomCode": "R07", "capacity": 30, "active": True,
        })["id"]
        slot = check("admin", "POST", "/admin/time-slots", 201, {
            "campusId": campus, "slotCode": tag, "startTime": "08:00", "endTime": "10:00", "active": True,
        })["id"]
        cls = {"classCode": tag, "courseId": 1, "teacherId": t.teacher_id,
               "roomId": room, "startDate": "2046-03-01"}
        class_id = check("staff", "POST", "/staff/classes", 201, cls)["id"]
        other = check("staff", "POST", "/staff/classes", 201, {**cls, "classCode": tag + "B"})["id"]
        student = query_scalar(conn, """SELECT s.id FROM students s JOIN users u ON u.id = s.user_id
                                       WHERE u.role='student' AND u.is_active=1 ORDER BY u.id LIMIT 1""")
        enrollment, _ = execute_stmt(
            conn, "INSERT INTO enrollments (student_id, class_id, status) VALUES (%s, %s, 'confirmed')",
            (student, class_id),
        )
        reviews = "/staff/schedule-versions"
        path = f"/staff/classes/{class_id}/schedule-versions"
        single = "/staff/schedules/drafts"
        spec = {"classId": class_id, "timeSlotId": slot, "startDate": "2046-03-02",
                "weekdays": [1, 2, 3, 4, 5, 6, 7], "sessionCount": 3, "durationMinutes": 90}
        lesson = {"classId": class_id, "eventDate": "2046-03-06", "timeSlot": "08:00 - 09:30", "title": tag}

        def submit(action, version, status=200, code=None, **fields):
            return check("staff", "POST", path, status, {
                "action": action, "expectedVersion": version, "reason": private, **fields,
            }, code)

        def assert_views(count):
            for role in ("teacher", "student"):
                timetable = check(role, "GET", f"/schedules/timetable?view=month&date=2046-03-02&classId={class_id}", 200)
                detail = check(role, "GET", f"/teacher/classes/{class_id}" if role == "teacher"
                               else "/student/dashboard", 200)
                rows = [s for s in detail["schedules"] if s["classId"] == class_id]
                t.assert_true(
                    len(timetable["sessions"]) == len(rows) == count
                    and private not in json.dumps([timetable, detail]),
                    f"{role}: only {count} published lessons, no review notes",
                )

        for role, status in (("anon", 401), ("teacher", 403), ("student", 403)):
            check(role, "GET", reviews, status)
            check(role, "GET", path, status)
            check(role, "POST", path, status, {"action": "approve"})
            check(role, "POST", single, status, lesson)
        submit("approve", 1, 404, "VERSION_NOT_FOUND")
        plan = check("staff", "POST", "/staff/schedules/preview", 200, spec)
        draft = check("staff", "POST", "/staff/schedules/generate", 201, {
            **spec, "expectedDates": [s["eventDate"] for s in plan["sessions"]],
            "expectedTimeSlot": plan["timeSlot"],
        })
        t.assert_true(draft["version"] == 1 and draft["status"] == "draft"
                      and query_scalar(conn, "SELECT end_date FROM classes WHERE id=%s", (class_id,)) is None,
                      "Generating a draft does not set the actual end date")
        check("staff", "POST", single, 409, lesson, "REVIEW_PENDING")
        check("staff", "POST", "/staff/schedules", 409, lesson, "REVIEW_PENDING")
        check("teacher", "POST", f"/teacher/classes/{class_id}/schedules", 409, lesson, "REVIEW_PENDING")
        submit("publish", 1, 409, "INVALID_REVIEW_STATE")
        submit("approve", 1, 400, "VALIDATION_ERROR", reason="   ")
        submit("edit", 1, 400, "VALIDATION_ERROR", lessonNumber=4, **lesson)
        submit("edit", 1, 409, "CLASS_CONFLICT", **{**lesson, "lessonNumber": 3, "eventDate": "2046-03-02"})
        history = check("admin", "GET", path, 200)["versions"]
        t.assert_true(len(history) == 1 and history[0]["snapshot"]["sessions"][-1]["eventDate"] == "2046-03-04",
                      "Invalid edits do not append or modify a version")
        submit("approve", 1)
        submit("edit", 2, lessonNumber=3, **lesson)
        submit("publish", 3, 409, "INVALID_REVIEW_STATE")
        submit("approve", 2, 409, "VERSION_CHANGED")
        holiday = check("admin", "POST", "/admin/holidays", 201, {
            "campusId": campus, "title": tag, "holidayDate": lesson["eventDate"],
        })["id"]
        submit("approve", 3, 409, "HOLIDAY")
        check("admin", "DELETE", f"/admin/holidays/{holiday}", 200)
        race = parallel_post(t.api, path, {"action": "approve", "expectedVersion": 3, "reason": private}, t.tokens["staff"])
        t.assert_true(sorted(r["status"] for r in race) == [200, 409], "Only one reviewer approves version 3")
        assert_views(0)
        check("admin", "PATCH", f"/admin/time-slots/{slot}", 200, {
            "campusId": campus, "slotCode": tag, "startTime": "08:00", "endTime": "09:00", "active": True,
        })
        submit("publish", 4, 409, "TIME_SLOT_UNAVAILABLE")
        check("admin", "PATCH", f"/admin/time-slots/{slot}", 200, {
            "campusId": campus, "slotCode": tag, "startTime": "08:00", "endTime": "10:00", "active": True,
        })
        closure = check("admin", "POST", "/admin/room-closures", 201, {
            "roomId": room, "startAt": "2046-03-06T09:00", "endAt": "2046-03-06T11:00", "reason": tag,
        })["id"]
        submit("publish", 4, 409, "ROOM_CLOSED")
        check("admin", "DELETE", f"/admin/room-closures/{closure}", 200)
        check("admin", "PATCH", f"/admin/campuses/{campus}/study-days", 200, {"studyDays": [1]})
        submit("publish", 4, 409, "NON_STUDY_DAY")
        check("admin", "PATCH", f"/admin/campuses/{campus}/study-days", 200, {"studyDays": list(range(1, 8))})
        collision = check("staff", "POST", "/staff/schedules", 201, {**lesson, "classId": other})["id"]
        submit("publish", 4, 409, "ROOM_CONFLICT")
        check("staff", "POST", f"/staff/schedules/{collision}/cancel", 200, {"reason": tag})
        actor = query_one(conn, "SELECT id, full_name AS fullName, role FROM users WHERE role='staff' LIMIT 1")
        publish = {"action": "publish", "expectedVersion": 4, "reason": private}
        with patch("app.core.schedule_approval.record_audit_log_strict", side_effect=RuntimeError("QA audit")):
            try:
                review_schedule(conn, actor, class_id, publish)
            except RuntimeError as exc:
                assert str(exc) == "QA audit"
            else:
                raise AssertionError("Missing strict audit")
        t.assert_true(not query_scalar(conn, "SELECT COUNT(*) FROM schedules WHERE class_id=%s", (class_id,))
                      and query_scalar(conn, "SELECT end_date FROM classes WHERE id=%s", (class_id,)) is None,
                      "Conflict or audit failure rolls back every lesson and the class dates")
        race = parallel_post(t.api, path, publish, t.tokens["staff"])
        t.assert_true(sorted(r["status"] for r in race) == [200, 409], "Two concurrent publications insert once")
        submit("publish", 5, 409, "INVALID_REVIEW_STATE")
        sessions = query_all(conn, "SELECT id,title FROM schedules WHERE class_id=%s ORDER BY event_date", (class_id,))
        t.assert_true(len(sessions) == 3 and sessions[-1]["title"] == tag and
                      str(query_scalar(conn, "SELECT end_date FROM classes WHERE id=%s", (class_id,))) == "2046-03-06",
                      "Publication uses edited dates and recomputes the class end date")
        history = check("staff", "GET", path, 200)["versions"]
        t.assert_true([v["status"] for v in history] == ["published", "approved", "draft", "approved", "draft"]
                      and history[-1]["snapshot"]["sessions"][-1]["eventDate"] == "2046-03-04"
                      and history[1]["reason"] == private and history[1]["actorName"] and history[1]["createdAt"]
                      and history[0]["snapshot"]["sessions"][-1]["scheduleId"] == sessions[-1]["id"],
                      "History retains original draft, approver, reason, timestamps and published IDs")
        assert_views(3)

        sid = sessions[0]["id"]
        session = f"/staff/schedules/{sid}"
        lock = session + "/lock"
        payload = {"locked": True, "reason": private}
        for role in ("teacher", "student"):
            check(role, "PATCH", lock, 403, payload)
        check("staff", "PATCH", lock, 400, {"locked": "true", "reason": tag}, "VALIDATION_ERROR")
        execute_stmt(conn, "UPDATE schedules SET checkin_open=1 WHERE id=%s", (sid,))
        check("staff", "PATCH", lock, 200, payload)
        check("teacher", "PATCH", f"/teacher/schedules/{sid}/checkin-toggle", 403, {}, "SESSION_LOCKED")
        check("teacher", "POST", f"/teacher/classes/{class_id}/attendance", 403, {
            "studentId": student, "scheduleId": sid, "status": "present",
        }, "SESSION_LOCKED")
        check("staff", "PATCH", lock, 409, payload, "LOCK_STATE_CHANGED")
        check("staff", "POST", session + "/cancel", 403, {"reason": tag}, "SESSION_LOCKED")
        check("staff", "POST", session + "/reschedule", 403, {**lesson, "reason": tag}, "SESSION_LOCKED")
        check("staff", "POST", session + "/substitute", 403, {"teacherId": 1, "reason": tag}, "SESSION_LOCKED")
        check("staff", "PATCH", lock, 403, {**payload, "locked": False}, "FORBIDDEN")
        check("admin", "PATCH", lock, 400, {"locked": False, "reason": ""}, "VALIDATION_ERROR")
        t.assert_true(query_one(conn, "SELECT checkin_open, is_locked FROM schedules WHERE id=%s", (sid,))
                      == {"checkin_open": 0, "is_locked": 1}, "Lock closes check-in and survives invalid unlock")
        check("admin", "PATCH", lock, 200, {"locked": False, "reason": private})
        logs = check("staff", "GET", session + "/history", 200)["auditLogs"]
        t.assert_true([log["action"] for log in logs[-2:]] == ["LOCK_SESSION", "UNLOCK_SESSION"]
                      and logs[-1]["actorRole"] == "admin" and private in logs[-1]["detail"],
                      "Audit contains lock and unlock with the administrator and reason")
        single_lesson = {**lesson, "eventDate": "2046-03-08"}
        check("staff", "POST", single, 201, single_lesson)
        submit("discard", 6)
        submit("publish", 7, 409, "INVALID_REVIEW_STATE")
        check("staff", "POST", single, 201, single_lesson)
        submit("approve", 8)
        submit("publish", 9)
        assert_views(4)
        latest = check("staff", "GET", reviews, 200)["reviews"]
        t.assert_true(any(v["classId"] == class_id and v["version"] == 10 and v["status"] == "published"
                          for v in latest), "Review list includes the latest version per class")
        legacy = check("staff", "POST", "/staff/classes", 201, {
            **cls, "classCode": tag + "L", "roomId": None, "room": "Old",
        })["id"]
        check("staff", "POST", single, 201, {**lesson, "classId": legacy, "eventDate": "2046-03-10"})
        check("admin", "POST", "/admin/holidays", 201, {
            "campusId": None, "title": tag, "holidayDate": "2046-03-10",
        })
        check("staff", "POST", f"/staff/classes/{legacy}/schedule-versions", 409,
              {"action": "approve", "expectedVersion": 1, "reason": tag}, "HOLIDAY")
    finally:
        if enrollment:
            execute_stmt(conn, "DELETE FROM enrollments WHERE id=%s", (enrollment,))
        if class_id:
            execute_stmt(conn, """DELETE a FROM audit_logs a JOIN schedules s
                                   ON a.target_table='schedules' AND a.target_id=s.id
                                   WHERE s.class_id=%s""", (class_id,))
            execute_stmt(conn, "DELETE FROM schedules WHERE class_id=%s", (class_id,))
        t.cleanup()
    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
