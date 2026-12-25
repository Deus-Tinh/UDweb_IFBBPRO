"""LH14: AI Agent điều phối đào tạo — HTTP routes (Rule 15 human-in-the-loop)."""
from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.ai_coordinator import (
    confirm_ai_proposal,
    create_ai_proposal,
    reject_ai_proposal,
)
from app.core.auth import is_valid_ymd_date, require_auth, require_roles
from app.db import get_db, query_all, query_one, serialize_row
from app.responses import ApiError, get_json_body, parse_strict_int, success_response

router = APIRouter(prefix="/ai-coordinator", tags=["ai-coordinator"])


def _parse_json_col(raw: Any, default: Any) -> Any:
    if raw is None:
        return default
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return default
    return raw


def _format_proposal(row: dict[str, Any], *, include_detail: bool = False) -> dict[str, Any]:
    out = serialize_row(row) or {}
    context = _parse_json_col(out.pop("contextJson", None), {})
    options = _parse_json_col(out.pop("optionsJson", None), [])
    warnings = _parse_json_col(out.pop("policyWarningsJson", None), [])
    exec_result = _parse_json_col(out.pop("executionResultJson", None), None)

    out["optionsCount"] = len(options) if isinstance(options, list) else 0
    out["policyWarnings"] = warnings
    if include_detail:
        out["context"] = context
        out["options"] = options
        out["executionResult"] = exec_result
    else:
        out["executionSummary"] = exec_result
    return out


@router.get("/proposals")
def list_proposals(
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    rows = query_all(
        conn,
        """SELECT p.id, p.proposal_code AS proposalCode, p.intent_type AS intentType,
                  p.prompt_text AS promptText, p.analysis_summary AS analysisSummary,
                  p.context_json AS contextJson, p.options_json AS optionsJson,
                  p.policy_warnings_json AS policyWarningsJson,
                  p.selected_option_id AS selectedOptionId, p.status,
                  p.decision_note AS decisionNote,
                  p.execution_result_json AS executionResultJson,
                  cu.full_name AS createdByName, du.full_name AS decidedByName,
                  p.decided_at AS decidedAt, p.created_at AS createdAt
           FROM ai_coordinator_proposals p
           JOIN users cu ON cu.id = p.created_by_user_id
           LEFT JOIN users du ON du.id = p.decided_by_user_id
           ORDER BY p.id DESC
           LIMIT 50""",
    )
    items = [_format_proposal(r, include_detail=False) for r in rows]
    summary = {
        "total": len(items),
        "proposed": sum(1 for i in items if i["status"] == "proposed"),
        "confirmed": sum(1 for i in items if i["status"] == "confirmed"),
        "rejected": sum(1 for i in items if i["status"] == "rejected"),
        "conflictBlocked": sum(1 for i in items if i["status"] == "conflict_blocked"),
    }
    return success_response({"items": items, "summary": summary})


@router.get("/proposals/{proposal_id}")
def get_proposal(
    proposal_id: int,
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    row = query_one(
        conn,
        """SELECT p.id, p.proposal_code AS proposalCode, p.intent_type AS intentType,
                  p.prompt_text AS promptText, p.analysis_summary AS analysisSummary,
                  p.context_json AS contextJson, p.options_json AS optionsJson,
                  p.policy_warnings_json AS policyWarningsJson,
                  p.selected_option_id AS selectedOptionId, p.status,
                  p.decision_note AS decisionNote,
                  p.execution_result_json AS executionResultJson,
                  cu.full_name AS createdByName, du.full_name AS decidedByName,
                  p.decided_at AS decidedAt, p.created_at AS createdAt
           FROM ai_coordinator_proposals p
           JOIN users cu ON cu.id = p.created_by_user_id
           LEFT JOIN users du ON du.id = p.decided_by_user_id
           WHERE p.id = %s LIMIT 1""",
        (proposal_id,),
    )
    if row is None:
        raise ApiError("NOT_FOUND", "Không tìm thấy đề xuất AI.", 404)
    return success_response(_format_proposal(row, include_detail=True))


@router.post("/proposals")
def create_proposal(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    prompt = str(body.get("prompt") or "").strip()
    if not prompt or len(prompt) > 1500:
        raise ApiError(
            "VALIDATION_ERROR",
            "Vui lòng nhập yêu cầu điều phối bằng tiếng Việt (1..1500 ký tự).",
            400,
        )

    explicit_intent: str | None = None
    if body.get("intentType") not in (None, ""):
        raw_intent = str(body["intentType"]).strip()
        if raw_intent not in (
            "term_reschedule",
            "substitute_or_makeup",
            "conflict_analysis",
            "leave_impact",
        ):
            raise ApiError("VALIDATION_ERROR", "intentType không hợp lệ.", 400)
        explicit_intent = raw_intent

    def _opt_pos_int(field: str) -> int | None:
        val = body.get(field)
        if val in (None, ""):
            return None
        parsed = parse_strict_int(val)
        if parsed is None or parsed <= 0:
            raise ApiError("VALIDATION_ERROR", f"{field} phải là số nguyên dương.", 400)
        return parsed

    class_id = _opt_pos_int("classId")
    schedule_id = _opt_pos_int("scheduleId")
    teacher_id = _opt_pos_int("teacherId")
    campus_id = _opt_pos_int("campusId")

    class_ids: list[int] | None = None
    if body.get("classIds") is not None:
        raw_cids = body.get("classIds")
        if not isinstance(raw_cids, list):
            raise ApiError("VALIDATION_ERROR", "classIds phải là mảng số nguyên.", 400)
        cleaned: list[int] = []
        for c in raw_cids:
            v = parse_strict_int(c)
            if v is None or v <= 0:
                raise ApiError("VALIDATION_ERROR", "Danh sách classIds chứa phần tử không hợp lệ.", 400)
            cleaned.append(v)
        class_ids = sorted(set(cleaned)) or None

    start_date: str | None = None
    if body.get("startDate") not in (None, ""):
        raw_sd = str(body["startDate"]).strip()
        if not is_valid_ymd_date(raw_sd):
            raise ApiError("VALIDATION_ERROR", "startDate phải đúng định dạng YYYY-MM-DD.", 400)
        start_date = raw_sd

    duration_minutes = 120
    if body.get("durationMinutes") not in (None, ""):
        dm = parse_strict_int(body["durationMinutes"])
        if dm is None or dm < 30 or dm > 360:
            raise ApiError("VALIDATION_ERROR", "durationMinutes phải từ 30 đến 360 phút.", 400)
        duration_minutes = dm

    result = create_ai_proposal(
        conn,
        user,
        prompt=prompt,
        explicit_intent=explicit_intent,
        class_id=class_id,
        schedule_id=schedule_id,
        teacher_id=teacher_id,
        campus_id=campus_id,
        class_ids=class_ids,
        start_date=start_date,
        duration_minutes=duration_minutes,
    )
    return success_response(
        result,
        "AI Agent đã phân tích và tạo phương án đề xuất chờ người phụ trách duyệt.",
        201,
    )


@router.post("/proposals/{proposal_id}/confirm")
def confirm_proposal_route(
    proposal_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    option_id = str(body.get("optionId") or "").strip()
    if not option_id or len(option_id) > 64:
        raise ApiError("VALIDATION_ERROR", "Vui lòng chọn phương án (optionId) hợp lệ để xác nhận.", 400)

    raw_note = body.get("note")
    note = str(raw_note).strip() if isinstance(raw_note, str) and raw_note.strip() else None
    if note is not None and len(note) > 255:
        raise ApiError("VALIDATION_ERROR", "Ghi chú duyệt tối đa 255 ký tự.", 400)

    result = confirm_ai_proposal(conn, user, proposal_id, option_id=option_id, note=note)
    return success_response(
        result,
        "Đã kiểm tra xung đột thực tế và áp dụng phương án đề xuất thành công.",
    )


@router.post("/proposals/{proposal_id}/reject")
def reject_proposal_route(
    proposal_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    note = str(body.get("note") or "").strip()
    if not note or len(note) > 255:
        raise ApiError("VALIDATION_ERROR", "Vui lòng nhập lý do từ chối (1..255 ký tự).", 400)

    result = reject_ai_proposal(conn, user, proposal_id, note=note)
    return success_response(result, "Đã từ chối đề xuất AI và lưu lịch sử.")
