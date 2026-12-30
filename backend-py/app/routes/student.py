from __future__ import annotations

import sys
from datetime import datetime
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
    get_app_timezone,
    resolve_schedule_bounds,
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


_OPEN_CLASS_STATUSES = ("open", "ongoing")
_OPEN_EXAM_REG_STATUSES = ("open", "closing_soon")
_CLOSED_EXAM_SESSION_STATUSES = ("cancelled", "rescheduled", "completed")


def _is_exam_future_and_open(schedule_row: dict[str, Any]) -> tuple[bool, str | None]:
    if str(schedule_row.get("schedule_type") or schedule_row.get("scheduleType") or "") != "exam":
        return False, "INVALID_EXAM_TYPE"
    reg_status = str(
        schedule_row.get("registration_status") or schedule_row.get("registrationStatus") or ""
    )
    if reg_status not in _OPEN_EXAM_REG_STATUSES:
        return False, "EXAM_REGISTRATION_CLOSED"
    sess_status = str(
        schedule_row.get("session_status") or schedule_row.get("sessionStatus") or "scheduled"
    )
    if sess_status in _CLOSED_EXAM_SESSION_STATUSES:
        return False, "EXAM_NOT_ACTIVE"
    bounds = resolve_schedule_bounds(schedule_row)
    start_at = bounds.get("startAt")
    if start_at:
        tz = get_app_timezone()
        try:
            start_dt = datetime.strptime(start_at, "%Y-%m-%d %H:%M:%S").replace(tzinfo=tz)
            if start_dt <= datetime.now(tz):
                return False, "EXAM_ALREADY_STARTED"
        except ValueError:
            return False, "EXAM_INVALID_SCHEDULE"
    return True, None


def _build_student_catalog(conn: Connection, student_id: int | None) -> dict[str, Any]:
    raw_open_classes = serialize_rows(
        query_all(
            conn,
            """SELECT c.id, c.class_code AS classCode, c.course_id AS courseId,
                      co.course_code AS courseCode, co.title AS courseTitle,
                      co.language_group AS languageGroup, co.level_label AS levelLabel,
                      co.duration_weeks AS durationWeeks, co.sessions_count AS sessionsCount,
                      co.original_fee AS originalFee, co.promo_fee AS promoFee,
                      co.discount_percent AS discountPercent,
                      t.full_name AS teacherName, t.specialization AS teacherSpecialization,
                      c.room, c.campus,
                      c.start_date AS startDate, c.max_students AS maxStudents,
                      c.status,
                      (SELECT COUNT(*) FROM enrollments e
                       WHERE e.class_id = c.id AND e.status IN ('confirmed', 'pending')) AS studentCount,
                      my_e.status AS myEnrollmentStatus
               FROM classes c
               JOIN courses co ON co.id = c.course_id
               LEFT JOIN teachers t ON t.id = c.teacher_id
               LEFT JOIN enrollments my_e ON my_e.class_id = c.id AND my_e.student_id = %s
               WHERE c.status IN ('open', 'ongoing') AND co.enrollment_status = 'open'
               ORDER BY c.start_date ASC, c.id ASC""",
            (student_id if student_id is not None else 0,),
        )
    )
    open_classes: list[dict[str, Any]] = []
    for row in raw_open_classes:
        max_s = int(row.get("maxStudents") or 0)
        count_s = int(row.get("studentCount") or 0)
        seats_rem = max(0, max_s - count_s)
        my_status = row.get("myEnrollmentStatus")
        can_enroll = seats_rem > 0 and my_status not in {
            "confirmed",
            "pending",
            "reserved",
            "transferred",
        }
        row["studentCount"] = count_s
        row["seatsRemaining"] = seats_rem
        row["canEnroll"] = can_enroll
        open_classes.append(row)

    promo_courses = serialize_rows(
        query_all(
            conn,
            """SELECT id, course_code AS courseCode, language_group AS languageGroup,
                      title, summary, level_label AS levelLabel,
                      duration_weeks AS durationWeeks, sessions_count AS sessionsCount,
                      original_fee AS originalFee, promo_fee AS promoFee,
                      discount_percent AS discountPercent, thumbnail_url AS thumbnailUrl
               FROM courses
               WHERE enrollment_status = 'open' AND discount_percent > 0
               ORDER BY discount_percent DESC, id ASC""",
        )
    )

    raw_exams = serialize_rows(
        query_all(
            conn,
            """SELECT s.id, s.schedule_code AS scheduleCode, s.schedule_type AS scheduleType,
                      s.title, s.event_date AS eventDate, s.time_slot AS timeSlot,
                      s.start_at AS startAt, s.end_at AS endAt, s.location,
                      s.registration_status AS registrationStatus,
                      s.session_status AS sessionStatus, s.summary,
                      cr.id AS registrationId, cr.status AS registrationRecordStatus
               FROM schedules s
               LEFT JOIN consultation_requests cr
                 ON cr.exam_schedule_id = s.id AND cr.student_id = %s
               WHERE s.schedule_type = 'exam'
                 AND s.registration_status IN ('open', 'closing_soon')
                 AND s.session_status NOT IN ('cancelled', 'rescheduled', 'completed')
               ORDER BY COALESCE(s.start_at, CONCAT(s.event_date, ' 00:00:00')) ASC, s.id ASC""",
            (student_id if student_id is not None else 0,),
        )
    )
    exam_schedules: list[dict[str, Any]] = []
    for ex in raw_exams:
        is_open, _ = _is_exam_future_and_open(ex)
        if not is_open:
            continue
        ex["alreadyRegistered"] = ex.get("registrationId") is not None
        exam_schedules.append(ex)

    exam_registrations: list[dict[str, Any]] = []
    if student_id is not None:
        exam_registrations = serialize_rows(
            query_all(
                conn,
                """SELECT cr.id, cr.exam_schedule_id AS scheduleId,
                          s.schedule_code AS scheduleCode, s.title,
                          s.event_date AS eventDate, s.time_slot AS timeSlot,
                          s.location, cr.status, cr.note, cr.created_at AS createdAt
                   FROM consultation_requests cr
                   JOIN schedules s ON s.id = cr.exam_schedule_id
                   WHERE cr.student_id = %s AND cr.exam_schedule_id IS NOT NULL
                   ORDER BY cr.id DESC""",
                (student_id,),
            )
        )

    return {
        "openClasses": open_classes,
        "promoCourses": promo_courses,
        "examSchedules": exam_schedules,
        "examRegistrations": exam_registrations,
    }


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
                "catalog": _build_student_catalog(conn, None),
            }
        )

    classes = serialize_rows(
        query_all(
            conn,
            """SELECT c.id, c.class_code AS classCode, co.title AS courseTitle, c.room, c.campus,
                      t.full_name AS teacherName, e.id AS enrollmentId,
                      e.status AS enrollmentStatus, e.quoted_fee AS quotedFee,
                      e.enrolled_at AS enrolledAt
               FROM enrollments e
               JOIN classes c ON c.id = e.class_id
               JOIN courses co ON co.id = c.course_id
               LEFT JOIN teachers t ON t.id = c.teacher_id
               WHERE e.student_id = %s AND e.status IN ('confirmed', 'pending')
               ORDER BY FIELD(e.status, 'confirmed', 'pending'), c.id ASC""",
            (student_id,),
        )
    )

    raw_schedules = query_all(
        conn,
        """SELECT s.id, s.schedule_code AS scheduleCode, s.class_id AS classId, c.class_code AS classCode,
                  s.title, s.event_date AS eventDate, s.time_slot AS timeSlot,
                  s.start_at AS startAt, s.end_at AS endAt, s.location,
                  s.session_status AS sessionStatus, s.checkin_open AS checkinOpen, s.is_locked AS isLocked,
                  pt.full_name AS primaryTeacherName,
                  COALESCE(st.full_name, pt.full_name) AS teacherName,
                  (sa.assignment_role = 'substitute') AS isSubstitute,
                  s.makeup_for_schedule_id AS makeupForScheduleId,
                  prev.schedule_code AS makeupForScheduleCode,
                  nxt.id AS replacedByScheduleId,
                  nxt.schedule_code AS replacedByScheduleCode,
                  a.status AS myAttendanceStatus, a.marked_by_role AS myMarkedByRole, a.checked_in_at AS myCheckedInAt
           FROM schedules s
           JOIN classes c ON c.id = s.class_id
           JOIN enrollments e ON e.class_id = c.id AND e.student_id = %s AND e.status = 'confirmed'
           LEFT JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
           LEFT JOIN teachers pt ON pt.id = c.teacher_id
           LEFT JOIN teachers st ON st.id = sa.teacher_id
           LEFT JOIN schedules prev ON prev.id = s.makeup_for_schedule_id
           LEFT JOIN schedules nxt ON nxt.makeup_for_schedule_id = s.id
           LEFT JOIN attendance a ON a.schedule_id = s.id AND a.student_id = %s
           WHERE s.schedule_type = 'class_session'
           ORDER BY COALESCE(s.start_at, CONCAT(s.event_date, ' 00:00:00')) ASC, s.id ASC""",
        (student_id, student_id),
    )
    schedules = [
        {**enrich_schedule_row(r), "isSubstitute": bool(r.get("isSubstitute"))}
        for r in raw_schedules
    ]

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
               WHERE e.student_id = %s AND e.status = 'confirmed'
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
                       ti.payment_status AS paymentStatus, ti.due_date AS dueDate, ti.paid_at AS paidAt,
                       (e.status='confirmed' AND ti.payment_status IN ('unpaid','partial')
                        AND ti.due_date <= %s AND ti.amount_paid < ti.amount_due) AS reminderDue
                FROM tuition_invoices ti
                JOIN enrollments e ON e.id = ti.enrollment_id
                JOIN classes c ON c.id = e.class_id
                JOIN courses co ON co.id = c.course_id
                WHERE e.student_id = %s
                ORDER BY ti.id DESC""",
            (datetime.now(get_app_timezone()).date(), student_id),
        )
    )
    tuition_invoices = [enrich_invoice_row(inv) for inv in raw_tuition]
    for inv in tuition_invoices:
        inv["reminderDue"] = bool(inv["reminderDue"] and not is_admin and inv["remainingBalance"] > 0)

    return success_response(
        {
            "activeStudentId": student_id,
            "availableStudents": available_students,
            "classes": classes,
            "schedules": schedules,
            "attendance": attendance,
            "grades": grades,
            "tuitionInvoices": tuition_invoices,
            "catalog": _build_student_catalog(conn, student_id),
        }
    )


@router.post("/enrollments")
def student_self_enroll(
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

    class_id = parse_strict_int(body.get("classId")) or 0
    target_student_id = (
        (parse_strict_int(body.get("studentId")) or 0)
        if is_admin and body.get("studentId") is not None
        else int(student_id or 0)
    )
    if class_id <= 0 or target_student_id <= 0:
        raise ApiError(
            "VALIDATION_ERROR",
            "Thiếu mã lớp học hoặc mã học viên cần đăng ký.",
            400,
        )

    begin_tx(conn)
    try:
        # Lock class row FIRST to serialize seat checks for the last available spot
        cls = query_one(
            conn,
            """SELECT c.id, c.class_code, c.status, c.max_students,
                      co.enrollment_status, co.promo_fee, co.title AS course_title
               FROM classes c
               JOIN courses co ON co.id = c.course_id
               WHERE c.id = %s
               LIMIT 1
               FOR UPDATE""",
            (class_id,),
        )
        if cls is None:
            rollback_tx(conn)
            raise ApiError("NOT_FOUND", "Không tìm thấy lớp học.", 404)

        if (
            str(cls["status"]) not in _OPEN_CLASS_STATUSES
            or str(cls["enrollment_status"]) != "open"
        ):
            rollback_tx(conn)
            raise ApiError(
                "CLASS_NOT_OPEN",
                "Lớp học hoặc khóa học này hiện không mở đăng ký.",
                400,
            )

        existing = query_one(
            conn,
            """SELECT id, status FROM enrollments
               WHERE student_id = %s AND class_id = %s
               LIMIT 1
               FOR UPDATE""",
            (target_student_id, class_id),
        )
        if existing is not None:
            existing_status = str(existing["status"])
            if existing_status in {"confirmed", "pending"}:
                rollback_tx(conn)
                raise ApiError(
                    "ALREADY_ENROLLED",
                    "Bạn đã đăng ký hoặc đang chờ duyệt lớp học này.",
                    409,
                )
            if existing_status in {"reserved", "transferred"}:
                rollback_tx(conn)
                raise ApiError(
                    "ENROLLMENT_STATUS_LOCKED",
                    "Hồ sơ ghi danh lớp này đang ở trạng thái bảo lưu/chuyển lớp. Vui lòng liên hệ Giáo vụ để được hỗ trợ.",
                    409,
                )

        cnt_row = query_one(
            conn,
            """SELECT COUNT(*) AS cnt FROM enrollments
               WHERE class_id = %s AND status IN ('confirmed', 'pending')""",
            (class_id,),
        )
        occupied = int((cnt_row or {}).get("cnt") or 0)
        max_students = int(cls["max_students"] or 0)
        if max_students > 0 and occupied >= max_students:
            rollback_tx(conn)
            raise ApiError(
                "CLASS_FULL",
                "Lớp học đã đủ sĩ số (tính cả các đơn đang chờ duyệt).",
                409,
            )

        quoted_fee = int(cls["promo_fee"] or 0)
        if existing is not None and str(existing["status"]) == "cancelled":
            enrollment_id = int(existing["id"])
            execute_stmt(
                conn,
                """UPDATE enrollments
                   SET status = 'pending', quoted_fee = %s, enrolled_at = NOW()
                   WHERE id = %s""",
                (quoted_fee, enrollment_id),
            )
            audit_action = "STUDENT_RE_ENROLL"
        else:
            enrollment_id, _ = execute_stmt(
                conn,
                """INSERT INTO enrollments (student_id, class_id, status, quoted_fee)
                   VALUES (%s, %s, 'pending', %s)""",
                (target_student_id, class_id, quoted_fee),
            )
            audit_action = "STUDENT_SELF_ENROLL"

        record_audit_log_strict(
            conn,
            user,
            audit_action,
            "enrollments",
            enrollment_id,
            f"Đăng ký chờ duyệt lớp {cls['class_code']} (HV #{target_student_id}, báo giá {quoted_fee} đ)",
        )
        commit_tx(conn)
    except ApiError:
        if in_transaction(conn):
            rollback_tx(conn)
        raise
    except pymysql.err.IntegrityError as exc:
        if in_transaction(conn):
            rollback_tx(conn)
        if exc.args and int(exc.args[0]) == 1062:
            raise ApiError(
                "ALREADY_ENROLLED",
                "Bạn đã đăng ký hoặc đang chờ duyệt lớp học này.",
                409,
            ) from exc
        raise
    except Exception as exc:
        if in_transaction(conn):
            rollback_tx(conn)
        print(f"[IFBBPRO student_enroll] {exc}", file=sys.stderr)
        raise ApiError("SERVER_ERROR", "Không thể gửi yêu cầu đăng ký lớp.", 500) from exc

    return success_response(
        {
            "id": enrollment_id,
            "classId": class_id,
            "classCode": str(cls["class_code"]),
            "status": "pending",
            "quotedFee": quoted_fee,
        },
        "Đã gửi yêu cầu đăng ký lớp (trạng thái Chờ duyệt). Suất học đã được giữ chỗ tạm thời.",
        201,
    )


@router.post("/exam-registrations")
def student_register_exam(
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
        if is_admin and body.get("studentId") is not None
        else int(student_id or 0)
    )
    note = str(body.get("note") or "").strip()[:500]

    if schedule_id <= 0 or target_student_id <= 0:
        raise ApiError(
            "VALIDATION_ERROR",
            "Thiếu mã kỳ thi hoặc mã học viên.",
            400,
        )

    begin_tx(conn)
    try:
        sch = query_one(
            conn,
            """SELECT id, schedule_type, schedule_code, title, event_date, time_slot,
                      start_at, end_at, registration_status, session_status
               FROM schedules
               WHERE id = %s
               LIMIT 1
               FOR UPDATE""",
            (schedule_id,),
        )
        if sch is None:
            rollback_tx(conn)
            raise ApiError("NOT_FOUND", "Không tìm thấy kỳ thi.", 404)

        is_open, reason_code = _is_exam_future_and_open(sch)
        if not is_open:
            rollback_tx(conn)
            messages = {
                "INVALID_EXAM_TYPE": "Lịch được chọn không phải là kỳ thi.",
                "EXAM_REGISTRATION_CLOSED": "Kỳ thi này đã đóng đăng ký.",
                "EXAM_NOT_ACTIVE": "Kỳ thi đã bị hủy, dời lịch hoặc hoàn tất.",
                "EXAM_ALREADY_STARTED": "Kỳ thi đã bắt đầu hoặc đã qua thời gian tổ chức.",
                "EXAM_INVALID_SCHEDULE": "Thời gian tổ chức kỳ thi chưa hợp lệ.",
            }
            raise ApiError(
                reason_code or "EXAM_REGISTRATION_CLOSED",
                messages.get(reason_code or "", "Không thể đăng ký kỳ thi này."),
                400,
            )

        st = query_one(
            conn,
            "SELECT id, full_name, phone, email FROM students WHERE id = %s LIMIT 1",
            (target_student_id,),
        )
        if st is None:
            rollback_tx(conn)
            raise ApiError("NOT_FOUND", "Không tìm thấy hồ sơ học viên.", 404)

        target_program = f"[EXAM:{sch['schedule_code']}] {sch['title']}"[:120]
        try:
            reg_id, _ = execute_stmt(
                conn,
                """INSERT INTO consultation_requests
                   (student_id, exam_schedule_id, full_name, phone, email, target_program, note, status)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, 'new')""",
                (
                    target_student_id,
                    schedule_id,
                    str(st["full_name"]),
                    str(st["phone"]),
                    st.get("email"),
                    target_program,
                    note if note != "" else None,
                ),
            )
        except pymysql.err.IntegrityError as exc:
            if exc.args and int(exc.args[0]) == 1062:
                rollback_tx(conn)
                raise ApiError(
                    "ALREADY_REGISTERED_EXAM",
                    "Bạn đã gửi đăng ký cho kỳ thi này trước đó.",
                    409,
                ) from exc
            raise

        record_audit_log_strict(
            conn,
            user,
            "STUDENT_EXAM_REGISTER",
            "consultation_requests",
            reg_id,
            f"Đăng ký kỳ thi {sch['schedule_code']} (HV #{target_student_id})",
        )
        commit_tx(conn)
    except ApiError:
        if in_transaction(conn):
            rollback_tx(conn)
        raise
    except Exception as exc:
        if in_transaction(conn):
            rollback_tx(conn)
        print(f"[IFBBPRO student_exam_register] {exc}", file=sys.stderr)
        raise ApiError("SERVER_ERROR", "Không thể gửi đăng ký kỳ thi.", 500) from exc

    return success_response(
        {
            "id": reg_id,
            "scheduleId": schedule_id,
            "scheduleCode": str(sch["schedule_code"]),
            "title": str(sch["title"]),
            "status": "new",
        },
        "Đã gửi đăng ký kỳ thi thành công.",
        201,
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
