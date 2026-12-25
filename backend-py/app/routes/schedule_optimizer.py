"""LH13: Term-wide schedule optimization API routes (creates LH07 drafts, never auto-publishes)."""
from __future__ import annotations

import json
import secrets
from datetime import date, datetime
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.core.auth import is_valid_ymd_date, require_auth, require_roles
from app.core.schedule_approval import lock_schedule_class, save_draft
from app.core.schedule_conflicts import schedule_mutex, validate_sessions
from app.core.schedule_helpers import get_app_timezone, parse_time_slot_bounds
from app.core.term_optimizer import DEFAULT_WEEKDAY_PATTERNS, run_db_term_optimization
from app.db import (
    execute_stmt,
    get_db,
    query_all,
    query_one,
    serialize_row,
    serialize_rows,
    transaction,
)
from app.responses import ApiError, get_json_body, parse_strict_int, success_response

router = APIRouter(prefix="/schedule-optimizer", tags=["schedule-optimizer"])


def _format_job_row(row: dict[str, Any], *, include_detail: bool = False) -> dict[str, Any]:
    out = serialize_row(row)
    cfg = json.loads(out.pop("configJson", "{}")) if isinstance(out.get("configJson"), str) else (out.pop("configJson", None) or {})
    res = json.loads(out.pop("resultJson", "{}")) if isinstance(out.get("resultJson"), str) else (out.pop("resultJson", None) or {})
    out["config"] = cfg
    if include_detail:
        out["result"] = res
    else:
        out["unscheduledPreview"] = [
            {"classCode": u["classCode"], "reasons": u["reasons"]}
            for u in res.get("unscheduled", [])[:5]
        ]
    return out


@router.get("/jobs")
def list_optimization_jobs(
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    rows = query_all(
        conn,
        """SELECT j.id, j.job_code AS jobCode, j.scope_type AS scopeType,
                  j.term_label AS termLabel, j.campus_id AS campusId,
                  cp.name AS campusName, j.start_date AS startDate, j.end_date AS endDate,
                  j.status, j.total_classes AS totalClasses,
                  j.scheduled_classes AS scheduledClasses,
                  j.unscheduled_classes AS unscheduledClasses,
                  j.total_target_sessions AS totalTargetSessions,
                  j.scheduled_sessions AS scheduledSessions,
                  j.duration_ms AS durationMs,
                  j.config_json AS configJson, j.result_json AS resultJson,
                  cu.full_name AS createdByName, au.full_name AS appliedByName,
                  j.applied_at AS appliedAt, j.created_at AS createdAt
           FROM schedule_generation_jobs j
           LEFT JOIN campuses cp ON cp.id = j.campus_id
           LEFT JOIN users cu ON cu.id = j.created_by_user_id
           LEFT JOIN users au ON au.id = j.applied_by_user_id
           ORDER BY j.id DESC
           LIMIT 50""",
    )
    items = [_format_job_row(r, include_detail=False) for r in rows]
    return success_response({"items": items})


@router.get("/jobs/{job_id}")
def get_optimization_job(
    job_id: int,
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    row = query_one(
        conn,
        """SELECT j.id, j.job_code AS jobCode, j.scope_type AS scopeType,
                  j.term_label AS termLabel, j.campus_id AS campusId,
                  cp.name AS campusName, j.start_date AS startDate, j.end_date AS endDate,
                  j.status, j.total_classes AS totalClasses,
                  j.scheduled_classes AS scheduledClasses,
                  j.unscheduled_classes AS unscheduledClasses,
                  j.total_target_sessions AS totalTargetSessions,
                  j.scheduled_sessions AS scheduledSessions,
                  j.duration_ms AS durationMs,
                  j.config_json AS configJson, j.result_json AS resultJson,
                  cu.full_name AS createdByName, au.full_name AS appliedByName,
                  j.applied_at AS appliedAt, j.created_at AS createdAt
           FROM schedule_generation_jobs j
           LEFT JOIN campuses cp ON cp.id = j.campus_id
           LEFT JOIN users cu ON cu.id = j.created_by_user_id
           LEFT JOIN users au ON au.id = j.applied_by_user_id
           WHERE j.id = %s LIMIT 1""",
        (job_id,),
    )
    if row is None:
        raise ApiError("NOT_FOUND", "Không tìm thấy phiên chạy tối ưu lịch.", 404)
    return success_response(_format_job_row(row, include_detail=True))


@router.post("/jobs")
def create_optimization_job(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    """Run LH13 term optimizer against live DB constraints and persist proposal job."""
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    term_label = str(body.get("termLabel") or "").strip()
    if term_label == "" or len(term_label) > 120:
        raise ApiError("VALIDATION_ERROR", "Vui lòng nhập tên kỳ/đợt tối ưu (1..120 ký tự).", 400)

    raw_start = str(body.get("startDate") or "").strip()
    if raw_start == "":
        raw_start = datetime.now(get_app_timezone()).strftime("%Y-%m-%d")
    if not is_valid_ymd_date(raw_start):
        raise ApiError("VALIDATION_ERROR", "startDate phải theo định dạng YYYY-MM-DD.", 400)
    start_dt = date.fromisoformat(raw_start)

    campus_id: int | None = None
    if body.get("campusId") not in (None, ""):
        campus_id = parse_strict_int(body.get("campusId"))
        if campus_id is None or campus_id <= 0:
            raise ApiError("VALIDATION_ERROR", "campusId không hợp lệ.", 400)

    class_ids: list[int] | None = None
    if body.get("classIds") is not None:
        raw_cids = body.get("classIds")
        if not isinstance(raw_cids, list):
            raise ApiError("VALIDATION_ERROR", "classIds phải là mảng số nguyên.", 400)
        parsed_cids: list[int] = []
        for item in raw_cids:
            val = parse_strict_int(item)
            if val is None or val <= 0:
                raise ApiError("VALIDATION_ERROR", "Danh sách classIds chứa mã lớp không hợp lệ.", 400)
            parsed_cids.append(val)
        class_ids = sorted(set(parsed_cids)) or None

    duration_minutes = 120
    if body.get("durationMinutes") not in (None, ""):
        dm = parse_strict_int(body.get("durationMinutes"))
        if dm is None or dm < 30 or dm > 360:
            raise ApiError("VALIDATION_ERROR", "durationMinutes phải nằm trong khoảng 30..360 phút.", 400)
        duration_minutes = dm

    patterns = DEFAULT_WEEKDAY_PATTERNS
    if body.get("weekdayPatterns") is not None:
        raw_pats = body.get("weekdayPatterns")
        if not isinstance(raw_pats, list) or not raw_pats:
            raise ApiError("VALIDATION_ERROR", "weekdayPatterns phải là mảng các bộ thứ ISO 1..7.", 400)
        cleaned_pats: list[list[int]] = []
        for pat in raw_pats:
            if not isinstance(pat, list) or not pat:
                raise ApiError("VALIDATION_ERROR", "Mỗi mẫu thứ học phải chứa ít nhất 1 thứ (1..7).", 400)
            days: list[int] = []
            for d_raw in pat:
                dv = parse_strict_int(d_raw)
                if dv is None or dv < 1 or dv > 7:
                    raise ApiError("VALIDATION_ERROR", "Thứ trong tuần phải là số nguyên 1..7.", 400)
                days.append(dv)
            cleaned_pats.append(sorted(set(days)))
        patterns = cleaned_pats

    scope_type = "classes" if class_ids else ("campus" if campus_id else "term")

    result = run_db_term_optimization(
        conn,
        start_date=start_dt,
        campus_id=campus_id,
        class_ids=class_ids,
        duration_minutes=duration_minutes,
        weekday_patterns=patterns,
    )

    max_end_date: str | None = None
    if result["scheduled"]:
        max_end_date = max(str(s["endDate"]) for s in result["scheduled"])

    job_code = f"OPT-{datetime.now(get_app_timezone()).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"
    config_payload = {
        "campusId": campus_id,
        "classIds": class_ids,
        "durationMinutes": duration_minutes,
        "weekdayPatterns": patterns,
    }

    with transaction(conn):
        job_id, _ = execute_stmt(
            conn,
            """INSERT INTO schedule_generation_jobs
               (job_code, scope_type, term_label, campus_id, start_date, end_date,
                status, total_classes, scheduled_classes, unscheduled_classes,
                total_target_sessions, scheduled_sessions, duration_ms,
                config_json, result_json, created_by_user_id)
               VALUES (%s, %s, %s, %s, %s, %s, 'completed', %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (
                job_code,
                scope_type,
                term_label,
                campus_id,
                raw_start,
                max_end_date,
                result["totalClasses"],
                result["scheduledClasses"],
                result["unscheduledClasses"],
                result["totalTargetSessions"],
                result["scheduledSessions"],
                result["durationMs"],
                json.dumps(config_payload, ensure_ascii=False),
                json.dumps(result, ensure_ascii=False),
                user["id"],
            ),
        )
        record_audit_log_strict(
            conn,
            user,
            "RUN_TERM_OPTIMIZER",
            "schedule_generation_jobs",
            job_id,
            f"Chạy tối ưu lịch {job_code} ({term_label}): xếp được {result['scheduledClasses']}/{result['totalClasses']} lớp ({result['scheduledSessions']}/{result['totalTargetSessions']} buổi) trong {result['durationMs']}ms",
        )

    return success_response(
        {
            "id": job_id,
            "jobCode": job_code,
            "scopeType": scope_type,
            "termLabel": term_label,
            "status": "completed",
            "startDate": raw_start,
            "endDate": max_end_date,
            "config": config_payload,
            "result": result,
        },
        f"Đã tối ưu xong {result['scheduledClasses']}/{result['totalClasses']} lớp ({result['scheduledSessions']} buổi) trong {result['durationMs']} ms.",
        201,
    )


@router.post("/jobs/{job_id}/apply")
def apply_optimization_job_as_drafts(
    job_id: int,
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    """Re-validate every scheduled class against live LH04 rules and save LH07 drafts (NEVER auto-publishes!)."""
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    with schedule_mutex(conn), transaction(conn):
        job = query_one(
            conn,
            """SELECT id, job_code, term_label, status, result_json
               FROM schedule_generation_jobs WHERE id = %s LIMIT 1 FOR UPDATE""",
            (job_id,),
        )
        if job is None:
            raise ApiError("NOT_FOUND", "Không tìm thấy phiên tối ưu lịch.", 404)
        if str(job["status"]) == "applied":
            raise ApiError("JOB_ALREADY_APPLIED", "Phiên tối ưu này đã được lưu thành bản nháp LH07 trước đó.", 409)

        result = json.loads(job["result_json"]) if isinstance(job["result_json"], str) else job["result_json"]
        scheduled = result.get("scheduled", [])
        if not scheduled:
            raise ApiError("NOTHING_TO_APPLY", "Phiên tối ưu không có lớp nào xếp được để lưu bản nháp.", 400)

        created_drafts: list[dict[str, Any]] = []
        # Also verify cross-class consistency inside the batch while checking against live DB!
        for item in scheduled:
            cls_id = int(item["classId"])
            room_id = int(item["roomId"])
            teacher_id = int(item["teacherId"])

            cls = lock_schedule_class(conn, cls_id)
            if cls["status"] not in ("open", "ongoing"):
                raise ApiError("CLASS_NOT_READY", f"Lớp {cls['class_code']} không còn ở trạng thái mở/đang học.", 409)

            # Update class room & teacher assignment to match optimized proposal
            location_str = f"{item['roomCode']} - {item['campusName']}"
            execute_stmt(
                conn,
                """UPDATE classes
                   SET room_id = %s, room = %s, campus = %s, teacher_id = %s
                   WHERE id = %s""",
                (room_id, item["roomCode"], item["campusName"], teacher_id, cls_id),
            )
            cls = lock_schedule_class(conn, cls_id)

            intervals: list[tuple[datetime, datetime]] = []
            for sess in item["sessions"]:
                bounds = parse_time_slot_bounds(sess["eventDate"], sess["timeSlot"])
                if bounds is None:
                    raise ApiError("VALIDATION_ERROR", f"Khung giờ buổi học lớp {cls['class_code']} không hợp lệ.", 400)
                intervals.append(
                    (datetime.fromisoformat(bounds["startAt"]), datetime.fromisoformat(bounds["endAt"]))
                )

            # Rule 10: Re-validate EVERY hard constraint against live DB before saving draft!
            validate_sessions(conn, cls_id, intervals, room_id=room_id, teacher_id=teacher_id)

            snapshot = {
                "wholeCourse": True,
                "startDate": item["startDate"],
                "location": location_str,
                "sessions": item["sessions"],
            }
            draft = save_draft(
                conn,
                user,
                cls,
                snapshot,
                f"Đề xuất từ bộ tối ưu kỳ {job['job_code']} ({job['term_label']})",
            )
            created_drafts.append(draft)

        execute_stmt(
            conn,
            """UPDATE schedule_generation_jobs
               SET status = 'applied', applied_by_user_id = %s, applied_at = NOW()
               WHERE id = %s""",
            (user["id"], job_id),
        )
        record_audit_log_strict(
            conn,
            user,
            "APPLY_OPTIMIZER_DRAFTS",
            "schedule_generation_jobs",
            job_id,
            f"Lưu {len(created_drafts)} bản nháp LH07 từ phiên tối ưu {job['job_code']} (chờ duyệt & công bố)",
        )

    return success_response(
        {
            "jobId": job_id,
            "jobCode": str(job["job_code"]),
            "status": "applied",
            "draftsCreated": len(created_drafts),
            "drafts": created_drafts,
        },
        f"Đã lưu {len(created_drafts)} bản nháp lịch (LH07) chờ duyệt và công bố.",
    )
