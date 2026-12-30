from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.affected_sessions import approve_changes, preview_changes
from app.core.auth import require_auth, require_roles
from app.core.schedule_adjustments import (
    assign_substitute,
    cancel_session,
    create_makeup_session,
    get_session_history,
    reschedule_session,
    set_session_lock,
)
from app.db import get_db
from app.responses import get_json_body, success_response

router = APIRouter(prefix="/staff/schedules", tags=["schedule adjustments"])


def _staff_or_admin(request: Request, conn: Connection = Depends(get_db)) -> dict[str, Any]:
    user = require_auth(conn, request)
    require_roles(user, ("staff", "admin"))
    return user


@router.post("/affected/preview")
def preview_affected_sessions(
    body: dict[str, Any] = Depends(get_json_body),
    _: dict[str, Any] = Depends(_staff_or_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    return success_response(preview_changes(conn, body))


@router.post("/affected/approve")
def approve_affected_sessions(
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_staff_or_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    return success_response(approve_changes(conn, user, body))


@router.post("/{schedule_id}/reschedule")
def staff_reschedule_session(
    schedule_id: int,
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_staff_or_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    data = reschedule_session(conn, user, schedule_id, body)
    return success_response(data, "Đã dời buổi học và kiểm tra lại toàn bộ ràng buộc.", 201)


@router.post("/{schedule_id}/substitute")
def staff_assign_substitute(
    schedule_id: int,
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_staff_or_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    data = assign_substitute(conn, user, schedule_id, body)
    return success_response(data, "Đã cập nhật giáo viên phụ trách buổi học.")


@router.post("/{schedule_id}/cancel")
def staff_cancel_session(
    schedule_id: int,
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_staff_or_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    data = cancel_session(conn, user, schedule_id, body)
    return success_response(data, "Đã hủy buổi học.")


@router.post("/{schedule_id}/makeup")
def staff_create_makeup_session(
    schedule_id: int,
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_staff_or_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    data = create_makeup_session(conn, user, schedule_id, body)
    return success_response(data, "Đã xếp buổi học bù liên kết với buổi gốc.", 201)


@router.patch("/{schedule_id}/lock")
def staff_set_session_lock(
    schedule_id: int,
    body: dict[str, Any] = Depends(get_json_body),
    user: dict[str, Any] = Depends(_staff_or_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    return success_response(set_session_lock(conn, user, schedule_id, body))


@router.get("/{schedule_id}/history")
def staff_session_history(
    schedule_id: int,
    _: dict[str, Any] = Depends(_staff_or_admin),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    return success_response(get_session_history(conn, schedule_id))
