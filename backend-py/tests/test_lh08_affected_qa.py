from __future__ import annotations

import json
import secrets
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from typing import Any
from unittest.mock import patch

import httpx
from qa_helpers import http_json, parallel_post
from schedule_qa import ScheduleQA

from app.core.affected_sessions import approve_changes
from app.core.auth import issue_access_token
from app.db import execute_stmt, query_all, query_one, query_scalar


def _parallel_distinct_tokens(
    api_base: str,
    path: str,
    payload: dict[str, Any],
    tokens: list[str],
) -> list[dict[str, Any]]:
    url = f"{api_base.rstrip('/')}{path}"
    barrier = threading.Barrier(len(tokens))

    def _send(tok: str) -> dict[str, Any]:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"Bearer {tok}",
        }
        with httpx.Client(trust_env=False, timeout=15.0) as client:
            barrier.wait()
            resp = client.post(url, json=payload, headers=headers)
        try:
            decoded = resp.json()
        except Exception:
            decoded = {}
        return {
            "status": resp.status_code,
            "body": decoded if isinstance(decoded, dict) else {},
        }

    with ThreadPoolExecutor(max_workers=len(tokens)) as pool:
        return list(pool.map(_send, tokens))


def main() -> int:
    t = ScheduleQA("test_lh08_affected_qa.py")
    check, conn = t.check, t.conn
    tag = "LH08-" + secrets.token_hex(4).upper()
    private = f"INTERNAL-{tag}"
    classes: list[int] = []
    leave_ids: list[int] = []
    trf_course_id: int | None = None
    preview = "/staff/schedules/affected/preview"
    approve = "/staff/schedules/affected/approve"
    notices = "/schedules/notifications"
    first = date(2048, 2, 3)
    slot = "08:00 - 09:30"

    def add_class(suffix: str, room_id: int, *, start_day: date = first, course_id: int = 1) -> int:
        key = check("staff", "POST", "/staff/classes", 201, {
            "courseId": course_id, "roomId": room_id, "classCode": tag + suffix, "teacherId": t.teacher_id,
            "startDate": start_day.isoformat(),
        })["id"]
        classes.append(key)
        return key

    def lesson(class_id: int, day: date, hours: str = slot) -> int:
        return check("staff", "POST", "/staff/schedules", 201, {
            "classId": class_id, "title": tag, "eventDate": day.isoformat(), "timeSlot": hours,
        })["id"]

    def holiday(day: date, campus_id: int | None) -> int:
        return check("admin", "POST", "/admin/holidays", 201, {
            "title": tag, "holidayDate": day.isoformat(), "campusId": campus_id,
        })["id"]

    def unread(role: str) -> list[dict[str, Any]]:
        return [n for n in check(role, "GET", notices, 200)["notifications"]
                if n["classCode"].startswith(tag)]

    def rows() -> list[dict[str, Any]]:
        return query_all(conn, "SELECT * FROM schedules WHERE class_id=%s ORDER BY id", (primary,))

    def lock(key: int, locked: bool) -> None:
        check("admin", "PATCH", f"/staff/schedules/{key}/lock", 200, {"reason": tag, "locked": locked})

    def create_leave(start_at: str, end_at: str, *, decision: str | None = None) -> int:
        lid = check("teacher", "POST", "/teacher-leaves", 201, {
            "startAt": start_at,
            "endAt": end_at,
            "leaveType": "personal",
            "reason": f"Xin nghỉ phép kiểm thử {tag}",
        })["id"]
        leave_ids.append(lid)
        if decision is not None:
            check("staff", "POST", f"/teacher-leaves/{lid}/decision", 200, {
                "decision": decision,
                "reviewNote": f"Xử lý đơn nghỉ {decision} {tag}",
            })
        return lid

    try:
        for role, status in (("anon", 401), ("student", 403), ("teacher", 403)):
            check(role, "POST", preview, status, {})
            check(role, "POST", approve, status, {})
        for role in ("admin", "staff"):
            check(role, "GET", notices, 403)
            check(role, "PATCH", f"{notices}/1/read", 403)
        for invalid in ({}, {"scheduleIds": [1, 1]}, {"scheduleIds": []}, {"scheduleIds": [True]},
                        {"scheduleIds": [1], "holidayId": 2}, {"holidayId": -1}):
            check("staff", "POST", preview, 400, invalid, "VALIDATION_ERROR")
        check("staff", "POST", preview, 404, {"holidayId": 4000000000}, "HOLIDAY_NOT_FOUND")
        check("staff", "POST", preview, 409, {"scheduleIds": [4000000000]}, "SOURCE_CHANGED")
        check("staff", "POST", approve, 400, {"reason": tag}, "VALIDATION_ERROR")

        rooms, campuses = [], []
        for suffix in ("A", "B"):
            campus = check("admin", "POST", "/admin/campuses", 201, {
                "campusCode": tag + suffix, "name": tag + suffix, "active": True,
            })["id"]
            campuses.append(campus)
            rooms.append(check("admin", "POST", "/admin/rooms", 201, {
                "campusId": campus, "roomCode": suffix, "capacity": 30, "active": True,
            })["id"])
        primary, other = add_class("1", rooms[0]), add_class("2", rooms[1])
        blocker = add_class("3", rooms[0])
        for role in ("teacher", "student"):
            row = query_one(conn, """SELECT id, email, role, session_version FROM users
                                   WHERE role=%s AND is_active=1 ORDER BY id LIMIT 1 OFFSET 1""", (role,))
            t.tokens["other_" + role] = issue_access_token(row)
        student, pending = [row["id"] for row in query_all(conn, """SELECT s.id FROM students s
            JOIN users u ON u.id=s.user_id WHERE u.role='student' AND u.is_active=1 ORDER BY u.id LIMIT 2""")]
        substitute = query_scalar(conn, """SELECT t.id FROM teachers t JOIN users u ON u.id=t.user_id
                                         WHERE u.role='teacher' ORDER BY u.id LIMIT 1 OFFSET 1""")
        execute_stmt(conn, """INSERT INTO enrollments (student_id,class_id,status)
                              VALUES (%s,%s,'confirmed'),(%s,%s,'pending')""", (student, primary, pending, primary))
        ids = [lesson(primary, first + timedelta(weeks=i)) for i in range(36)]
        affected = ids[2]
        day = first + timedelta(weeks=2)
        outside = lesson(other, day, "10:00 - 11:00")
        locked = lesson(blocker, day, "12:00 - 13:00")
        attended = lesson(blocker, day, "14:00 - 15:00")
        execute_stmt(conn, "INSERT INTO enrollments (student_id,class_id,status) VALUES (%s,%s,'confirmed')",
                     (student, blocker))
        execute_stmt(conn, """INSERT INTO attendance (student_id,class_id,schedule_id,session_date,status,marked_by_role)
                              VALUES (%s,%s,%s,%s,'present','teacher')""", (student, blocker, attended, day))
        lock(locked, True)
        check("staff", "POST", f"/staff/schedules/{affected}/substitute", 200,
              {"teacherId": substitute, "reason": private})
        scope = {"holidayId": holiday(day, campuses[0])}
        holiday(first + timedelta(weeks=36), None)
        before = rows()
        plan = check("admin", "POST", preview, 200, scope)
        delta = {s["id"]: s for s in plan["changes"]}
        t.assert_true(set(delta) == {affected, locked, attended} and outside not in delta
                      and delta[locked]["code"] == "SESSION_LOCKED"
                      and delta[attended]["code"] == "SESSION_HAS_ATTENDANCE",
                      "Only affected campus and date, locked and attended sessions flagged")
        t.assert_true(delta[affected]["teacherId"] == substitute
                      and delta[affected]["proposed"]["eventDate"] == (first + timedelta(weeks=37)).isoformat()
                      and before == rows() and not unread("student"), "Read-only preview skips another holiday")
        payload = {**scope, "expected": plan, "reason": private}
        check("staff", "POST", approve, 400, {**payload, "reason": " "}, "VALIDATION_ERROR")
        forged = json.loads(json.dumps(plan))
        forged["changes"][0]["proposed"]["timeSlot"] = "01:00 - 02:00"
        check("staff", "POST", approve, 409, {**payload, "expected": forged}, "PREVIEW_CHANGED")
        lock(affected, True)
        check("staff", "POST", approve, 409, payload, "PREVIEW_CHANGED")
        lock(affected, False)
        lesson(blocker, first + timedelta(weeks=37))
        check("staff", "POST", approve, 409, payload, "PREVIEW_CHANGED")
        plan = check("staff", "POST", preview, 200, scope)
        payload["expected"] = plan
        new_day = first + timedelta(weeks=38)
        t.assert_true(plan["changes"][0]["proposed"]["eventDate"] == new_day.isoformat()
                      and rows() == before, "Recompute skips occupied room, original 36 rows intact")
        race = parallel_post(t.api, approve, payload, t.tokens["staff"])
        t.assert_true(sorted(r["status"] for r in race) == [200, 409],
                      "Two reviewers can approve the same set only once")
        result = next(r["body"]["data"] for r in race if r["status"] == 200)
        after = rows()
        new_id = result["scheduleIds"][0]
        t.assert_true(len(after) == 37 and sum(r["session_status"] == "scheduled" for r in after) == 36
                      and after[-1]["makeup_for_schedule_id"] == affected and after[-1]["id"] == new_id
                      and all(a == b for a, b in zip(before, after) if a["id"] != affected)
                      and query_scalar(conn, "SELECT end_date FROM classes WHERE id=%s", (primary,)) == new_day,
                      "Exactly 36 live lessons, 35 unchanged, class end and lesson history updated")
        remaining = check("staff", "POST", preview, 200, scope)
        check("staff", "POST", approve, 409, {**payload, "expected": remaining}, "NO_MOVABLE_SESSIONS")
        t.assert_true(not unread("teacher") and not unread("other_student"),
                      "Neither original teacher nor pending student gets the notification")
        mine, theirs = unread("student"), unread("other_teacher")
        t.assert_true(len(mine) == len(theirs) == 1 and result["notificationCount"] == 2
                      and all(n["oldDate"] == day.isoformat() and n["eventDate"] == new_day.isoformat()
                              and n["scheduleId"] == new_id for n in mine + theirs)
                      and private not in json.dumps([mine, theirs, after[-1]["summary"]]),
                      "Effective substitute and confirmed student see dates without internal notes")
        profile = check("student", "GET", f"/students/{student}/profile-360", 200)
        course = next(e for e in profile["enrollments"] if e["classId"] == primary)
        t.assert_true(course["endDate"] == new_day.isoformat(),
                      "HS05 reflects the LH08 replacement date for the confirmed student")
        read = f"{notices}/{mine[0]['id']}/read"
        toggle = "UPDATE enrollments SET status=%s WHERE class_id=%s AND student_id=%s"
        execute_stmt(conn, toggle, ("cancelled", primary, student))
        t.assert_true(not unread("student"), "Revoked enrollment also revokes notification access")
        check("student", "PATCH", read, 404, {}, "NOTICE_NOT_FOUND")
        execute_stmt(conn, toggle, ("confirmed", primary, student))
        check("other_student", "PATCH", read, 404, {}, "NOTICE_NOT_FOUND")
        check("other_teacher", "PATCH", read, 404, {}, "NOTICE_NOT_FOUND")
        check("student", "PATCH", read, 200, {})
        t.assert_true(not unread("student") and unread("other_teacher") == theirs,
                      "Acknowledgements are scoped to one recipient")
        check("other_teacher", "PATCH", f"{notices}/{theirs[0]['id']}/read", 200, {})
        single = {"scheduleIds": [new_id]}
        invalid_day = (new_day.weekday() + 1) % 7 + 1
        study_days = f"/admin/campuses/{campuses[0]}/study-days"
        check("admin", "PATCH", study_days, 200, {"studyDays": [invalid_day]})
        empty = check("staff", "POST", preview, 200, single)
        t.assert_true(empty["changes"][0]["code"] == "NO_SLOT"
                      and empty["changes"][0]["proposed"] is None and rows() == after,
                      "An impossible recurrence is explained without changing the class")
        check("admin", "PATCH", study_days, 200, {"studyDays": list(range(1, 8))})
        missing = holiday(first + timedelta(weeks=4), campuses[0])
        old_plan = check("staff", "POST", preview, 200, {"holidayId": missing})
        check("admin", "DELETE", f"/admin/holidays/{missing}", 200)
        check("staff", "POST", approve, 404, {"holidayId": missing, "expected": old_plan,
              "reason": private}, "HOLIDAY_NOT_FOUND")
        t.assert_true(rows() == after, "A removed holiday cannot approve an old preview")
        check("staff", "POST", preview, 409, {"scheduleIds": [affected]}, "SOURCE_CHANGED")

        # Two different classes and campuses share a teacher, with the same next available time.
        pair = [add_class("4", rooms[0]), add_class("5", rooms[1])]
        base = date(2050, 1, 3)
        pair_ids = [lesson(pair[0], base), lesson(pair[1], base + timedelta(weeks=1))]
        lesson(pair[0], base + timedelta(weeks=1), "11:00 - 12:00")
        manual = {"scheduleIds": pair_ids}
        plan = check("staff", "POST", preview, 200, manual)
        t.assert_true([c["proposed"]["eventDate"] for c in plan["changes"]] ==
                      [(base + timedelta(weeks=k)).isoformat() for k in (2, 3)],
                      "Proposals in the same batch do not double-book the teacher")
        actor = query_one(conn, "SELECT id, full_name AS fullName, role FROM users WHERE role='staff' LIMIT 1")
        submit = {**manual, "expected": plan, "reason": private}
        with patch("app.core.affected_sessions.record_audit_log_strict", side_effect=[None, RuntimeError("qa")]):
            try:
                approve_changes(conn, actor, submit)
            except RuntimeError as exc:
                assert str(exc) == "qa"
            else:
                raise AssertionError("Missing simulated failure")
        t.assert_true(not unread("teacher") and check("staff", "POST", preview, 200, manual) == plan,
                      "A failure on the second move rolls back both lessons and notifications")
        result = check("admin", "POST", approve, 200, submit)
        t.assert_true(len(result["scheduleIds"]) == 2 and len(unread("teacher")) == 2,
                      "Manual selection moves exactly two lessons")
        for n in unread("teacher"):
            check("teacher", "PATCH", f"{notices}/{n['id']}/read", 200, {})

        # ── LH08 × LH09 Integration: Teacher leave statuses, partial/multi-day, stale preview, race & NO_SLOT ──
        lv_start = date(2051, 3, 6)  # Monday
        lv_cls = add_class("LV", rooms[0], start_day=lv_start)
        lv_sessions = [lesson(lv_cls, lv_start + timedelta(weeks=k)) for k in range(4)]
        lv_target = {"scheduleIds": [lv_sessions[0]]}
        cand1 = lv_start + timedelta(weeks=4)   # 2051-04-03
        cand2 = lv_start + timedelta(weeks=5)   # 2051-04-10
        cand3 = lv_start + timedelta(weeks=6)   # 2051-04-17
        cand6 = lv_start + timedelta(weeks=9)   # 2051-05-08
        cand7 = lv_start + timedelta(weeks=10)  # 2051-05-15

        # 1) Rejected & Pending leaves do NOT block rescheduling onto cand1
        create_leave(f"{cand1.isoformat()} 08:00", f"{cand1.isoformat()} 12:00", decision="rejected")
        p_rejected = check("staff", "POST", preview, 200, lv_target)
        t.assert_true(
            p_rejected["changes"][0]["proposed"]["eventDate"] == cand1.isoformat(),
            "LH08xLH09: Rejected leave does not block proposed reschedule date",
        )
        pending_lid = create_leave(f"{cand1.isoformat()} 07:00", f"{cand1.isoformat()} 18:00", decision=None)
        p_pending = check("staff", "POST", preview, 200, lv_target)
        t.assert_true(
            p_pending["changes"][0]["proposed"]["eventDate"] == cand1.isoformat(),
            "LH08xLH09: Pending leave does not block proposed reschedule date",
        )

        # 2) Approving the leave on cand1 triggers TEACHER_ON_APPROVED_LEAVE retry -> proposes cand2
        check("staff", "POST", f"/teacher-leaves/{pending_lid}/decision", 200, {
            "decision": "approved",
            "reviewNote": f"Duyệt nghỉ ngày {cand1.isoformat()} {tag}",
        })
        p_approved = check("staff", "POST", preview, 200, lv_target)
        t.assert_true(
            p_approved["changes"][0]["proposed"]["eventDate"] == cand2.isoformat(),
            "LH08xLH09: Approved full-day leave skips cand1 via TEACHER_ON_APPROVED_LEAVE to cand2",
        )

        # 3) Partial-day leave: non-overlapping afternoon leave keeps morning cand2; overlapping morning skips to cand3
        create_leave(f"{cand2.isoformat()} 13:00", f"{cand2.isoformat()} 17:30", decision="approved")
        p_partial_free = check("staff", "POST", preview, 200, lv_target)
        t.assert_true(
            p_partial_free["changes"][0]["proposed"]["eventDate"] == cand2.isoformat(),
            "LH08xLH09: Partial-day afternoon leave does not block morning 08:00-09:30 reschedule",
        )
        create_leave(f"{cand2.isoformat()} 08:45", f"{cand2.isoformat()} 10:30", decision="approved")
        p_partial_hit = check("staff", "POST", preview, 200, lv_target)
        t.assert_true(
            p_partial_hit["changes"][0]["proposed"]["eventDate"] == cand3.isoformat(),
            "LH08xLH09: Partial-day overlapping morning leave skips cand2 to cand3",
        )

        # 4) Multi-day consecutive leave spanning 3 consecutive study Mondays (cand3, cand4, cand5) -> proposes cand6
        create_leave(
            f"{(cand3 - timedelta(days=1)).isoformat()} 00:00",
            f"{(cand6 - timedelta(days=2)).isoformat()} 23:59",
            decision="approved",
        )
        stale_plan = check("staff", "POST", preview, 200, lv_target)
        t.assert_true(
            stale_plan["changes"][0]["proposed"]["eventDate"] == cand6.isoformat(),
            "LH08xLH09: Multi-day consecutive approved leave skips all 3 covered weeks to cand6",
        )

        # 5) Leave approved AFTER preview -> approve rejects with 409 PREVIEW_CHANGED & rolls back
        create_leave(f"{cand6.isoformat()} 07:30", f"{cand6.isoformat()} 11:00", decision="approved")
        check("staff", "POST", approve, 409, {
            **lv_target, "expected": stale_plan, "reason": private,
        }, "PREVIEW_CHANGED")
        t.assert_true(
            not unread("teacher"),
            "LH08xLH09: Leave approved after preview blocks stale approval with PREVIEW_CHANGED and 0 notifications",
        )

        # 6) Two distinct reviewers (staff + admin) concurrently approve the fresh proposal -> [200, 409]
        fresh_plan = check("staff", "POST", preview, 200, lv_target)
        t.assert_true(
            fresh_plan["changes"][0]["proposed"]["eventDate"] == cand7.isoformat(),
            "LH08xLH09: Re-preview advances cleanly to cand7 after post-preview leave",
        )
        dual_race = _parallel_distinct_tokens(
            t.api,
            approve,
            {**lv_target, "expected": fresh_plan, "reason": private},
            [t.tokens["staff"], t.tokens["admin"]],
        )
        t.assert_true(
            sorted(r["status"] for r in dual_race) == [200, 409],
            "LH08xLH09: Concurrent Staff and Admin approvals succeed exactly once ([200, 409])",
        )
        lv_notices = unread("teacher")
        t.assert_true(
            len(lv_notices) == 1 and lv_notices[0]["eventDate"] == cand7.isoformat(),
            "LH08xLH09: Concurrent dual-reviewer approval creates exactly 1 replacement session and 1 notice",
        )
        check("teacher", "PATCH", f"{notices}/{lv_notices[0]['id']}/read", 200, {})

        # 7) No valid date in 84-day lookahead window when covered by approved leave -> NO_SLOT
        block_start = cand7 + timedelta(days=1)
        create_leave(
            block_start.isoformat(),
            (block_start + timedelta(days=85)).isoformat(),
            decision="approved",
        )
        no_slot_plan = check("staff", "POST", preview, 200, {"scheduleIds": [lv_sessions[1]]})
        t.assert_true(
            no_slot_plan["changes"][0]["proposed"] is None
            and no_slot_plan["changes"][0]["code"] == "NO_SLOT"
            and "nghỉ dạy" in (no_slot_plan["changes"][0]["message"] or "").lower(),
            "LH08xLH09: 84-day window blocked by approved leave reports NO_SLOT with clear leave reason",
        )
        check("staff", "POST", approve, 409, {
            "scheduleIds": [lv_sessions[1]], "expected": no_slot_plan, "reason": private,
        }, "NO_MOVABLE_SESSIONS")

        # ── Notification RBAC & Recipient Lifecycle across TS05 Class Transfer & TS07 Reserve ──
        cur_c, _ = execute_stmt(
            conn,
            """INSERT INTO courses
               (course_code, language_group, title, summary, level_label, duration_weeks,
                sessions_count, original_fee, promo_fee, discount_percent, enrollment_status,
                thumbnail_url, is_featured)
               VALUES (%s, 'IELTS', %s, 'QA course', 'B2', 8, 24, 4000000, 3500000, 0, 'open',
                       '/images/hero-campus.jpg', 0)""",
            (tag + "CRS", f"Khóa kiểm thử {tag}"),
        )
        trf_course_id = int(cur_c)
        execute_stmt(
            conn,
            "INSERT IGNORE INTO teacher_qualifications (teacher_id, course_id) VALUES (%s, %s)",
            (t.teacher_id, trf_course_id),
        )
        trf_start = date(2052, 6, 3)
        trf_src = add_class("TSRC", rooms[0], start_day=trf_start, course_id=trf_course_id)
        trf_dst = add_class("TDST", rooms[0], start_day=trf_start + timedelta(days=1), course_id=trf_course_id)
        res_ret = add_class("TRET", rooms[0], start_day=trf_start + timedelta(days=2), course_id=trf_course_id)
        src_s1 = lesson(trf_src, trf_start, "08:00 - 09:30")
        src_s2 = lesson(trf_src, trf_start + timedelta(weeks=1), "08:00 - 09:30")
        dst_s1 = lesson(trf_dst, trf_start + timedelta(days=1), "10:00 - 11:30")
        dst_s2 = lesson(trf_dst, trf_start + timedelta(days=8), "10:00 - 11:30")
        ret_s1 = lesson(res_ret, trf_start + timedelta(days=2), "14:00 - 15:30")
        lesson(res_ret, trf_start + timedelta(days=9), "14:00 - 15:30")

        enr_resp = check("student", "POST", "/student/enrollments", 201, {
            "classId": trf_src,
        })
        src_enr_id = enr_resp["id"]
        check("staff", "POST", f"/staff/enrollments/{src_enr_id}/decision", 200, {
            "decision": "confirmed",
        })

        # Move src_s1 while student is confirmed in trf_src
        p_src1 = check("staff", "POST", preview, 200, {"scheduleIds": [src_s1]})
        r_src1 = check("staff", "POST", approve, 200, {
            "scheduleIds": [src_s1], "expected": p_src1, "reason": private,
        })
        src_notices = [n for n in unread("student") if n["classCode"] == tag + "TSRC"]
        t.assert_true(
            r_src1["notificationCount"] == 2
            and len(src_notices) == 1
            and private not in json.dumps(src_notices),
            "TS05xLH08: Confirmed student receives notice on source class without internal reason",
        )
        src_notice_id = src_notices[0]["id"]
        check("other_student", "PATCH", f"{notices}/{src_notice_id}/read", 404, {}, "NOTICE_NOT_FOUND")

        # Real TS05 transfer: trf_src -> trf_dst
        trf_http = http_json(t.api, "POST", "/class-transfers", {
            "enrollmentId": src_enr_id,
            "targetClassId": trf_dst,
            "reason": f"Chuyển lớp kiểm thử {tag}",
        }, token=t.tokens["staff"])
        t.assert_true(trf_http["status"] == 201, "staff POST /class-transfers -> 201")
        dst_enr_id = trf_http["body"]["data"]["transfer"]["toEnrollmentId"]
        t.assert_true(
            not [n for n in unread("student") if n["classCode"] == tag + "TSRC"],
            "TS05xLH08: Transferred-out student loses visibility of unread source-class notifications",
        )
        check("student", "PATCH", f"{notices}/{src_notice_id}/read", 404, {}, "NOTICE_NOT_FOUND")

        # Subsequent reschedule on trf_src does NOT notify transferred-out student; trf_dst DOES notify
        p_src2 = check("staff", "POST", preview, 200, {"scheduleIds": [src_s2]})
        r_src2 = check("staff", "POST", approve, 200, {
            "scheduleIds": [src_s2], "expected": p_src2, "reason": private,
        })
        p_dst1 = check("staff", "POST", preview, 200, {"scheduleIds": [dst_s1]})
        r_dst1 = check("staff", "POST", approve, 200, {
            "scheduleIds": [dst_s1], "expected": p_dst1, "reason": private,
        })
        dst_notices = [n for n in unread("student") if n["classCode"] == tag + "TDST"]
        t.assert_true(
            r_src2["notificationCount"] == 1
            and r_dst1["notificationCount"] == 2
            and len(dst_notices) == 1
            and private not in json.dumps(dst_notices),
            "TS05xLH08: Transferred student receives 0 new notices from old class and 1 from target class",
        )
        dst_notice_id = dst_notices[0]["id"]

        # Real TS07 reserve on trf_dst -> revokes unread notice access & stops new notices while reserved
        res_created = check("staff", "POST", "/reserves", 201, {
            "enrollmentId": dst_enr_id,
            "reason": f"Bảo lưu kiểm thử {tag}",
        })
        reserve_id = res_created["id"]
        t.assert_true(
            not [n for n in unread("student") if n["classCode"] == tag + "TDST"],
            "TS07xLH08: Reserved student loses visibility of unread class notifications",
        )
        check("student", "PATCH", f"{notices}/{dst_notice_id}/read", 404, {}, "NOTICE_NOT_FOUND")

        p_dst2 = check("staff", "POST", preview, 200, {"scheduleIds": [dst_s2]})
        r_dst2 = check("staff", "POST", approve, 200, {
            "scheduleIds": [dst_s2], "expected": p_dst2, "reason": private,
        })
        t.assert_true(
            r_dst2["notificationCount"] == 1 and not unread("student"),
            "TS07xLH08: Reserved student receives 0 notifications when old class reschedules",
        )

        # Real TS07 return from reserve into res_ret -> student receives & acknowledges notifications again
        ret_http = http_json(t.api, "POST", f"/reserves/{reserve_id}/return", {
            "targetClassId": res_ret,
            "note": f"Quay lại sau bảo lưu {tag}",
        }, token=t.tokens["staff"])
        t.assert_true(ret_http["status"] == 201, f"staff POST /reserves/{reserve_id}/return -> 201")
        p_ret1 = check("staff", "POST", preview, 200, {"scheduleIds": [ret_s1]})
        r_ret1 = check("staff", "POST", approve, 200, {
            "scheduleIds": [ret_s1], "expected": p_ret1, "reason": private,
        })
        ret_notices = [n for n in unread("student") if n["classCode"] == tag + "TRET"]
        t.assert_true(
            r_ret1["notificationCount"] == 2
            and len(ret_notices) == 1
            and private not in json.dumps(ret_notices),
            "TS07xLH08: Returned student from reserve receives notifications on new confirmed class",
        )
        check("student", "PATCH", f"{notices}/{ret_notices[0]['id']}/read", 200, {})
        t.assert_true(
            not [n for n in unread("student") if n["classCode"] == tag + "TRET"],
            "TS07xLH08: Returned student marks notification read cleanly",
        )
    finally:
        for lid in leave_ids:
            execute_stmt(conn, "DELETE FROM audit_logs WHERE target_table='teacher_leave_requests' AND target_id=%s", (lid,))
            execute_stmt(conn, "DELETE FROM teacher_leave_requests WHERE id=%s", (lid,))
        if classes:
            ph = ",".join(["%s"] * len(classes))
            c_tuple = tuple(classes)
            execute_stmt(conn, f"DELETE FROM enrollment_reserves WHERE source_class_id IN ({ph}) OR returned_class_id IN ({ph})", c_tuple + c_tuple)
            execute_stmt(conn, f"DELETE FROM class_transfers WHERE from_class_id IN ({ph}) OR to_class_id IN ({ph})", c_tuple + c_tuple)
            execute_stmt(conn, f"""DELETE tp FROM tuition_payments tp
                                   JOIN tuition_invoices ti ON ti.id=tp.invoice_id
                                   JOIN enrollments e ON e.id=ti.enrollment_id
                                   WHERE e.class_id IN ({ph})""", c_tuple)
            execute_stmt(conn, f"""DELETE rr FROM refund_requests rr
                                   JOIN tuition_invoices ti ON ti.id=rr.invoice_id
                                   JOIN enrollments e ON e.id=ti.enrollment_id
                                   WHERE e.class_id IN ({ph})""", c_tuple)
            execute_stmt(conn, f"""DELETE ti FROM tuition_invoices ti
                                   JOIN enrollments e ON e.id=ti.enrollment_id
                                   WHERE e.class_id IN ({ph})""", c_tuple)
        for cid in classes:
            execute_stmt(conn, "DELETE FROM attendance WHERE class_id=%s", (cid,))
            execute_stmt(conn, "DELETE FROM enrollments WHERE class_id=%s", (cid,))
            execute_stmt(conn, """DELETE a FROM audit_logs a JOIN schedules s
                                  ON a.target_table='schedules' AND a.target_id=s.id WHERE s.class_id=%s""", (cid,))
            execute_stmt(conn, "DELETE FROM schedules WHERE class_id=%s", (cid,))
        if trf_course_id is not None:
            for cid in (trf_src, trf_dst, res_ret):
                execute_stmt(conn, "DELETE FROM classes WHERE id=%s", (cid,))
                t.created.discard(("classes", cid))
            execute_stmt(conn, "DELETE FROM teacher_qualifications WHERE course_id=%s", (trf_course_id,))
            execute_stmt(conn, "DELETE FROM courses WHERE id=%s", (trf_course_id,))
        t.cleanup()
        # t.cleanup() drops classes in self.created and closes t.conn; delete trf_course_id before t.cleanup if needed
    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if not t.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
