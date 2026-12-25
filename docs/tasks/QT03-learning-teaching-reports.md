# QT03 — Báo cáo kết quả học tập và giờ thực dạy

## 1. Mục tiêu nghiệp vụ

- Tổng hợp chuyên cần trung bình và số học viên cần cảnh báo từ engine `KQ03` (`load_class_attendance_analytics`, bỏ qua buổi hủy/dời).
- Tổng hợp tỷ lệ đạt/chưa đạt/thiếu điểm theo chuẩn `passing_score` & trọng số từng khóa (**Quy tắc 07**) cùng số lượng chứng chỉ đã cấp (`CC01`).
- Tổng hợp giờ thực dạy **chỉ từ các bản chấm công `teacher_timesheets.status = 'approved'` trên buổi không bị hủy/dời**, tách minh bạch **dạy chính (`primary`)** và **dạy thay (`substitute`)** (**Quy tắc 14**).

## 2. Backend Python (`backend-py/`)

- Mở rộng shared engine `backend-py/app/core/reports_engine.py` (`build_learning_and_teaching_report`) và endpoint `GET /reports/learning-teaching?fromDate=&toDate=&courseId=&campusId=&teacherId=` (`admin`, `staff`) tại `backend-py/app/routes/reports.py`.

## 3. Frontend (`src/features/reports/`)

- Bổ sung `LearningTeachingReportPanel.tsx`, mở rộng `reports.types.ts`, `reportsApi.ts`, `index.ts`.
- Tích hợp vào mục **Báo cáo vận hành (`reports`)** của cả `AdminWorkspacePage.tsx` và `StaffWorkspacePage.tsx`.

## 4. Kiểm thử

- Backend QA: `backend-py/tests/test_qt03_learning_teaching_reports_qa.py`, `test_qt02_enrollment_reports_qa.py`, `test_endpoints_smoke.py`.
- Frontend: `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build`.
