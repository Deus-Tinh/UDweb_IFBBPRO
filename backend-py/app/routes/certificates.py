"""CC01: Xác nhận hoàn thành khóa học, cấp chứng chỉ và tra cứu xác thực công khai (Quy tắc 07 & T18)."""
from __future__ import annotations

import secrets
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.attendance_metrics import load_class_attendance_analytics
from app.core.audit import record_audit_log_strict
from app.core.auth import require_auth, require_roles
from app.core.schedule_helpers import get_app_timezone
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

router = APIRouter(tags=["certificates"])


def _classify_grade(overall_score: float, passing_score: float) -> str:
    if overall_score < passing_score:
        return "Chưa đạt"
    if overall_score >= 9.0:
        return "Xuất sắc"
    if overall_score >= 8.0:
        return "Giỏi"
    if overall_score >= 6.5:
        return "Khá"
    return "Đạt"


def _evaluate_class_eligibility(
    conn: Connection, class_id: int, *, only_enrollment_id: int | None = None
) -> list[dict[str, Any]]:
    """Evaluate Rule 07 & T18 certificate eligibility for confirmed enrollments in a class."""
    cls = query_one(
        conn,
        """SELECT c.id, c.class_code AS classCode, c.status AS classStatus,
                  c.course_id AS courseId, co.course_code AS courseCode,
                  co.title AS courseTitle, co.language_group AS languageGroup,
                  co.level_label AS levelLabel,
                  co.min_attendance_percent AS minAttendancePercent,
                  co.passing_score AS passingScore,
                  co.midterm_weight AS midtermWeight,
                  co.final_weight AS finalWeight
           FROM classes c
           JOIN courses co ON co.id = c.course_id
           WHERE c.id = %s LIMIT 1""",
        (class_id,),
    )
    if cls is None:
        return []

    min_att = int(cls["minAttendancePercent"] if cls.get("minAttendancePercent") is not None else 80)
    passing_score = float(cls["passingScore"] if cls.get("passingScore") is not None else 5.0)
    mid_w = int(cls["midtermWeight"] if cls.get("midtermWeight") is not None else 40)
    fin_w = int(cls["finalWeight"] if cls.get("finalWeight") is not None else 60)

    analytics = load_class_attendance_analytics(conn, class_id)
    att_by_enr: dict[int, dict[str, Any]] = {}
    if analytics is not None:
        for st_row in analytics.get("students", []):
            att_by_enr[int(st_row["enrollmentId"])] = st_row

    clauses = ["e.class_id = %s", "e.status = 'confirmed'"]
    params: list[Any] = [class_id]
    if only_enrollment_id is not None:
        clauses.append("e.id = %s")
        params.append(only_enrollment_id)

    enr_rows = serialize_rows(
        query_all(
            conn,
            f"""SELECT e.id AS enrollmentId,
                       e.student_id AS studentId,
                       st.student_code AS studentCode,
                       st.full_name AS studentName,
                       st.phone AS studentPhone,
                       g.midterm_score AS midtermScore,
                       g.final_score AS finalScore,
                       g.overall_score AS overallScore,
                       g.result_label AS resultLabel,
                       cert.id AS certificateId,
                       cert.certificate_code AS certificateCode,
                       cert.status AS certificateStatus
                FROM enrollments e
                JOIN students st ON st.id = e.student_id
                LEFT JOIN grades g ON g.enrollment_id = e.id
                LEFT JOIN certificates cert ON cert.enrollment_id = e.id
                WHERE {' AND '.join(clauses)}
                ORDER BY st.student_code ASC""",
            tuple(params),
        )
    )

    results: list[dict[str, Any]] = []
    for row in enr_rows:
        enr_id = int(row["enrollmentId"])
        att = att_by_enr.get(enr_id) or {}
        marked_sessions = int(att.get("markedSessions") or 0)
        excluded_cancelled = int(att.get("excludedCancelledSessions") or 0)
        att_rate_raw = att.get("attendanceRate")
        att_rate = float(att_rate_raw) if att_rate_raw is not None else None

        mid_raw = row.get("midtermScore")
        fin_raw = row.get("finalScore")
        mid_val = float(mid_raw) if mid_raw is not None else None
        fin_val = float(fin_raw) if fin_raw is not None else None

        blocking_reasons: list[str] = []

        # Rule 07: Attendance check (cancelled/rescheduled sessions excluded by KQ03 engine)
        if min_att > 0:
            if marked_sessions <= 0 or att_rate is None:
                blocking_reasons.append(
                    "Chưa có dữ liệu điểm danh buổi thực học để xét điều kiện chuyên cần."
                )
            elif att_rate < float(min_att):
                blocking_reasons.append(
                    f"Chuyên cần {att_rate:.1f}% thấp hơn mức tối thiểu {min_att}% của khóa học."
                )

        # Rule 07: Required component scores check ("Không chốt khi thiếu điểm bắt buộc")
        missing_required_grade = False
        if mid_w > 0 and mid_val is None:
            missing_required_grade = True
            blocking_reasons.append("Thiếu điểm giữa kỳ bắt buộc.")
        if fin_w > 0 and fin_val is None:
            missing_required_grade = True
            blocking_reasons.append("Thiếu điểm cuối kỳ bắt buộc.")

        computed_overall: float | None = None
        if not missing_required_grade:
            total_w = mid_w + fin_w
            if total_w > 0:
                weighted = ((mid_val or 0.0) * mid_w + (fin_val or 0.0) * fin_w) / float(total_w)
                computed_overall = round(weighted, 2)
            elif row.get("overallScore") is not None:
                computed_overall = round(float(row["overallScore"]), 2)

            if computed_overall is None:
                blocking_reasons.append("Chưa có điểm tổng kết hợp lệ.")
            elif computed_overall < passing_score:
                blocking_reasons.append(
                    f"Điểm tổng kết {computed_overall:.2f} thấp hơn điểm đạt tối thiểu {passing_score:.2f}."
                )

        already_issued = row.get("certificateId") is not None
        eligible = len(blocking_reasons) == 0 and not already_issued
        classification = (
            _classify_grade(computed_overall, passing_score)
            if computed_overall is not None
            else "Chưa đủ điểm"
        )

        results.append(
            {
                "enrollmentId": enr_id,
                "studentId": int(row["studentId"]),
                "studentCode": str(row["studentCode"]),
                "studentName": str(row["studentName"]),
                "classId": class_id,
                "classCode": str(cls["classCode"]),
                "courseId": int(cls["courseId"]),
                "courseCode": str(cls["courseCode"]),
                "courseTitle": str(cls["courseTitle"]),
                "markedSessions": marked_sessions,
                "excludedCancelledSessions": excluded_cancelled,
                "attendanceRate": att_rate,
                "minAttendancePercent": min_att,
                "midtermWeight": mid_w,
                "finalWeight": fin_w,
                "midtermScore": mid_val,
                "finalScore": fin_val,
                "overallScore": computed_overall,
                "passingScore": passing_score,
                "gradeClassification": classification,
                "alreadyIssued": already_issued,
                "certificateId": row.get("certificateId"),
                "certificateCode": row.get("certificateCode"),
                "certificateStatus": row.get("certificateStatus"),
                "eligible": eligible,
                "blockingReasons": blocking_reasons,
            }
        )

    return results


def _select_certificate_sql() -> str:
    return """SELECT cert.id,
                     cert.certificate_code AS certificateCode,
                     cert.enrollment_id AS enrollmentId,
                     cert.student_id AS studentId,
                     st.student_code AS studentCode,
                     st.full_name AS studentName,
                     cert.class_id AS classId,
                     c.class_code AS classCode,
                     cert.course_id AS courseId,
                     co.course_code AS courseCode,
                     co.title AS courseTitle,
                     co.language_group AS languageGroup,
                     co.level_label AS levelLabel,
                     cert.attendance_rate AS attendanceRate,
                     cert.min_attendance_percent AS minAttendancePercent,
                     cert.midterm_score AS midtermScore,
                     cert.final_score AS finalScore,
                     cert.overall_score AS overallScore,
                     cert.passing_score AS passingScore,
                     cert.grade_classification AS gradeClassification,
                     cert.status,
                     cert.issued_at AS issuedAt,
                     cert.issued_by_user_id AS issuedByUserId,
                     iu.full_name AS issuedByName,
                     cert.revoked_at AS revokedAt,
                     cert.revoked_by_user_id AS revokedByUserId,
                     ru.full_name AS revokedByName,
                     cert.revoke_reason AS revokeReason,
                     cert.notes,
                     cert.created_at AS createdAt
              FROM certificates cert
              JOIN students st ON st.id = cert.student_id
              JOIN classes c ON c.id = cert.class_id
              JOIN courses co ON co.id = cert.course_id
              LEFT JOIN users iu ON iu.id = cert.issued_by_user_id
              LEFT JOIN users ru ON ru.id = cert.revoked_by_user_id"""


def _format_cert(row: dict[str, Any]) -> dict[str, Any]:
    out = serialize_row(row)
    for key in ("attendanceRate", "midtermScore", "finalScore", "overallScore", "passingScore"):
        if out.get(key) is not None:
            out[key] = float(out[key])
    return out


@router.get("/certificates/verify")
def verify_certificate_public(
    code: str = Query(...),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    """Public verification endpoint by certificate code (exposes zero private PII like phone/email)."""
    clean_code = code.strip().upper()
    if clean_code == "":
        raise ApiError("VALIDATION_ERROR", "Vui lòng nhập mã chứng chỉ cần tra cứu.", 400)

    row = query_one(
        conn,
        f"{_select_certificate_sql()} WHERE cert.certificate_code = %s LIMIT 1",
        (clean_code,),
    )
    if row is None:
        raise ApiError("CERTIFICATE_NOT_FOUND", "Không tìm thấy chứng chỉ với mã đã nhập.", 404)

    cert = _format_cert(row)
    is_valid = cert["status"] == "issued"
    return success_response(
        {
            "valid": is_valid,
            "status": cert["status"],
            "certificateCode": cert["certificateCode"],
            "studentCode": cert["studentCode"],
            "studentName": cert["studentName"],
            "courseCode": cert["courseCode"],
            "courseTitle": cert["courseTitle"],
            "languageGroup": cert["languageGroup"],
            "levelLabel": cert["levelLabel"],
            "classCode": cert["classCode"],
            "attendanceRate": cert["attendanceRate"],
            "overallScore": cert["overallScore"],
            "gradeClassification": cert["gradeClassification"],
            "issuedAt": cert["issuedAt"],
            "revokedAt": cert["revokedAt"],
            "revokeReason": cert["revokeReason"],
        },
        "Chứng chỉ hợp lệ." if is_valid else "Chứng chỉ này đã bị thu hồi.",
    )


@router.get("/certificates/eligibility")
def check_certificate_eligibility(
    request: Request,
    classId: str | None = Query(default=None),
    enrollmentId: str | None = Query(default=None),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    cid = parse_strict_int(classId) if classId is not None and classId.strip() != "" else None
    eid = (
        parse_strict_int(enrollmentId)
        if enrollmentId is not None and enrollmentId.strip() != ""
        else None
    )
    if cid is None and eid is None:
        raise ApiError("VALIDATION_ERROR", "Vui lòng truyền classId hoặc enrollmentId.", 400)

    if eid is not None:
        enr = query_one(conn, "SELECT id, class_id FROM enrollments WHERE id = %s LIMIT 1", (eid,))
        if enr is None:
            raise ApiError("NOT_FOUND", "Không tìm thấy lượt ghi danh.", 404)
        cid = int(enr["class_id"])

    assert cid is not None
    cls_exists = query_one(conn, "SELECT id FROM classes WHERE id = %s LIMIT 1", (cid,))
    if cls_exists is None:
        raise ApiError("NOT_FOUND", "Không tìm thấy lớp học.", 404)

    items = _evaluate_class_eligibility(conn, cid, only_enrollment_id=eid)
    return success_response(
        {
            "classId": cid,
            "items": items,
            "summary": {
                "total": len(items),
                "eligible": sum(1 for i in items if i["eligible"]),
                "alreadyIssued": sum(1 for i in items if i["alreadyIssued"]),
                "ineligible": sum(1 for i in items if not i["eligible"] and not i["alreadyIssued"]),
            },
        }
    )


@router.get("/certificates")
def list_certificates(
    request: Request,
    studentId: str | None = Query(default=None),
    classId: str | None = Query(default=None),
    status: str | None = Query(default=None),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff", "student"))

    clauses = ["1 = 1"]
    params: list[Any] = []

    if user["role"] == "student":
        own_sid = user.get("studentId")
        if own_sid is None:
            raise ApiError("PROFILE_NOT_LINKED", "Tài khoản học viên chưa liên kết hồ sơ.", 403)
        if studentId is not None and studentId.strip() != "":
            req_sid = parse_strict_int(studentId)
            if req_sid is None or req_sid <= 0:
                raise ApiError("VALIDATION_ERROR", "studentId không hợp lệ.", 400)
            if req_sid != int(own_sid):
                raise ApiError(
                    "FORBIDDEN",
                    "Học viên chỉ được xem chứng chỉ của chính mình.",
                    403,
                )
        clauses.append("cert.student_id = %s")
        params.append(int(own_sid))
    elif studentId is not None and studentId.strip() != "":
        req_sid = parse_strict_int(studentId)
        if req_sid is None or req_sid <= 0:
            raise ApiError("VALIDATION_ERROR", "studentId không hợp lệ.", 400)
        clauses.append("cert.student_id = %s")
        params.append(req_sid)

    if classId is not None and classId.strip() != "":
        req_cid = parse_strict_int(classId)
        if req_cid is None or req_cid <= 0:
            raise ApiError("VALIDATION_ERROR", "classId không hợp lệ.", 400)
        clauses.append("cert.class_id = %s")
        params.append(req_cid)

    if status is not None and status.strip() != "":
        st_val = status.strip().lower()
        if st_val not in {"issued", "revoked"}:
            raise ApiError("VALIDATION_ERROR", "Trạng thái chứng chỉ không hợp lệ.", 400)
        clauses.append("cert.status = %s")
        params.append(st_val)

    raw_rows = query_all(
        conn,
        f"{_select_certificate_sql()} WHERE {' AND '.join(clauses)} ORDER BY cert.id DESC LIMIT 250",
        tuple(params),
    )
    items = [_format_cert(r) for r in raw_rows]
    summary = {
        "total": len(items),
        "issued": sum(1 for i in items if i["status"] == "issued"),
        "revoked": sum(1 for i in items if i["status"] == "revoked"),
    }
    return success_response({"items": items, "summary": summary})


@router.post("/certificates")
def issue_certificate(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    """Issue a completion certificate strictly after Rule 07 & T18 attendance + grade verification."""
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    enrollment_id = parse_strict_int(body.get("enrollmentId")) or 0
    notes = str(body.get("notes") or "").strip()

    if enrollment_id <= 0:
        raise ApiError("VALIDATION_ERROR", "Vui lòng chọn lượt ghi danh cần cấp chứng chỉ.", 400)
    if len(notes) > 500:
        raise ApiError("VALIDATION_ERROR", "Ghi chú tối đa 500 ký tự.", 400)

    with transaction(conn):
        enr = query_one(
            conn,
            "SELECT id, student_id, class_id, status FROM enrollments WHERE id = %s LIMIT 1 FOR UPDATE",
            (enrollment_id,),
        )
        if enr is None:
            raise ApiError("NOT_FOUND", "Không tìm thấy lượt ghi danh.", 404)
        if str(enr["status"]) != "confirmed":
            raise ApiError(
                "ENROLLMENT_NOT_CONFIRMED",
                f"Chỉ cấp chứng chỉ cho lượt học đã xác nhận (trạng thái hiện tại: '{enr['status']}').",
                409,
            )

        existing = query_one(
            conn,
            "SELECT id, certificate_code FROM certificates WHERE enrollment_id = %s LIMIT 1 FOR UPDATE",
            (enrollment_id,),
        )
        if existing is not None:
            raise ApiError(
                "CERTIFICATE_ALREADY_ISSUED",
                f"Lượt học này đã được cấp chứng chỉ mã {existing['certificate_code']}.",
                409,
            )

        eval_list = _evaluate_class_eligibility(
            conn, int(enr["class_id"]), only_enrollment_id=enrollment_id
        )
        if not eval_list:
            raise ApiError("NOT_FOUND", "Không thể đánh giá điều kiện hoàn thành của lượt học.", 404)

        ev = eval_list[0]
        if not ev["eligible"]:
            raise ApiError(
                "CERTIFICATE_NOT_ELIGIBLE",
                "Học viên chưa đủ điều kiện cấp chứng chỉ: " + " ".join(ev["blockingReasons"]),
                409,
                {"blockingReasons": ev["blockingReasons"]},
            )

        year = datetime.now(get_app_timezone()).year
        cert_code = f"CERT-{year}-{enrollment_id:05d}-{secrets.token_hex(2).upper()}"
        att_rate = float(ev["attendanceRate"]) if ev["attendanceRate"] is not None else 100.0
        overall = float(ev["overallScore"])

        cert_id, _ = execute_stmt(
            conn,
            """INSERT INTO certificates
               (certificate_code, enrollment_id, student_id, class_id, course_id,
                attendance_rate, min_attendance_percent, midterm_score, final_score,
                overall_score, passing_score, grade_classification, status,
                issued_by_user_id, notes)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'issued', %s, %s)""",
            (
                cert_code,
                enrollment_id,
                ev["studentId"],
                ev["classId"],
                ev["courseId"],
                att_rate,
                ev["minAttendancePercent"],
                ev["midtermScore"],
                ev["finalScore"],
                overall,
                ev["passingScore"],
                ev["gradeClassification"],
                user["id"],
                notes or None,
            ),
        )

        record_audit_log_strict(
            conn,
            user,
            "ISSUE_CERTIFICATE",
            "certificates",
            cert_id,
            f"Cấp chứng chỉ {cert_code} cho {ev['studentCode']} ({ev['classCode']}, điểm {overall:.2f}, chuyên cần {att_rate:.1f}%)",
        )

    created = query_one(conn, f"{_select_certificate_sql()} WHERE cert.id = %s LIMIT 1", (cert_id,))
    assert created is not None
    return success_response(
        _format_cert(created),
        f"Đã cấp chứng chỉ hoàn thành {cert_code} ({ev['gradeClassification']}).",
        201,
    )


@router.post("/certificates/{cert_id}/revoke")
def revoke_certificate(
    cert_id: int,
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    """Admin-only certificate revocation with mandatory reason & audit trail."""
    user = require_auth(conn, request)
    require_roles(user, ("admin",))

    reason = str(body.get("reason") or "").strip()
    if reason == "":
        raise ApiError("VALIDATION_ERROR", "Vui lòng nhập lý do thu hồi chứng chỉ.", 400)
    if len(reason) > 255:
        raise ApiError("VALIDATION_ERROR", "Lý do thu hồi tối đa 255 ký tự.", 400)

    with transaction(conn):
        cert = query_one(
            conn,
            "SELECT id, certificate_code, status FROM certificates WHERE id = %s LIMIT 1 FOR UPDATE",
            (cert_id,),
        )
        if cert is None:
            raise ApiError("NOT_FOUND", "Không tìm thấy chứng chỉ.", 404)
        if str(cert["status"]) == "revoked":
            raise ApiError("CERTIFICATE_ALREADY_REVOKED", "Chứng chỉ này đã được thu hồi trước đó.", 409)

        execute_stmt(
            conn,
            """UPDATE certificates
               SET status = 'revoked',
                   revoked_at = NOW(),
                   revoked_by_user_id = %s,
                   revoke_reason = %s
               WHERE id = %s""",
            (user["id"], reason, cert_id),
        )
        record_audit_log_strict(
            conn,
            user,
            "REVOKE_CERTIFICATE",
            "certificates",
            cert_id,
            f"Thu hồi chứng chỉ {cert['certificate_code']}: {reason}"[:255],
        )

    updated = query_one(conn, f"{_select_certificate_sql()} WHERE cert.id = %s LIMIT 1", (cert_id,))
    assert updated is not None
    return success_response(_format_cert(updated), "Đã thu hồi chứng chỉ.")
