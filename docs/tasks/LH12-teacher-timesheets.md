# Task LH12 — Xác nhận giờ thực dạy (Chấm công giảng dạy)

- **Mã việc:** `LH12`
- **Người thực hiện:** `Lê Duy Khánh`
- **Ngày hoàn thành:** `2026-12-23`
- **Phạm vi:** Migration CSDL (`teacher_timesheets`, bảng thứ 29) + Backend Python FastAPI (`teacher_timesheets.py`) + Frontend React/TypeScript (`TeacherTimesheetsPanel`) + QA cô lập DB (`test_lh12_teacher_timesheets_qa.py`)

---

## 1. Tóm tắt thay đổi

### Cơ sở dữ liệu (`docs/database/`)

- **[20261223_lh12_teacher_timesheets.sql](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/docs/database/migrations/20261223_lh12_teacher_timesheets.sql)** (idempotent, đã đồng bộ vào [schema.sql](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/docs/database/schema.sql) và chạy trên MariaDB local `ifbbpro_center` — tổng **29 bảng**):
  - Tạo bảng **`teacher_timesheets`** (`UNIQUE(schedule_id, teacher_id)`, `assignment_role` `'primary'|'substitute'`, `check_in_at`, `check_out_at`, `scheduled_minutes`, `taught_minutes`, `status`, `teacher_note`, `reviewed_by_user_id`, `reviewed_at`, `review_note`, `CHECK (check_out_at > check_in_at)`).
- Cập nhật [provision_qa_db.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/tests/provision_qa_db.py) (29 bảng) và [test_legacy_migration_qa.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/tests/test_legacy_migration_qa.py).

### Backend (`backend-py/`)

- **[teacher_timesheets.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/app/routes/teacher_timesheets.py)** (đăng ký trong [main.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/app/main.py)):
  - `GET /teacher-timesheets` & `GET /teacher-timesheets/summary`: Tra cứu và tổng hợp giờ thực dạy đã duyệt (tách rõ giờ dạy chính vs dạy thay, hoàn toàn tách biệt khỏi điểm danh học viên và đơn nghỉ phép).
  - `PUT /schedules/{schedule_id}/timesheet`: Chỉ giáo viên thực dạy hiệu lực (`assert_can_write_teacher_session`) hoặc Admin được ghi giờ vào/ra (`15..480` phút); chặn buổi hủy/dời (`400 SESSION_NOT_ACTIVE`) và bản chấm công đã duyệt (`409 TIMESHEET_ALREADY_APPROVED`).
  - `POST /teacher-timesheets/{timesheet_id}/decision`: Giáo vụ/Admin đối chiếu giờ vào/ra + **bắt buộc có sổ đầu bài `KQ02`** (`409 SESSION_LOG_REQUIRED`), xác minh đúng người thực dạy (`409 TEACHER_NOT_EFFECTIVE_FOR_SESSION`), chặn buổi hủy (`409 SESSION_CANCELLED_ZERO_MINUTES`) và **chặn duyệt công hai lần** (`409 TIMESHEET_ALREADY_APPROVED`), ghi `audit_logs` đầy đủ.

### Frontend (`src/`)

- [teacherTimesheets.types.ts](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/teachers/types/teacherTimesheets.types.ts), [teacherTimesheetsApi.ts](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/teachers/services/teacherTimesheetsApi.ts), [TeacherTimesheetsPanel.tsx](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/teachers/components/TeacherTimesheetsPanel.tsx), export tại [index.ts](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/teachers/index.ts).
- Tích hợp vào [TeacherWorkspacePage.tsx](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/pages/TeacherWorkspacePage.tsx) (tab **Chấm công dạy (LH12)**) và [StaffWorkspacePage.tsx](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/pages/StaffWorkspacePage.tsx) (tab **Danh mục giảng viên**).

---

## 2. Kiểm thử tự động

- **[test_lh12_teacher_timesheets_qa.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/tests/test_lh12_teacher_timesheets_qa.py)** (đăng ký trong `run-qa-tests.ps1`): Kiểm thử toàn diện Quy tắc 14 (B dạy thay A 90 phút → B được 90 phút, A được 0; yêu cầu có sổ đầu bài `KQ02`; chặn duyệt trùng `409`; buổi hủy = 0 phút kể cả khi hủy sau khi gửi; quy trình từ chối → gửi lại → duyệt; tách biệt hoàn toàn với 0 điểm danh HV và đơn nghỉ phép).
