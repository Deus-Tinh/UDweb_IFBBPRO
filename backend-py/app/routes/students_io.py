"""HS06: Nhập / Xuất danh sách học viên (Excel .xlsx & CSV UTF-8 BOM)."""
from __future__ import annotations

import base64
import binascii
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse, Response
from pymysql.connections import Connection

from app.core.audit import record_audit_log_strict
from app.core.auth import (
    is_valid_email,
    is_valid_ymd_date,
    normalize_vn_phone,
    require_auth,
    require_roles,
)
from app.core.facilities import validate_code
from app.core.schedule_helpers import get_app_timezone
from app.core.spreadsheet import (
    build_csv_bytes,
    build_xlsx_bytes,
    normalize_header_key,
    normalize_spreadsheet_date,
    parse_csv_rows,
    parse_xlsx_bytes,
)
from app.db import execute_stmt, get_db, query_all, transaction
from app.responses import ApiError, get_json_body, parse_strict_bool, success_response
from app.routes.foundation import (
    _ALLOWED_STUDENT_STATUSES,
    _generate_unique_code,
    query_filtered_students,
)

router = APIRouter(tags=["students-io"])

MAX_IMPORT_ROWS = 1000

_TEMPLATE_HEADERS = [
    "fullName",
    "phone",
    "email",
    "dateOfBirth",
    "address",
    "guardianName",
    "guardianPhone",
    "notes",
    "studentCode",
    "status",
]

_TEMPLATE_SAMPLE_ROWS = [
    [
        "Nguyễn Minh Khang",
        "0912345678",
        "minhkhang@example.com",
        "2004-05-18",
        "123 Nguyễn Văn Cừ, Q.5, TP.HCM",
        "Nguyễn Văn Hùng",
        "0909876543",
        "Học viên đăng ký khóa IELTS Foundation",
        "",
        "active",
    ]
]

_EXPORT_HEADERS = [
    "Mã HV",
    "Họ và tên",
    "Số điện thoại",
    "Email",
    "Ngày sinh",
    "Địa chỉ",
    "Phụ huynh",
    "SĐT phụ huynh",
    "Trạng thái",
    "Tài khoản",
    "Lớp đã ghi danh",
    "Công nợ (VNĐ)",
    "Ghi chú",
    "Ngày tạo",
]

_STATUS_EXPORT_LABELS = {
    "active": "Đang học",
    "paused": "Bảo lưu",
    "completed": "Hoàn thành",
    "inactive": "Ngưng học",
}

_STATUS_IMPORT_ALIASES = {
    "active": "active",
    "danghoc": "active",
    "paused": "paused",
    "baoluu": "paused",
    "completed": "completed",
    "hoanthanh": "completed",
    "inactive": "inactive",
    "ngunghoc": "inactive",
}

_HEADER_FIELD_MAP: dict[str, str] = {
    "fullname": "fullName",
    "hoten": "fullName",
    "hovaten": "fullName",
    "tenhocvien": "fullName",
    "phone": "phone",
    "sdt": "phone",
    "sodienthoai": "phone",
    "dienthoai": "phone",
    "email": "email",
    "dateofbirth": "dateOfBirth",
    "dob": "dateOfBirth",
    "ngaysinh": "dateOfBirth",
    "address": "address",
    "diachi": "address",
    "guardianname": "guardianName",
    "phuhuynh": "guardianName",
    "hotenphuhuynh": "guardianName",
    "guardianphone": "guardianPhone",
    "sdtphuhuynh": "guardianPhone",
    "sodienthoaiphuhuynh": "guardianPhone",
    "notes": "notes",
    "note": "notes",
    "ghichu": "notes",
    "studentcode": "studentCode",
    "mahv": "studentCode",
    "mahocvien": "studentCode",
    "status": "status",
    "trangthai": "status",
}


def _require_staff_or_admin(request: Request, conn: Connection) -> dict[str, Any]:
    user = require_auth(conn, request)
    require_roles(user, ("staff", "admin"))
    return user


def _map_table_rows(
    headers: list[str], raw_rows: list[tuple[int, list[str]]]
) -> list[tuple[int, dict[str, Any]]]:
    col_to_field: dict[int, str] = {}
    for idx, header in enumerate(headers):
        norm = normalize_header_key(header)
        field = _HEADER_FIELD_MAP.get(norm)
        if field and field not in col_to_field.values():
            col_to_field[idx] = field

    mapped_fields = set(col_to_field.values())
    if "fullName" not in mapped_fields or "phone" not in mapped_fields:
        raise ApiError(
            "VALIDATION_ERROR",
            "File nhập thiếu cột bắt buộc 'fullName' (Họ và tên) hoặc 'phone' (Số điện thoại). Hãy tải file mẫu chuẩn để điền dữ liệu.",
            400,
        )

    records: list[tuple[int, dict[str, Any]]] = []
    for row_num, cells in raw_rows:
        item: dict[str, Any] = {}
        for col_idx, field_name in col_to_field.items():
            item[field_name] = cells[col_idx] if col_idx < len(cells) else ""
        records.append((row_num, item))
    return records


def _extract_import_records(body: dict[str, Any]) -> list[tuple[int, dict[str, Any]]]:
    has_xlsx = bool(body.get("xlsxBase64"))
    has_csv = body.get("csvText") is not None and str(body.get("csvText") or "").strip() != ""
    has_rows = body.get("rows") is not None

    provided_sources = int(has_xlsx) + int(has_csv) + int(has_rows)
    if provided_sources == 0:
        raise ApiError(
            "VALIDATION_ERROR",
            "Vui lòng cung cấp dữ liệu nhập (xlsxBase64, csvText hoặc rows).",
            400,
        )
    if provided_sources > 1:
        raise ApiError(
            "VALIDATION_ERROR",
            "Chỉ gửi một nguồn dữ liệu trong mỗi lần nhập (xlsxBase64, csvText hoặc rows).",
            400,
        )

    if has_xlsx:
        raw_b64 = str(body.get("xlsxBase64") or "").strip()
        if "," in raw_b64 and raw_b64.startswith("data:"):
            raw_b64 = raw_b64.split(",", 1)[1]
        try:
            xlsx_bytes = base64.b64decode(raw_b64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ApiError(
                "VALIDATION_ERROR",
                "Dữ liệu file Excel (base64) không hợp lệ.",
                400,
            ) from exc
        try:
            headers, raw_rows = parse_xlsx_bytes(xlsx_bytes)
        except ValueError as exc:
            raise ApiError("VALIDATION_ERROR", str(exc), 400) from exc
        if not headers:
            raise ApiError("VALIDATION_ERROR", "File Excel trống, không có dòng tiêu đề.", 400)
        return _map_table_rows(headers, raw_rows)

    if has_csv:
        csv_text = str(body.get("csvText") or "")
        headers, raw_rows = parse_csv_rows(csv_text)
        if not headers:
            raise ApiError("VALIDATION_ERROR", "File CSV trống, không có dòng tiêu đề.", 400)
        return _map_table_rows(headers, raw_rows)

    raw_list = body.get("rows")
    if not isinstance(raw_list, list):
        raise ApiError("VALIDATION_ERROR", "Trường 'rows' phải là một danh sách đối tượng.", 400)
    records: list[tuple[int, dict[str, Any]]] = []
    for idx, entry in enumerate(raw_list, start=2):
        if not isinstance(entry, dict):
            raise ApiError(
                "VALIDATION_ERROR",
                f"Dòng {idx} trong 'rows' phải là đối tượng JSON hợp lệ.",
                400,
            )
        normalized_entry: dict[str, Any] = {}
        for k, v in entry.items():
            mapped = _HEADER_FIELD_MAP.get(normalize_header_key(str(k)), str(k))
            normalized_entry[mapped] = "" if v is None else str(v).strip()
        if all(str(val).strip() == "" for val in normalized_entry.values()):
            continue
        records.append((idx, normalized_entry))
    return records


def _parse_status_value(raw: str) -> str | None:
    cleaned = raw.strip()
    if cleaned == "":
        return "active"
    norm = normalize_header_key(cleaned)
    mapped = _STATUS_IMPORT_ALIASES.get(norm)
    if mapped and mapped in _ALLOWED_STUDENT_STATUSES:
        return mapped
    return None


@router.get("/students/import-template")
def download_student_import_template(
    request: Request,
    format: str = Query(default="xlsx"),
    conn: Connection = Depends(get_db),
) -> Response:
    _require_staff_or_admin(request, conn)
    fmt = format.strip().lower()
    if fmt not in {"csv", "xlsx"}:
        raise ApiError(
            "VALIDATION_ERROR",
            "Định dạng mẫu chỉ hỗ trợ 'xlsx' hoặc 'csv'.",
            400,
        )

    if fmt == "csv":
        content = build_csv_bytes(_TEMPLATE_HEADERS, _TEMPLATE_SAMPLE_ROWS)
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="mau-nhap-hoc-vien-ifbbpro.csv"',
                "Cache-Control": "no-store",
            },
        )

    content = build_xlsx_bytes("MauNhapHocVien", _TEMPLATE_HEADERS, _TEMPLATE_SAMPLE_ROWS)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="mau-nhap-hoc-vien-ifbbpro.xlsx"',
            "Cache-Control": "no-store",
        },
    )


@router.post("/students/import")
async def import_students_batch(
    request: Request,
    body: dict[str, Any] = Depends(get_json_body),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    actor = _require_staff_or_admin(request, conn)

    mode = str(body.get("mode") or "commit").strip().lower()
    if mode not in {"commit", "dry_run"}:
        raise ApiError(
            "VALIDATION_ERROR",
            "Chế độ nhập (mode) chỉ chấp nhận 'commit' hoặc 'dry_run'.",
            400,
        )

    allow_partial = True
    if "allowPartial" in body and body.get("allowPartial") is not None:
        parsed_partial = parse_strict_bool(body.get("allowPartial"))
        if parsed_partial is None:
            raise ApiError("VALIDATION_ERROR", "Trường allowPartial phải là boolean.", 400)
        allow_partial = parsed_partial

    file_name = str(body.get("fileName") or "students-import").strip()[:120]
    records = _extract_import_records(body)

    if len(records) == 0:
        raise ApiError(
            "VALIDATION_ERROR",
            "Không tìm thấy dòng dữ liệu học viên nào để nhập.",
            400,
        )
    if len(records) > MAX_IMPORT_ROWS:
        raise ApiError(
            "VALIDATION_ERROR",
            f"Mỗi lần nhập chỉ hỗ trợ tối đa {MAX_IMPORT_ROWS} dòng học viên.",
            400,
        )

    existing_rows = query_all(
        conn,
        """SELECT id, student_code, full_name, phone, date_of_birth
           FROM students""",
    )
    existing_codes: set[str] = set()
    phone_to_codes: dict[str, list[str]] = {}
    name_dob_to_codes: dict[tuple[str, str], list[str]] = {}

    for row in existing_rows:
        code = str(row["student_code"]).upper()
        existing_codes.add(code)
        norm_p = normalize_vn_phone(str(row.get("phone") or ""))
        if norm_p:
            phone_to_codes.setdefault(norm_p, []).append(code)
        dob_val = row.get("date_of_birth")
        dob_str = dob_val.strftime("%Y-%m-%d") if hasattr(dob_val, "strftime") else str(dob_val or "")
        name_key = str(row.get("full_name") or "").strip().lower()
        if name_key and dob_str:
            name_dob_to_codes.setdefault((name_key, dob_str), []).append(code)

    seen_batch_codes: set[str] = set()
    batch_phone_rows: dict[str, list[str]] = {}
    batch_name_dob_rows: dict[tuple[str, str], list[str]] = {}

    validated_rows: list[dict[str, Any]] = []
    row_errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    for row_num, rec in records:
        errors_for_row: list[dict[str, Any]] = []

        full_name = str(rec.get("fullName") or "").strip()
        raw_phone = str(rec.get("phone") or "").strip()
        email = str(rec.get("email") or "").strip().lower()
        raw_dob = str(rec.get("dateOfBirth") or "").strip()
        dob = normalize_spreadsheet_date(raw_dob) if raw_dob else ""
        address = str(rec.get("address") or "").strip()[:255]
        guardian_name = str(rec.get("guardianName") or "").strip()[:120]
        raw_guardian_phone = str(rec.get("guardianPhone") or "").strip()
        notes = str(rec.get("notes") or "").strip()[:500]
        raw_code = str(rec.get("studentCode") or "").strip()
        raw_status = str(rec.get("status") or "").strip()

        if len(full_name) < 2 or len(full_name) > 120:
            errors_for_row.append(
                {
                    "rowNumber": row_num,
                    "field": "fullName",
                    "message": "Họ tên học viên bắt buộc từ 2 đến 120 ký tự.",
                }
            )

        phone = normalize_vn_phone(raw_phone)
        if phone is None:
            errors_for_row.append(
                {
                    "rowNumber": row_num,
                    "field": "phone",
                    "message": "Số điện thoại học viên không hợp lệ (định dạng VN 10–11 số).",
                }
            )

        if email and not is_valid_email(email):
            errors_for_row.append(
                {
                    "rowNumber": row_num,
                    "field": "email",
                    "message": f"Email '{email}' không hợp lệ.",
                }
            )

        if dob and not is_valid_ymd_date(dob):
            errors_for_row.append(
                {
                    "rowNumber": row_num,
                    "field": "dateOfBirth",
                    "message": f"Ngày sinh '{raw_dob}' không hợp lệ (dùng YYYY-MM-DD hoặc DD/MM/YYYY).",
                }
            )

        guardian_phone: str | None = None
        if raw_guardian_phone:
            guardian_phone = normalize_vn_phone(raw_guardian_phone)
            if guardian_phone is None:
                errors_for_row.append(
                    {
                        "rowNumber": row_num,
                        "field": "guardianPhone",
                        "message": "Số điện thoại phụ huynh không hợp lệ.",
                    }
                )

        status_val = _parse_status_value(raw_status)
        if status_val is None:
            errors_for_row.append(
                {
                    "rowNumber": row_num,
                    "field": "status",
                    "message": f"Trạng thái '{raw_status}' không hợp lệ (active, paused, completed, inactive).",
                }
            )

        code_val: str | None = None
        if raw_code:
            try:
                code_val = validate_code(raw_code, "Mã học viên")
            except ApiError as exc:
                errors_for_row.append(
                    {
                        "rowNumber": row_num,
                        "field": "studentCode",
                        "message": exc.message,
                    }
                )
            else:
                if code_val in existing_codes:
                    errors_for_row.append(
                        {
                            "rowNumber": row_num,
                            "field": "studentCode",
                            "message": f"Mã học viên '{code_val}' đã tồn tại trong hệ thống.",
                        }
                    )
                elif code_val in seen_batch_codes:
                    errors_for_row.append(
                        {
                            "rowNumber": row_num,
                            "field": "studentCode",
                            "message": f"Mã học viên '{code_val}' bị trùng ngay trong file nhập.",
                        }
                    )

        if errors_for_row:
            row_errors.extend(errors_for_row)
            continue

        assert phone is not None and status_val is not None
        if code_val is not None:
            seen_batch_codes.add(code_val)

        # HS03 potential duplicate warnings (Rule 01: warn only, do NOT block)
        reasons: list[str] = []
        matched_refs: list[str] = []
        if phone in phone_to_codes:
            reasons.append("phone")
            matched_refs.extend(phone_to_codes[phone])
        if phone in batch_phone_rows:
            if "phone" not in reasons:
                reasons.append("phone")
            matched_refs.extend(batch_phone_rows[phone])

        name_dob_key = (full_name.lower(), dob) if dob else None
        if name_dob_key:
            if name_dob_key in name_dob_to_codes:
                reasons.append("name_dob")
                matched_refs.extend(name_dob_to_codes[name_dob_key])
            if name_dob_key in batch_name_dob_rows:
                if "name_dob" not in reasons:
                    reasons.append("name_dob")
                matched_refs.extend(batch_name_dob_rows[name_dob_key])

        if reasons:
            warnings.append(
                {
                    "rowNumber": row_num,
                    "fullName": full_name,
                    "phone": phone,
                    "reasons": reasons,
                    "matchedStudentCodes": sorted(set(matched_refs)),
                }
            )

        row_label = code_val or f"ROW-{row_num}"
        batch_phone_rows.setdefault(phone, []).append(row_label)
        if name_dob_key:
            batch_name_dob_rows.setdefault(name_dob_key, []).append(row_label)

        validated_rows.append(
            {
                "rowNumber": row_num,
                "studentCode": code_val,
                "fullName": full_name,
                "phone": phone,
                "email": email or None,
                "dateOfBirth": dob or None,
                "address": address or None,
                "guardianName": guardian_name or None,
                "guardianPhone": guardian_phone,
                "notes": notes or None,
                "status": status_val,
            }
        )

    failed_row_numbers = sorted({int(err["rowNumber"]) for err in row_errors})
    failed_count = len(failed_row_numbers)
    valid_count = len(validated_rows)

    if mode == "dry_run":
        return success_response(
            {
                "mode": "dry_run",
                "fileName": file_name,
                "totalRows": len(records),
                "validCount": valid_count,
                "importedCount": 0,
                "failedCount": failed_count,
                "warningsCount": len(warnings),
                "importedStudents": [],
                "rowErrors": row_errors,
                "warnings": warnings,
            },
            f"Đã kiểm tra {len(records)} dòng: {valid_count} hợp lệ, {failed_count} dòng lỗi, {len(warnings)} cảnh báo trùng.",
            200,
        )

    if not allow_partial and failed_count > 0:
        return success_response(
            {
                "mode": "commit",
                "allowPartial": False,
                "fileName": file_name,
                "totalRows": len(records),
                "validCount": valid_count,
                "importedCount": 0,
                "failedCount": failed_count,
                "warningsCount": len(warnings),
                "importedStudents": [],
                "rowErrors": row_errors,
                "warnings": warnings,
            },
            f"Chưa nhập dữ liệu vì có {failed_count} dòng lỗi (chế độ nghiêm ngặt allowPartial=false).",
            200,
        )

    imported_students: list[dict[str, Any]] = []
    if validated_rows:
        with transaction(conn):
            first_inserted_id: int | None = None
            for item in validated_rows:
                code = item["studentCode"] or _generate_unique_code(
                    conn, "students", "student_code", "HV"
                )
                new_id, _ = execute_stmt(
                    conn,
                    """INSERT INTO students
                       (student_code, full_name, phone, email, date_of_birth, address, guardian_name, guardian_phone, notes, status)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                    (
                        code,
                        item["fullName"],
                        item["phone"],
                        item["email"],
                        item["dateOfBirth"],
                        item["address"],
                        item["guardianName"],
                        item["guardianPhone"],
                        item["notes"],
                        item["status"],
                    ),
                )
                if first_inserted_id is None:
                    first_inserted_id = new_id
                imported_students.append(
                    {
                        "id": new_id,
                        "rowNumber": item["rowNumber"],
                        "studentCode": code,
                        "fullName": item["fullName"],
                        "phone": item["phone"],
                        "status": item["status"],
                    }
                )

            assert first_inserted_id is not None
            record_audit_log_strict(
                conn,
                actor,
                "IMPORT_STUDENTS",
                "students",
                first_inserted_id,
                f"Nhập danh sách học viên từ '{file_name}': thành công {len(imported_students)}/{len(records)}, lỗi {failed_count} dòng, cảnh báo trùng {len(warnings)}.",
            )

    status_code = 201 if imported_students else 200
    msg = (
        f"Đã nhập thành công {len(imported_students)}/{len(records)} học viên"
        + (f" ({failed_count} dòng lỗi cần kiểm tra lại)." if failed_count else ".")
    )
    return success_response(
        {
            "mode": "commit",
            "allowPartial": allow_partial,
            "fileName": file_name,
            "totalRows": len(records),
            "validCount": valid_count,
            "importedCount": len(imported_students),
            "failedCount": failed_count,
            "warningsCount": len(warnings),
            "importedStudents": imported_students,
            "rowErrors": row_errors,
            "warnings": warnings,
        },
        msg,
        status_code,
    )


@router.get("/students/export")
def export_students_spreadsheet(
    request: Request,
    format: str = Query(default="xlsx"),
    q: str = Query(default=""),
    status: str = Query(default=""),
    classId: int | None = Query(default=None),
    courseId: int | None = Query(default=None),
    debtStatus: str = Query(default=""),
    conn: Connection = Depends(get_db),
) -> Response:
    actor = _require_staff_or_admin(request, conn)
    fmt = format.strip().lower()
    if fmt not in {"csv", "xlsx"}:
        raise ApiError(
            "VALIDATION_ERROR",
            "Định dạng xuất chỉ hỗ trợ 'xlsx' hoặc 'csv'.",
            400,
        )

    items = query_filtered_students(
        conn,
        q=q,
        status=status,
        class_id=classId,
        course_id=courseId,
        debt_status=debtStatus,
    )

    export_rows: list[list[Any]] = []
    for st in items:
        export_rows.append(
            [
                st.get("studentCode") or "",
                st.get("fullName") or "",
                st.get("phone") or "",
                st.get("email") or "",
                st.get("dateOfBirth") or "",
                st.get("address") or "",
                st.get("guardianName") or "",
                st.get("guardianPhone") or "",
                _STATUS_EXPORT_LABELS.get(str(st.get("status") or ""), str(st.get("status") or "")),
                "Đã liên kết" if st.get("hasAccount") else "Chưa có TK",
                st.get("classCodes") or "",
                int(st.get("totalDebt") or 0),
                st.get("notes") or "",
                st.get("createdAt") or "",
            ]
        )

    stamp = datetime.now(get_app_timezone()).strftime("%Y%m%d")
    with transaction(conn):
        record_audit_log_strict(
            conn,
            actor,
            "EXPORT_STUDENTS",
            "students",
            int(items[0]["id"]) if items else None,
            f"Xuất danh sách {len(items)} học viên định dạng {fmt.upper()} (q='{q.strip()}', status='{status.strip()}', debtStatus='{debtStatus.strip()}').",
        )

    if fmt == "csv":
        content = build_csv_bytes(_EXPORT_HEADERS, export_rows)
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="danh-sach-hoc-vien-{stamp}.csv"',
                "Cache-Control": "no-store",
            },
        )

    content = build_xlsx_bytes("DanhSachHocVien", _EXPORT_HEADERS, export_rows)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="danh-sach-hoc-vien-{stamp}.xlsx"',
            "Cache-Control": "no-store",
        },
    )
