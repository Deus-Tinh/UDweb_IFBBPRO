from __future__ import annotations

import base64
import binascii
import io
import json
import re
import secrets
import zipfile
from pathlib import Path
from typing import Any
from uuid import uuid4

from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.core.auth import normalize_vn_phone
from app.db import execute_stmt, query_all, query_one, query_scalar, serialize_rows, transaction
from app.responses import ApiError, parse_strict_int

MAX_CV_BYTES = 5 * 1024 * 1024
MAX_DOCX_UNCOMPRESSED_BYTES = 12 * 1024 * 1024
MAX_DOCX_DOCUMENT_XML_BYTES = 4 * 1024 * 1024
MAX_DOCX_ENTRIES = 500
_ALLOWED_TARGET_ROLES = frozenset({"teacher", "staff"})
_ALLOWED_APP_STATUSES = frozenset({"pending", "approved", "rejected"})
_EXT_META: dict[str, tuple[str, bytes]] = {
    ".pdf": ("application/pdf", b"%PDF-"),
    ".docx": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        b"PK\x03\x04",
    ),
    ".png": ("image/png", b"\x89PNG\r\n\x1a\n"),
    ".jpg": ("image/jpeg", b"\xff\xd8\xff"),
    ".jpeg": ("image/jpeg", b"\xff\xd8\xff"),
}
_SAFE_STORAGE_KEY_RE = re.compile(r"^[0-9a-f]{32}\.(pdf|docx|png|jpg|jpeg)$")
_BACKEND_ROOT = Path(__file__).resolve().parent.parent.parent
STORAGE_DIR = _BACKEND_ROOT / "storage" / "applications"


def _ensure_storage_dir() -> Path:
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    return STORAGE_DIR.resolve()


def _sanitize_original_filename(raw_name: Any) -> tuple[str, str]:
    cleaned = Path(str(raw_name or "").replace("\\", "/")).name.strip()
    if not cleaned:
        raise ApiError("VALIDATION_ERROR", "Vui lòng chọn file CV hợp lệ.", 400)
    ext = Path(cleaned).suffix.lower()
    if ext not in _EXT_META:
        raise ApiError(
            "VALIDATION_ERROR",
            "Chỉ chấp nhận file CV định dạng PDF, DOCX, PNG hoặc JPG/JPEG.",
            400,
        )
    return cleaned[:180], ext


def _validate_docx_bytes(raw_bytes: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            infos = zf.infolist()
            if len(infos) > MAX_DOCX_ENTRIES:
                raise ApiError(
                    "VALIDATION_ERROR",
                    "File DOCX vượt quá giới hạn thành phần cho phép.",
                    400,
                )
            total_uncompressed = 0
            doc_xml_info: zipfile.ZipInfo | None = None
            for info in infos:
                name = info.filename
                if name.startswith(("/", "\\")) or ".." in name.replace("\\", "/").split("/"):
                    raise ApiError(
                        "VALIDATION_ERROR",
                        "Cấu trúc đường dẫn trong file DOCX không an toàn.",
                        400,
                    )
                total_uncompressed += int(info.file_size or 0)
                if total_uncompressed > MAX_DOCX_UNCOMPRESSED_BYTES:
                    raise ApiError(
                        "VALIDATION_ERROR",
                        "Kích thước giải nén file DOCX vượt quá giới hạn an toàn (12 MB).",
                        400,
                    )
                if name == "word/document.xml":
                    doc_xml_info = info
            if doc_xml_info is None:
                raise ApiError(
                    "VALIDATION_ERROR",
                    "File DOCX không hợp lệ (thiếu nội dung word/document.xml).",
                    400,
                )
            if int(doc_xml_info.file_size or 0) > MAX_DOCX_DOCUMENT_XML_BYTES:
                raise ApiError(
                    "VALIDATION_ERROR",
                    "Nội dung văn bản trong file DOCX quá lớn.",
                    400,
                )
    except zipfile.BadZipFile as exc:
        raise ApiError("VALIDATION_ERROR", "File DOCX bị hỏng hoặc không đúng định dạng.", 400) from exc


def decode_and_verify_cv_bytes(raw_b64: Any, original_name: Any) -> tuple[bytes, str, str, str]:
    safe_name, ext = _sanitize_original_filename(original_name)
    if not isinstance(raw_b64, str) or raw_b64.strip() == "":
        raise ApiError("VALIDATION_ERROR", "Thiếu nội dung file CV đính kèm.", 400)
    payload_b64 = raw_b64.strip()
    if payload_b64.startswith("data:") and "," in payload_b64:
        payload_b64 = payload_b64.split(",", 1)[1].strip()
    try:
        raw_bytes = base64.b64decode(payload_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ApiError("VALIDATION_ERROR", "Dữ liệu file CV không hợp lệ (lỗi mã hóa base64).", 400) from exc

    size_bytes = len(raw_bytes)
    if size_bytes == 0:
        raise ApiError("VALIDATION_ERROR", "File CV trống.", 400)
    if size_bytes > MAX_CV_BYTES:
        raise ApiError("VALIDATION_ERROR", "Dung lượng file CV tối đa 5 MB.", 400)

    mime_type, magic = _EXT_META[ext]
    if not raw_bytes.startswith(magic):
        raise ApiError(
            "VALIDATION_ERROR",
            "Nội dung file không khớp với định dạng PDF/DOCX/PNG/JPG đã khai báo.",
            400,
        )
    if ext == ".docx":
        _validate_docx_bytes(raw_bytes)

    storage_key = f"{uuid4().hex}{ext}"
    return raw_bytes, safe_name, mime_type, storage_key


_decode_and_verify_cv = decode_and_verify_cv_bytes


def _parse_course_ids(raw: Any) -> list[int]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ApiError("VALIDATION_ERROR", "Danh sách khóa học phải là mảng ID.", 400)
    out: list[int] = []
    seen: set[int] = set()
    for item in raw:
        parsed = parse_strict_int(item)
        if parsed is None or parsed <= 0:
            raise ApiError("VALIDATION_ERROR", "Mã khóa học không hợp lệ.", 400)
        if parsed not in seen:
            seen.add(parsed)
            out.append(parsed)
    return out


def _decode_json_ids(raw: Any) -> list[int]:
    if raw is None:
        return []
    if isinstance(raw, list):
        return [int(x) for x in raw if isinstance(x, int) or str(x).isdigit()]
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return [int(x) for x in parsed if isinstance(x, int) or str(x).isdigit()]
        except ValueError:
            return []
    return []


def _format_app_row(row: dict[str, Any], course_codes_by_id: dict[int, str]) -> dict[str, Any]:
    desired_ids = _decode_json_ids(row.pop("desiredCourseIdsRaw", None))
    row["desiredCourseIds"] = desired_ids
    row["desiredCourseCodes"] = [
        course_codes_by_id[cid] for cid in desired_ids if cid in course_codes_by_id
    ]
    return row


def list_application_courses(conn: Connection) -> list[dict[str, Any]]:
    return serialize_rows(
        query_all(
            conn,
            "SELECT id, course_code AS courseCode, title FROM courses ORDER BY course_code ASC, id ASC",
        )
    )


def submit_application(
    conn: Connection, user: dict[str, Any], body: dict[str, Any]
) -> dict[str, Any]:
    if user["role"] == "admin":
        raise ApiError("ADMIN_CANNOT_APPLY", "Tài khoản Admin không nộp hồ sơ ứng tuyển.", 403)

    target_role = str(body.get("targetRole") or "").strip().lower()
    if target_role not in _ALLOWED_TARGET_ROLES:
        raise ApiError("VALIDATION_ERROR", "Vị trí ứng tuyển phải là 'teacher' hoặc 'staff'.", 400)

    specialization = str(body.get("specialization") or "").strip()[:120]
    qualification = str(body.get("qualification") or "").strip()[:160]
    department = str(body.get("department") or "").strip()[:120]
    experience_note = str(body.get("experienceNote") or "").strip()[:500]
    desired_course_ids = _parse_course_ids(body.get("desiredCourseIds"))

    if target_role == "teacher" and specialization == "":
        raise ApiError(
            "VALIDATION_ERROR",
            "Ứng tuyển Giáo viên bắt buộc ghi rõ chuyên môn / môn muốn dạy.",
            400,
        )
    if target_role == "staff" and department == "":
        department = "Phòng Học vụ & Tuyển sinh"

    if desired_course_ids:
        found = int(
            query_scalar(
                conn,
                "SELECT COUNT(*) FROM courses WHERE id IN %s",
                (tuple(desired_course_ids),),
            )
            or 0
        )
        if found != len(desired_course_ids):
            raise ApiError("COURSE_NOT_FOUND", "Có khóa học đã chọn không tồn tại.", 404)

    cv_bytes, cv_original_name, cv_mime_type, storage_key = _decode_and_verify_cv(
        body.get("cvContentBase64"), body.get("cvFileName")
    )

    storage_dir = _ensure_storage_dir()
    file_path = (storage_dir / storage_key).resolve()
    if not file_path.is_relative_to(storage_dir):
        raise ApiError("VALIDATION_ERROR", "Đường dẫn lưu trữ CV không hợp lệ.", 400)

    file_written = False
    try:
        with transaction(conn):
            dup = query_one(
                conn,
                "SELECT id FROM job_applications WHERE user_id = %s AND status = 'pending' LIMIT 1 FOR UPDATE",
                (user["id"],),
            )
            if dup is not None:
                raise ApiError(
                    "APPLICATION_ALREADY_PENDING",
                    "Bạn đang có một hồ sơ ứng tuyển chờ Admin duyệt. Vui lòng đợi kết quả trước khi gửi đơn mới.",
                    409,
                )

            file_path.write_bytes(cv_bytes)
            file_written = True

            app_id, _ = execute_stmt(
                conn,
                """INSERT INTO job_applications
                   (user_id, target_role, specialization, qualification, desired_course_ids,
                    department, experience_note, cv_storage_key, cv_original_name,
                    cv_mime_type, cv_size_bytes, status)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'pending')""",
                (
                    user["id"],
                    target_role,
                    specialization if specialization else None,
                    qualification if qualification else None,
                    json.dumps(desired_course_ids) if desired_course_ids else None,
                    department if department else None,
                    experience_note if experience_note else None,
                    storage_key,
                    cv_original_name,
                    cv_mime_type,
                    len(cv_bytes),
                ),
            )
            record_audit_log_strict(
                conn,
                user,
                "SUBMIT_JOB_APPLICATION",
                "job_applications",
                app_id,
                f"Nộp hồ sơ ứng tuyển vị trí {target_role} (CV: {len(cv_bytes)} bytes)",
            )
    except Exception:
        if file_written and file_path.exists():
            try:
                file_path.unlink()
            except OSError:
                pass
        raise

    return {
        "id": app_id,
        "targetRole": target_role,
        "status": "pending",
        "cvOriginalName": cv_original_name,
        "cvSizeBytes": len(cv_bytes),
    }


def list_my_applications(conn: Connection, user: dict[str, Any]) -> list[dict[str, Any]]:
    courses = list_application_courses(conn)
    course_codes = {int(c["id"]): str(c["courseCode"]) for c in courses}
    rows = serialize_rows(
        query_all(
            conn,
            """SELECT id, target_role AS targetRole, specialization, qualification,
                      desired_course_ids AS desiredCourseIdsRaw, department,
                      experience_note AS experienceNote,
                      cv_original_name AS cvOriginalName, cv_mime_type AS cvMimeType,
                      cv_size_bytes AS cvSizeBytes, status,
                      decision_reason AS decisionReason, reviewed_at AS reviewedAt,
                      created_at AS createdAt
               FROM job_applications
               WHERE user_id = %s
               ORDER BY id DESC""",
            (user["id"],),
        )
    )
    return [_format_app_row(r, course_codes) for r in rows]


def list_admin_applications(conn: Connection, status_filter: str | None = None) -> dict[str, Any]:
    courses = list_application_courses(conn)
    course_codes = {int(c["id"]): str(c["courseCode"]) for c in courses}
    clauses = ["1 = 1"]
    params: list[Any] = []
    if status_filter and status_filter in _ALLOWED_APP_STATUSES:
        clauses.append("ja.status = %s")
        params.append(status_filter)
    where_sql = " AND ".join(clauses)

    rows = serialize_rows(
        query_all(
            conn,
            f"""SELECT ja.id, ja.user_id AS userId, u.full_name AS fullName,
                       u.email, COALESCE(u.phone, st.phone, tc.phone) AS phone,
                       u.role AS currentRole, u.address, u.bio,
                       ja.target_role AS targetRole, ja.specialization,
                       ja.qualification, ja.desired_course_ids AS desiredCourseIdsRaw,
                       ja.department, ja.experience_note AS experienceNote,
                       ja.cv_original_name AS cvOriginalName,
                       ja.cv_mime_type AS cvMimeType,
                       ja.cv_size_bytes AS cvSizeBytes,
                       ja.status, ja.decision_reason AS decisionReason,
                       ja.reviewed_at AS reviewedAt,
                       ja.created_teacher_id AS createdTeacherId,
                       ru.full_name AS reviewedByName,
                       ja.created_at AS createdAt
                FROM job_applications ja
                JOIN users u ON u.id = ja.user_id
                LEFT JOIN students st ON st.user_id = u.id
                LEFT JOIN teachers tc ON tc.user_id = u.id
                LEFT JOIN users ru ON ru.id = ja.reviewed_by_user_id
                WHERE {where_sql}
                ORDER BY FIELD(ja.status, 'pending', 'rejected', 'approved'), ja.id DESC""",
            tuple(params),
        )
    )
    formatted = [_format_app_row(r, course_codes) for r in rows]
    summary = {"pending": 0, "approved": 0, "rejected": 0}
    for item in formatted:
        s = str(item.get("status") or "")
        if s in summary:
            summary[s] += 1
    return {"applications": formatted, "courses": courses, "summary": summary}


def read_admin_application_cv(conn: Connection, app_id: int) -> tuple[Path, str, str]:
    row = query_one(
        conn,
        """SELECT cv_storage_key, cv_original_name, cv_mime_type
           FROM job_applications WHERE id = %s LIMIT 1""",
        (app_id,),
    )
    if row is None:
        raise ApiError("NOT_FOUND", "Không tìm thấy hồ sơ ứng tuyển.", 404)

    storage_key = str(row["cv_storage_key"] or "")
    if not _SAFE_STORAGE_KEY_RE.fullmatch(storage_key):
        raise ApiError("CV_FILE_NOT_FOUND", "Khóa lưu trữ file CV không hợp lệ.", 404)

    storage_dir = _ensure_storage_dir()
    file_path = (storage_dir / storage_key).resolve()
    if not file_path.is_relative_to(storage_dir) or not file_path.is_file():
        raise ApiError("CV_FILE_NOT_FOUND", "Không tìm thấy file CV trên máy chủ.", 404)

    return file_path, str(row["cv_original_name"]), str(row["cv_mime_type"])


def extract_admin_application_cv(conn: Connection, app_id: int) -> dict[str, Any]:
    from app.core.cv_extractor import extract_cv_hybrid

    file_path, original_name, mime_type = read_admin_application_cv(conn, app_id)
    return extract_cv_hybrid(conn, file_path.read_bytes(), original_name, mime_type)


def decide_admin_application(
    conn: Connection, admin_user: dict[str, Any], app_id: int, body: dict[str, Any]
) -> dict[str, Any]:
    decision = str(body.get("decision") or "").strip().lower()
    if decision not in {"approved", "rejected"}:
        raise ApiError(
            "VALIDATION_ERROR",
            "Quyết định duyệt hồ sơ phải là 'approved' hoặc 'rejected'.",
            400,
        )
    reason = str(body.get("reason") or "").strip()[:255]
    if decision == "rejected" and reason == "":
        raise ApiError("VALIDATION_ERROR", "Từ chối hồ sơ ứng tuyển bắt buộc nhập lý do.", 400)

    override_course_ids = (
        _parse_course_ids(body.get("courseIds")) if "courseIds" in body and body.get("courseIds") is not None else None
    )
    override_dept = str(body.get("department") or "").strip()[:120]
    req_teacher_id = (
        parse_strict_int(body.get("teacherProfileId"))
        if body.get("teacherProfileId") is not None
        else None
    )
    override_full_name = str(body.get("fullName") or "").strip()[:120]
    override_phone_raw = str(body.get("phone") or "").strip()
    override_phone: str | None = None
    if override_phone_raw != "":
        override_phone = normalize_vn_phone(re.sub(r"[\s.\-]+", "", override_phone_raw))
        if not override_phone:
            raise ApiError("VALIDATION_ERROR", "Số điện thoại Việt Nam không hợp lệ.", 400)
    override_specialization = str(body.get("specialization") or "").strip()[:120]
    override_qualification = str(body.get("qualification") or "").strip()[:160]
    override_address = str(body.get("address") or "").strip()[:255]
    override_bio = str(body.get("bio") or "").strip()[:500]

    with transaction(conn):
        app_row = query_one(
            conn,
            "SELECT * FROM job_applications WHERE id = %s LIMIT 1 FOR UPDATE",
            (app_id,),
        )
        if app_row is None:
            raise ApiError("NOT_FOUND", "Không tìm thấy hồ sơ ứng tuyển.", 404)

        current_status = str(app_row["status"])
        if current_status == decision:
            return {
                "id": app_id,
                "status": current_status,
                "createdTeacherId": app_row.get("created_teacher_id"),
                "idempotent": True,
            }
        if current_status != "pending":
            raise ApiError(
                "APPLICATION_ALREADY_DECIDED",
                "Hồ sơ ứng tuyển này đã được xử lý trước đó.",
                409,
            )

        target_user_id = int(app_row["user_id"])
        target_user = query_one(
            conn,
            """SELECT u.id, u.email, u.full_name, u.role, u.phone, u.address, u.bio,
                      u.department, u.account_status, u.is_active, st.phone AS student_phone
               FROM users u
               LEFT JOIN students st ON st.user_id = u.id
               WHERE u.id = %s LIMIT 1 FOR UPDATE""",
            (target_user_id,),
        )
        if target_user is None:
            raise ApiError("NOT_FOUND", "Không tìm thấy tài khoản ứng viên.", 404)
        if str(target_user["role"]) == "admin":
            raise ApiError("ADMIN_ACCOUNT_LOCKED", "Không thể thay đổi vai trò tài khoản Admin.", 403)
        if str(target_user["account_status"]) == "pending_verification":
            raise ApiError("PENDING_VERIFICATION_LOCKED", "Tài khoản đang chờ xác minh hồ sơ.", 403)

        if decision == "rejected":
            execute_stmt(
                conn,
                """UPDATE job_applications
                   SET status = 'rejected', reviewed_by_user_id = %s,
                       reviewed_at = NOW(), decision_reason = %s
                   WHERE id = %s""",
                (admin_user["id"], reason, app_id),
            )
            record_audit_log_strict(
                conn,
                admin_user,
                "ADMIN_REJECT_APPLICATION",
                "job_applications",
                app_id,
                f"Từ chối ứng tuyển #{app_id} ({target_user['email']} → {app_row['target_role']}). Lý do: {reason}",
            )
            return {
                "id": app_id,
                "status": "rejected",
                "decisionReason": reason,
                "idempotent": False,
            }

        target_role = str(app_row["target_role"])
        created_teacher_id: int | None = None

        if target_role == "teacher":
            course_ids = (
                override_course_ids
                if override_course_ids is not None
                else _decode_json_ids(app_row.get("desired_course_ids"))
            )
            if course_ids:
                found = int(
                    query_scalar(
                        conn,
                        "SELECT COUNT(*) FROM courses WHERE id IN %s",
                        (tuple(course_ids),),
                    )
                    or 0
                )
                if found != len(course_ids):
                    raise ApiError("COURSE_NOT_FOUND", "Có khóa học phân công không tồn tại.", 404)

            existing_teacher = query_one(
                conn,
                "SELECT id, teacher_code FROM teachers WHERE user_id = %s LIMIT 1 FOR UPDATE",
                (target_user_id,),
            )
            eff_full_name = override_full_name or str(target_user["full_name"])
            eff_phone = (
                override_phone
                or str(target_user.get("phone") or target_user.get("student_phone") or "0900000000")
            )[:24]
            eff_spec = override_specialization or str(app_row.get("specialization") or "")
            eff_qual = override_qualification or str(app_row.get("qualification") or "")
            eff_addr = override_address or str(target_user.get("address") or "")
            eff_bio = (
                override_bio
                or str(target_user.get("bio") or app_row.get("experience_note") or "").strip()[:500]
            )
            if existing_teacher is not None:
                created_teacher_id = int(existing_teacher["id"])
                execute_stmt(
                    conn,
                    """UPDATE teachers
                       SET full_name = COALESCE(NULLIF(%s, ''), full_name),
                           phone = COALESCE(NULLIF(%s, ''), phone),
                           specialization = COALESCE(NULLIF(%s, ''), specialization),
                           qualification = COALESCE(NULLIF(%s, ''), qualification),
                           address = COALESCE(NULLIF(%s, ''), address),
                           bio = COALESCE(NULLIF(%s, ''), bio),
                           is_active = 1
                       WHERE id = %s""",
                    (
                        override_full_name,
                        override_phone or "",
                        eff_spec,
                        eff_qual,
                        override_address,
                        override_bio,
                        created_teacher_id,
                    ),
                )
            elif req_teacher_id is not None and req_teacher_id > 0:
                cand = query_one(
                    conn,
                    "SELECT id, user_id, is_active FROM teachers WHERE id = %s LIMIT 1 FOR UPDATE",
                    (req_teacher_id,),
                )
                if cand is None:
                    raise ApiError("PROFILE_NOT_FOUND", "Không tìm thấy hồ sơ giáo viên đã chọn.", 404)
                if cand["user_id"] is not None and int(cand["user_id"]) != target_user_id:
                    raise ApiError("PROFILE_ALREADY_LINKED", "Hồ sơ giáo viên đã liên kết tài khoản khác.", 409)
                if not bool(cand["is_active"]):
                    raise ApiError("TEACHER_INACTIVE", "Không thể gắn tài khoản vào hồ sơ giáo viên đang ngừng hoạt động.", 409)
                execute_stmt(
                    conn,
                    "UPDATE teachers SET user_id = %s WHERE id = %s",
                    (target_user_id, req_teacher_id),
                )
                created_teacher_id = req_teacher_id
            else:
                teacher_code = "GV-" + secrets.token_hex(3).upper()[:5]
                created_teacher_id, _ = execute_stmt(
                    conn,
                    """INSERT INTO teachers
                       (user_id, teacher_code, full_name, phone, email, specialization,
                        qualification, address, bio, is_active)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 1)""",
                    (
                        target_user_id,
                        teacher_code,
                        eff_full_name,
                        eff_phone,
                        str(target_user["email"]),
                        eff_spec or "Giảng dạy ngoại ngữ",
                        eff_qual if eff_qual else None,
                        eff_addr if eff_addr else None,
                        eff_bio if eff_bio else None,
                    ),
                )

            if course_ids:
                for cid in course_ids:
                    execute_stmt(
                        conn,
                        "INSERT IGNORE INTO teacher_qualifications (teacher_id, course_id) VALUES (%s, %s)",
                        (created_teacher_id, cid),
                    )

            execute_stmt(
                conn,
                """UPDATE users
                   SET role = 'teacher',
                       full_name = COALESCE(NULLIF(%s, ''), full_name),
                       phone = COALESCE(NULLIF(%s, ''), phone),
                       address = COALESCE(NULLIF(%s, ''), address),
                       bio = COALESCE(NULLIF(%s, ''), bio),
                       session_version = session_version + 1
                   WHERE id = %s""",
                (
                    override_full_name,
                    override_phone or "",
                    override_address,
                    override_bio,
                    target_user_id,
                ),
            )
        else:
            dept_val = override_dept or str(app_row.get("department") or "Phòng Học vụ & Tuyển sinh")
            execute_stmt(
                conn,
                """UPDATE users
                   SET role = 'staff', department = %s, session_version = session_version + 1
                   WHERE id = %s""",
                (dept_val, target_user_id),
            )

        execute_stmt(
            conn,
            """UPDATE job_applications
               SET status = 'approved', reviewed_by_user_id = %s, reviewed_at = NOW(),
                   decision_reason = %s, created_teacher_id = %s
               WHERE id = %s""",
            (admin_user["id"], reason if reason else None, created_teacher_id, app_id),
        )
        record_audit_log_strict(
            conn,
            admin_user,
            "ADMIN_APPROVE_APPLICATION",
            "job_applications",
            app_id,
            f"Duyệt ứng tuyển #{app_id} ({target_user['email']} → {target_role})"
            + (f", hồ sơ GV #{created_teacher_id}" if created_teacher_id else ""),
        )

    return {
        "id": app_id,
        "status": "approved",
        "targetRole": target_role,
        "createdTeacherId": created_teacher_id,
        "idempotent": False,
    }
