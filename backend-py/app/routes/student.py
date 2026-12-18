from __future__ import annotations

import sys
from typing import Any

import pymysql
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.core.auth import (
    assert_student_enrolled_class,
    require_auth,
    require_roles,
)
from app.core.schedule_helpers import (
    enrich_schedule_row,
    evaluate_schedule_checkin_state,
    format_checkin_closed_message,
)
from app.core.tuition_helpers import INVOICE_AGGREGATE_COLUMNS_SQL, enrich_invoice_row
from app.db import (
    begin_tx,
    commit_tx,
    execute_stmt,
    get_db,
    in_transaction,
    query_all,
    query_one,
    rollback_tx,
    serialize_rows,
)
from app.responses import ApiError, get_json_body, parse_strict_int, success_response

router = APIRouter(prefix="/student", tags=["student"])


def _resolve_student_context(
    conn: Connection, request: Request
) -> tuple[dict[str, Any], bool, list[dict[str, Any]], int | None]:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "student"))

    is_admin = user["role"] == "admin"
    available_students: list[dict[str, Any]] = []
    student_id: int | None = user["studentId"]

    if is_admin:
        available_students = serialize_rows(
            query_all(
                conn,
                "SELECT id, student_code AS studentCode, full_name AS fullName, phone, email, status FROM students ORDER BY id ASC",
            )
        )
        raw_req_sid = request.query_params.get("studentId")
        req_sid = parse_strict_int(raw_req_sid) if raw_req_sid is not None else None
        if req_sid is not None and req_sid > 0:
            student_id = req_sid
        elif available_students:
            student_id = int(available_students[0]["id"])

    return user, is_admin, available_students, student_id


@router.get("/dashboard")
def student_dashboard(
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    _, is_admin, available_students, student_id = _resolve_student_context(conn, request)

    if not is_admin and student_id is None:
        raise ApiError(
            "PROFILE_NOT_LINKED",
            "Tài khoản học viên chưa liên kết hồ sơ học viên hợp lệ.",
            403,
        )

    if student_id is None:
        return success_response(
            {
                "activeStudentId": None,
                "availableStudents": available_students,
                "classes": [],
                "schedules": [],
                "attendance": [],
                "grades": [],
                "tuitionInvoices": [],
            }
        )

    classes = serialize_rows(
        query_all(
            conn,
            """SELECT c.id, c.class_code AS classCode, co.title AS courseTitle, c.room, c.campus,
                      t.full_name AS teacherName, e.status AS enrollmentStatus
               FROM enrollments e
               JOIN classes c ON c.id = e.class_id
               JOIN courses co ON co.id = c.course_id
               LEFT JOIN teachers t ON t.id = c.teacher_id
               WHERE e.student_id = %s AND e.status IN ('confirmed', 'pending')
               ORDER BY c.id ASC""",
            (student_id,),
        )
    )

    raw_schedules = query_all(
        conn,
        """SELECT s.id, s.schedule_code AS scheduleCode, s.class_id AS classId, c.class_code AS classCode,
                  s.title, s.event_date AS eventDate, s.time_slot AS timeSlot,
                  s.start_at AS startAt, s.end_at AS endAt, s.location,
                  s.session_status AS sessionStatus, s.checkin_open AS checkinOpen, s.is_locked AS isLocked,
                  a.status AS myAttendanceStatus, a.marked_by_role AS myMarkedByRole, a.checked_in_at AS myCheckedInAt
           FROM schedules s
           JOIN classes c ON c.id = s.class_id
           JOIN enrollments e ON e.class_id = c.id AND e.student_id = %s AND e.status IN ('confirmed', 'pending')
           LEFT JOIN attendance a ON a.schedule_id = s.id AND a.student_id = %s
           WHERE s.schedule_type = 'class_session'
           ORDER BY COALESCE(s.start_at, CONCAT(s.event_date, ' 00:00:00')) ASC, s.id ASC""",
        (student_id, student_id),
    )
    schedules = [enrich_schedule_row(r) for r in raw_schedules]

    attendance = serialize_rows(
        query_all(
            conn,
            """SELECT a.id, a.class_id AS classId, c.class_code AS classCode, a.schedule_id AS scheduleId,
                      s.title AS scheduleTitle, s.time_slot AS timeSlot, a.session_date AS sessionDate,
                      a.status, a.marked_by_role AS markedByRole, a.checked_in_at AS checkedInAt, a.note
               FROM attendance a
               JOIN classes c ON c.id = a.class_id
               LEFT JOIN schedules s ON s.id = a.schedule_id
               WHERE a.student_id = %s
               ORDER BY a.session_date DESC, a.id DESC""",
            (student_id,),
        )
    )

    grades = serialize_rows(
        query_all(
            conn,
            """SELECT c.class_code AS classCode, co.title AS courseTitle,
                      g.midterm_score AS midtermScore, g.final_score AS finalScore,
                      g.overall_score AS overallScore, g.result_label AS resultLabel
               FROM enrollments e
               JOIN classes c ON c.id = e.class_id
               JOIN courses co ON co.id = c.course_id
               LEFT JOIN grades g ON g.enrollment_id = e.id
               WHERE e.student_id = %s
               ORDER BY c.id ASC""",
            (student_id,),
        )
    )

    raw_tuition = serialize_rows(
        query_all(
            conn,
            f"""SELECT ti.id, ti.invoice_code AS invoiceCode, c.class_code AS classCode, co.title AS courseTitle,
                       ti.amount_due AS amountDue, ti.amount_paid AS amountPaid,
                       {INVOICE_AGGREGATE_COLUMNS_SQL},
                       ti.payment_status AS paymentStatus, ti.due_date AS dueDate, ti.paid_at AS paidAt
                FROM tuition_invoices ti
                JOIN enrollments e ON e.id = ti.enrollment_id
                JOIN classes c ON c.id = e.class_id
                JOIN courses co ON co.id = c.course_id
                WHERE e.student_id = %s
                ORDER BY ti.id DESC""",
            (student_id,),
        )
    )
    tuition_invoices = [enrich_invoice_row(inv) for inv in raw_tuition]

    return success_response(
        {
            "activeStudentId": student_id,
            "availableStudents": available_students,
            "classes": classes,
            "schedules": schedules,
            "attendance": attendance,
            "grades": grades,
            "tuitionInvoices": tuition_invoices,
        }
    )


@router.post("/attendance/check-in")
def student_check_in(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user, is_admin, _, student_id = _resolve_student_context(conn, request)

    if not is_admin and student_id is None:
        raise ApiError(
            "PROFILE_NOT_LINKED",
            "Tài khoản học viên chưa liên kết hồ sơ học viên hợp lệ.",
            403,
        )

    schedule_id = parse_strict_int(body.get("scheduleId")) or 0
    target_student_id = (
        (parse_strict_int(body.get("studentId")) or 0)
        if is_admin
        else int(student_id or 0)
    )
    override_reason = str(body.get("overrideReason") or "").strip()

    if schedule_id <= 0 or target_student_id <= 0:
        raise ApiError(
            "VALIDATION_ERROR",
            "Thiếu mã buổi học hoặc mã học viên cần điểm danh.",
            400,
        )

    begin_tx(conn)
    try:
        # Lock schedule row at write time so checkin_open/session_status toggles cannot race
        schedule = query_one(
            conn,
            """SELECT id, class_id, schedule_type, title, event_date, time_slot,
                      start_at, end_at, session_status, is_locked, checkin_open
               FROM schedules
               WHERE id = %s AND schedule_type = 'class_session'
               LIMIT 1
               FOR UPDATE""",
            (schedule_id,),
        )
        if schedule is None or schedule["class_id"] is None:
            rollback_tx(conn)
            raise ApiError("NOT_FOUND", "Không tìm thấy buổi học.", 404)

        class_id = int(schedule["class_id"])
        assert_student_enrolled_class(conn, target_student_id, class_id)

        eval_state = evaluate_schedule_checkin_state(schedule)
        if eval_state["sessionStatus"] in {"cancelled", "rescheduled"}:
            rollback_tx(conn)
            raise ApiError(
                "SESSION_NOT_ACTIVE",
                format_checkin_closed_message(eval_state["checkinClosedReason"]),
                400,
            )

        needs_override = not eval_state["effectiveCheckinOpen"]
        if not is_admin:
            if needs_override:
                rollback_tx(conn)
                reason_code = eval_state["checkinClosedReason"] or "CHECKIN_CLOSED"
                raise ApiError(
                    reason_code, format_checkin_closed_message(reason_code), 400
                )
        elif needs_override and override_reason == "":
            rollback_tx(conn)
            raise ApiError(
                "OVERRIDE_REASON_REQUIRED",
                "Admin check-in hộ ngoài khung giờ mở cổng bắt buộc nhập lý do.",
                400,
            )

        marked_by_role = "admin" if is_admin else "student"
        note = (
            (
                f"Admin check-in ngoại lệ: {override_reason}"
                if needs_override
                else "Admin điểm danh hộ học viên"
            )
            if is_admin
            else "Học viên tự điểm danh trực tuyến"
        )

        raw_event_date = schedule["event_date"]
        session_date = (
            raw_event_date.strftime("%Y-%m-%d")
            if hasattr(raw_event_date, "strftime")
            else str(raw_event_date)
        )

        if not is_admin:
            # Student self check-in can ONLY insert a new attendance row; NEVER overwrite existing rows
            try:
                execute_stmt(
                    conn,
                    """INSERT INTO attendance
                       (class_id, schedule_id, student_id, session_date, status, marked_by_role, checked_in_at, note)
                       VALUES (%s, %s, %s, %s, 'present', 'student', NOW(), %s)""",
                    (class_id, schedule_id, target_student_id, session_date, note),
                )
            except pymysql.err.IntegrityError as exc:
                err_code = int(exc.args[0]) if exc.args else 0
                is_dup_attendance = err_code == 1062 and (
                    "uq_attendance_schedule_student" in str(exc)
                    or query_one(
                        conn,
                        "SELECT id FROM attendance WHERE schedule_id = %s AND student_id = %s LIMIT 1",
                        (schedule_id, target_student_id),
                    )
                    is not None
                )
                rollback_tx(conn)
                if is_dup_attendance:
                    raise ApiError(
                        "ALREADY_MARKED",
                        "Buổi học này đã có bản ghi điểm danh trước đó, học viên không thể tự ghi đè.",
                        409,
                    ) from exc
                raise
        else:
            execute_stmt(
                conn,
                """INSERT INTO attendance
                   (class_id, schedule_id, student_id, session_date, status, marked_by_role, checked_in_at, note)
                   VALUES (%s, %s, %s, %s, 'present', %s, NOW(), %s)
                   ON DUPLICATE KEY UPDATE
                     class_id = VALUES(class_id),
                     session_date = VALUES(session_date),
                     status = 'present',
                     marked_by_role = VALUES(marked_by_role),
                     checked_in_at = NOW(),
                     note = VALUES(note)""",
                (class_id, schedule_id, target_student_id, session_date, marked_by_role, note),
            )

        if is_admin and needs_override:
            action = "ADMIN_STUDENT_CHECKIN_OVERRIDE"
            detail = f"Admin check-in hộ ngoại lệ HV #{target_student_id} buổi \"{schedule['title']}\" (#{schedule_id}). Lý do: {override_reason}"
        elif is_admin:
            action = "ADMIN_STUDENT_CHECKIN"
            detail = f"Admin check-in hộ cho HV #{target_student_id} buổi \"{schedule['title']}\" (#{schedule_id})"
        else:
            action = "STUDENT_SELF_CHECKIN"
            detail = f"Tự check-in cho HV #{target_student_id} buổi \"{schedule['title']}\" (#{schedule_id})"

        record_audit_log_strict(
            conn, user, action, "attendance", target_student_id, detail
        )

        commit_tx(conn)
    except ApiError:
        if in_transaction(conn):
            rollback_tx(conn)
        raise
    except pymysql.MySQLError:
        if in_transaction(conn):
            rollback_tx(conn)
        raise
    except Exception as exc:
        if in_transaction(conn):
            rollback_tx(conn)
        print(f"[IFBBPRO student_checkin] {exc}", file=sys.stderr)
        raise ApiError("SERVER_ERROR", "Không thể ghi nhận check-in điểm danh.", 500) from exc

    return success_response(
        {
            "scheduleId": schedule_id,
            "classId": class_id,
            "studentId": target_student_id,
            "sessionDate": session_date,
            "status": "present",
        },
        (
            "Admin đã điểm danh hộ học viên thành công."
            if is_admin
            else "Điểm danh thành công."
        ),
    )
