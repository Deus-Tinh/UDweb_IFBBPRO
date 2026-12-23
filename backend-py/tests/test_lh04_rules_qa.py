from __future__ import annotations

import secrets

from schedule_qa import ScheduleQA

from app.db import execute_stmt, query_scalar


def main() -> int:
    t = ScheduleQA("test_lh04_rules_qa.py")
    check, conn = t.check, t.conn
    tag = "LH04-" + secrets.token_hex(5)
    rules, admin, mine = "/staff/schedule-rules", "/admin/schedule-rules", "/teacher/availability"
    teacher_id = course_id = None
    periods: list[int] = []
    try:
        teacher_id, _ = execute_stmt(
            conn, """INSERT INTO teachers (teacher_code,full_name,phone,email,specialization)
                     VALUES (%s,%s,'',%s,'IELTS')""", (tag, tag, tag+"@qa.local"),
        )
        course_id, _ = execute_stmt(
            conn, """INSERT INTO courses
                     (course_code,language_group,title,summary,level_label,original_fee,promo_fee,thumbnail_url)
                     VALUES (%s,'IELTS',%s,'QA','QA',1000000,900000,'/images/hero-campus.jpg')""", (tag, tag),
        )
        campus_id = check("admin", "POST", "/admin/campuses", 201, {
            "campusCode": tag, "name": tag, "active": True,
        })["id"]
        teacher = f"{admin}/teachers/{teacher_id}"
        course = f"{admin}/courses/{course_id}"
        campus = f"{admin}/campuses/{campus_id}"
        for role in ("teacher", "student"):
            check(role, "GET", rules, 403)
        check("admin", "GET", rules, 200)
        policy = {"courseIds": [course_id], "maxDailyMinutes": 240, "maxWeeklyMinutes": 900}
        for path, body in ((teacher, policy), (course, {"requiredEquipment": "Loa, Máy chiếu"}),
                           (campus, {"travelMinutes": 25})):
            check("staff", "PATCH", path, 403, body)
            check("admin", "PATCH", path, 200, body)
        check("admin", "PATCH", course, 400, {"requiredEquipment": "X"*501})
        for bad in (True, -1, 1441, 2.5):
            check("admin", "PATCH", campus, 400, {"travelMinutes": bad})
        for bad in ({"courseIds": [course_id, course_id]}, {"maxDailyMinutes": 0},
                    {"maxWeeklyMinutes": 10081}, {"courseIds": [True]}):
            check("admin", "PATCH", teacher, 400, {**policy, **bad})
        check("admin", "PATCH", teacher, 404, {**policy, "courseIds": [4294967295]})
        catalog = check("staff", "GET", rules, 200)
        saved = next(r for r in catalog["teachers"] if r["id"] == teacher_id)
        t.assert_true(
            all(saved[k] == v for k, v in policy.items())
            and any(r["id"] == course_id and r["requiredEquipment"] == "Loa, Máy chiếu" for r in catalog["courses"])
            and any(r["id"] == campus_id and r["travelMinutes"] == 25 for r in catalog["campuses"]),
            "Staff sees all three policies and invalid writes preserve the original selection",
        )
        check("admin", "PATCH", teacher, 200, {"maxDailyMinutes": None, "maxWeeklyMinutes": None, "courseIds": []})
        t.assert_true(not query_scalar(conn, "SELECT COUNT(*) FROM teacher_qualifications WHERE teacher_id=%s",
                                       (teacher_id,)), "Reset clears course restrictions")

        busy = {"kind": "unavailable", "weekday": 3, "startTime": "17:30", "endTime": "19:00"}
        for role in ("student", "staff", "admin"):
            check(role, "POST", mine, 403, busy)
        for bad in ({"kind": "x"}, {"weekday": 8}, {"endTime":"17:30"}, {"startTime": "7:00"}):
            check("teacher", "POST", mine, 400, {**busy, **bad})
        other_id, _ = execute_stmt(
            conn, """INSERT INTO teacher_availability
                     (teacher_id,day_of_week,start_time,end_time,availability_type)
                     VALUES (%s,3,'17:30','19:00','unavailable')""", (teacher_id,),
        )
        check("teacher", "PATCH", f"{mine}/{other_id}", 404, busy)
        check("teacher", "DELETE", f"{mine}/{other_id}", 404)
        own_id = check("teacher", "POST", mine, 201, {**busy, "teacherId": teacher_id})["id"]
        periods.append(own_id)
        check("teacher", "POST", mine, 409, {**busy, "startTime":"18:59"}, "PERIOD_OVERLAP")
        periods.append(check("teacher", "POST", mine, 201, {
            **busy, "startTime": "19:00", "endTime": "20:00",
        })["id"])
        check("teacher", "PATCH", f"{mine}/{own_id}", 200, {**busy, "kind":"available"})
        result = check("teacher", "GET", mine, 200)["availability"]
        t.assert_true(
            all(r["teacherId"] == t.teacher_id for r in result)
            and {**busy,"kind":"available","teacherId":t.teacher_id,"id":own_id} in result,
            "Teacher identity comes from the session and reads are scoped to self",
        )
        check("teacher", "DELETE", f"{mine}/{own_id}", 200)
        check("teacher", "DELETE", f"{mine}/{own_id}", 404)
        t.assert_true(query_scalar(conn, """SELECT COUNT(*) FROM audit_logs
                        WHERE target_table='teacher_availability' AND target_id=%s""", (own_id,)) == 3,
                      "Availability changes are audited once per successful write")
    finally:
        for period in periods:
            execute_stmt(conn, "DELETE FROM teacher_availability WHERE id=%s", (period,))
            execute_stmt(conn, "DELETE FROM audit_logs WHERE target_table='teacher_availability' AND target_id=%s",
                         (period,))
        for table, item_id in (("teachers", teacher_id), ("courses", course_id)):
            if item_id:
                execute_stmt(conn, f"DELETE FROM {table} WHERE id=%s", (item_id,))
                execute_stmt(conn, "DELETE FROM audit_logs WHERE target_table=%s AND target_id=%s",
                             (table, item_id))
        t.cleanup()
    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
