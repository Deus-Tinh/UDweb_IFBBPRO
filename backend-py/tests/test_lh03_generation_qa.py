from __future__ import annotations

import secrets
from unittest.mock import patch

from qa_helpers import parallel_post
from schedule_qa import ScheduleQA

from app.core.schedule_generation import plan_class_schedule
from app.db import execute_stmt, query_all, query_one, query_scalar


def main() -> int:
    t = ScheduleQA("test_lh03_generation_qa.py")
    check, conn = t.check, t.conn
    tag = "LH03-" + secrets.token_hex(5).upper()
    preview, generate = "/staff/schedules/preview", "/staff/schedules/generate"
    class_id = None
    try:
        campus = {"campusCode": tag, "name": "Cơ sở 3", "active": True}
        first = check("admin", "POST", "/admin/campuses", 201, campus)["id"]
        second = check("admin", "POST", "/admin/campuses", 201, {**campus, "campusCode": tag+"B"})["id"]
        check("admin", "PATCH", f"/admin/campuses/{first}/study-days", 200, {"studyDays": [1, 3, 5]})
        room = {"campusId": first, "roomCode": "B03", "capacity": 20, "active": True}
        room_id = check("admin", "POST", "/admin/rooms", 201, room)["id"]
        slot = {"campusId": first, "slotCode": tag, "startTime": "18:30", "endTime": "20:30", "active": True}
        slot_id = check("admin", "POST", "/admin/time-slots", 201, slot)["id"]
        other_id = check("admin", "POST", "/admin/time-slots", 201,
                         {**slot, "campusId": second, "slotCode": tag+"B"})["id"]
        cls = {"courseId": 1, "teacherId": t.teacher_id, "classCode": tag,
               "roomId": room_id, "startDate": "2040-06-01"}
        class_id = check("staff", "POST", "/staff/classes", 201, cls)["id"]
        spec = {"classId": class_id, "timeSlotId": slot_id, "startDate": "2040-06-04",
                "sessionCount": 36, "durationMinutes": 90, "weekdays": [5, 1, 3]}
        for path in (preview, generate):
            for role, status in (("anon", 401), ("teacher", 403), ("student", 403)):
                check(role, "POST", path, status, spec)
        for invalid in (
            {"weekdays": []}, {"weekdays": [1, 1]}, {"weekdays": [True]}, {"weekdays": [8]},
            {"sessionCount": 0}, {"sessionCount": 367}, {"sessionCount": 1.25},
            {"durationMinutes": 121}, {"durationMinutes": 0}, {"startDate": "2040-02-30"},
            {"startDate": "0999-12-03"}, {"timeSlotId": False},
        ):
            check("staff", "POST", preview, 400, {**spec, **invalid}, "VALIDATION_ERROR")
        check("staff", "POST", generate, 400, spec, "VALIDATION_ERROR")
        check("staff", "POST", preview, 409, {**spec, "weekdays": [1, 2]}, "NON_STUDY_DAY")
        check("staff", "POST", preview, 409, {**spec, "timeSlotId": other_id}, "TIME_SLOT_UNAVAILABLE")
        check("staff", "POST", preview, 409, {**spec, "startDate": "9999-12-31"}, "SCHEDULE_LIMIT_REACHED")
        check("admin", "PATCH", f"/admin/time-slots/{slot_id}", 200, {**slot, "active": False})
        check("staff", "POST", preview, 409, spec, "TIME_SLOT_UNAVAILABLE")
        check("admin", "PATCH", f"/admin/time-slots/{slot_id}", 200, slot)
        check("admin", "PATCH", f"/admin/rooms/{room_id}", 200, {**room, "active": False})
        check("staff", "POST", preview, 409, spec, "ROOM_INACTIVE")
        check("admin", "PATCH", f"/admin/rooms/{room_id}", 200, room)
        for field in ("room_id", "teacher_id"):
            execute_stmt(conn, f"UPDATE classes SET {field} = NULL WHERE id = %s", (class_id,))
            check("staff", "POST", preview, 409, spec, "CLASS_NOT_READY")
            execute_stmt(conn, "UPDATE classes SET room_id = %s, teacher_id = %s WHERE id = %s",
                         (room_id, t.teacher_id, class_id))
        execute_stmt(conn, "UPDATE classes SET status='completed' WHERE id=%s", (class_id,))
        check("staff", "POST", preview, 409, spec, "CLASS_NOT_READY")
        execute_stmt(conn, "UPDATE classes SET status='open' WHERE id=%s", (class_id,))
        before = check("admin", "POST", preview, 200, spec)
        for campus_id, day in ((None, "04"), (first, "06"), (second, "11")):
            check("admin", "POST", "/admin/holidays", 201, {
                "campusId": campus_id, "holidayDate": f"2040-06-{day}", "title": tag,
            })
        for day, start in (("08", "19:59"), ("11", "20:00")):
            check("admin", "POST", "/admin/room-closures", 201, {
                "roomId": room_id, "startAt": f"2040-06-{day}T{start}",
                "endAt": f"2040-06-{day}T20:30", "reason": "Bảo trì",
            })
        plan = check("staff", "POST", preview, 200, spec)
        dates = [s["eventDate"] for s in plan["sessions"]]
        t.assert_true(
            [s["eventDate"] for s in plan["skipped"]] == ["2040-06-04", "2040-06-06", "2040-06-08"]
            and dates[:3] == ["2040-06-11", "2040-06-13", "2040-06-15"]
            and len(set(dates)) == 36 and plan["endDate"] == dates[-1] == "2040-08-31"
            and plan["timeSlot"] == "18:30 - 20:00" and plan["location"] == "B03 - Cơ sở 3",
            "36 sessions, correct skip reasons, campus scope and adjacent maintenance boundary",
        )
        confirm = {**spec, "expectedDates": dates, "expectedTimeSlot": plan["timeSlot"]}
        check("staff", "POST", generate, 409, {
            **confirm, "expectedDates": [s["eventDate"] for s in before["sessions"]]
        }, "PREVIEW_CHANGED")
        check("staff", "POST", generate, 409, {**confirm, "expectedTimeSlot": "18:30 - 20:30"}, "PREVIEW_CHANGED")
        with patch("app.core.schedule_approval.record_audit_log_strict", side_effect=RuntimeError("QA audit")):
            try:
                actor = query_one(conn, "SELECT id, full_name AS fullName FROM users WHERE role='staff' LIMIT 1")
                plan_class_schedule(conn, actor, confirm, save=True)
            except RuntimeError as exc:
                assert str(exc) == "QA audit"
            else:
                raise AssertionError("Missing strict audit")
        t.assert_true(
            not query_scalar(conn, "SELECT COUNT(*) FROM schedules WHERE class_id=%s", (class_id,))
            and query_scalar(conn, "SELECT start_date='2040-06-01' AND end_date IS NULL FROM classes WHERE id=%s",
                             (class_id,)) == 1,
            "Previews, stale confirmations and failed audit leave the entire class unchanged",
        )
        race = parallel_post(t.api, generate, confirm, t.tokens["staff"])
        draft = next(r["body"]["data"] for r in race if r["status"] == 201)
        t.assert_true(
            sorted(r["status"] for r in race) == [201, 409]
            and {k: draft[k] for k in plan} == plan
            and draft["version"] == 1 and draft["status"] == "draft"
            and next(r["body"]["code"] for r in race if r["status"] == 409) == "REVIEW_PENDING"
            and not query_scalar(conn, "SELECT COUNT(*) FROM schedules WHERE class_id=%s", (class_id,)),
            "Concurrent confirmations create the exact preview once as a private draft",
        )
        versions = f"/staff/classes/{class_id}/schedule-versions"
        check("staff", "POST", versions, 200, {"action": "approve", "expectedVersion": 1, "reason": tag})
        check("staff", "POST", versions, 200, {"action": "publish", "expectedVersion": 2, "reason": tag})
        check("admin", "POST", preview, 409, spec, "CLASS_HAS_SESSIONS")
        rows = query_all(
            conn, """SELECT event_date, room_id, time_slot_id, start_at, end_at, checkin_open
                     FROM schedules WHERE class_id=%s ORDER BY start_at""", (class_id,),
        )
        t.assert_true(
            [row["event_date"].isoformat() for row in rows] == dates
            and all(row["room_id"] == room_id and row["time_slot_id"] == slot_id
                    and (row["end_at"] - row["start_at"]).total_seconds() == 5400
                    and not row["checkin_open"] for row in rows),
            "All rows persist the selected slot, duration and room without enabling check-in",
        )
        overview = check("staff", "GET", "/staff/overview", 200)
        linked = next(c for c in overview["classes"] if c["id"] == class_id)
        t.assert_true(
            linked["startDate"] == spec["startDate"] and linked["endDate"] == dates[-1]
            and linked["sessionsCount"] == query_scalar(conn, "SELECT sessions_count FROM courses WHERE id=1")
            and query_one(conn, """SELECT COUNT(*) AS n FROM audit_logs WHERE target_table='classes'
                          AND target_id=%s AND action='GENERATE_SCHEDULE'""", (class_id,)) == {"n": 1},
            "A single audit, requested start date, last actual class date and course default",
        )
    finally:
        if class_id:
            execute_stmt(conn, "DELETE FROM schedules WHERE class_id=%s", (class_id,))
        t.cleanup()
    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
