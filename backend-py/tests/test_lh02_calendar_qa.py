from __future__ import annotations

import secrets

from qa_helpers import parallel_post
from schedule_qa import ScheduleQA

from app.db import execute_stmt, query_one, query_scalar


def main() -> int:
    t = ScheduleQA("test_lh02_calendar_qa.py")
    check, conn = t.check, t.conn
    tag = "LH02-" + secrets.token_hex(5).upper()
    slots, holidays = "/admin/time-slots", "/admin/holidays"
    monday = "2040-05-07"

    def create_class(suffix: str, campus_id: int | None) -> int:
        data = {"courseId": 1, "teacherId": t.teacher_id, "classCode": tag + suffix, "startDate": monday}
        if campus_id:
            room = {"campusId": campus_id, "roomCode": "P01", "capacity": 18, "active": True}
            data["roomId"] = check("admin", "POST", "/admin/rooms", 201, room)["id"]
        return check("staff", "POST", "/staff/classes", 201, data)["id"]

    try:
        check("anon", "GET", "/staff/calendar", 401)
        for role in ("student", "teacher"):
            check(role, "GET", "/staff/calendar", 403)
        campus = {"campusCode": tag, "name": "Cơ sở 1", "active": True}
        first = check("admin", "POST", "/admin/campuses", 201, campus)["id"]
        second = check("admin", "POST", "/admin/campuses", 201, {**campus, "campusCode": tag + "2"})["id"]
        days = f"/admin/campuses/{first}/study-days"
        check("staff", "PATCH", days, 403, {"studyDays": [1]})
        for invalid in ([], [1, 1], [True], [0], [8], ["1"]):
            check("admin", "PATCH", days, 400, {"studyDays": invalid})
        check("admin", "PATCH", days, 200, {"studyDays": [7, 1]})

        slot = {"campusId": first, "slotCode": tag, "startTime": "07:30", "endTime": "09:00", "active": True}
        check("staff", "POST", slots, 403, slot)
        for bad in ("24:00", "7:00", "08:60", "09:00", "10:00"):
            check("admin", "POST", slots, 400, {**slot, "startTime": bad})
        slot_id = check("admin", "POST", slots, 201, slot)["id"]
        slot_path = f"{slots}/{slot_id}"
        check("admin", "POST", slots, 409, {**slot, "campusId": second}, "DUPLICATE_OR_CONSTRAINT")
        check("admin", "POST", slots, 409, {**slot, "slotCode": tag + "A"}, "TIME_SLOT_CONFLICT")
        check("admin", "PATCH", slot_path, 400, {**slot, "campusId": second})
        check("admin", "PATCH", slot_path, 400, {**slot, "slotCode": tag + "A"})
        other = {**slot, "slotCode": tag + "B", "active": False}
        other_id = check("admin", "POST", slots, 201, other)["id"]
        check("admin", "PATCH", f"{slots}/{other_id}", 409, {**other, "active": True}, "TIME_SLOT_CONFLICT")
        check("admin", "PATCH", f"{slots}/{other_id}", 200, {**other, "active": True, "startTime": "08:00"})

        cls = create_class("A", first)
        other_cls = create_class("B", second)
        legacy = create_class("C", None)
        overview = check("staff", "GET", "/staff/overview", 200)
        by_id = {row["id"]: row["campusId"] for row in overview["classes"]}
        t.assert_true(by_id[cls] == first and by_id[legacy] is None, "Overview reports room campus or null")
        booking = {"classId": cls, "eventDate": monday, "timeSlot": "07:30 - 09:00", "title": tag}
        staff_path, teacher_path = "/staff/schedules", f"/teacher/classes/{cls}/schedules"
        check("staff", "POST", staff_path, 409, {**booking, "eventDate": "2040-05-08"}, "NON_STUDY_DAY")
        confirmed = check("teacher", "POST", teacher_path, 201, booking)["id"]
        execute_stmt(conn, "UPDATE schedules SET is_locked = 1 WHERE id = %s", (confirmed,))
        check("admin", "PATCH", slot_path, 200, {**slot, "active": False})
        custom = check("staff", "POST", staff_path, 201, {**booking, "eventDate": "2040-05-13"})["id"]
        t.assert_true(
            query_scalar(conn, "SELECT time_slot_id FROM schedules WHERE id = %s", (custom,)) is None,
            "Sunday allowed, inactive slot not linked",
        )
        check("admin", "PATCH", slot_path, 200, {**slot, "endTime": "09:15"})
        # The three classes use one teacher. Keep the same holiday date but distinct intervals.
        alt = check("staff", "POST", staff_path, 201,
                    {**booking, "classId": other_cls, "timeSlot": "09:00 - 10:30"})["id"]
        old = check("staff", "POST", staff_path, 201,
                    {**booking, "classId": legacy, "timeSlot": "10:30 - 12:00"})["id"]
        execute_stmt(conn, "UPDATE schedules SET session_status = 'ongoing' WHERE id = %s", (alt,))
        for state in ("cancelled", "rescheduled", "completed"):
            excluded = check("staff", "POST", staff_path, 201, {**booking, "timeSlot": "13:00 - 15:00"})["id"]
            execute_stmt(conn, "UPDATE schedules SET session_status = %s WHERE id = %s", (state, excluded))

        holiday = {"campusId": first, "holidayDate": monday, "title": "Nghỉ lễ"}
        check("staff", "POST", holidays, 403, holiday)
        check("admin", "POST", holidays, 400, {**holiday, "holidayDate": "2040-02-30"})
        check("admin", "POST", holidays, 400, {**holiday, "title": " "})
        check("admin", "POST", holidays, 400, {"title": "Test", "holidayDate": monday})
        local_id = check("admin", "POST", holidays, 201, holiday)["id"]
        check("admin", "POST", holidays, 409, holiday)
        check("teacher", "POST", teacher_path, 409, booking, "HOLIDAY")
        check("staff", "POST", staff_path, 409, booking, "HOLIDAY")
        other_booking = {**booking, "classId": other_cls, "timeSlot": "15:00 - 16:00"}
        unaffected = check("staff", "POST", staff_path, 201, other_booking)["id"]

        global_holiday = {**holiday, "campusId": None}
        race = parallel_post(t.api, holidays, global_holiday, t.tokens["admin"])
        t.assert_true(sorted(r["status"] for r in race) == [201, 409], "Concurrent global holidays are unique")
        global_id = next(r["body"]["data"]["id"] for r in race if r["status"] == 201)
        t.created.add(("holidays", global_id))
        global_path = f"{holidays}/{global_id}"
        check("staff", "POST", staff_path, 409, {**booking, "classId": legacy}, "HOLIDAY")
        check("staff", "POST", staff_path, 409, other_booking, "HOLIDAY")
        check("admin", "PATCH", global_path, 409, holiday)
        calendar = check("staff", "GET", "/staff/calendar", 200)
        campuses = {c["id"]: c for c in calendar["campuses"]}
        t.assert_true(
            campuses[first]["studyDays"] == [1, 7] and campuses[second]["studyDays"] == list(range(1, 8))
            and {**slot, "id": slot_id, "endTime": "09:15"} in calendar["timeSlots"],
            "Calendar returns ISO weekdays and HH:mm slot times",
        )
        impacts = {h["id"]: h["affectedSessions"] for h in calendar["holidays"]}
        t.assert_true(
            impacts[local_id] == [{"id": confirmed, "classCode": tag + "A", "title": tag,
                                   "timeSlot": "07:30 - 09:00", "location": "P01 - Cơ sở 1",
                                   "isLocked": True}]
            and {s["id"] for s in impacts[global_id]} == {confirmed, old, alt, unaffected},
            "Impacts respect campus by room ID, include locked and ongoing sessions, exclude inactive sessions",
        )
        t.assert_true(
            query_one(conn, "SELECT time_slot_id, time_slot, session_status FROM schedules WHERE id = %s", (confirmed,))
            == {"time_slot_id": slot_id, "time_slot": "07:30 - 09:00", "session_status": "scheduled"},
            "Slot edits and holidays leave published session snapshots unchanged",
        )
        check("admin", "PATCH", global_path, 200, {**global_holiday, "holidayDate": "2040-05-14"})
        check("staff", "POST", staff_path, 201, {**booking, "classId": legacy, "timeSlot": "12:00 - 13:00"})
        check("staff", "DELETE", global_path, 403)
        check("admin", "DELETE", global_path, 200)
        check("admin", "DELETE", global_path, 404)
        t.assert_true(
            query_scalar(conn, "SELECT COUNT(*) FROM audit_logs WHERE target_table='holidays' AND target_id=%s",
                         (global_id,)) == 3,
            "Only successful holiday create, edit and delete actions are audited",
        )
    finally:
        t.cleanup()
    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
