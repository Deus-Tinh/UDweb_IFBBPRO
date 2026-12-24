from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.auth import is_valid_ymd_date, require_auth, require_roles
from app.core.timesheets import (
    admin_decide_timesheet,
    list_admin_timesheets,
    list_staff_timesheets,
    list_teacher_timesheets,
    staff_confirm_timesheet,
    teacher_checkin_timesheet,
)
from app.db import get_db
from app.responses import ApiError, get_json_body, parse_strict_int, success_response

router = APIRouter(tags=["timesheets"])


def _parse_query_filters(request: Request) -> dict[str, Any]:
    qp = request.query_params
    status = (qp.get("status") or "").strip().lower() or None
    teacher_raw = qp.get("teacherId")
    teacher_id = parse_strict_int(teacher_raw) if teacher_raw is not None and teacher_raw != "" else None
    from_date = (qp.get("fromDate") or "").strip() or None
    to_date = (qp.get("toDate") or "").strip() or None
    if from_date is not None and not is_valid_ymd_date(from_date):
        raise ApiError("VALIDATION_ERROR", "fromDate phải đúng định dạng YYYY-MM-DD.", 400)
    if to_date is not None and not is_valid_ymd_date(to_date):
        raise ApiError("VALIDATION_ERROR", "toDate phải đúng định dạng YYYY-MM-DD.", 400)
    return {
        "status": status,
        "teacher_id": teacher_id,
        "from_date": from_date,
        "to_date": to_date,
    }


@router.post("/teacher/schedules/{schedule_id}/timesheet-checkin")
def route_teacher_checkin_timesheet(
    schedule_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("teacher",))
    data, idempotent = teacher_checkin_timesheet(conn, user, schedule_id, body.get("note"))
    msg = (
        "Bạn đã check-in giảng dạy cho buổi này trước đó."
        if idempotent
        else "Đã gửi check-in giảng dạy (chờ Giáo vụ xác nhận)."
    )
    return success_response(data, msg, 200 if idempotent else 201)


@router.get("/teacher/timesheets")
def route_teacher_list_timesheets(
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("teacher",))
    return success_response(list_teacher_timesheets(conn, user))


@router.get("/staff/timesheets")
def route_staff_list_timesheets(
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("staff", "admin"))
    return success_response(list_staff_timesheets(conn, **_parse_query_filters(request)))


@router.post("/staff/timesheets")
def route_staff_confirm_timesheet(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    # Maker-Checker: only staff confirms teaching attendance (admin approves/rejects)
    require_roles(user, ("staff",))
    data = staff_confirm_timesheet(conn, user, body)
    return success_response(data, "Đã xác nhận chấm công giáo viên và gửi Admin duyệt.")


@router.get("/admin/timesheets")
def route_admin_list_timesheets(
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin",))
    return success_response(list_admin_timesheets(conn, **_parse_query_filters(request)))


@router.post("/admin/timesheets/{timesheet_id}/decision")
def route_admin_decide_timesheet(
    timesheet_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin",))
    data = admin_decide_timesheet(conn, user, timesheet_id, body)
    msg = (
        "Bản ghi chấm công đã được xử lý với cùng quyết định trước đó."
        if data.get("idempotent")
        else (
            "Đã duyệt chốt bảng công giáo viên."
            if data.get("status") == "approved"
            else "Đã từ chối bảng công giáo viên."
        )
    )
    return success_response(data, msg)
