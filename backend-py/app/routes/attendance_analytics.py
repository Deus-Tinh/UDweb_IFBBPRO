"""KQ03: Tỷ lệ chuyên cần & cảnh báo vắng theo lớp, toàn trung tâm và học viên."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.attendance_metrics import (
    compute_student_class_attendance_metrics,
    load_class_attendance_analytics,
)
from app.core.auth import (
    require_auth,
    require_roles,
    resolve_teacher_class_access,
)
from app.db import get_db, query_all, serialize_rows
from app.responses import ApiError, parse_strict_bool, parse_strict_int, success_response

router = APIRouter(tags=["attendance-analytics"])

_ALLOWED_ALERT_LEVELS = frozenset({"all", "warning", "critical"})
_SEVERITY_ORDER = {"critical": 0, "warning": 1, "none": 2}


@router.get("/classes/{class_id}/attendance-summary")
def get_class_attendance_summary(
    class_id: int,
    request: Request,
    warningOnly: str = Query(default="false"),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff", "teacher"))

    scope = resolve_teacher_class_access(conn, user, class_id)
    if scope == "substitute":
        raise ApiError(
            "CLASS_ACCESS_DENIED",
            "Giáo viên dạy thay không có quyền xem thống kê chuyên cần toàn khóa của lớp.",
            403,
        )

    parsed_warn = parse_strict_bool(warningOnly)
    if parsed_warn is None:
        raise ApiError("VALIDATION_ERROR", "Tham số warningOnly phải là true hoặc false.", 400)

    analytics = load_class_attendance_analytics(conn, class_id, warning_only=parsed_warn)
    if analytics is None:
        raise ApiError("NOT_FOUND", "Không tìm thấy lớp học.", 404)

    return success_response(analytics)


@router.get("/staff/attendance-alerts")
def list_staff_attendance_alerts(
    request: Request,
    classId: int | None = Query(default=None),
    courseId: int | None = Query(default=None),
    level: str = Query(default="all"),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    level_clean = level.strip().lower()
    if level_clean not in _ALLOWED_ALERT_LEVELS:
        raise ApiError(
            "VALIDATION_ERROR",
            "Mức cảnh báo chỉ chấp nhận 'all', 'warning' hoặc 'critical'.",
            400,
        )

    where_parts = ["c.status IN ('open', 'ongoing')"]
    params: list[Any] = []
    if classId is not None and classId > 0:
        where_parts.append("c.id = %s")
        params.append(classId)
    if courseId is not None and courseId > 0:
        where_parts.append("c.course_id = %s")
        params.append(courseId)

    class_rows = query_all(
        conn,
        f"SELECT c.id FROM classes c WHERE {' AND '.join(where_parts)} ORDER BY c.id ASC",
        params or None,
    )

    alerts: list[dict[str, Any]] = []
    for row in class_rows:
        analytics = load_class_attendance_analytics(conn, int(row["id"]), warning_only=True)
        if not analytics:
            continue
        cls_info = analytics["classInfo"]
        for st in analytics["students"]:
            if level_clean != "all" and st["warningLevel"] != level_clean:
                continue
            alerts.append(
                {
                    **st,
                    "classId": int(cls_info["id"]),
                    "classCode": cls_info["classCode"],
                    "courseId": int(cls_info["courseId"]),
                    "courseTitle": cls_info["courseTitle"],
                    "teacherName": cls_info.get("teacherName"),
                }
            )

    alerts.sort(
        key=lambda item: (
            _SEVERITY_ORDER.get(item["warningLevel"], 9),
            item["attendanceRate"] if item["attendanceRate"] is not None else 999.0,
            str(item.get("classCode") or ""),
            str(item.get("studentCode") or ""),
        )
    )

    critical_count = sum(1 for a in alerts if a["warningLevel"] == "critical")
    warning_count = sum(1 for a in alerts if a["warningLevel"] == "warning")

    return success_response(
        {
            "items": alerts,
            "summary": {
                "totalAlerts": len(alerts),
                "criticalCount": critical_count,
                "warningCount": warning_count,
            },
        }
    )


@router.get("/student/attendance-summary")
def get_student_attendance_summary(
    request: Request,
    studentId: str | None = Query(default=None),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "student"))

    target_student_id: int | None
    if user["role"] == "admin":
        if studentId is not None and studentId.strip() != "":
            parsed_sid = parse_strict_int(studentId)
            if parsed_sid is None or parsed_sid <= 0:
                raise ApiError("VALIDATION_ERROR", "studentId không hợp lệ.", 400)
            target_student_id = parsed_sid
        else:
            first_st = query_all(conn, "SELECT id FROM students ORDER BY id ASC LIMIT 1")
            target_student_id = int(first_st[0]["id"]) if first_st else None
    else:
        if user.get("studentId") is None:
            raise ApiError(
                "PROFILE_NOT_LINKED",
                "Tài khoản học viên chưa liên kết hồ sơ học tập.",
                403,
            )
        target_student_id = int(user["studentId"])

    if target_student_id is None:
        return success_response(
            {
                "studentId": None,
                "summary": {"totalClasses": 0, "warningCount": 0, "criticalCount": 0},
                "classes": [],
            }
        )

    enrollments = serialize_rows(
        query_all(
            conn,
            """SELECT e.id AS enrollmentId, e.student_id AS studentId,
                      e.class_id AS classId, e.enrolled_at AS enrolledAt,
                      st.student_code AS studentCode, st.full_name AS fullName,
                      st.phone, st.email,
                      c.class_code AS classCode, c.status AS classStatus,
                      co.id AS courseId, co.title AS courseTitle,
                      co.min_attendance_percent AS minAttendancePercent
               FROM enrollments e
               JOIN students st ON st.id = e.student_id
               JOIN classes c ON c.id = e.class_id
               JOIN courses co ON co.id = c.course_id
               WHERE e.student_id = %s AND e.status = 'confirmed'
               ORDER BY c.id ASC""",
            (target_student_id,),
        )
    )

    class_summaries: list[dict[str, Any]] = []
    for enr in enrollments:
        cid = int(enr["classId"])
        min_pct = int(enr.get("minAttendancePercent") or 80)
        sessions = serialize_rows(
            query_all(
                conn,
                """SELECT s.id, s.schedule_code AS scheduleCode, s.title,
                          s.event_date AS eventDate, s.time_slot AS timeSlot,
                          s.session_status AS sessionStatus,
                          COALESCE(s.start_at, TIMESTAMP(s.event_date, '00:00:00')) AS effectiveStartAt,
                          COALESCE(s.end_at, TIMESTAMP(s.event_date, '23:59:59')) AS effectiveEndAt,
                          (COALESCE(s.start_at, TIMESTAMP(s.event_date, '00:00:00')) <= NOW()) AS isOccurred
                   FROM schedules s
                   WHERE s.class_id = %s AND s.schedule_type = 'class_session'
                   ORDER BY COALESCE(s.start_at, TIMESTAMP(s.event_date, '00:00:00')) ASC, s.id ASC""",
                (cid,),
            )
        )
        att_rows = query_all(
            conn,
            "SELECT schedule_id, status FROM attendance WHERE class_id = %s AND student_id = %s",
            (cid, target_student_id),
        )
        att_map = {int(r["schedule_id"]): str(r["status"]) for r in att_rows}
        metrics = compute_student_class_attendance_metrics(
            enrollment=enr,
            sessions=sessions,
            attendance_by_schedule=att_map,
            min_attendance_percent=min_pct,
        )
        class_summaries.append(
            {
                **metrics,
                "classId": cid,
                "classCode": enr["classCode"],
                "classStatus": enr["classStatus"],
                "courseId": int(enr["courseId"]),
                "courseTitle": enr["courseTitle"],
            }
        )

    critical_count = sum(1 for c in class_summaries if c["warningLevel"] == "critical")
    warning_count = sum(1 for c in class_summaries if c["warningLevel"] == "warning")

    return success_response(
        {
            "studentId": target_student_id,
            "summary": {
                "totalClasses": len(class_summaries),
                "warningCount": warning_count,
                "criticalCount": critical_count,
            },
            "classes": class_summaries,
        }
    )
