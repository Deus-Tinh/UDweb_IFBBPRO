"""TS01: Kiểm tra đầu vào theo 4 kỹ năng và gợi ý trình độ / khóa / lớp học phù hợp."""
from __future__ import annotations

import math
import unicodedata
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.core.auth import is_valid_ymd_date, require_auth, require_roles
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

router = APIRouter(tags=["placement-tests"])

_ENGLISH_GROUPS = frozenset({"ielts", "toeic", "giaotiep", "tienganh", "english"})


def _norm(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.strip().lower())
    ascii_only = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return "".join(ch for ch in ascii_only.replace("đ", "d") if ch.isalnum())


def _today_ymd() -> str:
    return datetime.now(get_app_timezone()).strftime("%Y-%m-%d")


def _parse_optional_score(raw: Any, label: str) -> float | None:
    if raw is None or raw == "":
        return None
    if isinstance(raw, bool):
        raise ApiError("VALIDATION_ERROR", f"{label} phải là số từ 0 đến 10.", 400)
    try:
        val = float(raw)
    except (TypeError, ValueError) as exc:
        raise ApiError("VALIDATION_ERROR", f"{label} phải là số từ 0 đến 10.", 400) from exc
    if not math.isfinite(val) or val < 0.0 or val > 10.0:
        raise ApiError("VALIDATION_ERROR", f"{label} phải nằm trong khoảng 0–10.", 400)
    return round(val, 2)


def _classify_level(overall_score: float) -> tuple[int, str]:
    if overall_score < 4.0:
        return 1, "Sơ cấp (A1-A2)"
    if overall_score < 6.0:
        return 2, "Cơ bản (A2-B1)"
    if overall_score < 7.5:
        return 3, "Trung cấp (B1-B2)"
    return 4, "Nâng cao (B2-C1)"


def _course_supported_tiers(level_label: str) -> set[int]:
    n = _norm(level_label)
    if "moitrinhdo" in n or "all" in n:
        return {1, 2, 3, 4}
    tiers: set[int] = set()
    if any(k in n for k in ("socap", "a1", "n5", "hsk1", "hsk2", "topiki", "beginner")):
        tiers.add(1)
    if any(k in n for k in ("coban", "a2", "n4", "foundation", "pre", "sotrungcap")):
        tiers.add(2)
    if any(k in n for k in ("trungcap", "kha", "b1", "b2", "n3", "hsk3", "hsk4", "topikii", "intermediate")):
        tiers.add(3)
    if any(k in n for k in ("nangcao", "c1", "c2", "n2", "n1", "hsk5", "hsk6", "advanced", "700", "65")):
        tiers.add(4)
    return tiers or {1, 2, 3, 4}


def _skill_insights(
    listening: float | None,
    reading: float | None,
    writing: float | None,
    speaking: float | None,
) -> tuple[str | None, str | None]:
    pairs = [
        ("Nghe (Listening)", listening),
        ("Đọc (Reading)", reading),
        ("Viết (Writing)", writing),
        ("Nói (Speaking)", speaking),
    ]
    valid = [(name, val) for name, val in pairs if val is not None]
    if not valid:
        return None, None
    weakest = min(valid, key=lambda x: x[1])[0]
    strongest = max(valid, key=lambda x: x[1])[0]
    return weakest, strongest


def build_placement_recommendations(
    conn: Connection,
    *,
    student_id: int,
    language_group: str,
    overall_score: float,
) -> dict[str, Any]:
    """Recommend suitable courses and open classes with available seats."""
    target_tier, recommended_level = _classify_level(overall_score)
    target_lang_norm = _norm(language_group)

    courses = serialize_rows(
        query_all(
            conn,
            """SELECT id, course_code AS courseCode, language_group AS languageGroup,
                      title, level_label AS levelLabel, duration_weeks AS durationWeeks,
                      sessions_count AS sessionsCount, original_fee AS originalFee,
                      promo_fee AS promoFee, enrollment_status AS enrollmentStatus
               FROM courses
               WHERE enrollment_status IN ('open', 'upcoming')
               ORDER BY id ASC""",
        )
    )

    scored_courses: list[dict[str, Any]] = []
    for co in courses:
        co_lang_norm = _norm(str(co.get("languageGroup") or ""))
        exact_lang = co_lang_norm == target_lang_norm
        family_english = (
            target_lang_norm in _ENGLISH_GROUPS and co_lang_norm in _ENGLISH_GROUPS
        )
        if not exact_lang and not family_english:
            continue

        supported_tiers = _course_supported_tiers(str(co.get("levelLabel") or ""))
        tier_exact = target_tier in supported_tiers
        min_tier_dist = min(abs(target_tier - t) for t in supported_tiers)

        score = 0
        reasons: list[str] = []
        if exact_lang:
            score += 50
            reasons.append(f"Đúng nhóm ngoại ngữ {co['languageGroup']}")
        else:
            score += 25
            reasons.append(f"Cùng hệ Tiếng Anh ({co['languageGroup']})")

        if tier_exact:
            score += 35
            reasons.append(f"Khớp trình độ {recommended_level}")
        elif min_tier_dist == 1:
            score += 15
            reasons.append(f"Trình độ gần khớp ({co['levelLabel']})")

        if co.get("enrollmentStatus") == "open":
            score += 15
            reasons.append("Đang mở tuyển sinh")

        scored_courses.append(
            {
                **co,
                "matchScore": score,
                "matchReason": "; ".join(reasons),
            }
        )

    scored_courses.sort(key=lambda c: (-int(c["matchScore"]), int(c["id"])))
    recommended_courses = scored_courses[:5]
    course_score_map = {int(c["id"]): c for c in recommended_courses}

    recommended_classes: list[dict[str, Any]] = []
    if course_score_map:
        course_ids = tuple(course_score_map.keys())
        class_rows = serialize_rows(
            query_all(
                conn,
                """SELECT c.id AS classId,
                          c.class_code AS classCode,
                          c.course_id AS courseId,
                          co.course_code AS courseCode,
                          co.title AS courseTitle,
                          co.language_group AS languageGroup,
                          co.level_label AS levelLabel,
                          COALESCE(c.tuition_fee, co.promo_fee) AS tuitionFee,
                          c.campus,
                          c.room,
                          c.start_date AS startDate,
                          c.max_students AS maxStudents,
                          c.status AS classStatus,
                          t.full_name AS teacherName,
                          (SELECT COUNT(*) FROM enrollments e
                           WHERE e.class_id = c.id AND e.status IN ('confirmed', 'pending')) AS occupiedSeats,
                          (SELECT COUNT(*) FROM enrollments e_me
                           WHERE e_me.class_id = c.id AND e_me.student_id = %s
                             AND e_me.status IN ('confirmed', 'pending', 'reserved')) AS alreadyEnrolled
                   FROM classes c
                   JOIN courses co ON co.id = c.course_id
                   LEFT JOIN teachers t ON t.id = c.teacher_id
                   WHERE c.course_id IN %s
                     AND c.status IN ('open', 'ongoing')
                   ORDER BY c.start_date ASC, c.id ASC""",
                (student_id, course_ids),
            )
        )
        for cls in class_rows:
            max_s = int(cls.get("maxStudents") or 0)
            occ = int(cls.get("occupiedSeats") or 0)
            seats_rem = max(0, max_s - occ)
            already = int(cls.get("alreadyEnrolled") or 0) > 0
            if seats_rem <= 0 or already:
                continue
            c_meta = course_score_map[int(cls["courseId"])]
            cls["occupiedSeats"] = occ
            cls["seatsRemaining"] = seats_rem
            cls["matchScore"] = int(c_meta["matchScore"]) + (5 if cls["classStatus"] == "open" else 0)
            cls["matchReason"] = f"{c_meta['matchReason']}; còn {seats_rem} chỗ trống"
            cls.pop("alreadyEnrolled", None)
            recommended_classes.append(cls)

        recommended_classes.sort(
            key=lambda cl: (-int(cl["matchScore"]), str(cl.get("startDate") or ""), int(cl["classId"]))
        )

    return {
        "recommendedTier": target_tier,
        "recommendedLevel": recommended_level,
        "recommendedCourses": recommended_courses,
        "recommendedClasses": recommended_classes,
    }


def _select_placement_test(conn: Connection, test_id: int) -> dict[str, Any] | None:
    row = query_one(
        conn,
        """SELECT pt.id,
                  pt.student_id AS studentId,
                  st.student_code AS studentCode,
                  st.full_name AS studentName,
                  st.phone AS studentPhone,
                  pt.language_group AS languageGroup,
                  pt.test_date AS testDate,
                  pt.listening_score AS listeningScore,
                  pt.reading_score AS readingScore,
                  pt.writing_score AS writingScore,
                  pt.speaking_score AS speakingScore,
                  pt.overall_score AS overallScore,
                  pt.recommended_level AS recommendedLevel,
                  pt.recommended_course_id AS recommendedCourseId,
                  co.course_code AS recommendedCourseCode,
                  co.title AS recommendedCourseTitle,
                  pt.evaluated_by_user_id AS evaluatedByUserId,
                  u.full_name AS evaluatedByName,
                  pt.notes,
                  pt.created_at AS createdAt,
                  pt.updated_at AS updatedAt
           FROM placement_tests pt
           JOIN students st ON st.id = pt.student_id
           LEFT JOIN courses co ON co.id = pt.recommended_course_id
           LEFT JOIN users u ON u.id = pt.evaluated_by_user_id
           WHERE pt.id = %s LIMIT 1""",
        (test_id,),
    )
    item = serialize_row(row)
    if item is None:
        return None
    for k in ("listeningScore", "readingScore", "writingScore", "speakingScore", "overallScore"):
        if item.get(k) is not None:
            item[k] = float(item[k])
    weakest, strongest = _skill_insights(
        item.get("listeningScore"),
        item.get("readingScore"),
        item.get("writingScore"),
        item.get("speakingScore"),
    )
    item["weakestSkill"] = weakest
    item["strongestSkill"] = strongest
    return item


@router.get("/placement-tests")
def list_placement_tests(
    request: Request,
    studentId: int | None = Query(default=None),
    languageGroup: str = Query(default=""),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff", "teacher", "student"))

    where_parts: list[str] = []
    params: list[Any] = []

    if user["role"] == "student":
        if user.get("studentId") is None:
            raise ApiError("PROFILE_NOT_LINKED", "Tài khoản học viên chưa liên kết hồ sơ.", 403)
        where_parts.append("pt.student_id = %s")
        params.append(int(user["studentId"]))
    elif studentId is not None and studentId > 0:
        where_parts.append("pt.student_id = %s")
        params.append(studentId)

    if languageGroup.strip():
        where_parts.append("pt.language_group = %s")
        params.append(languageGroup.strip())

    where_sql = f"WHERE {' AND '.join(where_parts)}" if where_parts else ""
    rows = serialize_rows(
        query_all(
            conn,
            f"""SELECT pt.id,
                       pt.student_id AS studentId,
                       st.student_code AS studentCode,
                       st.full_name AS studentName,
                       st.phone AS studentPhone,
                       pt.language_group AS languageGroup,
                       pt.test_date AS testDate,
                       pt.listening_score AS listeningScore,
                       pt.reading_score AS readingScore,
                       pt.writing_score AS writingScore,
                       pt.speaking_score AS speakingScore,
                       pt.overall_score AS overallScore,
                       pt.recommended_level AS recommendedLevel,
                       pt.recommended_course_id AS recommendedCourseId,
                       co.course_code AS recommendedCourseCode,
                       co.title AS recommendedCourseTitle,
                       pt.evaluated_by_user_id AS evaluatedByUserId,
                       u.full_name AS evaluatedByName,
                       pt.notes,
                       pt.created_at AS createdAt
                FROM placement_tests pt
                JOIN students st ON st.id = pt.student_id
                LEFT JOIN courses co ON co.id = pt.recommended_course_id
                LEFT JOIN users u ON u.id = pt.evaluated_by_user_id
                {where_sql}
                ORDER BY pt.test_date DESC, pt.id DESC""",
            params or None,
        )
    )
    for item in rows:
        for k in ("listeningScore", "readingScore", "writingScore", "speakingScore", "overallScore"):
            if item.get(k) is not None:
                item[k] = float(item[k])
        weakest, strongest = _skill_insights(
            item.get("listeningScore"),
            item.get("readingScore"),
            item.get("writingScore"),
            item.get("speakingScore"),
        )
        item["weakestSkill"] = weakest
        item["strongestSkill"] = strongest

    return success_response({"items": rows, "total": len(rows)})


@router.post("/placement-tests")
async def create_placement_test(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = require_auth(conn, request)
    require_roles(actor, ("admin", "staff", "teacher"))

    student_id = parse_strict_int(body.get("studentId"))
    if student_id is None or student_id <= 0:
        raise ApiError("VALIDATION_ERROR", "Vui lòng chọn học viên hợp lệ (studentId).", 400)

    language_group = str(body.get("languageGroup") or "").strip()[:64]
    if len(language_group) < 2:
        raise ApiError(
            "VALIDATION_ERROR", "Vui lòng chọn nhóm ngoại ngữ kiểm tra đầu vào.", 400
        )

    test_date = str(body.get("testDate") or _today_ymd()).strip()
    if not is_valid_ymd_date(test_date):
        raise ApiError(
            "VALIDATION_ERROR", "Ngày kiểm tra phải theo định dạng YYYY-MM-DD.", 400
        )

    listening = _parse_optional_score(body.get("listeningScore"), "Điểm Nghe")
    reading = _parse_optional_score(body.get("readingScore"), "Điểm Đọc")
    writing = _parse_optional_score(body.get("writingScore"), "Điểm Viết")
    speaking = _parse_optional_score(body.get("speakingScore"), "Điểm Nói")

    provided = [v for v in (listening, reading, writing, speaking) if v is not None]
    if not provided:
        raise ApiError(
            "VALIDATION_ERROR",
            "Vui lòng nhập ít nhất 1 điểm kỹ năng đầu vào (Nghe, Đọc, Viết hoặc Nói).",
            400,
        )

    overall_score = round(sum(provided) / len(provided), 2)
    notes = str(body.get("notes") or "").strip()[:500]
    explicit_course_id = (
        parse_strict_int(body.get("recommendedCourseId"))
        if body.get("recommendedCourseId") not in (None, "")
        else None
    )

    with transaction(conn):
        student = query_one(
            conn,
            "SELECT id, student_code, full_name FROM students WHERE id = %s FOR UPDATE",
            (student_id,),
        )
        if student is None:
            raise ApiError("STUDENT_NOT_FOUND", "Không tìm thấy hồ sơ học viên.", 404)

        recs = build_placement_recommendations(
            conn,
            student_id=student_id,
            language_group=language_group,
            overall_score=overall_score,
        )

        rec_course_id: int | None
        if explicit_course_id is not None:
            if explicit_course_id <= 0 or query_one(
                conn, "SELECT id FROM courses WHERE id = %s", (explicit_course_id,)
            ) is None:
                raise ApiError("COURSE_NOT_FOUND", "Không tìm thấy khóa học gợi ý đã chọn.", 404)
            rec_course_id = explicit_course_id
        else:
            rec_course_id = (
                int(recs["recommendedCourses"][0]["id"])
                if recs["recommendedCourses"]
                else None
            )

        test_id, _ = execute_stmt(
            conn,
            """INSERT INTO placement_tests
               (student_id, language_group, test_date, listening_score, reading_score,
                writing_score, speaking_score, overall_score, recommended_level,
                recommended_course_id, evaluated_by_user_id, notes)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (
                student_id,
                language_group,
                test_date,
                listening,
                reading,
                writing,
                speaking,
                overall_score,
                recs["recommendedLevel"],
                rec_course_id,
                int(actor["id"]),
                notes or None,
            ),
        )
        record_audit_log_strict(
            conn,
            actor,
            "CREATE_PLACEMENT_TEST",
            "placement_tests",
            test_id,
            f"Ghi nhận kiểm tra đầu vào {language_group} cho HV {student['student_code']}: TB {overall_score:.2f} -> {recs['recommendedLevel']}.",
        )

    test_row = _select_placement_test(conn, test_id)
    assert test_row is not None
    return success_response(
        {
            "id": test_id,
            "test": test_row,
            **recs,
        },
        "Đã lưu kết quả kiểm tra đầu vào và gợi ý trình độ / lớp học phù hợp.",
        201,
    )


@router.get("/placement-tests/{test_id}/recommendations")
def get_placement_test_recommendations(
    test_id: int,
    request: Request,
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff", "teacher", "student"))

    test_row = _select_placement_test(conn, test_id)
    if test_row is None:
        raise ApiError("PLACEMENT_TEST_NOT_FOUND", "Không tìm thấy kết quả kiểm tra đầu vào.", 404)

    if user["role"] == "student":
        if user.get("studentId") is None or int(test_row["studentId"]) != int(user["studentId"]):
            raise ApiError(
                "FORBIDDEN",
                "Học viên chỉ được xem kết quả kiểm tra đầu vào và gợi ý lớp của chính mình.",
                403,
            )

    recs = build_placement_recommendations(
        conn,
        student_id=int(test_row["studentId"]),
        language_group=str(test_row["languageGroup"]),
        overall_score=float(test_row["overallScore"]),
    )
    return success_response({"test": test_row, **recs})
