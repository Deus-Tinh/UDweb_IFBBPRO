from __future__ import annotations

import json
import re
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse


class ApiError(Exception):
    """Domain/HTTP error rendered in the standard {code, message, details?} contract."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: dict[str, list[str]] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details


def success_response(
    data: Any, message: str | None = None, status_code: int = 200
) -> JSONResponse:
    body: dict[str, Any] = {
        "success": True,
        "data": data,
    }
    if message is not None:
        body["message"] = message
    return JSONResponse(content=body, status_code=status_code)


def error_response(
    code: str,
    message: str,
    status_code: int,
    details: dict[str, list[str]] | None = None,
) -> JSONResponse:
    body: dict[str, Any] = {
        "code": code,
        "message": message,
    }
    if details is not None:
        body["details"] = details
    return JSONResponse(content=body, status_code=status_code)


async def get_json_body(request: Request) -> dict[str, Any]:
    """Parse request body as a JSON object; empty body yields {}; malformed JSON raises 400."""
    raw = await request.body()
    if not raw or not raw.strip():
        return {}
    try:
        decoded = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ApiError("INVALID_JSON", "Dữ liệu JSON gửi lên không hợp lệ.", 400) from exc
    if not isinstance(decoded, dict):
        raise ApiError("INVALID_JSON", "Dữ liệu JSON gửi lên không hợp lệ.", 400)
    return decoded


def format_vnd(amount: int) -> str:
    """Format integer VND using dot thousands separator (matching PHP number_format(..., 0, ',', '.'))."""
    return f"{amount:,}".replace(",", ".")


def parse_strict_int(raw: Any) -> int | None:
    """Mirror PHP FILTER_VALIDATE_INT semantics for JSON numbers/strings."""
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw
    if isinstance(raw, float):
        if raw.is_integer():
            return int(raw)
        return None
    if isinstance(raw, str):
        s = raw.strip()
        if re.fullmatch(r"[+-]?\d+", s):
            try:
                return int(s)
            except ValueError:
                return None
    return None


def parse_strict_bool(raw: Any) -> bool | None:
    """Mirror PHP filter_var($val, FILTER_VALIDATE_BOOLEAN, FILTER_NULL_ON_FAILURE)."""
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, int):
        if raw == 1:
            return True
        if raw == 0:
            return False
        return None
    if isinstance(raw, str):
        lowered = raw.strip().lower()
        if lowered in {"1", "true", "on", "yes"}:
            return True
        if lowered in {"0", "false", "off", "no", ""}:
            return False
    return None
