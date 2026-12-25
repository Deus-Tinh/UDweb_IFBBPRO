"""LH09: Quản lý đơn xin nghỉ dạy, xác định buổi ảnh hưởng và chặn phân công mới."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.core.auth import require_auth, require_roles
from app.db import (
    execute_stmt,
    get_db,
    query_all,
    query_one,
    serialize_row,
    serialize_rows,
    transaction,
)
from app.responses import ApiError, get_json_body, parse_strict_int, success_response

router = APIRouter(tags=["teacher-leaves"])

_ALLOWED_LEAVE_TYPES = frozenset({"personal", "sick", "annual", "emergency", "other"})
_ALLOWED_LEAVE_STATUSES = frozenset({"pending", "approved", "rejected", "cancelled", "all"})
_MAX_LEAVE_DAYS = 90


def _parse_leave_datetime(raw: Any, label: str, *, end_of_day: bool = False) -> datetime:
    if not isinstance(raw, str) or not raw.strip():
        raise ApiError("VALIDATION_ERROR", f"Vui lòng nhập {label} hợp lệ.", 400)
    text = raw.strip().replace("T", " ")
    # Date-only YYYY-MM-DD convenience
    if len(text) == 10:
        try:
            d = datetime.strptime(text, "%Y-%m-%d")
            return d.replace(hour=23, minute=59, second=59) if end_of_day else d
        except ValueError as exc:
            raise ApiError("VALIDATION_ERROR", f"{label} không đúng định dạng ngày/giờ.", 400) from exc
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(text[:19], fmt)
        except ValueError:
            continue
    raise ApiError(
        "VALIDATION_ERROR",
        f"{label} phải theo định dạng YYYY-MM-DD hoặc YYYY-MM-DD HH:MM.",
        400,
    )


def find_affected_sessions(
    conn: Connection,
    teacher_id: int,
    start_at: datetime | str,
    end_at: datetime | str,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Find active class sessions where teacher_id is effective teacher overlapping [start_at, end_at].

    Honors Rule 11: lists ALL impacted sessions (both unlocked and locked), flags locked sessions
    as 'requires_admin_unlock', and leaves unaffected sessions untouched.
    """
    rows = serialize_rows(
        query_all(
            conn,
            """SELECT s.id AS scheduleId,
                      s.schedule_code AS scheduleCode,
                      s.class_id AS classId,
                      c.class_code AS classCode,
                      co.title AS courseTitle,
                      s.title,
                      s.event_date AS eventDate,
                      s.time_slot AS timeSlot,
                      s.start_at AS startAt,
                      s.end_at AS endAt,
                      s.location,
                      s.session_status AS sessionStatus,
                      s.is_locked AS isLocked,
                      COALESCE(sa.assignment_role, 'primary') AS assignmentRole
               FROM schedules s
               JOIN classes c ON c.id = s.class_id
               JOIN courses co ON co.id = c.course_id
               LEFT JOIN session_assignments sa ON sa.schedule_id = s.id AND sa.status = 'active'
               WHERE s.schedule_type = 'class_session'
                 AND s.session_status IN ('scheduled', 'ongoing')
                 AND COALESCE(sa.teacher_id, c.teacher_id) = %s
                 AND COALESCE(s.start_at, TIMESTAMP(s.event_date, '00:00:00')) < %s
                 AND COALESCE(s.end_at, TIMESTAMP(s.event_date, '23:59:59')) > %s
               ORDER BY COALESCE(s.start_at, TIMESTAMP(s.event_date, '00:00:00')) ASC, s.id ASC""",
            (teacher_id, end_at, start_at),
        )
    )

    locked_count = 0
    for item in rows:
        locked = bool(item.get("isLocked"))
        item["isLocked"] = locked
        if locked:
            locked_count += 1
            item["actionRequired"] = "requires_admin_unlock"
            item["actionNote"] = (
                "Buổi học đã khóa: cần báo Quản trị viên (Admin) mở khóa trước khi dạy thay hoặc dời lịch."
            )
        else:
            item["actionRequired"] = "needs_substitute_or_makeup"
            item["actionNote"] = "Cần phân công giáo viên dạy thay hoặc xếp lịch học bù."

    unlocked_count = len(rows) - locked_count
    impact = {
        "totalAffected": len(rows),
        "lockedCount": locked_count,
        "unlockedCount": unlocked_count,
        "requiresAdminAttention": locked_count > 0,
    }
    return rows, impact


def _select_leave_row(conn: Connection, leave_id: int) -> dict[str, Any] | None:
    row = query_one(
        conn,
        """SELECT l.id,
                  l.teacher_id AS teacherId,
                  t.teacher_code AS teacherCode,
                  t.full_name AS teacherName,
                  t.phone AS teacherPhone,
                  l.leave_type AS leaveType,
                  l.start_at AS startAt,
                  l.end_at AS endAt,
                  l.reason,
                  l.status,
                  l.reviewed_by_user_id AS reviewedByUserId,
                  u.full_name AS reviewedByName,
                  l.reviewed_at AS reviewedAt,
                  l.review_note AS reviewNote,
                  l.affected_sessions_count AS affectedSessionsCount,
                  l.created_at AS createdAt,
                  l.updated_at AS updatedAt
           FROM teacher_leave_requests l
           JOIN teachers t ON t.id = l.teacher_id
           LEFT JOIN users u ON u.id = l.reviewed_by_user_id
           WHERE l.id = %s LIMIT 1""",
        (leave_id,),
    )
    return serialize_row(row)


@router.get("/teacher-leaves")
def list_teacher_leaves(
    request: Request,
    status: str = Query(default="all"),
    teacherId: int | None = Query(default=None),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff", "teacher"))

    status_clean = status.strip().lower()
    if status_clean not in _ALLOWED_LEAVE_STATUSES:
        raise ApiError(
            "VALIDATION_ERROR",
            "Trạng thái lọc chỉ chấp nhận pending, approved, rejected, cancelled hoặc all.",
            400,
        )

    where_parts: list[str] = []
    params: list[Any] = []

    if user["role"] == "teacher":
        if user.get("teacherId") is None:
            raise ApiError("FORBIDDEN", "Tài khoản chưa liên kết hồ sơ giảng viên.", 403)
        where_parts.append("l.teacher_id = %s")
        params.append(int(user["teacherId"]))
    elif teacherId is not None and teacherId > 0:
        where_parts.append("l.teacher_id = %s")
        params.append(teacherId)

    if status_clean != "all":
        where_parts.append("l.status = %s")
        params.append(status_clean)

    where_sql = f"WHERE {' AND '.join(where_parts)}" if where_parts else ""
    rows = serialize_rows(
        query_all(
            conn,
            f"""SELECT l.id,
                       l.teacher_id AS teacherId,
                       t.teacher_code AS teacherCode,
                       t.full_name AS teacherName,
                       t.phone AS teacherPhone,
                       l.leave_type AS leaveType,
                       l.start_at AS startAt,
                       l.end_at AS endAt,
                       l.reason,
                       l.status,
                       l.reviewed_by_user_id AS reviewedByUserId,
                       u.full_name AS reviewedByName,
                       l.reviewed_at AS reviewedAt,
                       l.review_note AS reviewNote,
                       l.affected_sessions_count AS affectedSessionsCount,
                       l.created_at AS createdAt,
                       l.updated_at AS updatedAt
                FROM teacher_leave_requests l
                JOIN teachers t ON t.id = l.teacher_id
                LEFT JOIN users u ON u.id = l.reviewed_by_user_id
                {where_sql}
                ORDER BY FIELD(l.status, 'pending', 'approved', 'rejected', 'cancelled'),
                         l.start_at DESC, l.id DESC""",
            params or None,
        )
    )

    for item in rows:
        affected, impact = find_affected_sessions(
            conn, int(item["teacherId"]), item["startAt"], item["endAt"]
        )
        item["liveAffectedCount"] = impact["totalAffected"]
        item["lockedAffectedCount"] = impact["lockedCount"]
        item["requiresAdminAttention"] = impact["requiresAdminAttention"]
        item["affectedSessions"] = affected

    summary = {
        "total": len(rows),
        "pendingCount": sum(1 for r in rows if r["status"] == "pending"),
        "approvedCount": sum(1 for r in rows if r["status"] == "approved"),
        "rejectedCount": sum(1 for r in rows if r["status"] == "rejected"),
        "cancelledCount": sum(1 for r in rows if r["status"] == "cancelled"),
    }
    return success_response({"items": rows, "summary": summary})


@router.get("/teacher-leaves/{leave_id}")
def get_teacher_leave_detail(
    leave_id: int,
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff", "teacher"))

    leave = _select_leave_row(conn, leave_id)
    if leave is None:
        raise ApiError("LEAVE_NOT_FOUND", "Không tìm thấy đơn xin nghỉ dạy.", 404)

    if user["role"] == "teacher":
        if user.get("teacherId") is None or int(leave["teacherId"]) != int(user["teacherId"]):
            raise ApiError(
                "FORBIDDEN",
                "Giáo viên chỉ được xem đơn xin nghỉ dạy của chính mình.",
                403,
            )

    affected, impact = find_affected_sessions(
        conn, int(leave["teacherId"]), leave["startAt"], leave["endAt"]
    )
    return success_response(
        {
            "leave": leave,
            "affectedSessions": affected,
            "impactSummary": impact,
        }
    )


@router.post("/teacher-leaves")
async def create_teacher_leave_request(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff", "teacher"))

    if user["role"] == "teacher":
        if user.get("teacherId") is None:
            raise ApiError("FORBIDDEN", "Tài khoản chưa liên kết hồ sơ giảng viên.", 403)
        requested_tid = parse_strict_int(body.get("teacherId")) if body.get("teacherId") is not None else None
        if requested_tid is not None and requested_tid != int(user["teacherId"]):
            raise ApiError(
                "FORBIDDEN",
                "Giáo viên không thể tạo đơn xin nghỉ dạy thay cho giảng viên khác.",
                403,
            )
        target_teacher_id = int(user["teacherId"])
    else:
        parsed_tid = parse_strict_int(body.get("teacherId"))
        if parsed_tid is None or parsed_tid <= 0:
            raise ApiError("VALIDATION_ERROR", "Vui lòng chọn giảng viên (teacherId).", 400)
        target_teacher_id = parsed_tid

    start_dt = _parse_leave_datetime(body.get("startAt"), "Thời điểm bắt đầu nghỉ", end_of_day=False)
    end_dt = _parse_leave_datetime(body.get("endAt"), "Thời điểm kết thúc nghỉ", end_of_day=True)
    if end_dt <= start_dt:
        raise ApiError(
            "VALIDATION_ERROR",
            "Thời điểm kết thúc nghỉ phải sau thời điểm bắt đầu nghỉ.",
            400,
        )
    if end_dt - start_dt > timedelta(days=_MAX_LEAVE_DAYS):
        raise ApiError(
            "VALIDATION_ERROR",
            f"Khoảng thời gian nghỉ mỗi đơn tối đa {_MAX_LEAVE_DAYS} ngày.",
            400,
        )

    leave_type = str(body.get("leaveType") or "personal").strip().lower()
    if leave_type not in _ALLOWED_LEAVE_TYPES:
        raise ApiError(
            "VALIDATION_ERROR",
            "Loại nghỉ dạy chỉ chấp nhận personal, sick, annual, emergency hoặc other.",
            400,
        )

    reason = str(body.get("reason") or "").strip()
    if len(reason) < 5 or len(reason) > 500:
        raise ApiError(
            "VALIDATION_ERROR",
            "Lý do xin nghỉ dạy phải từ 5 đến 500 ký tự.",
            400,
        )

    with transaction(conn):
        teacher_row = query_one(
            conn,
            "SELECT id, teacher_code, full_name, is_active FROM teachers WHERE id = %s FOR UPDATE",
            (target_teacher_id,),
        )
        if teacher_row is None:
            raise ApiError("TEACHER_NOT_FOUND", "Không tìm thấy hồ sơ giảng viên.", 404)
        if not bool(teacher_row["is_active"]):
            raise ApiError("TEACHER_INACTIVE", "Giảng viên đang ngừng hoạt động.", 409)

        overlap = query_one(
            conn,
            """SELECT id, status FROM teacher_leave_requests
               WHERE teacher_id = %s
                 AND status IN ('pending', 'approved')
                 AND start_at < %s AND end_at > %s
               LIMIT 1 FOR UPDATE""",
            (target_teacher_id, end_dt, start_dt),
        )
        if overlap is not None:
            raise ApiError(
                "OVERLAPPING_LEAVE_REQUEST",
                f"Đã có đơn xin nghỉ dạy trùng khung thời gian (đơn #{overlap['id']}, trạng thái '{overlap['status']}').",
                409,
            )

        affected, impact = find_affected_sessions(conn, target_teacher_id, start_dt, end_dt)
        leave_id, _ = execute_stmt(
            conn,
            """INSERT INTO teacher_leave_requests
               (teacher_id, leave_type, start_at, end_at, reason, status, affected_sessions_count)
               VALUES (%s, %s, %s, %s, %s, 'pending', %s)""",
            (
                target_teacher_id,
                leave_type,
                start_dt.strftime("%Y-%m-%d %H:%M:%S"),
                end_dt.strftime("%Y-%m-%d %H:%M:%S"),
                reason,
                impact["totalAffected"],
            ),
        )
        record_audit_log_strict(
            conn,
            user,
            "CREATE_TEACHER_LEAVE",
            "teacher_leave_requests",
            leave_id,
            f"Đơn nghỉ dạy GV {teacher_row['teacher_code']} ({start_dt:%Y-%m-%d %H:%M} -> {end_dt:%Y-%m-%d %H:%M}), ảnh hưởng {impact['totalAffected']} buổi ({impact['lockedCount']} buổi khóa).",
        )

    leave = _select_leave_row(conn, leave_id)
    return success_response(
        {
            "id": leave_id,
            "leave": leave,
            "affectedSessions": affected,
            "impactSummary": impact,
        },
        "Đã gửi đơn xin nghỉ dạy thành công.",
        201,
    )


@router.post("/teacher-leaves/{leave_id}/decision")
async def decide_teacher_leave_request(
    leave_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = require_auth(conn, request)
    require_roles(actor, ("admin", "staff"))

    decision = str(body.get("decision") or "").strip().lower()
    if decision not in {"approved", "rejected"}:
        raise ApiError(
            "VALIDATION_ERROR",
            "Quyết định duyệt đơn nghỉ dạy chỉ chấp nhận 'approved' hoặc 'rejected'.",
            400,
        )

    review_note = str(body.get("reviewNote") or body.get("note") or "").strip()[:255]
    if decision == "rejected" and len(review_note) < 5:
        raise ApiError(
            "VALIDATION_ERROR",
            "Khi từ chối đơn xin nghỉ dạy, vui lòng nhập lý do từ chối (tối thiểu 5 ký tự).",
            400,
        )

    with transaction(conn):
        row = query_one(
            conn,
            "SELECT * FROM teacher_leave_requests WHERE id = %s FOR UPDATE",
            (leave_id,),
        )
        if row is None:
            raise ApiError("LEAVE_NOT_FOUND", "Không tìm thấy đơn xin nghỉ dạy.", 404)
        if str(row["status"]) != "pending":
            raise ApiError(
                "LEAVE_ALREADY_DECIDED",
                f"Đơn nghỉ dạy hiện ở trạng thái '{row['status']}', không thể duyệt lại.",
                409,
            )

        teacher_id = int(row["teacher_id"])
        if decision == "approved":
            other_approved = query_one(
                conn,
                """SELECT id FROM teacher_leave_requests
                   WHERE teacher_id = %s AND id <> %s AND status = 'approved'
                     AND start_at < %s AND end_at > %s
                   LIMIT 1 FOR UPDATE""",
                (teacher_id, leave_id, row["end_at"], row["start_at"]),
            )
            if other_approved is not None:
                raise ApiError(
                    "OVERLAPPING_LEAVE_REQUEST",
                    f"Giáo viên đã có đơn nghỉ dạy được duyệt trùng thời gian (#{other_approved['id']}).",
                    409,
                )

        affected, impact = find_affected_sessions(
            conn, teacher_id, row["start_at"], row["end_at"]
        )
        execute_stmt(
            conn,
            """UPDATE teacher_leave_requests
               SET status = %s,
                   reviewed_by_user_id = %s,
                   reviewed_at = NOW(),
                   review_note = %s,
                   affected_sessions_count = %s
               WHERE id = %s""",
            (
                decision,
                int(actor["id"]),
                review_note or (
                    "Giáo vụ đã phê duyệt nghỉ dạy và kích hoạt chặn phân công mới."
                    if decision == "approved"
                    else review_note
                ),
                impact["totalAffected"],
                leave_id,
            ),
        )
        record_audit_log_strict(
            conn,
            actor,
            "APPROVE_TEACHER_LEAVE" if decision == "approved" else "REJECT_TEACHER_LEAVE",
            "teacher_leave_requests",
            leave_id,
            f"{'Duyệt' if decision == 'approved' else 'Từ chối'} đơn nghỉ dạy #{leave_id} (GV #{teacher_id}): ảnh hưởng {impact['totalAffected']} buổi, {impact['lockedCount']} buổi khóa.",
        )

    leave = _select_leave_row(conn, leave_id)
    msg = (
        f"Đã phê duyệt đơn nghỉ dạy. Xác định {impact['totalAffected']} buổi cần xử lý"
        + (f" (gồm {impact['lockedCount']} buổi đã khóa cần báo Admin)." if impact["lockedCount"] else ".")
        if decision == "approved"
        else "Đã từ chối đơn xin nghỉ dạy."
    )
    return success_response(
        {
            "leave": leave,
            "affectedSessions": affected,
            "impactSummary": impact,
        },
        msg,
    )


@router.post("/teacher-leaves/{leave_id}/cancel")
async def cancel_teacher_leave_request(
    leave_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = require_auth(conn, request)
    require_roles(actor, ("admin", "staff", "teacher"))
    cancel_note = str(body.get("note") or body.get("reviewNote") or "").strip()[:255]

    with transaction(conn):
        row = query_one(
            conn,
            "SELECT * FROM teacher_leave_requests WHERE id = %s FOR UPDATE",
            (leave_id,),
        )
        if row is None:
            raise ApiError("LEAVE_NOT_FOUND", "Không tìm thấy đơn xin nghỉ dạy.", 404)

        current_status = str(row["status"])
        if actor["role"] == "teacher":
            if actor.get("teacherId") is None or int(row["teacher_id"]) != int(actor["teacherId"]):
                raise ApiError("FORBIDDEN", "Bạn chỉ được hủy đơn xin nghỉ dạy của chính mình.", 403)
            if current_status != "pending":
                raise ApiError(
                    "LEAVE_CANNOT_BE_CANCELLED_BY_TEACHER",
                    "Đơn nghỉ dạy đã được xử lý; vui lòng liên hệ Giáo vụ nếu muốn thu hồi lịch nghỉ.",
                    409,
                )
        else:
            if current_status not in {"pending", "approved"}:
                raise ApiError(
                    "LEAVE_ALREADY_DECIDED",
                    f"Đơn nghỉ dạy đang ở trạng thái '{current_status}', không thể hủy.",
                    409,
                )

        execute_stmt(
            conn,
            """UPDATE teacher_leave_requests
               SET status = 'cancelled',
                   reviewed_by_user_id = %s,
                   reviewed_at = NOW(),
                   review_note = %s
               WHERE id = %s""",
            (
                int(actor["id"]),
                cancel_note or "Đã hủy đơn xin nghỉ dạy.",
                leave_id,
            ),
        )
        record_audit_log_strict(
            conn,
            actor,
            "CANCEL_TEACHER_LEAVE",
            "teacher_leave_requests",
            leave_id,
            f"Hủy đơn nghỉ dạy #{leave_id} (trạng thái trước: {current_status}).",
        )

    leave = _select_leave_row(conn, leave_id)
    return success_response({"leave": leave}, "Đã hủy đơn xin nghỉ dạy.")
