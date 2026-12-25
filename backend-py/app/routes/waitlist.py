"""TS03: Danh sách chờ theo khóa học và ca học (Quy tắc 03: chưa xếp lớp thì chưa giữ chỗ và chưa tính phí)."""
from __future__ import annotations

import sys
from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.core.auth import require_auth, require_roles
from app.core.schedule_conflicts import schedule_mutex, validate_enrollment
from app.core.schedule_helpers import get_app_timezone
from app.db import (
    begin_tx,
    commit_tx,
    execute_stmt,
    get_db,
    in_transaction,
    query_all,
    query_one,
    rollback_tx,
    serialize_row,
    serialize_rows,
    transaction,
)
from app.responses import ApiError, format_vnd, get_json_body, parse_strict_int, success_response

router = APIRouter(tags=["waitlist"])

VALID_SHIFTS = frozenset({"morning", "afternoon", "evening", "weekend", "flexible"})
VALID_STATUSES = frozenset({"waiting", "notified", "enrolled", "cancelled"})
ACTIVE_WAITLIST_STATUSES = frozenset({"waiting", "notified"})
OPEN_CLASS_STATUSES = frozenset({"open", "ongoing"})


def _fmt_time(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, timedelta):
        total_seconds = int(value.total_seconds())
        hours = (total_seconds // 3600) % 24
        minutes = (total_seconds % 3600) // 60
        return f"{hours:02d}:{minutes:02d}"
    text = str(value).strip()
    if len(text) >= 5 and ":" in text:
        parts = text.split(":")
        return f"{int(parts[0]):02d}:{int(parts[1]):02d}"
    return text or None


def _base_select_sql() -> str:
    return """SELECT w.id,
                     w.student_id AS studentId,
                     st.student_code AS studentCode,
                     st.full_name AS studentName,
                     st.phone AS studentPhone,
                     st.email AS studentEmail,
                     w.course_id AS courseId,
                     co.course_code AS courseCode,
                     co.title AS courseTitle,
                     co.language_group AS languageGroup,
                     co.level_label AS levelLabel,
                     co.promo_fee AS coursePromoFee,
                     w.campus_id AS campusId,
                     cp.campus_code AS campusCode,
                     cp.name AS campusName,
                     w.preferred_time_slot_id AS preferredTimeSlotId,
                     ts.slot_code AS preferredSlotCode,
                     ts.start_time AS preferredSlotStart,
                     ts.end_time AS preferredSlotEnd,
                     w.preferred_shift AS preferredShift,
                     w.preferred_days AS preferredDays,
                     w.status,
                     w.priority_order AS priorityOrder,
                     w.notified_at AS notifiedAt,
                     w.notified_class_id AS notifiedClassId,
                     nc.class_code AS notifiedClassCode,
                     w.enrolled_class_id AS enrolledClassId,
                     ec.class_code AS enrolledClassCode,
                     w.enrollment_id AS enrollmentId,
                     enr.status AS enrollmentStatus,
                     ti.id AS invoiceId,
                     ti.invoice_code AS invoiceCode,
                     w.notes,
                     w.created_by_user_id AS createdByUserId,
                     cu.full_name AS createdByName,
                     w.updated_by_user_id AS updatedByUserId,
                     uu.full_name AS updatedByName,
                     w.created_at AS createdAt,
                     w.updated_at AS updatedAt
              FROM waitlist_entries w
              JOIN students st ON st.id = w.student_id
              JOIN courses co ON co.id = w.course_id
              LEFT JOIN campuses cp ON cp.id = w.campus_id
              LEFT JOIN time_slots ts ON ts.id = w.preferred_time_slot_id
              LEFT JOIN classes nc ON nc.id = w.notified_class_id
              LEFT JOIN classes ec ON ec.id = w.enrolled_class_id
              LEFT JOIN enrollments enr ON enr.id = w.enrollment_id
              LEFT JOIN tuition_invoices ti ON ti.enrollment_id = w.enrollment_id
              LEFT JOIN users cu ON cu.id = w.created_by_user_id
              LEFT JOIN users uu ON uu.id = w.updated_by_user_id"""


def _compute_queue_positions(
    conn: Connection, buckets: set[tuple[int, str]]
) -> dict[int, int]:
    """Compute 1-based FIFO queue positions per (course_id, preferred_shift) for active entries."""
    if not buckets:
        return {}
    course_ids = tuple(sorted({cid for cid, _ in buckets}))
    rows = query_all(
        conn,
        """SELECT id, course_id, preferred_shift
           FROM waitlist_entries
           WHERE course_id IN %s
             AND status IN ('waiting', 'notified')
           ORDER BY course_id ASC, preferred_shift ASC, priority_order ASC, created_at ASC, id ASC""",
        (course_ids,),
    )
    counters: dict[tuple[int, str], int] = {}
    positions: dict[int, int] = {}
    for r in rows:
        key = (int(r["course_id"]), str(r["preferred_shift"]))
        if key not in buckets:
            continue
        counters[key] = counters.get(key, 0) + 1
        positions[int(r["id"])] = counters[key]
    return positions


def _format_waitlist_row(
    row: dict[str, Any], queue_positions: dict[int, int]
) -> dict[str, Any]:
    out = serialize_row(row)
    start_str = _fmt_time(row.get("preferredSlotStart"))
    end_str = _fmt_time(row.get("preferredSlotEnd"))
    out["preferredSlotStart"] = start_str
    out["preferredSlotEnd"] = end_str
    out["preferredSlotLabel"] = (
        f"{out['preferredSlotCode']} ({start_str} - {end_str})"
        if out.get("preferredSlotCode") and start_str and end_str
        else (out.get("preferredSlotCode") or None)
    )
    entry_id = int(out["id"])
    status = str(out["status"])
    out["queuePosition"] = queue_positions.get(entry_id) if status in ACTIVE_WAITLIST_STATUSES else None
    out["seatHeld"] = status == "enrolled" and out.get("enrollmentId") is not None
    out["invoiceCreated"] = out.get("invoiceId") is not None
    return out


def _select_waitlist_entry(conn: Connection, entry_id: int) -> dict[str, Any] | None:
    row = query_one(conn, f"{_base_select_sql()} WHERE w.id = %s LIMIT 1", (entry_id,))
    if row is None:
        return None
    buckets: set[tuple[int, str]] = set()
    if str(row["status"]) in ACTIVE_WAITLIST_STATUSES:
        buckets.add((int(row["courseId"]), str(row["preferredShift"])))
    positions = _compute_queue_positions(conn, buckets)
    return _format_waitlist_row(row, positions)


def _validate_campus_and_slot(
    conn: Connection,
    campus_id: int | None,
    slot_id: int | None,
) -> tuple[int | None, int | None]:
    resolved_campus = campus_id
    resolved_slot = slot_id
    if resolved_slot is not None:
        ts = query_one(
            conn,
            "SELECT id, campus_id, is_active FROM time_slots WHERE id = %s LIMIT 1",
            (resolved_slot,),
        )
        if ts is None:
            raise ApiError("NOT_FOUND", "Không tìm thấy khung ca học đã chọn.", 404)
        if int(ts.get("is_active") or 0) != 1:
            raise ApiError("TIME_SLOT_INACTIVE", "Khung ca học đã chọn hiện đang ngừng sử dụng.", 400)
        slot_campus_id = int(ts["campus_id"])
        if resolved_campus is not None and resolved_campus != slot_campus_id:
            raise ApiError(
                "CAMPUS_SLOT_MISMATCH",
                "Khung ca học không thuộc cơ sở đã chọn.",
                400,
            )
        resolved_campus = slot_campus_id

    if resolved_campus is not None:
        cp = query_one(
            conn,
            "SELECT id, is_active FROM campuses WHERE id = %s LIMIT 1",
            (resolved_campus,),
        )
        if cp is None:
            raise ApiError("NOT_FOUND", "Không tìm thấy cơ sở học đã chọn.", 404)
        if int(cp.get("is_active") or 0) != 1:
            raise ApiError("CAMPUS_INACTIVE", "Cơ sở học đã chọn hiện không hoạt động.", 400)

    return resolved_campus, resolved_slot


@router.get("/waitlist")
def list_waitlist_entries(
    request: Request,
    courseId: str | None = Query(default=None),
    studentId: str | None = Query(default=None),
    preferredShift: str | None = Query(default=None),
    campusId: str | None = Query(default=None),
    status: str | None = Query(default=None),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff", "student"))

    clauses: list[str] = ["1 = 1"]
    params: list[Any] = []

    if user["role"] == "student":
        own_sid = user.get("studentId")
        if own_sid is None:
            raise ApiError(
                "PROFILE_NOT_LINKED",
                "Tài khoản học viên chưa liên kết hồ sơ học viên hợp lệ.",
                403,
            )
        if studentId is not None and studentId.strip() != "":
            req_sid = parse_strict_int(studentId)
            if req_sid is None or req_sid <= 0:
                raise ApiError("VALIDATION_ERROR", "studentId không hợp lệ.", 400)
            if req_sid != int(own_sid):
                raise ApiError(
                    "FORBIDDEN",
                    "Học viên chỉ được xem danh sách chờ của chính mình.",
                    403,
                )
        clauses.append("w.student_id = %s")
        params.append(int(own_sid))
    elif studentId is not None and studentId.strip() != "":
        req_sid = parse_strict_int(studentId)
        if req_sid is None or req_sid <= 0:
            raise ApiError("VALIDATION_ERROR", "studentId không hợp lệ.", 400)
        clauses.append("w.student_id = %s")
        params.append(req_sid)

    if courseId is not None and courseId.strip() != "":
        req_cid = parse_strict_int(courseId)
        if req_cid is None or req_cid <= 0:
            raise ApiError("VALIDATION_ERROR", "courseId không hợp lệ.", 400)
        clauses.append("w.course_id = %s")
        params.append(req_cid)

    if campusId is not None and campusId.strip() != "":
        req_cpid = parse_strict_int(campusId)
        if req_cpid is None or req_cpid <= 0:
            raise ApiError("VALIDATION_ERROR", "campusId không hợp lệ.", 400)
        clauses.append("w.campus_id = %s")
        params.append(req_cpid)

    if preferredShift is not None and preferredShift.strip() != "":
        shift_val = preferredShift.strip().lower()
        if shift_val not in VALID_SHIFTS:
            raise ApiError("VALIDATION_ERROR", "Ca học mong muốn không hợp lệ.", 400)
        clauses.append("w.preferred_shift = %s")
        params.append(shift_val)

    if status is not None and status.strip() != "":
        st_val = status.strip().lower()
        if st_val == "active":
            clauses.append("w.status IN ('waiting', 'notified')")
        elif st_val in VALID_STATUSES:
            clauses.append("w.status = %s")
            params.append(st_val)
        else:
            raise ApiError("VALIDATION_ERROR", "Trạng thái danh sách chờ không hợp lệ.", 400)

    raw_rows = query_all(
        conn,
        f"""{_base_select_sql()}
            WHERE {' AND '.join(clauses)}
            ORDER BY FIELD(w.status, 'notified', 'waiting', 'enrolled', 'cancelled'),
                     w.priority_order ASC, w.created_at ASC, w.id ASC
            LIMIT 250""",
        tuple(params),
    )

    buckets: set[tuple[int, str]] = {
        (int(r["courseId"]), str(r["preferredShift"]))
        for r in raw_rows
        if str(r["status"]) in ACTIVE_WAITLIST_STATUSES
    }
    positions = _compute_queue_positions(conn, buckets)
    items = [_format_waitlist_row(r, positions) for r in raw_rows]

    summary = {
        "total": len(items),
        "waiting": sum(1 for i in items if i["status"] == "waiting"),
        "notified": sum(1 for i in items if i["status"] == "notified"),
        "enrolled": sum(1 for i in items if i["status"] == "enrolled"),
        "cancelled": sum(1 for i in items if i["status"] == "cancelled"),
    }

    return success_response({"items": items, "summary": summary})


@router.post("/waitlist")
def create_waitlist_entry(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff", "student"))

    if user["role"] == "student":
        own_sid = user.get("studentId")
        if own_sid is None:
            raise ApiError(
                "PROFILE_NOT_LINKED",
                "Tài khoản học viên chưa liên kết hồ sơ học viên hợp lệ.",
                403,
            )
        raw_sid = body.get("studentId")
        if raw_sid is not None and raw_sid != "":
            parsed_sid = parse_strict_int(raw_sid)
            if parsed_sid is None or parsed_sid <= 0:
                raise ApiError("VALIDATION_ERROR", "studentId không hợp lệ.", 400)
            if parsed_sid != int(own_sid):
                raise ApiError(
                    "FORBIDDEN",
                    "Học viên chỉ được đăng ký danh sách chờ cho chính mình.",
                    403,
                )
        student_id = int(own_sid)
    else:
        student_id = parse_strict_int(body.get("studentId")) or 0
        if student_id <= 0:
            raise ApiError("VALIDATION_ERROR", "Vui lòng chọn học viên.", 400)

    course_id = parse_strict_int(body.get("courseId")) or 0
    if course_id <= 0:
        raise ApiError("VALIDATION_ERROR", "Vui lòng chọn khóa học mong muốn.", 400)

    preferred_shift = str(body.get("preferredShift") or "evening").strip().lower()
    if preferred_shift not in VALID_SHIFTS:
        raise ApiError(
            "VALIDATION_ERROR",
            "Ca học mong muốn phải thuộc morning, afternoon, evening, weekend hoặc flexible.",
            400,
        )

    raw_campus = body.get("campusId")
    campus_id: int | None = None
    if raw_campus is not None and raw_campus != "":
        campus_id = parse_strict_int(raw_campus)
        if campus_id is None or campus_id <= 0:
            raise ApiError("VALIDATION_ERROR", "campusId không hợp lệ.", 400)

    raw_slot = body.get("preferredTimeSlotId")
    slot_id: int | None = None
    if raw_slot is not None and raw_slot != "":
        slot_id = parse_strict_int(raw_slot)
        if slot_id is None or slot_id <= 0:
            raise ApiError("VALIDATION_ERROR", "preferredTimeSlotId không hợp lệ.", 400)

    preferred_days = str(body.get("preferredDays") or "").strip()
    if len(preferred_days) > 64:
        raise ApiError("VALIDATION_ERROR", "Lịch ngày mong muốn tối đa 64 ký tự.", 400)

    notes = str(body.get("notes") or "").strip()
    if len(notes) > 500:
        raise ApiError("VALIDATION_ERROR", "Ghi chú tối đa 500 ký tự.", 400)

    priority_order = 100
    if user["role"] in {"admin", "staff"} and body.get("priorityOrder") not in (None, ""):
        p_val = parse_strict_int(body.get("priorityOrder"))
        if p_val is None or p_val < 1 or p_val > 1000:
            raise ApiError("VALIDATION_ERROR", "Độ ưu tiên phải từ 1 đến 1000.", 400)
        priority_order = p_val

    with transaction(conn):
        student = query_one(
            conn,
            "SELECT id, student_code, full_name FROM students WHERE id = %s LIMIT 1",
            (student_id,),
        )
        if student is None:
            raise ApiError("NOT_FOUND", "Không tìm thấy hồ sơ học viên.", 404)

        course = query_one(
            conn,
            "SELECT id, course_code, title, enrollment_status FROM courses WHERE id = %s LIMIT 1",
            (course_id,),
        )
        if course is None:
            raise ApiError("NOT_FOUND", "Không tìm thấy khóa học.", 404)
        if str(course["enrollment_status"]) == "closed":
            raise ApiError(
                "COURSE_CLOSED",
                "Khóa học này đã đóng tuyển sinh, không thể đăng ký danh sách chờ.",
                400,
            )

        resolved_campus, resolved_slot = _validate_campus_and_slot(conn, campus_id, slot_id)

        # Rule 02: block joining waitlist if student is already actively enrolled/pending in an open/ongoing class of this course
        active_enr = query_one(
            conn,
            """SELECT e.id, c.class_code, e.status
               FROM enrollments e
               JOIN classes c ON c.id = e.class_id
               WHERE e.student_id = %s
                 AND c.course_id = %s
                 AND c.status IN ('open', 'ongoing')
                 AND e.status IN ('confirmed', 'pending')
               LIMIT 1""",
            (student_id, course_id),
        )
        if active_enr is not None:
            raise ApiError(
                "ALREADY_ENROLLED_IN_COURSE",
                f"Học viên đã có ghi danh hiệu lực ở lớp {active_enr['class_code']} thuộc khóa học này.",
                409,
            )

        # Prevent duplicate active waitlist for same (student, course, shift)
        dup = query_one(
            conn,
            """SELECT id, status FROM waitlist_entries
               WHERE student_id = %s
                 AND course_id = %s
                 AND preferred_shift = %s
                 AND status IN ('waiting', 'notified')
               LIMIT 1 FOR UPDATE""",
            (student_id, course_id, preferred_shift),
        )
        if dup is not None:
            raise ApiError(
                "WAITLIST_DUPLICATE",
                "Học viên đã có yêu cầu đang chờ cho khóa học và ca học này.",
                409,
            )

        # Rule 03: ONLY insert waitlist row — NEVER reserve a class seat or create an invoice
        entry_id, _ = execute_stmt(
            conn,
            """INSERT INTO waitlist_entries
               (student_id, course_id, campus_id, preferred_time_slot_id,
                preferred_shift, preferred_days, status, priority_order,
                created_by_user_id, updated_by_user_id, notes)
               VALUES (%s, %s, %s, %s, %s, %s, 'waiting', %s, %s, %s, %s)""",
            (
                student_id,
                course_id,
                resolved_campus,
                resolved_slot,
                preferred_shift,
                preferred_days or None,
                priority_order,
                user["id"],
                user["id"],
                notes or None,
            ),
        )

        record_audit_log_strict(
            conn,
            user,
            "CREATE_WAITLIST_ENTRY",
            "waitlist_entries",
            entry_id,
            f"Thêm {student['student_code']} vào danh sách chờ {course['course_code']} (ca: {preferred_shift}) — chưa giữ chỗ, chưa phát sinh học phí",
        )

    created = _select_waitlist_entry(conn, entry_id)
    return success_response(
        created,
        "Đã ghi nhận vào danh sách chờ (chưa giữ chỗ lớp và chưa phát sinh học phí).",
        201,
    )


@router.patch("/waitlist/{entry_id}")
def update_waitlist_entry(
    entry_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff", "student"))

    with transaction(conn):
        existing = query_one(
            conn,
            """SELECT w.id, w.student_id, w.course_id, w.campus_id, w.preferred_time_slot_id,
                      w.preferred_shift, w.preferred_days, w.status, w.priority_order,
                      w.notified_class_id, w.notes,
                      st.student_code, co.course_code
               FROM waitlist_entries w
               JOIN students st ON st.id = w.student_id
               JOIN courses co ON co.id = w.course_id
               WHERE w.id = %s
               LIMIT 1 FOR UPDATE""",
            (entry_id,),
        )
        if existing is None:
            raise ApiError("NOT_FOUND", "Không tìm thấy mục danh sách chờ.", 404)

        is_student = user["role"] == "student"
        if is_student:
            if user.get("studentId") is None or int(user["studentId"]) != int(existing["student_id"]):
                raise ApiError(
                    "FORBIDDEN",
                    "Học viên chỉ được cập nhật yêu cầu danh sách chờ của chính mình.",
                    403,
                )

        current_status = str(existing["status"])
        if current_status not in ACTIVE_WAITLIST_STATUSES:
            raise ApiError(
                "WAITLIST_ALREADY_CLOSED",
                f"Mục danh sách chờ đang ở trạng thái '{current_status}', không thể cập nhật thêm.",
                409,
            )

        next_status = current_status
        if "status" in body and body.get("status") not in (None, ""):
            req_status = str(body.get("status")).strip().lower()
            if req_status == "enrolled":
                raise ApiError(
                    "USE_PROMOTE_ENDPOINT",
                    "Vui lòng sử dụng luồng xếp lớp (/waitlist/{id}/promote) để kiểm tra chỗ, lịch học và tạo phiếu thu.",
                    400,
                )
            if req_status not in VALID_STATUSES:
                raise ApiError("VALIDATION_ERROR", "Trạng thái danh sách chờ không hợp lệ.", 400)
            if is_student and req_status != "cancelled":
                raise ApiError(
                    "FORBIDDEN",
                    "Học viên chỉ có thể hủy yêu cầu danh sách chờ của mình.",
                    403,
                )
            next_status = req_status

        next_shift = str(existing["preferred_shift"])
        if "preferredShift" in body and body.get("preferredShift") not in (None, ""):
            req_shift = str(body.get("preferredShift")).strip().lower()
            if req_shift not in VALID_SHIFTS:
                raise ApiError("VALIDATION_ERROR", "Ca học mong muốn không hợp lệ.", 400)
            next_shift = req_shift

        next_campus = existing["campus_id"]
        if "campusId" in body:
            raw_cp = body.get("campusId")
            if raw_cp is None or raw_cp == "":
                next_campus = None
            else:
                parsed_cp = parse_strict_int(raw_cp)
                if parsed_cp is None or parsed_cp <= 0:
                    raise ApiError("VALIDATION_ERROR", "campusId không hợp lệ.", 400)
                next_campus = parsed_cp

        next_slot = existing["preferred_time_slot_id"]
        if "preferredTimeSlotId" in body:
            raw_sl = body.get("preferredTimeSlotId")
            if raw_sl is None or raw_sl == "":
                next_slot = None
            else:
                parsed_sl = parse_strict_int(raw_sl)
                if parsed_sl is None or parsed_sl <= 0:
                    raise ApiError("VALIDATION_ERROR", "preferredTimeSlotId không hợp lệ.", 400)
                next_slot = parsed_sl

        next_campus, next_slot = _validate_campus_and_slot(conn, next_campus, next_slot)

        next_days = existing["preferred_days"]
        if "preferredDays" in body:
            days_val = str(body.get("preferredDays") or "").strip()
            if len(days_val) > 64:
                raise ApiError("VALIDATION_ERROR", "Lịch ngày mong muốn tối đa 64 ký tự.", 400)
            next_days = days_val or None

        next_notes = existing["notes"]
        if "notes" in body:
            notes_val = str(body.get("notes") or "").strip()
            if len(notes_val) > 500:
                raise ApiError("VALIDATION_ERROR", "Ghi chú tối đa 500 ký tự.", 400)
            next_notes = notes_val or None

        next_priority = int(existing["priority_order"])
        if not is_student and "priorityOrder" in body and body.get("priorityOrder") not in (None, ""):
            p_val = parse_strict_int(body.get("priorityOrder"))
            if p_val is None or p_val < 1 or p_val > 1000:
                raise ApiError("VALIDATION_ERROR", "Độ ưu tiên phải từ 1 đến 1000.", 400)
            next_priority = p_val

        next_notified_class_id = existing["notified_class_id"]
        if not is_student and "notifiedClassId" in body:
            raw_nc = body.get("notifiedClassId")
            if raw_nc is None or raw_nc == "":
                next_notified_class_id = None
            else:
                nc_id = parse_strict_int(raw_nc)
                if nc_id is None or nc_id <= 0:
                    raise ApiError("VALIDATION_ERROR", "notifiedClassId không hợp lệ.", 400)
                nc_row = query_one(
                    conn,
                    "SELECT id, course_id, status FROM classes WHERE id = %s LIMIT 1",
                    (nc_id,),
                )
                if nc_row is None:
                    raise ApiError("NOT_FOUND", "Không tìm thấy lớp đề xuất thông báo.", 404)
                if int(nc_row["course_id"]) != int(existing["course_id"]):
                    raise ApiError(
                        "COURSE_MISMATCH",
                        "Lớp thông báo không thuộc cùng khóa học của danh sách chờ.",
                        400,
                    )
                next_notified_class_id = nc_id

        # If shift changed while active, ensure no duplicate active waitlist on new shift
        if next_status in ACTIVE_WAITLIST_STATUSES and next_shift != str(existing["preferred_shift"]):
            dup = query_one(
                conn,
                """SELECT id FROM waitlist_entries
                   WHERE student_id = %s AND course_id = %s AND preferred_shift = %s
                     AND status IN ('waiting', 'notified') AND id <> %s
                   LIMIT 1""",
                (existing["student_id"], existing["course_id"], next_shift, entry_id),
            )
            if dup is not None:
                raise ApiError(
                    "WAITLIST_DUPLICATE",
                    "Học viên đã có mục chờ đang hoạt động cho khóa học và ca học mới này.",
                    409,
                )

        set_notified_now = next_status == "notified" and current_status != "notified"
        execute_stmt(
            conn,
            """UPDATE waitlist_entries
               SET campus_id = %s,
                   preferred_time_slot_id = %s,
                   preferred_shift = %s,
                   preferred_days = %s,
                   status = %s,
                   priority_order = %s,
                   notified_at = CASE WHEN %s = 1 THEN NOW() ELSE notified_at END,
                   notified_class_id = %s,
                   notes = %s,
                   updated_by_user_id = %s
               WHERE id = %s""",
            (
                next_campus,
                next_slot,
                next_shift,
                next_days,
                next_status,
                next_priority,
                1 if set_notified_now else 0,
                next_notified_class_id,
                next_notes,
                user["id"],
                entry_id,
            ),
        )

        action_name = (
            "CANCEL_WAITLIST_ENTRY"
            if next_status == "cancelled"
            else ("NOTIFY_WAITLIST_ENTRY" if set_notified_now else "UPDATE_WAITLIST_ENTRY")
        )
        record_audit_log_strict(
            conn,
            user,
            action_name,
            "waitlist_entries",
            entry_id,
            f"Cập nhật danh sách chờ #{entry_id} ({existing['student_code']} - {existing['course_code']}: {current_status} -> {next_status}, ca: {next_shift})",
        )

    updated = _select_waitlist_entry(conn, entry_id)
    msg = (
        "Đã hủy mục danh sách chờ."
        if updated and updated["status"] == "cancelled"
        else (
            "Đã đánh dấu thông báo mở chỗ (chưa giữ chỗ và chưa phát sinh học phí)."
            if updated and updated["status"] == "notified"
            else "Đã cập nhật danh sách chờ."
        )
    )
    return success_response(updated, msg)


@router.get("/waitlist/{entry_id}/matching-classes")
def list_waitlist_matching_classes(
    entry_id: int,
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    entry = query_one(
        conn,
        "SELECT id, student_id, course_id, campus_id, status FROM waitlist_entries WHERE id = %s LIMIT 1",
        (entry_id,),
    )
    if entry is None:
        raise ApiError("NOT_FOUND", "Không tìm thấy mục danh sách chờ.", 404)

    rows = serialize_rows(
        query_all(
            conn,
            """SELECT c.id AS classId,
                      c.class_code AS classCode,
                      c.course_id AS courseId,
                      co.course_code AS courseCode,
                      co.title AS courseTitle,
                      COALESCE(c.tuition_fee, co.promo_fee) AS tuitionFee,
                      c.campus,
                      r.campus_id AS campusId,
                      c.room,
                      c.start_date AS startDate,
                      c.max_students AS maxStudents,
                      c.status AS classStatus,
                      t.full_name AS teacherName,
                      (SELECT COUNT(*) FROM enrollments e
                       WHERE e.class_id = c.id AND e.status IN ('confirmed', 'pending')) AS occupiedSeats
               FROM classes c
               JOIN courses co ON co.id = c.course_id
               LEFT JOIN rooms r ON r.id = c.room_id
               LEFT JOIN teachers t ON t.id = c.teacher_id
               WHERE c.course_id = %s
                 AND c.status IN ('open', 'ongoing')
               ORDER BY c.start_date ASC, c.id ASC""",
            (entry["course_id"],),
        )
    )

    preferred_campus = entry.get("campus_id")
    classes_out: list[dict[str, Any]] = []
    for cl in rows:
        max_s = int(cl.get("maxStudents") or 0)
        occ = int(cl.get("occupiedSeats") or 0)
        rem = max(0, max_s - occ)
        cl["occupiedSeats"] = occ
        cl["seatsRemaining"] = rem
        cl["isFull"] = max_s > 0 and rem <= 0
        cl["matchesCampus"] = (
            preferred_campus is None
            or (cl.get("campusId") is not None and int(cl["campusId"]) == int(preferred_campus))
        )
        classes_out.append(cl)

    classes_out.sort(
        key=lambda x: (
            1 if x["isFull"] else 0,
            0 if x["matchesCampus"] else 1,
            str(x.get("startDate") or ""),
            int(x["classId"]),
        )
    )

    return success_response({"entryId": entry_id, "classes": classes_out})


@router.post("/waitlist/{entry_id}/promote")
def promote_waitlist_entry(
    entry_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    """Promote an active waitlist entry into a target class under schedule_mutex + row locks."""
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    class_id = parse_strict_int(body.get("classId")) or 0
    if class_id <= 0:
        raise ApiError("VALIDATION_ERROR", "Vui lòng chọn lớp đích để xếp học viên.", 400)

    confirm_immediately = body.get("confirmImmediately", True)
    if not isinstance(confirm_immediately, bool):
        raise ApiError("VALIDATION_ERROR", "confirmImmediately phải là kiểu boolean.", 400)

    with schedule_mutex(conn):
        return _promote_waitlist_tx(conn, user, entry_id, class_id, confirm_immediately)


def _promote_waitlist_tx(
    conn: Connection,
    user: dict[str, Any],
    entry_id: int,
    class_id: int,
    confirm_immediately: bool,
) -> JSONResponse:
    begin_tx(conn)
    try:
        # Lock class first (consistent with student_create_enrollment) to serialize last-seat races
        cls = query_one(
            conn,
            """SELECT c.id, c.course_id, c.class_code, c.status, c.max_students,
                      c.tuition_fee, co.promo_fee, co.course_code, co.title AS course_title
               FROM classes c
               JOIN courses co ON co.id = c.course_id
               WHERE c.id = %s
               LIMIT 1
               FOR UPDATE""",
            (class_id,),
        )
        if cls is None:
            rollback_tx(conn)
            raise ApiError("NOT_FOUND", "Không tìm thấy lớp học đích.", 404)

        entry = query_one(
            conn,
            """SELECT w.id, w.student_id, w.course_id, w.status, w.preferred_shift,
                      st.student_code, st.full_name AS student_name
               FROM waitlist_entries w
               JOIN students st ON st.id = w.student_id
               WHERE w.id = %s
               LIMIT 1
               FOR UPDATE""",
            (entry_id,),
        )
        if entry is None:
            rollback_tx(conn)
            raise ApiError("NOT_FOUND", "Không tìm thấy mục danh sách chờ.", 404)

        if str(entry["status"]) not in ACTIVE_WAITLIST_STATUSES:
            rollback_tx(conn)
            raise ApiError(
                "WAITLIST_ALREADY_CLOSED",
                f"Mục danh sách chờ đã ở trạng thái '{entry['status']}', không thể xếp lớp.",
                409,
            )

        if int(cls["course_id"]) != int(entry["course_id"]):
            rollback_tx(conn)
            raise ApiError(
                "COURSE_MISMATCH",
                "Lớp học đích không thuộc khóa học mà học viên đã đăng ký chờ.",
                400,
            )

        if str(cls["status"]) not in OPEN_CLASS_STATUSES:
            rollback_tx(conn)
            raise ApiError(
                "CLASS_NOT_OPEN",
                "Lớp học đích hiện không ở trạng thái mở hoặc đang học.",
                400,
            )

        student_id = int(entry["student_id"])

        # Rule 02: prevent duplicate active enrollment for same course
        dup_course = query_one(
            conn,
            """SELECT e.id, c.class_code
               FROM enrollments e
               JOIN classes c ON c.id = e.class_id
               WHERE e.student_id = %s
                 AND c.course_id = %s
                 AND c.status IN ('open', 'ongoing')
                 AND e.status IN ('confirmed', 'pending')
               LIMIT 1 FOR UPDATE""",
            (student_id, entry["course_id"]),
        )
        if dup_course is not None:
            rollback_tx(conn)
            raise ApiError(
                "ALREADY_ENROLLED_IN_COURSE",
                f"Học viên đã có lượt ghi danh hiệu lực tại lớp {dup_course['class_code']} cùng khóa học.",
                409,
            )

        # Rule 03: check available seat strictly under class row lock
        occ_row = query_one(
            conn,
            """SELECT COUNT(*) AS cnt FROM enrollments
               WHERE class_id = %s AND status IN ('confirmed', 'pending')""",
            (class_id,),
        )
        occupied = int((occ_row or {}).get("cnt") or 0)
        max_students = int(cls["max_students"] or 0)
        if max_students > 0 and occupied >= max_students:
            rollback_tx(conn)
            raise ApiError(
                "CLASS_FULL",
                f"Lớp {cls['class_code']} đã đủ sĩ số ({occupied}/{max_students}). Học viên vẫn được giữ trong danh sách chờ và chưa phát sinh học phí.",
                409,
            )

        # Rule 04 / LH04: check student schedule conflicts & campus travel buffers
        validate_enrollment(conn, class_id, student_id)

        existing_enr = query_one(
            conn,
            """SELECT id, status FROM enrollments
               WHERE student_id = %s AND class_id = %s
               LIMIT 1 FOR UPDATE""",
            (student_id, class_id),
        )
        if existing_enr is not None and str(existing_enr["status"]) in {"reserved", "transferred"}:
            rollback_tx(conn)
            raise ApiError(
                "ENROLLMENT_STATUS_LOCKED",
                "Hồ sơ ghi danh trước đó của học viên tại lớp này đang ở trạng thái bảo lưu/chuyển lớp.",
                409,
            )

        fee = (
            int(cls["tuition_fee"])
            if cls.get("tuition_fee") is not None
            else int(cls["promo_fee"] or 0)
        )
        target_enr_status = "confirmed" if confirm_immediately else "pending"

        if existing_enr is not None and str(existing_enr["status"]) == "cancelled":
            enrollment_id = int(existing_enr["id"])
            execute_stmt(
                conn,
                """UPDATE enrollments
                   SET status = %s, quoted_fee = %s, enrolled_at = NOW()
                   WHERE id = %s""",
                (target_enr_status, fee, enrollment_id),
            )
        else:
            enrollment_id, _ = execute_stmt(
                conn,
                """INSERT INTO enrollments (student_id, class_id, status, quoted_fee)
                   VALUES (%s, %s, %s, %s)""",
                (student_id, class_id, target_enr_status, fee),
            )

        invoice_id: int | None = None
        invoice_code: str | None = None
        due_date: str | None = None
        if confirm_immediately:
            due_date = (datetime.now(get_app_timezone()) + timedelta(days=7)).strftime("%Y-%m-%d")
            stable_code = f"PT-ENR-{enrollment_id:06d}"
            existing_inv = query_one(
                conn,
                """SELECT id, invoice_code, amount_due, due_date
                   FROM tuition_invoices WHERE enrollment_id = %s LIMIT 1 FOR UPDATE""",
                (enrollment_id,),
            )
            if existing_inv is None:
                invoice_id, _ = execute_stmt(
                    conn,
                    """INSERT INTO tuition_invoices
                       (enrollment_id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status, due_date)
                       VALUES (%s, %s, %s, 0, 0, 'unpaid', %s)""",
                    (enrollment_id, stable_code, fee, due_date),
                )
                invoice_code = stable_code
            else:
                invoice_id = int(existing_inv["id"])
                invoice_code = str(existing_inv["invoice_code"])
                raw_due = existing_inv.get("due_date")
                due_date = (
                    raw_due.strftime("%Y-%m-%d")
                    if hasattr(raw_due, "strftime")
                    else str(raw_due)
                )

        execute_stmt(
            conn,
            """UPDATE waitlist_entries
               SET status = 'enrolled',
                   enrolled_class_id = %s,
                   enrollment_id = %s,
                   updated_by_user_id = %s
               WHERE id = %s""",
            (class_id, enrollment_id, user["id"], entry_id),
        )

        audit_detail = (
            f"Xếp học viên {entry['student_code']} từ danh sách chờ #{entry_id} vào lớp {cls['class_code']} "
            f"(trạng thái: {target_enr_status}"
            + (f", sinh phiếu thu {invoice_code} {format_vnd(fee)} đ)" if invoice_code else ", chưa sinh phiếu thu)")
        )
        record_audit_log_strict(
            conn,
            user,
            "PROMOTE_WAITLIST_TO_CLASS",
            "waitlist_entries",
            entry_id,
            audit_detail,
        )
        commit_tx(conn)
    except ApiError:
        if in_transaction(conn):
            rollback_tx(conn)
        raise
    except Exception as exc:
        if in_transaction(conn):
            rollback_tx(conn)
        print(f"[IFBBPRO promote_waitlist] {exc}", file=sys.stderr)
        raise ApiError("SERVER_ERROR", "Không thể xếp lớp từ danh sách chờ.", 500) from exc

    updated_entry = _select_waitlist_entry(conn, entry_id)
    return success_response(
        {
            "entry": updated_entry,
            "enrollmentId": enrollment_id,
            "enrollmentStatus": target_enr_status,
            "classId": class_id,
            "classCode": str(cls["class_code"]),
            "invoiceId": invoice_id,
            "invoiceCode": invoice_code,
            "amountDue": fee if confirm_immediately else 0,
            "dueDate": due_date,
            "seatHeld": True,
            "invoiceCreated": invoice_id is not None,
        },
        (
            f"Đã xếp {entry['student_name']} vào lớp {cls['class_code']} và tạo phiếu thu {invoice_code} ({format_vnd(fee)} đ)."
            if confirm_immediately
            else f"Đã chuyển {entry['student_name']} sang đơn ghi danh chờ duyệt lớp {cls['class_code']}."
        ),
        201,
    )
