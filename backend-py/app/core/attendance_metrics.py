"""KQ03: Single-source-of-truth attendance rate & absence warning engine.

Rules enforced (KQ03 & Business Rule 07):
  - Only count active class sessions (schedule_type='class_session', session_status NOT IN ('cancelled','rescheduled')).
  - Only count sessions belonging to the student's enrollment window (session end_at / date >= enrollment enrolled_at).
  - Do not count future unmarked sessions as absences; surface them separately as upcomingSessions.
  - Count both 'present' and 'late' as attended; 'absent_excused' and 'absent_unexcused' as absent.
  - Evaluate warningLevel ('none' | 'warning' | 'critical') against courses.min_attendance_percent,
    consecutive absences, and unexcused absences.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pymysql.connections import Connection

from app.db import query_all, serialize_rows

_EXCLUDED_SESSION_STATUSES = frozenset({"cancelled", "rescheduled"})
_ATTENDED_STATUSES = frozenset({"present", "late"})
_ABSENT_STATUSES = frozenset({"absent_excused", "absent_unexcused"})
_SEVERITY_ORDER = {"critical": 0, "warning": 1, "none": 2}


def _to_dt(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    text = str(value).strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(text[:19], fmt)
        except ValueError:
            continue
    return None


def _session_in_enrollment_window(
    session: dict[str, Any], enrolled_at: datetime | None
) -> bool:
    if enrolled_at is None:
        return True
    session_end = _to_dt(session.get("effectiveEndAt"))
    if session_end is None:
        return True
    return session_end >= enrolled_at


def compute_student_class_attendance_metrics(
    *,
    enrollment: dict[str, Any],
    sessions: list[dict[str, Any]],
    attendance_by_schedule: dict[int, str],
    min_attendance_percent: int,
) -> dict[str, Any]:
    """Compute exact KQ03 attendance metrics & absence warnings for one student enrollment."""
    enrolled_dt = _to_dt(enrollment.get("enrolledAt"))

    excluded_cancelled = 0
    excluded_before_enrollment = 0
    eligible_occurred = 0
    upcoming_sessions = 0

    present_count = 0
    late_count = 0
    absent_excused = 0
    absent_unexcused = 0
    unmarked_occurred = 0

    marked_statuses_chrono: list[str] = []

    for sch in sessions:
        status_str = str(sch.get("sessionStatus") or "scheduled")
        if status_str in _EXCLUDED_SESSION_STATUSES:
            excluded_cancelled += 1
            continue

        if not _session_in_enrollment_window(sch, enrolled_dt):
            excluded_before_enrollment += 1
            continue

        sch_id = int(sch["id"])
        att_status = attendance_by_schedule.get(sch_id)
        is_occurred = bool(sch.get("isOccurred"))

        if not is_occurred and att_status is None:
            upcoming_sessions += 1
            continue

        eligible_occurred += 1
        if att_status is None:
            unmarked_occurred += 1
            continue

        marked_statuses_chrono.append(att_status)
        if att_status == "present":
            present_count += 1
        elif att_status == "late":
            late_count += 1
        elif att_status == "absent_excused":
            absent_excused += 1
        elif att_status == "absent_unexcused":
            absent_unexcused += 1

    marked_sessions = len(marked_statuses_chrono)
    attended_count = present_count + late_count
    total_absent = absent_excused + absent_unexcused

    # Compute trailing/current and max consecutive absences (most relevant: trailing & max)
    max_consecutive_absences = 0
    current_streak = 0
    for st in marked_statuses_chrono:
        if st in _ABSENT_STATUSES:
            current_streak += 1
            if current_streak > max_consecutive_absences:
                max_consecutive_absences = current_streak
        else:
            current_streak = 0
    trailing_consecutive_absences = current_streak

    attendance_rate: float | None = (
        round((attended_count * 100.0) / marked_sessions, 2)
        if marked_sessions > 0
        else None
    )

    meets_requirement = (
        True if attendance_rate is None else attendance_rate >= float(min_attendance_percent)
    )

    warning_level = "none"
    warning_reasons: list[str] = []

    if marked_sessions > 0:
        assert attendance_rate is not None
        is_critical = False
        is_warning = False

        if attendance_rate < float(min_attendance_percent):
            is_critical = True
            warning_reasons.append(
                f"Tỷ lệ chuyên cần {attendance_rate:.1f}% thấp hơn mức tối thiểu {min_attendance_percent}% của khóa học."
            )
        if absent_unexcused >= 3:
            is_critical = True
            warning_reasons.append(
                f"Vắng không phép {absent_unexcused} buổi (ngưỡng nghiêm trọng >= 3 buổi)."
            )
        if trailing_consecutive_absences >= 3 or max_consecutive_absences >= 3:
            is_critical = True
            streak_val = max(trailing_consecutive_absences, max_consecutive_absences)
            warning_reasons.append(
                f"Vắng liên tiếp {streak_val} buổi thực học."
            )

        if not is_critical:
            buffer_threshold = min(100.0, float(min_attendance_percent) + 10.0)
            if total_absent >= 1 and attendance_rate < buffer_threshold:
                is_warning = True
                warning_reasons.append(
                    f"Tỷ lệ chuyên cần {attendance_rate:.1f}% sắp chạm ngưỡng tối thiểu {min_attendance_percent}%."
                )
            if absent_unexcused == 2:
                is_warning = True
                warning_reasons.append("Đã vắng không phép 2 buổi.")
            if max(trailing_consecutive_absences, max_consecutive_absences) == 2:
                is_warning = True
                warning_reasons.append("Đã vắng liên tiếp 2 buổi thực học.")

        if is_critical:
            warning_level = "critical"
        elif is_warning:
            warning_level = "warning"

    return {
        "enrollmentId": int(enrollment["enrollmentId"]),
        "studentId": int(enrollment["studentId"]),
        "studentCode": enrollment.get("studentCode"),
        "fullName": enrollment.get("fullName"),
        "phone": enrollment.get("phone"),
        "email": enrollment.get("email"),
        "enrolledAt": enrollment.get("enrolledAt"),
        "eligibleOccurredSessions": eligible_occurred,
        "markedSessions": marked_sessions,
        "unmarkedSessions": unmarked_occurred,
        "upcomingSessions": upcoming_sessions,
        "excludedCancelledSessions": excluded_cancelled,
        "excludedBeforeEnrollmentSessions": excluded_before_enrollment,
        "presentCount": present_count,
        "lateCount": late_count,
        "attendedCount": attended_count,
        "absentExcusedCount": absent_excused,
        "absentUnexcusedCount": absent_unexcused,
        "totalAbsentCount": total_absent,
        "consecutiveAbsences": trailing_consecutive_absences,
        "maxConsecutiveAbsences": max_consecutive_absences,
        "attendanceRate": attendance_rate,
        "minAttendancePercent": int(min_attendance_percent),
        "meetsAttendanceRequirement": meets_requirement,
        "warningLevel": warning_level,
        "warningReasons": warning_reasons,
    }


def load_class_attendance_analytics(
    conn: Connection,
    class_id: int,
    *,
    warning_only: bool = False,
) -> dict[str, Any] | None:
    """Load complete KQ03 attendance summary for a single class."""
    cls_rows = serialize_rows(
        query_all(
            conn,
            """SELECT c.id, c.class_code AS classCode, c.status AS classStatus,
                      c.course_id AS courseId, co.course_code AS courseCode,
                      co.title AS courseTitle, co.min_attendance_percent AS minAttendancePercent,
                      t.full_name AS teacherName
               FROM classes c
               JOIN courses co ON co.id = c.course_id
               LEFT JOIN teachers t ON t.id = c.teacher_id
               WHERE c.id = %s LIMIT 1""",
            (class_id,),
        )
    )
    if not cls_rows:
        return None
    cls_info = cls_rows[0]
    min_pct = int(cls_info.get("minAttendancePercent") or 80)
    cls_info["minAttendancePercent"] = min_pct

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
            (class_id,),
        )
    )

    enrollments = serialize_rows(
        query_all(
            conn,
            """SELECT e.id AS enrollmentId, e.student_id AS studentId,
                      e.enrolled_at AS enrolledAt,
                      st.student_code AS studentCode, st.full_name AS fullName,
                      st.phone, st.email
               FROM enrollments e
               JOIN students st ON st.id = e.student_id
               WHERE e.class_id = %s AND e.status = 'confirmed'
               ORDER BY st.student_code ASC""",
            (class_id,),
        )
    )

    att_rows = query_all(
        conn,
        """SELECT student_id, schedule_id, status
           FROM attendance
           WHERE class_id = %s""",
        (class_id,),
    )
    att_by_student: dict[int, dict[int, str]] = {}
    for row in att_rows:
        sid = int(row["student_id"])
        sch_id = int(row["schedule_id"])
        att_by_student.setdefault(sid, {})[sch_id] = str(row["status"])

    all_student_metrics: list[dict[str, Any]] = []
    for enr in enrollments:
        sid = int(enr["studentId"])
        metrics = compute_student_class_attendance_metrics(
            enrollment=enr,
            sessions=sessions,
            attendance_by_schedule=att_by_student.get(sid, {}),
            min_attendance_percent=min_pct,
        )
        all_student_metrics.append(metrics)

    all_student_metrics.sort(
        key=lambda item: (
            _SEVERITY_ORDER.get(item["warningLevel"], 9),
            item["attendanceRate"] if item["attendanceRate"] is not None else 999.0,
            str(item.get("studentCode") or ""),
        )
    )

    rated_values = [
        float(m["attendanceRate"])
        for m in all_student_metrics
        if m["attendanceRate"] is not None
    ]
    avg_rate = round(sum(rated_values) / len(rated_values), 2) if rated_values else None
    critical_count = sum(1 for m in all_student_metrics if m["warningLevel"] == "critical")
    warning_count = sum(1 for m in all_student_metrics if m["warningLevel"] == "warning")
    ok_count = sum(1 for m in all_student_metrics if m["warningLevel"] == "none")

    excluded_cancelled_total = sum(
        1 for s in sessions if str(s.get("sessionStatus") or "") in _EXCLUDED_SESSION_STATUSES
    )
    active_occurred_total = sum(
        1
        for s in sessions
        if str(s.get("sessionStatus") or "") not in _EXCLUDED_SESSION_STATUSES
        and bool(s.get("isOccurred"))
    )
    upcoming_total = sum(
        1
        for s in sessions
        if str(s.get("sessionStatus") or "") not in _EXCLUDED_SESSION_STATUSES
        and not bool(s.get("isOccurred"))
    )

    filtered_students = (
        [m for m in all_student_metrics if m["warningLevel"] != "none"]
        if warning_only
        else all_student_metrics
    )

    return {
        "classInfo": cls_info,
        "sessionBreakdown": {
            "totalScheduled": len(sessions),
            "activeOccurred": active_occurred_total,
            "upcoming": upcoming_total,
            "excludedCancelledOrRescheduled": excluded_cancelled_total,
        },
        "summary": {
            "totalConfirmedStudents": len(all_student_metrics),
            "averageAttendanceRate": avg_rate,
            "okCount": ok_count,
            "warningCount": warning_count,
            "criticalCount": critical_count,
        },
        "students": filtered_students,
    }
