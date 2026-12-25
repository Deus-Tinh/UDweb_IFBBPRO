# QT02 — Báo cáo tuyển sinh và sĩ số lớp

## 1. Mục tiêu nghiệp vụ

- Tổng hợp trực tiếp từ các bảng giao dịch nguồn (`enrollments`, `class_transfers`, `enrollment_reserves`, `waitlist_entries`, `classes`, `courses`, `campuses`) để đảm bảo báo cáo khớp 100% dữ liệu nguồn.
- Cung cấp bộ lọc linh hoạt theo khoảng ngày (`fromDate`, `toDate`), khóa học (`courseId`), cơ sở (`campusId`) và trạng thái lớp (`status`).
- Hiển thị KPI tổng quan (tuyển mới theo trạng thái, số học viên đang học, lượt chuyển lớp, bảo lưu, quay lại sau bảo lưu, hàng chờ FIFO đang hoạt động, tỷ lệ lấp đầy chung), bảng tổng hợp theo khóa học và bảng chi tiết sĩ số & mức độ lấp đầy từng lớp (`full`, `high`, `moderate`, `low`).

## 2. Backend Python (`backend-py/`)

- Shared aggregation engine: `backend-py/app/core/reports_engine.py` (`parse_report_filters`, `build_enrollment_capacity_report` — thiết kế sẵn để `QT05` xuất Excel/PDF tái sử dụng cùng nguồn tính toán).
- Endpoint: `GET /reports/enrollments?fromDate=&toDate=&courseId=&campusId=&status=` (`admin`, `staff`) tại `backend-py/app/routes/reports.py`.

## 3. Frontend (`src/features/reports/`)

- `types/reports.types.ts`, `services/reportsApi.ts`, `components/EnrollmentReportPanel.tsx`, export qua `index.ts`.
- Tích hợp mục **Báo cáo vận hành (`reports`)** vào cả `AdminWorkspacePage.tsx` và `StaffWorkspacePage.tsx`.

## 4. Kiểm thử

- Backend QA: `backend-py/tests/test_qt02_enrollment_reports_qa.py`, `test_cc01_certificates_qa.py`, `test_endpoints_smoke.py`.
- Frontend: `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build`.
