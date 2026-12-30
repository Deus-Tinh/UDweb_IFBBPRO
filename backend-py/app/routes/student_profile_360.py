"""HS05 route: GET /students/{student_id}/profile-360 with strict owner & role RBAC."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.auth import require_auth
from app.core.student_profile_360 import build_student_profile_360
from app.db import get_db, query_scalar
from app.responses import ApiError, success_response

router = APIRouter(tags=["students-profile-360"])


@router.get("/students/{student_id}/profile-360")
def get_student_profile_360(
    student_id: int,
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    role = str(user.get("role") or "")

    if role == "student":
        own_student_id = query_scalar(
            conn,
            "SELECT id FROM students WHERE user_id = %s LIMIT 1",
            (int(user["id"]),),
        )
        if own_student_id is None or int(own_student_id) != student_id:
            raise ApiError(
                "FORBIDDEN",
                "Học viên chỉ được xem hồ sơ học tập 360° của chính mình.",
                403,
            )
        data = build_student_profile_360(
            conn,
            student_id,
            viewer_role="student",
            redact_internal=True,
        )
        return success_response(data)

    if role not in {"admin", "staff"}:
        raise ApiError(
            "FORBIDDEN",
            "Bạn không có quyền truy cập hồ sơ học tập 360°.",
            403,
        )

    if student_id <= 0:
        raise ApiError(
            "VALIDATION_ERROR",
            "ID học viên phải là số nguyên dương.",
            400,
        )

    data = build_student_profile_360(
        conn,
        student_id,
        viewer_role=role,
        redact_internal=False,
    )
    return success_response(data)
