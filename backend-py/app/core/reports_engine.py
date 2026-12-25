"""Shared report aggregation engine for QT02 (enrollment & capacity), QT03, and QT05 exports.

All metrics are computed strictly from live transactional source tables (enrollments,
class_transfers, enrollment_reserves, waitlist_entries, classes, courses, campuses).
"""
from __future__ import annotations

from typing import Any

from pymysql.connections import Connection

from app.core.attendance_metrics import load_class_attendance_analytics
from app.core.auth import is_valid_ymd_date
from app.core.tuition_helpers import INVOICE_AGGREGATE_COLUMNS_SQL, enrich_invoice_row
from app.db import query_all, query_scalar, serialize_rows
from app.responses import ApiError, parse_strict_int

VALID_CLASS_STATUSES = frozenset({"open", "ongoing", "completed", "cancelled"})


def parse_report_filters(
    *,
    from_date: str | None = None,
    to_date: str | None = None,
    course_id: str | None = None,
    campus_id: str | None = None,
    teacher_id: str | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    fd = (from_date or "").strip() or None
    td = (to_date or "").strip() or None
    if fd is not None and not is_valid_ymd_date(fd):
        raise ApiError("VALIDATION_ERROR", "fromDate phải theo định dạng YYYY-MM-DD.", 400)
    if td is not None and not is_valid_ymd_date(td):
        raise ApiError("VALIDATION_ERROR", "toDate phải theo định dạng YYYY-MM-DD.", 400)
    if fd is not None and td is not None and fd > td:
        raise ApiError("VALIDATION_ERROR", "fromDate không được lớn hơn toDate.", 400)

    cid: int | None = None
    if course_id is not None and course_id.strip() != "":
        cid = parse_strict_int(course_id)
        if cid is None or cid <= 0:
            raise ApiError("VALIDATION_ERROR", "courseId không hợp lệ.", 400)

    cpid: int | None = None
    if campus_id is not None and campus_id.strip() != "":
        cpid = parse_strict_int(campus_id)
        if cpid is None or cpid <= 0:
            raise ApiError("VALIDATION_ERROR", "campusId không hợp lệ.", 400)

    tid: int | None = None
    if teacher_id is not None and teacher_id.strip() != "":
        tid = parse_strict_int(teacher_id)
        if tid is None or tid <= 0:
            raise ApiError("VALIDATION_ERROR", "teacherId không hợp lệ.", 400)

    st_val: str | None = None
    if status is not None and status.strip() != "":
        st_val = status.strip().lower()
        if st_val not in VALID_CLASS_STATUSES:
            raise ApiError("VALIDATION_ERROR", "Trạng thái lớp không hợp lệ.", 400)

    return {
        "fromDate": fd,
        "toDate": td,
        "courseId": cid,
        "campusId": cpid,
        "teacherId": tid,
        "status": st_val,
    }


def _capacity_band(fill_rate: float, occupied: int, max_students: int) -> str:
    if max_students > 0 and occupied >= max_students:
        return "full"
    if fill_rate >= 80.0:
        return "high"
    if fill_rate >= 50.0:
        return "moderate"
    return "low"


def build_enrollment_capacity_report(
    conn: Connection, filters: dict[str, Any]
) -> dict[str, Any]:
    """Build QT02 enrollment, transfer, reserve, waitlist, and class fill-rate report."""
    fd: str | None = filters["fromDate"]
    td: str | None = filters["toDate"]
    cid: int | None = filters["courseId"]
    cpid: int | None = filters["campusId"]
    st_val: str | None = filters["status"]

    class_clauses = ["1 = 1"]
    class_params: list[Any] = []
    if cid is not None:
        class_clauses.append("c.course_id = %s")
        class_params.append(cid)
    if cpid is not None:
        class_clauses.append("r.campus_id = %s")
        class_params.append(cpid)
    if st_val is not None:
        class_clauses.append("c.status = %s")
        class_params.append(st_val)

    class_rows = serialize_rows(
        query_all(
            conn,
            f"""SELECT c.id AS classId,
                       c.class_code AS classCode,
                       c.course_id AS courseId,
                       co.course_code AS courseCode,
                       co.title AS courseTitle,
                       co.language_group AS languageGroup,
                       c.campus AS campusLabel,
                       r.campus_id AS campusId,
                       cp.name AS campusName,
                       c.room,
                       c.start_date AS startDate,
                       c.status,
                       c.max_students AS maxStudents,
                       (SELECT COUNT(*) FROM enrollments e
                        WHERE e.class_id = c.id AND e.status = 'confirmed') AS confirmedCount,
                       (SELECT COUNT(*) FROM enrollments e
                        WHERE e.class_id = c.id AND e.status = 'pending') AS pendingCount,
                       (SELECT COUNT(*) FROM enrollments e
                        WHERE e.class_id = c.id AND e.status = 'reserved') AS reservedCount,
                       (SELECT COUNT(*) FROM enrollments e
                        WHERE e.class_id = c.id AND e.status = 'transferred') AS transferredOutCount
                FROM classes c
                JOIN courses co ON co.id = c.course_id
                LEFT JOIN rooms r ON r.id = c.room_id
                LEFT JOIN campuses cp ON cp.id = r.campus_id
                WHERE {' AND '.join(class_clauses)}
                ORDER BY c.start_date DESC, c.id DESC""",
            tuple(class_params),
        )
    )

    by_class: list[dict[str, Any]] = []
    matched_class_ids: list[int] = []
    course_buckets: dict[int, dict[str, Any]] = {}

    # Seed course buckets for matching courses so courses with 0 classes or 0 enrollments still aggregate cleanly
    course_clauses = ["1 = 1"]
    course_params: list[Any] = []
    if cid is not None:
        course_clauses.append("id = %s")
        course_params.append(cid)
    all_courses = serialize_rows(
        query_all(
            conn,
            f"""SELECT id, course_code AS courseCode, title, language_group AS languageGroup
                FROM courses WHERE {' AND '.join(course_clauses)} ORDER BY id ASC""",
            tuple(course_params),
        )
    )
    for co in all_courses:
        co_id = int(co["id"])
        course_buckets[co_id] = {
            "courseId": co_id,
            "courseCode": str(co["courseCode"]),
            "courseTitle": str(co["title"]),
            "languageGroup": str(co["languageGroup"]),
            "classesCount": 0,
            "newEnrollments": 0,
            "confirmedEnrollments": 0,
            "pendingEnrollments": 0,
            "transfersIn": 0,
            "transfersOut": 0,
            "reservesCount": 0,
            "activeWaitlist": 0,
            "totalCapacity": 0,
            "occupiedSeats": 0,
            "fillRatePercent": 0.0,
        }

    total_capacity = 0
    total_occupied = 0
    total_confirmed = 0
    open_or_ongoing = 0
    full_classes = 0

    for cl in class_rows:
        cl_id = int(cl["classId"])
        co_id = int(cl["courseId"])
        matched_class_ids.append(cl_id)
        max_s = int(cl.get("maxStudents") or 0)
        conf_c = int(cl.get("confirmedCount") or 0)
        pend_c = int(cl.get("pendingCount") or 0)
        occ = conf_c + pend_c
        rem = max(0, max_s - occ)
        fill_pct = round((occ * 100.0) / max_s, 2) if max_s > 0 else 0.0
        cl_status = str(cl["status"])

        if cl_status != "cancelled":
            total_capacity += max_s
            total_occupied += occ
            total_confirmed += conf_c
            if max_s > 0 and occ >= max_s:
                full_classes += 1
        if cl_status in {"open", "ongoing"}:
            open_or_ongoing += 1

        bucket = course_buckets.get(co_id)
        if bucket is not None:
            bucket["classesCount"] += 1
            if cl_status != "cancelled":
                bucket["totalCapacity"] += max_s
                bucket["occupiedSeats"] += occ
                bucket["confirmedEnrollments"] += conf_c
                bucket["pendingEnrollments"] += pend_c

        by_class.append(
            {
                "classId": cl_id,
                "classCode": str(cl["classCode"]),
                "courseId": co_id,
                "courseCode": str(cl["courseCode"]),
                "courseTitle": str(cl["courseTitle"]),
                "languageGroup": str(cl["languageGroup"]),
                "campusName": str(cl.get("campusName") or cl.get("campusLabel") or ""),
                "room": str(cl.get("room") or ""),
                "startDate": str(cl.get("startDate") or ""),
                "status": cl_status,
                "maxStudents": max_s,
                "confirmedCount": conf_c,
                "pendingCount": pend_c,
                "occupiedSeats": occ,
                "seatsRemaining": rem,
                "reservedCount": int(cl.get("reservedCount") or 0),
                "transferredOutCount": int(cl.get("transferredOutCount") or 0),
                "fillRatePercent": fill_pct,
                "capacityBand": _capacity_band(fill_pct, occ, max_s),
            }
        )

    # New enrollments in date window (scoped to matched classes)
    new_enr_total = 0
    new_enr_confirmed = 0
    new_enr_pending = 0
    new_enr_cancelled = 0
    active_distinct_students = 0
    transfers_count = 0
    reserves_count = 0
    reserve_returns_count = 0

    if matched_class_ids:
        cls_tuple = tuple(matched_class_ids)
        active_distinct_students = int(
            query_scalar(
                conn,
                "SELECT COUNT(DISTINCT student_id) FROM enrollments WHERE class_id IN %s AND status = 'confirmed'",
                (cls_tuple,),
            )
            or 0
        )

        # Enrollments in window
        enr_clauses = ["e.class_id IN %s"]
        enr_params: list[Any] = [cls_tuple]
        if fd is not None:
            enr_clauses.append("DATE(e.enrolled_at) >= %s")
            enr_params.append(fd)
        if td is not None:
            enr_clauses.append("DATE(e.enrolled_at) <= %s")
            enr_params.append(td)

        enr_agg = query_all(
            conn,
            f"""SELECT c.course_id AS courseId, e.status, COUNT(*) AS cnt
                FROM enrollments e
                JOIN classes c ON c.id = e.class_id
                WHERE {' AND '.join(enr_clauses)}
                GROUP BY c.course_id, e.status""",
            tuple(enr_params),
        )
        for row in enr_agg:
            cnt = int(row["cnt"] or 0)
            st_e = str(row["status"])
            co_id = int(row["courseId"])
            new_enr_total += cnt
            if st_e == "confirmed":
                new_enr_confirmed += cnt
            elif st_e == "pending":
                new_enr_pending += cnt
            elif st_e == "cancelled":
                new_enr_cancelled += cnt
            if co_id in course_buckets:
                course_buckets[co_id]["newEnrollments"] += cnt

        # Transfers in window (either from_class_id or to_class_id in matched classes)
        tr_clauses = ["(ct.from_class_id IN %s OR ct.to_class_id IN %s)"]
        tr_params: list[Any] = [cls_tuple, cls_tuple]
        if fd is not None:
            tr_clauses.append("DATE(ct.created_at) >= %s")
            tr_params.append(fd)
        if td is not None:
            tr_clauses.append("DATE(ct.created_at) <= %s")
            tr_params.append(td)

        tr_rows = query_all(
            conn,
            f"""SELECT ct.id, fc.course_id AS fromCourseId, tc.course_id AS toCourseId,
                       ct.from_class_id AS fromClassId, ct.to_class_id AS toClassId
                FROM class_transfers ct
                JOIN classes fc ON fc.id = ct.from_class_id
                JOIN classes tc ON tc.id = ct.to_class_id
                WHERE {' AND '.join(tr_clauses)}""",
            tuple(tr_params),
        )
        matched_set = set(matched_class_ids)
        transfers_count = len(tr_rows)
        for tr in tr_rows:
            f_co = int(tr["fromCourseId"])
            t_co = int(tr["toCourseId"])
            if int(tr["fromClassId"]) in matched_set and f_co in course_buckets:
                course_buckets[f_co]["transfersOut"] += 1
            if int(tr["toClassId"]) in matched_set and t_co in course_buckets:
                course_buckets[t_co]["transfersIn"] += 1

        # Reserves in window
        res_clauses = ["er.source_class_id IN %s"]
        res_params: list[Any] = [cls_tuple]
        if fd is not None:
            res_clauses.append("DATE(er.reserved_at) >= %s")
            res_params.append(fd)
        if td is not None:
            res_clauses.append("DATE(er.reserved_at) <= %s")
            res_params.append(td)

        res_rows = query_all(
            conn,
            f"""SELECT sc.course_id AS courseId, COUNT(*) AS cnt
                FROM enrollment_reserves er
                JOIN classes sc ON sc.id = er.source_class_id
                WHERE {' AND '.join(res_clauses)}
                GROUP BY sc.course_id""",
            tuple(res_params),
        )
        for rr in res_rows:
            cnt = int(rr["cnt"] or 0)
            reserves_count += cnt
            co_id = int(rr["courseId"])
            if co_id in course_buckets:
                course_buckets[co_id]["reservesCount"] += cnt

        # Reserve returns in window
        ret_clauses = ["er.returned_class_id IN %s", "er.status = 'returned'"]
        ret_params: list[Any] = [cls_tuple]
        if fd is not None:
            ret_clauses.append("DATE(er.returned_at) >= %s")
            ret_params.append(fd)
        if td is not None:
            ret_clauses.append("DATE(er.returned_at) <= %s")
            ret_params.append(td)
        reserve_returns_count = int(
            query_scalar(
                conn,
                f"SELECT COUNT(*) FROM enrollment_reserves er WHERE {' AND '.join(ret_clauses)}",
                tuple(ret_params),
            )
            or 0
        )

    # Active waitlist entries matching course / campus filters
    wl_clauses = ["w.status IN ('waiting', 'notified')"]
    wl_params: list[Any] = []
    if cid is not None:
        wl_clauses.append("w.course_id = %s")
        wl_params.append(cid)
    if cpid is not None:
        wl_clauses.append("(w.campus_id = %s OR w.campus_id IS NULL)")
        wl_params.append(cpid)
    wl_rows = query_all(
        conn,
        f"SELECT w.course_id AS courseId, COUNT(*) AS cnt FROM waitlist_entries w WHERE {' AND '.join(wl_clauses)} GROUP BY w.course_id",
        tuple(wl_params),
    )
    active_waitlist_total = 0
    for wr in wl_rows:
        cnt = int(wr["cnt"] or 0)
        active_waitlist_total += cnt
        co_id = int(wr["courseId"])
        if co_id in course_buckets:
            course_buckets[co_id]["activeWaitlist"] += cnt

    by_course: list[dict[str, Any]] = []
    for bucket in course_buckets.values():
        cap = int(bucket["totalCapacity"])
        occ = int(bucket["occupiedSeats"])
        bucket["fillRatePercent"] = round((occ * 100.0) / cap, 2) if cap > 0 else 0.0
        if (
            cid is not None
            or bucket["classesCount"] > 0
            or bucket["activeWaitlist"] > 0
            or bucket["newEnrollments"] > 0
        ):
            by_course.append(bucket)

    overall_fill = round((total_occupied * 100.0) / total_capacity, 2) if total_capacity > 0 else 0.0

    filter_courses = serialize_rows(
        query_all(conn, "SELECT id, course_code AS courseCode, title FROM courses ORDER BY id ASC")
    )
    filter_campuses = serialize_rows(
        query_all(conn, "SELECT id, campus_code AS campusCode, name FROM campuses ORDER BY id ASC")
    )

    return {
        "filters": filters,
        "kpis": {
            "newEnrollments": new_enr_total,
            "confirmedNewEnrollments": new_enr_confirmed,
            "pendingNewEnrollments": new_enr_pending,
            "cancelledNewEnrollments": new_enr_cancelled,
            "activeStudentsCount": active_distinct_students,
            "transfersCount": transfers_count,
            "reservesCount": reserves_count,
            "reserveReturnsCount": reserve_returns_count,
            "activeWaitlistCount": active_waitlist_total,
            "totalClasses": len(by_class),
            "openOrOngoingClasses": open_or_ongoing,
            "fullClassesCount": full_classes,
            "totalCapacity": total_capacity,
            "totalOccupiedSeats": total_occupied,
            "totalConfirmedSeats": total_confirmed,
            "overallFillRatePercent": overall_fill,
        },
        "byCourse": by_course,
        "byClass": by_class,
        "filterOptions": {
            "courses": filter_courses,
            "campuses": filter_campuses,
        },
    }


def build_learning_and_teaching_report(
    conn: Connection, filters: dict[str, Any]
) -> dict[str, Any]:
    """Build QT03 learning outcomes (KQ03 attendance + Rule 07 pass rates + certs) & approved teaching hours (Rule 14)."""
    fd: str | None = filters["fromDate"]
    td: str | None = filters["toDate"]
    cid: int | None = filters["courseId"]
    cpid: int | None = filters["campusId"]
    tid: int | None = filters.get("teacherId")

    # ── 1. Learning Outcomes & Attendance by Class ────────────────────────────
    class_clauses = ["c.status <> 'cancelled'"]
    class_params: list[Any] = []
    if cid is not None:
        class_clauses.append("c.course_id = %s")
        class_params.append(cid)
    if cpid is not None:
        class_clauses.append("r.campus_id = %s")
        class_params.append(cpid)
    if tid is not None:
        class_clauses.append(
            "(c.teacher_id = %s OR EXISTS (SELECT 1 FROM teacher_timesheets tt2 JOIN schedules s2 ON s2.id = tt2.schedule_id WHERE s2.class_id = c.id AND tt2.teacher_id = %s))"
        )
        class_params.extend([tid, tid])

    class_rows = serialize_rows(
        query_all(
            conn,
            f"""SELECT c.id AS classId,
                       c.class_code AS classCode,
                       c.course_id AS courseId,
                       co.course_code AS courseCode,
                       co.title AS courseTitle,
                       co.min_attendance_percent AS minAttendancePercent,
                       co.passing_score AS passingScore,
                       co.midterm_weight AS midtermWeight,
                       co.final_weight AS finalWeight,
                       c.teacher_id AS teacherId,
                       t.full_name AS teacherName,
                       c.status
                FROM classes c
                JOIN courses co ON co.id = c.course_id
                LEFT JOIN rooms r ON r.id = c.room_id
                LEFT JOIN teachers t ON t.id = c.teacher_id
                WHERE {' AND '.join(class_clauses)}
                ORDER BY c.start_date DESC, c.id DESC""",
            tuple(class_params),
        )
    )

    learning_by_class: list[dict[str, Any]] = []
    total_evaluated = 0
    total_passed = 0
    total_failed = 0
    total_incomplete = 0
    total_issued_certs = 0
    total_at_risk = 0
    global_attended_sessions = 0
    global_marked_sessions = 0

    for cl in class_rows:
        cl_id = int(cl["classId"])
        passing_score = float(cl["passingScore"] if cl.get("passingScore") is not None else 5.0)
        mid_w = int(cl["midtermWeight"] if cl.get("midtermWeight") is not None else 40)
        fin_w = int(cl["finalWeight"] if cl.get("finalWeight") is not None else 60)

        # Reuse KQ03 single-source-of-truth attendance engine (excludes cancelled/rescheduled!)
        att_data = load_class_attendance_analytics(conn, cl_id)
        cls_attended = 0
        cls_marked = 0
        cls_at_risk = 0
        if att_data is not None:
            for st_att in att_data.get("students", []):
                cls_attended += int(st_att.get("attendedCount") or 0)
                cls_marked += int(st_att.get("markedSessions") or 0)
                if st_att.get("warningLevel") in {"warning", "critical"}:
                    cls_at_risk += 1

        global_attended_sessions += cls_attended
        global_marked_sessions += cls_marked
        total_at_risk += cls_at_risk
        cls_att_rate = (
            round((cls_attended * 100.0) / cls_marked, 2) if cls_marked > 0 else None
        )

        # Evaluate grades & issued certificates for confirmed enrollments in this class
        enr_rows = query_all(
            conn,
            """SELECT e.id AS enrollmentId,
                      g.midterm_score AS midtermScore,
                      g.final_score AS finalScore,
                      g.overall_score AS overallScore,
                      (cert.id IS NOT NULL AND cert.status = 'issued') AS hasIssuedCert
               FROM enrollments e
               LEFT JOIN grades g ON g.enrollment_id = e.id
               LEFT JOIN certificates cert ON cert.enrollment_id = e.id
               WHERE e.class_id = %s AND e.status = 'confirmed'""",
            (cl_id,),
        )

        cls_graded = 0
        cls_passed = 0
        cls_failed = 0
        cls_incomplete = 0
        cls_certs = 0

        for er in enr_rows:
            if int(er.get("hasIssuedCert") or 0) == 1:
                cls_certs += 1
            mid_val = float(er["midtermScore"]) if er.get("midtermScore") is not None else None
            fin_val = float(er["finalScore"]) if er.get("finalScore") is not None else None
            missing_req = (mid_w > 0 and mid_val is None) or (fin_w > 0 and fin_val is None)
            if missing_req:
                cls_incomplete += 1
                continue
            total_w = mid_w + fin_w
            if total_w > 0:
                overall = round(((mid_val or 0.0) * mid_w + (fin_val or 0.0) * fin_w) / float(total_w), 2)
            elif er.get("overallScore") is not None:
                overall = round(float(er["overallScore"]), 2)
            else:
                cls_incomplete += 1
                continue

            cls_graded += 1
            if overall >= passing_score:
                cls_passed += 1
            else:
                cls_failed += 1

        total_evaluated += cls_graded
        total_passed += cls_passed
        total_failed += cls_failed
        total_incomplete += cls_incomplete
        total_issued_certs += cls_certs

        cls_pass_rate = (
            round((cls_passed * 100.0) / cls_graded, 2) if cls_graded > 0 else None
        )

        learning_by_class.append(
            {
                "classId": cl_id,
                "classCode": str(cl["classCode"]),
                "courseCode": str(cl["courseCode"]),
                "courseTitle": str(cl["courseTitle"]),
                "teacherName": cl.get("teacherName"),
                "status": str(cl["status"]),
                "confirmedStudents": len(enr_rows),
                "averageAttendanceRatePercent": cls_att_rate,
                "atRiskStudentsCount": cls_at_risk,
                "gradedCount": cls_graded,
                "passedCount": cls_passed,
                "failedCount": cls_failed,
                "incompleteCount": cls_incomplete,
                "passRatePercent": cls_pass_rate,
                "issuedCertificatesCount": cls_certs,
            }
        )

    # ── 2. Approved Actual Teaching Hours (Rule 14: primary + substitute, cancelled=0) ─
    ts_clauses = [
        "tt.status = 'approved'",
        "s.schedule_type = 'class_session'",
        "s.session_status NOT IN ('cancelled', 'rescheduled')",
    ]
    ts_params: list[Any] = []
    if fd is not None:
        ts_clauses.append("s.event_date >= %s")
        ts_params.append(fd)
    if td is not None:
        ts_clauses.append("s.event_date <= %s")
        ts_params.append(td)
    if cid is not None:
        ts_clauses.append("c.course_id = %s")
        ts_params.append(cid)
    if cpid is not None:
        ts_clauses.append("r.campus_id = %s")
        ts_params.append(cpid)
    if tid is not None:
        ts_clauses.append("tt.teacher_id = %s")
        ts_params.append(tid)

    ts_rows = query_all(
        conn,
        f"""SELECT tt.teacher_id AS teacherId,
                   t.teacher_code AS teacherCode,
                   t.full_name AS fullName,
                   t.specialization,
                   CASE
                     WHEN tt.assignment_role = 'substitute'
                          OR sa.assignment_role = 'substitute'
                          OR (c.teacher_id IS NOT NULL AND tt.teacher_id <> c.teacher_id)
                     THEN 'substitute'
                     ELSE 'primary'
                   END AS effectiveRole,
                   tt.taught_minutes AS taughtMinutes
            FROM teacher_timesheets tt
            JOIN teachers t ON t.id = tt.teacher_id
            JOIN schedules s ON s.id = tt.schedule_id
            JOIN classes c ON c.id = s.class_id
            LEFT JOIN rooms r ON r.id = COALESCE(s.room_id, c.room_id)
            LEFT JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
            WHERE {' AND '.join(ts_clauses)}
            ORDER BY tt.teacher_id ASC, s.event_date ASC, tt.id ASC""",
        tuple(ts_params),
    )

    teacher_buckets: dict[int, dict[str, Any]] = {}
    t_clauses = ["is_active = 1"]
    t_params: list[Any] = []
    if tid is not None:
        t_clauses.append("id = %s")
        t_params.append(tid)
    for t_row in serialize_rows(
        query_all(
            conn,
            f"SELECT id, teacher_code AS teacherCode, full_name AS fullName, specialization FROM teachers WHERE {' AND '.join(t_clauses)} ORDER BY id ASC",
            tuple(t_params),
        )
    ):
        t_id = int(t_row["id"])
        teacher_buckets[t_id] = {
            "teacherId": t_id,
            "teacherCode": str(t_row["teacherCode"]),
            "fullName": str(t_row["fullName"]),
            "specialization": str(t_row["specialization"]),
            "approvedSessionsCount": 0,
            "primarySessionsCount": 0,
            "substituteSessionsCount": 0,
            "primaryMinutes": 0,
            "substituteMinutes": 0,
            "totalMinutes": 0,
            "primaryHours": 0.0,
            "substituteHours": 0.0,
            "totalHours": 0.0,
        }

    total_approved_sessions = 0
    total_primary_min = 0
    total_sub_min = 0

    for tr in ts_rows:
        t_id = int(tr["teacherId"])
        mins = int(tr.get("taughtMinutes") or 0)
        eff_role = str(tr["effectiveRole"])
        if t_id not in teacher_buckets:
            teacher_buckets[t_id] = {
                "teacherId": t_id,
                "teacherCode": str(tr["teacherCode"]),
                "fullName": str(tr["fullName"]),
                "specialization": str(tr["specialization"]),
                "approvedSessionsCount": 0,
                "primarySessionsCount": 0,
                "substituteSessionsCount": 0,
                "primaryMinutes": 0,
                "substituteMinutes": 0,
                "totalMinutes": 0,
                "primaryHours": 0.0,
                "substituteHours": 0.0,
                "totalHours": 0.0,
            }
        b = teacher_buckets[t_id]
        b["approvedSessionsCount"] += 1
        total_approved_sessions += 1
        if eff_role == "substitute":
            b["substituteSessionsCount"] += 1
            b["substituteMinutes"] += mins
            total_sub_min += mins
        else:
            b["primarySessionsCount"] += 1
            b["primaryMinutes"] += mins
            total_primary_min += mins

    teaching_by_teacher: list[dict[str, Any]] = []
    for b in teacher_buckets.values():
        b["totalMinutes"] = int(b["primaryMinutes"]) + int(b["substituteMinutes"])
        b["primaryHours"] = round(int(b["primaryMinutes"]) / 60.0, 2)
        b["substituteHours"] = round(int(b["substituteMinutes"]) / 60.0, 2)
        b["totalHours"] = round(int(b["totalMinutes"]) / 60.0, 2)
        teaching_by_teacher.append(b)

    teaching_by_teacher.sort(key=lambda x: (-int(x["totalMinutes"]), int(x["teacherId"])))

    total_approved_min = total_primary_min + total_sub_min
    avg_att_rate = (
        round((global_attended_sessions * 100.0) / global_marked_sessions, 2)
        if global_marked_sessions > 0
        else None
    )
    overall_pass_rate = (
        round((total_passed * 100.0) / total_evaluated, 2)
        if total_evaluated > 0
        else None
    )

    filter_courses = serialize_rows(
        query_all(conn, "SELECT id, course_code AS courseCode, title FROM courses ORDER BY id ASC")
    )
    filter_campuses = serialize_rows(
        query_all(conn, "SELECT id, campus_code AS campusCode, name FROM campuses ORDER BY id ASC")
    )
    filter_teachers = serialize_rows(
        query_all(
            conn,
            "SELECT id, teacher_code AS teacherCode, full_name AS fullName FROM teachers WHERE is_active = 1 ORDER BY id ASC",
        )
    )

    return {
        "filters": filters,
        "kpis": {
            "totalEvaluatedEnrollments": total_evaluated,
            "passedCount": total_passed,
            "failedCount": total_failed,
            "incompleteGradesCount": total_incomplete,
            "passRatePercent": overall_pass_rate,
            "issuedCertificatesCount": total_issued_certs,
            "averageAttendanceRatePercent": avg_att_rate,
            "studentsAtRiskCount": total_at_risk,
            "approvedTeachingSessions": total_approved_sessions,
            "totalApprovedMinutes": total_approved_min,
            "totalApprovedHours": round(total_approved_min / 60.0, 2),
            "primaryApprovedMinutes": total_primary_min,
            "primaryApprovedHours": round(total_primary_min / 60.0, 2),
            "substituteApprovedMinutes": total_sub_min,
            "substituteApprovedHours": round(total_sub_min / 60.0, 2),
        },
        "learningByClass": learning_by_class,
        "teachingByTeacher": teaching_by_teacher,
        "filterOptions": {
            "courses": filter_courses,
            "campuses": filter_campuses,
            "teachers": filter_teachers,
        },
    }


def build_tuition_reconciliation_report(
    conn: Connection, filters: dict[str, Any]
) -> dict[str, Any]:
    """Build voucher-backed tuition reconciliation rows for QT05 exports (Rule 06 & BUG-10/11)."""
    fd: str | None = filters["fromDate"]
    td: str | None = filters["toDate"]
    cid: int | None = filters["courseId"]
    cpid: int | None = filters["campusId"]

    clauses = ["1 = 1"]
    params: list[Any] = []
    if fd is not None:
        clauses.append("COALESCE(DATE(ti.paid_at), ti.due_date) >= %s")
        params.append(fd)
    if td is not None:
        clauses.append("COALESCE(DATE(ti.paid_at), ti.due_date) <= %s")
        params.append(td)
    if cid is not None:
        clauses.append("c.course_id = %s")
        params.append(cid)
    if cpid is not None:
        clauses.append("r.campus_id = %s")
        params.append(cpid)

    raw_invoices = serialize_rows(
        query_all(
            conn,
            f"""SELECT ti.id,
                       ti.invoice_code AS invoiceCode,
                       ti.enrollment_id AS enrollmentId,
                       e.status AS enrollmentStatus,
                       st.student_code AS studentCode,
                       st.full_name AS studentName,
                       c.class_code AS classCode,
                       co.course_code AS courseCode,
                       co.title AS courseTitle,
                       ti.amount_due AS amountDue,
                       ti.amount_paid AS amountPaid,
                       {INVOICE_AGGREGATE_COLUMNS_SQL},
                       ti.payment_status AS paymentStatus,
                       ti.due_date AS dueDate,
                       ti.paid_at AS paidAt
                FROM tuition_invoices ti
                JOIN enrollments e ON e.id = ti.enrollment_id
                JOIN students st ON st.id = e.student_id
                JOIN classes c ON c.id = e.class_id
                JOIN courses co ON co.id = c.course_id
                LEFT JOIN rooms r ON r.id = c.room_id
                WHERE {' AND '.join(clauses)}
                ORDER BY ti.id DESC""",
            tuple(params),
        )
    )
    items = [enrich_invoice_row(inv) for inv in raw_invoices]

    summary = {
        "totalInvoices": len(items),
        "totalAmountDue": sum(int(i["amountDue"]) for i in items),
        "totalAmountPaid": sum(int(i["amountPaid"]) for i in items),
        "totalDisbursedRefund": sum(int(i["disbursedRefundAmount"]) for i in items),
        "totalPendingPayout": sum(int(i["pendingPayoutAmount"]) for i in items),
        "totalNetPaid": sum(int(i["netPaid"]) for i in items),
        "totalRemainingBalance": sum(int(i["remainingBalance"]) for i in items),
    }
    return {"filters": filters, "summary": summary, "items": items}
