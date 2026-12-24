# Task KQ03 — Tỷ lệ chuyên cần và cảnh báo vắng

- **Mã việc:** `KQ03`
- **Người thực hiện:** `Lê Duy Khánh`
- **Ngày hoàn thành:** `2026-12-23`
- **Phạm vi:** Backend Python FastAPI (`backend-py/app/core/attendance_metrics.py`, `backend-py/app/routes/attendance_analytics.py`) + Frontend React/TypeScript (`src/features/attendance/`, tích hợp 3 cổng Giáo viên / Giáo vụ / Học viên) + QA cô lập DB (`backend-py/tests/test_kq03_attendance_alerts_qa.py`)

---

## 1. Tóm tắt thay đổi

### Backend (`backend-py/`)

- **[attendance_metrics.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/app/core/attendance_metrics.py):**
  - Động cơ tính toán chuyên cần dùng chung (`compute_student_class_attendance_metrics`, `load_class_attendance_analytics`) tuân thủ đúng `KQ03` và Quy tắc 07 & 13:
    - **Loại bỏ tuyệt đối** buổi hủy (`cancelled`) và buổi đã dời (`rescheduled`), kể cả khi có bản ghi điểm danh mồ côi; buổi học bù tính 1 lần.
    - **Chỉ tính trong khoảng thời gian ghi danh** của từng học viên (`effectiveEndAt >= enrollments.enrolled_at`), tránh phạt học viên ghi danh muộn.
    - **Không tính buổi tương lai chưa chấm** thành vắng (tách riêng `upcomingSessions`), không phát cảnh báo giả khi `markedSessions == 0`.
    - Tính cả `present` và `late` là có tham dự; phân mức cảnh báo `none` / `warning` / `critical` theo `courses.min_attendance_percent`, số buổi vắng không phép và số buổi vắng liên tiếp.
- **[attendance_analytics.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/app/routes/attendance_analytics.py)** (đăng ký trong [main.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/app/main.py)):
  - `GET /classes/{class_id}/attendance-summary?warningOnly=true|false`: Thống kê chuyên cần toàn lớp (chặn GV dạy thay theo Quy tắc 12 và chặn HV).
  - `GET /staff/attendance-alerts?classId=&courseId=&level=all|warning|critical`: Cảnh báo vắng toàn trung tâm trên các lớp `open`/`ongoing` cho Giáo vụ & Admin.
  - `GET /student/attendance-summary[?studentId=]`: Chuyên cần & cảnh báo cá nhân của học viên (chống IDOR: HV luôn chỉ đọc dữ liệu của chính mình).

### Frontend (`src/`)

- Bổ sung [attendanceAnalytics.types.ts](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/attendance/types/attendanceAnalytics.types.ts), [attendanceAnalyticsApi.ts](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/attendance/services/attendanceAnalyticsApi.ts) và 3 component chuẩn `RolePortalShell` (`ADR-012 5px`):
  - [ClassAttendanceSummaryPanel.tsx](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/attendance/components/ClassAttendanceSummaryPanel.tsx) → tích hợp vào [TeacherWorkspacePage.tsx](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/pages/TeacherWorkspacePage.tsx) (tab Điểm danh lớp).
  - [StaffAttendanceAlertsPanel.tsx](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/attendance/components/StaffAttendanceAlertsPanel.tsx) → tích hợp vào [StaffWorkspacePage.tsx](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/pages/StaffWorkspacePage.tsx) (tab Hồ sơ học viên).
  - [StudentAttendanceSummaryCard.tsx](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/attendance/components/StudentAttendanceSummaryCard.tsx) → tích hợp vào [StudentWorkspacePage.tsx](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/pages/StudentWorkspacePage.tsx) (tab Lịch học & Điểm danh).

---

## 2. Kiểm thử tự động

- **[test_kq03_attendance_alerts_qa.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/tests/test_kq03_attendance_alerts_qa.py)** (đã đăng ký vào `run-qa-tests.ps1`): Kiểm thử toàn diện RBAC, chống IDOR, loại buổi hủy/dời kể cả có dòng điểm danh mồ côi, loại buổi trước ngày ghi danh, học bù, buổi tương lai, trường hợp 0 buổi chấm, mức `warning`/`critical`, sắp xếp độ nghiêm trọng và bộ lọc `warningOnly`/`level`.
