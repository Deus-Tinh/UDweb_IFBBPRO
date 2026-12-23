from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.auth import require_auth, require_roles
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
