from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.auth import require_auth, require_roles
from app.core.tuition_discounts import create_discount, decide_discount, list_discounts
from app.db import get_db
from app.responses import get_json_body, success_response

router = APIRouter(prefix="/tuition-discounts", tags=["tuition-discounts"])


@router.get("")
def discounts(request: Request, conn: Connection = Depends(get_db)) -> JSONResponse:
    actor = require_auth(conn, request)
    require_roles(actor, ("staff", "admin", "student"))
    return success_response({"discounts": list_discounts(conn, actor)})


@router.post("")
def request_discount(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = require_auth(conn, request)
    require_roles(actor, ("staff",))
    return success_response(
        create_discount(conn, actor, body), "Đã gửi đề nghị miễn giảm để duyệt.", 201
    )


@router.post("/{discount_id}/decision")
def review_discount(
    discount_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = require_auth(conn, request)
    require_roles(actor, ("admin",))
    return success_response(
        decide_discount(conn, actor, discount_id, body), "Đã xử lý đề nghị miễn giảm."
    )
