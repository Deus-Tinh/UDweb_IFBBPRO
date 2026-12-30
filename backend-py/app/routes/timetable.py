from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.auth import require_auth, require_roles
from app.core.schedule_notifications import mark_read, unread_changes
from app.core.timetable import query_timetable
from app.db import get_db
from app.responses import success_response

router = APIRouter(prefix="/schedules", tags=["timetable"])


@router.get("/timetable")
def get_timetable(
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user: dict[str, Any] = require_auth(conn, request)
    require_roles(user, ("admin", "staff", "teacher", "student"))
    data = query_timetable(conn, user, dict(request.query_params))
    return success_response(data)


@router.get("/notifications")
def get_schedule_notifications(request: Request, conn: Connection = Depends(get_db)) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("teacher", "student"))
    return success_response({"notifications": unread_changes(conn, user)})


@router.patch("/notifications/{notification_id}/read")
def read_schedule_notification(
    notification_id: int, request: Request, conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("teacher", "student"))
    mark_read(conn, user, notification_id)
    return success_response({"id": notification_id})
