from __future__ import annotations

from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse, JSONResponse
from pymysql.connections import Connection

from app.core.applications import (
    decide_admin_application,
    decode_and_verify_cv_bytes,
    extract_admin_application_cv,
    list_admin_applications,
    list_application_courses,
    list_my_applications,
    read_admin_application_cv,
    submit_application,
)
from app.core.auth import require_auth, require_roles
from app.core.cv_extractor import extract_cv_hybrid, import_teacher_from_cv_draft
from app.db import get_db
from app.responses import get_json_body, success_response

router = APIRouter(tags=["applications"])


@router.get("/applications/courses")
def route_application_courses(
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    require_auth(conn, request)
    return success_response({"courses": list_application_courses(conn)})


@router.get("/applications/my")
def route_my_applications(
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    return success_response({"applications": list_my_applications(conn, user)})


@router.post("/applications")
def route_submit_application(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    data = submit_application(conn, user, body)
    return success_response(
        data,
        "Đã nộp hồ sơ ứng tuyển thành công. Chỉ Admin có quyền xem CV và xét duyệt.",
        201,
    )


@router.get("/admin/applications")
def route_admin_list_applications(
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin",))
    status_filter = (request.query_params.get("status") or "").strip().lower() or None
    return success_response(list_admin_applications(conn, status_filter))


@router.get("/admin/applications/{app_id}/cv")
def route_admin_download_cv(
    app_id: int,
    request: Request,
    conn: Connection = Depends(get_db),
) -> FileResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin",))
    file_path, original_name, mime_type = read_admin_application_cv(conn, app_id)
    encoded = quote(original_name)
    return FileResponse(
        path=file_path,
        media_type=mime_type,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{encoded}",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


@router.post("/admin/applications/{app_id}/decision")
def route_admin_decide_application(
    app_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin",))
    data = decide_admin_application(conn, user, app_id, body)
    msg = (
        "Hồ sơ này đã được xử lý với cùng quyết định trước đó."
        if data.get("idempotent")
        else (
            "Đã duyệt hồ sơ và cấp quyền tài khoản."
            if data.get("status") == "approved"
            else "Đã từ chối hồ sơ ứng tuyển."
        )
    )
    return success_response(data, msg)


@router.post("/admin/applications/{app_id}/extract-cv")
def route_admin_extract_application_cv(
    app_id: int,
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin",))
    data = extract_admin_application_cv(conn, app_id)
    return success_response(data, "Đã trích xuất thông tin dự thảo từ CV.")


@router.post("/admin/teachers/cv-extract")
def route_admin_extract_teacher_cv(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin",))
    cv_bytes, original_name, mime_type, _storage_key = decode_and_verify_cv_bytes(
        body.get("cvContentBase64"), body.get("cvFileName")
    )
    data = extract_cv_hybrid(conn, cv_bytes, original_name, mime_type)
    return success_response(data, "Đã trích xuất bản nháp hồ sơ giáo viên từ CV.")


@router.post("/admin/teachers/import-from-cv")
def route_admin_import_teacher_from_cv(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin",))
    data = import_teacher_from_cv_draft(conn, user, body)
    return success_response(data, "Đã tạo hồ sơ và phân quyền Giáo viên thành công.", 201)
