from __future__ import annotations

import secrets

from schedule_qa import ScheduleQA
from qa_helpers import parallel_post

from app.db import query_one, query_scalar


def main() -> int:
    t = ScheduleQA("test_lh01_facilities_qa.py")
    check, conn = t.check, t.conn
    tag = "LH01-" + secrets.token_hex(5).upper()
    try:

        campus = {"campusCode": tag.lower(), "name": "Cơ sở 1", "active": True}
        check("anon", "GET", "/staff/facilities", 401)
        for role in ("teacher", "student"):
            check(role, "GET", "/staff/facilities", 403)
        check("staff", "POST", "/admin/campuses", 403, campus)
        check("admin", "POST", "/admin/campuses", 400, {**campus, "campusCode": "A B"})
        campus_id = check("admin", "POST", "/admin/campuses", 201, campus)["id"]
        check("admin", "POST", "/admin/campuses", 409, {**campus, "campusCode": tag})
        campus_path = f"/admin/campuses/{campus_id}"
        check("admin", "PATCH", campus_path, 400, {**campus, "campusCode": tag + "X"})
        second = check("admin", "POST", "/admin/campuses", 201, {**campus, "campusCode": tag + "2"})

        room = {"campusId": campus_id, "roomCode": "p.105", "capacity": 18,
                "equipment": "Máy chiếu, loa", "active": True}
        check("admin", "POST", "/admin/rooms", 404, {**room, "campusId": 4294967295})
        for invalid in (0, 65536, 1.5, True):
            check("admin", "POST", "/admin/rooms", 400, {**room, "capacity": invalid})
        check("admin", "POST", "/admin/rooms", 400, {**room, "equipment": "x" * 501})
        room_id = check("admin", "POST", "/admin/rooms", 201, room)["id"]
        room_path = f"/admin/rooms/{room_id}"
        check("admin", "POST", "/admin/rooms", 409, room)
        other = check("admin", "POST", "/admin/rooms", 201, {**room, "campusId": second["id"]})
        check("admin", "PATCH", room_path, 400, {**room, "campusId": second["id"]})
        check("staff", "PATCH", room_path, 403, room)
        check("admin", "PATCH", room_path, 200, {**room, "active": False})

        cls = {"courseId": 1, "classCode": tag, "teacherId": t.teacher_id, "roomId": room_id,
               "room": "ignore", "startDate": "2030-01-01"}
        check("staff", "POST", "/staff/classes", 409, cls, "ROOM_INACTIVE")
        check("admin", "PATCH", room_path, 200, room)
        check("staff", "POST", "/staff/classes", 400, {**cls, "roomId": 0})
        check("staff", "POST", "/staff/classes", 400, {**cls, "maxStudents": 0})
        check("staff", "POST", "/staff/classes", 409, {**cls, "maxStudents": 19}, "ROOM_CAPACITY_EXCEEDED")
        class_id = check("staff", "POST", "/staff/classes", 201, cls)["id"]
        overview = check("staff", "GET", "/staff/overview", 200)
        saved = next(c for c in overview["classes"] if c["id"] == class_id)
        t.assert_true(
            (saved["maxStudents"], saved["roomId"], saved["room"], saved["campus"])
            == (18, room_id, "P.105", campus["name"]),
            "Linked class snapshots actual room and campus, defaults to 18 students",
        )
        check("admin", "PATCH", room_path, 409, {**room, "capacity": 17}, "ROOM_CAPACITY_EXCEEDED")

        closure = {"roomId": room_id, "startAt": "2030-01-02T08:00",
                   "endAt": "2030-01-02T10:00", "reason": "Bảo trì"}
        closures = "/admin/room-closures"
        check("staff", "POST", closures, 403, closure)
        check("admin", "POST", closures, 400, {**closure, "endAt": closure["startAt"]})
        check("admin", "POST", closures, 400, {**closure, "startAt": "2030-01-02T08:00Z"})
        check("admin", "POST", closures, 400, {**closure, "reason": " "})
        race = parallel_post(t.api, closures, closure, t.tokens["admin"])
        t.assert_true(sorted(r["status"] for r in race) == [201, 409], "Concurrent overlap rejected")
        closure_id = next(r["body"]["data"]["id"] for r in race if r["status"] == 201)
        t.created.add(("room_closures", closure_id))
        closure_path = f"{closures}/{closure_id}"
        check("admin", "PATCH", closure_path, 400, {**closure, "roomId": other["id"]})
        check("admin", "PATCH", closure_path, 200, {**closure, "reason": "Thay loa"})
        check("admin", "POST", closures, 409, {**closure, "startAt": "2030-01-02T07:00"}, "ROOM_CLOSURE_OVERLAP")
        check("admin", "POST", closures, 201, {**closure, "startAt": closure["endAt"], "endAt": "2030-01-02T11:00"})
        check("admin", "PATCH", closure_path, 409, {**closure, "endAt": "2030-01-02T10:01"})
        catalog = check("staff", "GET", "/staff/facilities", 200)
        t.assert_true(
            {**campus, "id": campus_id, "campusCode": tag} in catalog["campuses"]
            and {**room, "id": room_id, "roomCode": "P.105"} in catalog["rooms"]
            and {**closure, "id": closure_id, "reason": "Thay loa"} in catalog["closures"],
            "Catalog returns normalized codes, equipment and VN local closure times",
        )

        session = {"classId": class_id, "eventDate": "2030-01-02", "timeSlot": "07:30 - 08:01",
                   "title": tag, "location": "ignore"}
        teacher_path = f"/teacher/classes/{class_id}/schedules"
        check("staff", "POST", "/staff/schedules", 409, session, "ROOM_CLOSED")
        check("teacher", "POST", teacher_path, 409, session, "ROOM_CLOSED")
        check("admin", "PATCH", campus_path, 200, {**campus, "active": False})
        before = {**session, "timeSlot": "07:00 - 08:00"}
        check("teacher", "POST", teacher_path, 409, before, "ROOM_INACTIVE")
        check("admin", "PATCH", campus_path, 200, campus)
        schedule = check("teacher", "POST", teacher_path, 201, before)
        t.assert_true(
            query_one(conn, "SELECT room_id, location FROM schedules WHERE id = %s", (schedule["id"],))
            == {"room_id": room_id, "location": "P.105 - Cơ sở 1"},
            "Teacher booking respects exact boundary and server-side room identity",
        )
        check("admin", "PATCH", closure_path, 409, {**closure, "startAt": "2030-01-02T07:59"}, "ROOM_SCHEDULE_CONFLICT")
        check("staff", "DELETE", closure_path, 403)
        check("admin", "DELETE", closure_path, 200)
        check("admin", "DELETE", closure_path, 404)
        check("staff", "POST", "/staff/schedules", 201, {**session, "timeSlot": "08:00 - 10:00"})
        check("admin", "POST", closures, 409, closure, "ROOM_SCHEDULE_CONFLICT")
        t.assert_true(
            query_scalar(conn, """SELECT COUNT(*) FROM audit_logs
                            WHERE target_table='room_closures' AND target_id=%s""", (closure_id,)) == 3,
            "Only successful closure create, edit and delete are audited",
        )
    finally:
        t.cleanup()
    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
