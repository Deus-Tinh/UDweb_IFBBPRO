"""QT02, QT03 & QT05: Operational reporting and role-scoped Excel/CSV/PDF exports."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse, Response
from pymysql.connections import Connection

from app.core.audit import record_audit_log
from app.core.auth import require_auth, require_roles
from app.core.pdf_report import build_tabular_pdf_bytes
from app.core.reports_engine import (
    build_enrollment_capacity_report,
    build_learning_and_teaching_report,
    build_tuition_reconciliation_report,
    parse_report_filters,
)
from app.core.schedule_helpers import get_app_timezone
from app.core.spreadsheet import build_csv_bytes, build_xlsx_bytes
from app.db import get_db
from app.responses import ApiError, format_vnd, parse_strict_int, success_response

router = APIRouter(prefix="/reports", tags=["reports"])

VALID_REPORT_TYPES = frozenset({"enrollments", "learning", "teaching_hours", "tuition"})
VALID_EXPORT_FORMATS = frozenset({"xlsx", "csv", "pdf"})


@router.get("/enrollments")
def report_enrollments_and_capacity(
    request: Request,
    fromDate: str | None = Query(default=None),
    toDate: str | None = Query(default=None),
    courseId: str | None = Query(default=None),
    campusId: str | None = Query(default=None),
    status: str | None = Query(default=None),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    """QT02: Thống kê tuyển mới, chuyển lớp, bảo lưu, hàng chờ và tỷ lệ lấp đầy lớp."""
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    filters = parse_report_filters(
        from_date=fromDate,
        to_date=toDate,
        course_id=courseId,
        campus_id=campusId,
        status=status,
    )
    report = build_enrollment_capacity_report(conn, filters)
    return success_response(report)


@router.get("/learning-teaching")
def report_learning_and_teaching(
    request: Request,
    fromDate: str | None = Query(default=None),
    toDate: str | None = Query(default=None),
    courseId: str | None = Query(default=None),
    campusId: str | None = Query(default=None),
    teacherId: str | None = Query(default=None),
    conn: Connection = Depends(get_db),
) -> JSONResponse:
    """QT03: Tổng hợp chuyên cần (KQ03), tỷ lệ đạt (Quy tắc 07) và giờ thực dạy kể cả dạy thay (Quy tắc 14)."""
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff"))

    filters = parse_report_filters(
        from_date=fromDate,
        to_date=toDate,
        course_id=courseId,
        campus_id=campusId,
        teacher_id=teacherId,
    )
    report = build_learning_and_teaching_report(conn, filters)
    return success_response(report)


def _prepare_export_dataset(
    conn: Connection,
    report_type: str,
    filters: dict[str, Any],
) -> tuple[str, str, list[str], list[str], list[list[Any]]]:
    """Return (sheet_name, title, summary_lines, headers, rows) matching live QT02/QT03/QT04 data."""
    if report_type == "enrollments":
        data = build_enrollment_capacity_report(conn, filters)
        k = data["kpis"]
        summary_lines = [
            f"Tuyen moi: {k['newEnrollments']} | Chuyen lop: {k['transfersCount']} | Bao luu: {k['reservesCount']} | Cho FIFO: {k['activeWaitlistCount']}",
            f"Tong lop: {k['totalClasses']} | Giu cho: {k['totalOccupiedSeats']}/{k['totalCapacity']} | Ty le lap day: {k['overallFillRatePercent']:.2f}%",
        ]
        headers = [
            "Mã lớp",
            "Mã khóa",
            "Tên khóa học",
            "Cơ sở",
            "Phòng",
            "Khai giảng",
            "Trạng thái",
            "Sĩ số tối đa",
            "Đã xác nhận",
            "Chờ duyệt",
            "Đang giữ chỗ",
            "Còn trống",
            "Lấp đầy (%)",
        ]
        rows = [
            [
                r["classCode"],
                r["courseCode"],
                r["courseTitle"],
                r["campusName"],
                r["room"],
                r["startDate"],
                r["status"],
                r["maxStudents"],
                r["confirmedCount"],
                r["pendingCount"],
                r["occupiedSeats"],
                r["seatsRemaining"],
                f"{r['fillRatePercent']:.2f}",
            ]
            for r in data["byClass"]
        ]
        return "TuyenSinh_SiSo", "BAO CAO TUYEN SINH VA SI SO LOP (QT02)", summary_lines, headers, rows

    if report_type == "learning":
        data = build_learning_and_teaching_report(conn, filters)
        k = data["kpis"]
        att_txt = f"{k['averageAttendanceRatePercent']:.2f}%" if k["averageAttendanceRatePercent"] is not None else "N/A"
        pass_txt = f"{k['passRatePercent']:.2f}%" if k["passRatePercent"] is not None else "N/A"
        summary_lines = [
            f"Chuyen can TB (KQ03): {att_txt} | Canh bao vang: {k['studentsAtRiskCount']} HV",
            f"Ty le dat: {pass_txt} (Dat: {k['passedCount']}, Khong dat: {k['failedCount']}, Thieu diem: {k['incompleteGradesCount']}) | Chung chi: {k['issuedCertificatesCount']}",
        ]
        headers = [
            "Mã lớp",
            "Mã khóa",
            "Tên khóa học",
            "Giáo viên",
            "HV xác nhận",
            "Chuyên cần TB (%)",
            "Cảnh báo KQ03",
            "Đạt",
            "Không đạt",
            "Thiếu điểm",
            "Tỷ lệ đạt (%)",
            "Chứng chỉ",
        ]
        rows = [
            [
                r["classCode"],
                r["courseCode"],
                r["courseTitle"],
                r["teacherName"] or "",
                r["confirmedStudents"],
                f"{r['averageAttendanceRatePercent']:.2f}" if r["averageAttendanceRatePercent"] is not None else "",
                r["atRiskStudentsCount"],
                r["passedCount"],
                r["failedCount"],
                r["incompleteCount"],
                f"{r['passRatePercent']:.2f}" if r["passRatePercent"] is not None else "",
                r["issuedCertificatesCount"],
            ]
            for r in data["learningByClass"]
        ]
        return "KetQuaHocTap", "BAO CAO KET QUA HOC TAP VA CHUYEN CAN (QT03)", summary_lines, headers, rows

    if report_type == "teaching_hours":
        data = build_learning_and_teaching_report(conn, filters)
        k = data["kpis"]
        summary_lines = [
            f"Tong buoi da duyet: {k['approvedTeachingSessions']} | Tong thuc day: {k['totalApprovedHours']:.2f} gio ({k['totalApprovedMinutes']} phut)",
            f"Day chinh: {k['primaryApprovedHours']:.2f} gio ({k['primaryApprovedMinutes']}p) | Day thay: {k['substituteApprovedHours']:.2f} gio ({k['substituteApprovedMinutes']}p)",
        ]
        headers = [
            "Mã GV",
            "Họ tên giáo viên",
            "Chuyên môn",
            "Tổng buổi duyệt",
            "Buổi chính",
            "Buổi dạy thay",
            "Phút dạy chính",
            "Phút dạy thay",
            "Tổng phút",
            "Tổng giờ thực dạy",
        ]
        rows = [
            [
                r["teacherCode"],
                r["fullName"],
                r["specialization"],
                r["approvedSessionsCount"],
                r["primarySessionsCount"],
                r["substituteSessionsCount"],
                r["primaryMinutes"],
                r["substituteMinutes"],
                r["totalMinutes"],
                f"{r['totalHours']:.2f}",
            ]
            for r in data["teachingByTeacher"]
        ]
        return "GioThucDay", "BAO CAO GIO THUC DAY GIAO VIEN (QT03 / QUY TAC 14)", summary_lines, headers, rows

    # tuition
    data = build_tuition_reconciliation_report(conn, filters)
    s = data["summary"]
    summary_lines = [
        f"Tong phieu: {s['totalInvoices']} | Phai thu: {format_vnd(s['totalAmountDue'])} VND | Da thu: {format_vnd(s['totalAmountPaid'])} VND",
        f"Da chi hoan: {format_vnd(s['totalDisbursedRefund'])} VND | Thuc thu: {format_vnd(s['totalNetPaid'])} VND | Con no: {format_vnd(s['totalRemainingBalance'])} VND",
    ]
    headers = [
        "Mã phiếu",
        "Mã HV",
        "Họ tên học viên",
        "Mã lớp",
        "Khóa học",
        "Phải thu (VND)",
        "Đã thu (VND)",
        "Đã chi hoàn (VND)",
        "Chờ chi hoàn (VND)",
        "Thực thu (VND)",
        "Còn nợ (VND)",
        "Trạng thái",
        "Hạn đóng",
    ]
    rows = [
        [
            r["invoiceCode"],
            r["studentCode"],
            r["studentName"],
            r["classCode"],
            r["courseTitle"],
            r["amountDue"],
            r["amountPaid"],
            r["disbursedRefundAmount"],
            r["pendingPayoutAmount"],
            r["netPaid"],
            r["remainingBalance"],
            r["paymentStatus"],
            r["dueDate"],
        ]
        for r in data["items"]
    ]
    return "DoiSoatHocPhi", "BAO CAO DOI SOAT HOC PHI VA CONG NO (QUY TAC 06)", summary_lines, headers, rows


@router.get("/export")
def export_report_file(
    request: Request,
    reportType: str = Query(...),
    format: str = Query(default="xlsx"),
    fromDate: str | None = Query(default=None),
    toDate: str | None = Query(default=None),
    courseId: str | None = Query(default=None),
    campusId: str | None = Query(default=None),
    teacherId: str | None = Query(default=None),
    status: str | None = Query(default=None),
    conn: Connection = Depends(get_db),
) -> Response:
    """QT05: Role-scoped report export in .xlsx, .csv, or .pdf with formula neutralization & audit logging."""
    user = require_auth(conn, request)
    require_roles(user, ("admin", "staff", "teacher"))

    r_type = reportType.strip().lower()
    if r_type not in VALID_REPORT_TYPES:
        raise ApiError(
            "VALIDATION_ERROR",
            "reportType phải là enrollments, learning, teaching_hours hoặc tuition.",
            400,
        )

    fmt = format.strip().lower()
    if fmt not in VALID_EXPORT_FORMATS:
        raise ApiError("VALIDATION_ERROR", "format xuất báo cáo phải là xlsx, csv hoặc pdf.", 400)

    # Rule 08 strict role scoping: teacher can ONLY export their own teaching_hours
    effective_teacher_id = teacherId
    if user["role"] == "teacher":
        if r_type != "teaching_hours":
            raise ApiError(
                "FORBIDDEN",
                "Giáo viên chỉ được xuất báo cáo giờ thực dạy cá nhân.",
                403,
            )
        own_tid = user.get("teacherId")
        if own_tid is None:
            raise ApiError("PROFILE_NOT_LINKED", "Tài khoản giáo viên chưa liên kết hồ sơ.", 403)
        if teacherId is not None and teacherId.strip() != "":
            req_tid = parse_strict_int(teacherId)
            if req_tid is None or req_tid <= 0:
                raise ApiError("VALIDATION_ERROR", "teacherId không hợp lệ.", 400)
            if req_tid != int(own_tid):
                raise ApiError(
                    "FORBIDDEN",
                    "Giáo viên chỉ được xuất giờ dạy của chính mình.",
                    403,
                )
        effective_teacher_id = str(own_tid)

    filters = parse_report_filters(
        from_date=fromDate,
        to_date=toDate,
        course_id=courseId,
        campus_id=campusId,
        teacher_id=effective_teacher_id,
        status=status if r_type == "enrollments" else None,
    )

    sheet_name, title, summary_lines, headers, rows = _prepare_export_dataset(
        conn, r_type, filters
    )

    now_dt = datetime.now(get_app_timezone())
    stamp = now_dt.strftime("%Y%m%d")
    generated_str = now_dt.strftime("%Y-%m-%d %H:%M (%Z)")
    filename = f"ifbbpro-{r_type}-{stamp}.{fmt}"

    if fmt == "xlsx":
        payload = build_xlsx_bytes(sheet_name, headers, rows)
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    elif fmt == "csv":
        payload = build_csv_bytes(headers, rows)
        media_type = "text/csv; charset=utf-8"
    else:
        subtitle = f"Nguoi xuat: {user.get('fullName', '')} ({user['role']}) | Thoi diem: {generated_str}"
        payload = build_tabular_pdf_bytes(
            title=title,
            subtitle=subtitle,
            summary_lines=summary_lines,
            headers=headers,
            rows=rows,
        )
        media_type = "application/pdf"

    record_audit_log(
        conn,
        user,
        "EXPORT_REPORT",
        "reports",
        None,
        f"Xuất báo cáo {r_type} định dạng .{fmt} ({len(rows)} dòng)",
    )

    return Response(
        content=payload,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )
