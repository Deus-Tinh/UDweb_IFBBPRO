# QT05 — Xuất dữ liệu báo cáo (Excel / CSV / PDF) theo quyền

## 1. Mục tiêu nghiệp vụ

- Cho phép xuất báo cáo tuyển sinh (`enrollments`), kết quả học tập & chuyên cần (`learning`), giờ thực dạy (`teaching_hours`) và đối soát học phí (`tuition`) dưới 3 định dạng **`.xlsx`**, **`.csv`** (UTF-8 BOM) và **`.pdf`** (PDF 1.4 chuẩn, hoàn toàn bằng thư viện chuẩn Python — không phát sinh dependency mới).
- **Phân quyền nghiêm ngặt (Quy tắc 08):**
  - `admin`, `staff`: xuất đầy đủ cả 4 loại báo cáo.
  - `teacher`: **chỉ được xuất `teaching_hours` của chính mình** (chặn `403` trên 3 báo cáo còn lại và chống IDOR khi truyền `teacherId` khác).
  - `student`: chặn `403` toàn bộ.
- **An toàn & kiểm toán:** Khử tấn công chèn công thức Excel (`=`, `+`, `-`, `@`) qua `spreadsheet.py`, gắn header `X-Content-Type-Options: nosniff` + `Cache-Control: no-store`, và ghi `EXPORT_REPORT` vào `audit_logs`.

## 2. Backend Python (`backend-py/`)

- Pure-stdlib PDF generator: `backend-py/app/core/pdf_report.py` (`build_tabular_pdf_bytes`).
- Tuition reconciliation dataset: `build_tuition_reconciliation_report` trong `backend-py/app/core/reports_engine.py` (tái sử dụng `compute_invoice_accounting`, khớp Quy tắc 06 & `BUG-10/11`).
- Endpoint: `GET /reports/export?reportType=&format=&fromDate=&toDate=&courseId=&campusId=&teacherId=&status=` tại `backend-py/app/routes/reports.py`.

## 3. Frontend (`src/features/reports/`)

- Bổ sung `downloadReportExport` (`httpDownload`) và component `ReportExportPanel.tsx`.
- Tích hợp vào `AdminWorkspacePage.tsx` (`reports`), `StaffWorkspacePage.tsx` (`reports`), và `TeacherWorkspacePage.tsx` (`timesheets`, khóa phạm vi `teaching_hours` cá nhân).

## 4. Kiểm thử

- Backend QA: `backend-py/tests/test_qt05_report_exports_qa.py`, `test_qt03_learning_teaching_reports_qa.py`, `test_endpoints_smoke.py`.
- Frontend: `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build`.
