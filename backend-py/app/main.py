from __future__ import annotations

import os
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pymysql
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import load_app_config, validate_runtime_config
from app.db import create_connection, query_scalar
from app.responses import ApiError, error_response, success_response
from app.routes import (
    admin,
    ai_coordinator,
    applications,
    attendance_analytics,
    auth,
    certificates,
    class_transfers,
    enrollment_reserves,
    foundation,
    placement_tests,
    reports,
    schedule_adjustments,
    schedule_optimizer,
    schedule_rules,
    session_logs,
    staff,
    student,
    student_profile_360,
    students_io,
    teacher,
    teacher_leaves,
    teacher_timesheets,
    timesheets,
    timetable,
    tuition_discounts,
    payment_voids,
    waitlist,
)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    # Fail fast at startup if IFBBPRO_APP_ENV or IFBBPRO_JWT_SECRET is invalid.
    validate_runtime_config()
    yield


app = FastAPI(
    title="IFBBPRO Language Center API",
    version="1.0.0",
    description="Python FastAPI backend for UDweb_IFBBPRO",
    lifespan=lifespan,
)

_cors_origins = load_app_config().get("cors", {}).get("allowed_origins", [])
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
    expose_headers=["Content-Disposition"],
    max_age=86400,
)


@app.exception_handler(ApiError)
async def handle_api_error(_request: Request, exc: ApiError) -> JSONResponse:
    return error_response(exc.code, exc.message, exc.status_code, exc.details)


@app.exception_handler(StarletteHTTPException)
async def handle_http_exception(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    if exc.status_code in {404, 405}:
        return error_response(
            "ROUTE_NOT_FOUND",
            f"Endpoint {request.method.upper()} {request.url.path} không tồn tại.",
            404,
        )
    return error_response(
        "HTTP_ERROR", str(exc.detail or "Lỗi yêu cầu HTTP."), exc.status_code
    )


@app.exception_handler(RequestValidationError)
async def handle_validation_error(
    _request: Request, _exc: RequestValidationError
) -> JSONResponse:
    return error_response(
        "VALIDATION_ERROR", "Dữ liệu yêu cầu không hợp lệ.", 400
    )


@app.exception_handler(pymysql.err.IntegrityError)
async def handle_integrity_error(
    _request: Request, _exc: pymysql.err.IntegrityError
) -> JSONResponse:
    return error_response(
        "DUPLICATE_OR_CONSTRAINT",
        "Dữ liệu bị trùng mã hoặc vi phạm ràng buộc khóa ngoại.",
        409,
    )


@app.exception_handler(pymysql.MySQLError)
async def handle_mysql_error(
    _request: Request, exc: pymysql.MySQLError
) -> JSONResponse:
    print(f"[IFBBPRO pdo] {exc}", file=sys.stderr)
    return error_response(
        "DATABASE_ERROR", "Lỗi xử lý cơ sở dữ liệu MySQL.", 500
    )


@app.exception_handler(Exception)
async def handle_unexpected_error(
    _request: Request, exc: Exception
) -> JSONResponse:
    print(f"[IFBBPRO error] {exc}", file=sys.stderr)
    return error_response(
        "INTERNAL_ERROR", "Lỗi nội bộ máy chủ Python.", 500
    )


def _health_check() -> JSONResponse:
    conn = None
    try:
        cfg = validate_runtime_config()
        conn = create_connection()
        actual_db = str(query_scalar(conn, "SELECT DATABASE()") or "")
        payload: dict[str, str] = {"status": "ok", "database": "connected"}
        qa_run_id = (os.getenv("IFBBPRO_QA_RUN_ID") or "").strip()
        if cfg["app_env"] == "test" and qa_run_id != "":
            payload["qaRunId"] = qa_run_id
            payload["databaseName"] = actual_db
        return success_response(
            payload,
            "IFBBPRO Python API đang hoạt động.",
        )
    except ValueError as exc:
        print(f"[IFBBPRO config] {exc}", file=sys.stderr)
        return error_response("SERVER_MISCONFIGURED", str(exc), 500)
    except Exception as exc:
        print(f"[IFBBPRO health] {exc}", file=sys.stderr)
        return error_response(
            "DB_UNAVAILABLE",
            "Không kết nối được MySQL XAMPP. Vui lòng kiểm tra dịch vụ MySQL.",
            503,
        )
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


@app.get("/")
def root_health() -> JSONResponse:
    return _health_check()


@app.get("/health")
def health() -> JSONResponse:
    return _health_check()


app.include_router(auth.router)
app.include_router(student_profile_360.router)
app.include_router(students_io.router)
app.include_router(foundation.router)
app.include_router(placement_tests.router)
app.include_router(waitlist.router)
app.include_router(class_transfers.router)
app.include_router(enrollment_reserves.router)
app.include_router(certificates.router)
app.include_router(reports.router)
app.include_router(admin.router)
app.include_router(applications.router)
app.include_router(staff.router)
app.include_router(tuition_discounts.router)
app.include_router(payment_voids.router)
app.include_router(schedule_rules.router)
app.include_router(schedule_adjustments.router)
app.include_router(schedule_optimizer.router)
app.include_router(ai_coordinator.router)
app.include_router(timetable.router)
app.include_router(session_logs.router)
app.include_router(attendance_analytics.router)
app.include_router(teacher_leaves.router)
app.include_router(teacher_timesheets.router)
app.include_router(timesheets.router)
app.include_router(teacher.router)
app.include_router(student.router)
