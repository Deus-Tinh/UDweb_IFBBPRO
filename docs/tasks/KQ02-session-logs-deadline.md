# Task KQ02 — Nội dung buổi học (sổ đầu bài) và hạn sửa

- **Mã việc:** `KQ02`
- **Người thực hiện:** `Lê Duy Khánh`
- **Ngày hoàn thành:** `2026-12-23`
- **Phạm vi:** Migration CSDL (`session_logs` + `courses.session_log_edit_hours`) + Backend Python FastAPI (`backend-py/app/routes/session_logs.py`) + Frontend React/TypeScript (`src/features/attendance/`) + QA cô lập DB (`backend-py/tests/test_kq02_session_logs_qa.py`)

---

## 1. Tóm tắt thay đổi

### Cơ sở dữ liệu (`docs/database/`)

- **[20261223_kq02_session_logs.sql](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/docs/database/migrations/20261223_kq02_session_logs.sql)** (idempotent, đã đồng bộ vào [schema.sql](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/docs/database/schema.sql)):
  - Thêm cột `courses.session_log_edit_hours` (`SMALLINT UNSIGNED NOT NULL DEFAULT 48`) cho phép trung tâm cấu hình hạn sửa sổ đầu bài (1–720 giờ sau khi kết thúc buổi học) theo từng khóa.
  - Tạo bảng **`session_logs`** (bảng thứ 27, khớp thiết kế `ERD.md` & `DATA-DICTIONARY.md`) với `UNIQUE(schedule_id)`, `teacher_id`, `lesson_topic`, `lesson_summary`, `homework`, `teacher_notes`, `edit_deadline_at`, `submitted_by_user_id`, `updated_by_user_id`, `override_reason`.
- Cập nhật [provision_qa_db.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/tests/provision_qa_db.py) (27 bảng) và [test_legacy_migration_qa.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/tests/test_legacy_migration_qa.py) (kiểm thử nâng cấp idempotent tới 27 bảng).

### Backend (`backend-py/`)

- **[session_logs.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/app/routes/session_logs.py)** (đăng ký trong [main.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/app/main.py)):
  - `GET /classes/{class_id}/session-logs` & `GET /schedules/{schedule_id}/session-log`: Phân quyền 4 vai trò (học viên chỉ thấy lớp `confirmed` và bị ẩn `teacherNotes`/`overrideReason`; giáo viên dạy thay chỉ thấy/sửa buổi được giao theo Quy tắc 12).
  - `PUT /schedules/{schedule_id}/session-log`: Lưu/cập nhật nội dung buổi học + bài tập về nhà; chặn buổi hủy/dời (`400 SESSION_NOT_ACTIVE`), buổi chưa bắt đầu (`400 SESSION_NOT_STARTED`), quá hạn sửa với giáo viên (`409 SESSION_LOG_EDIT_EXPIRED`), buổi khóa với giáo viên/giáo vụ (`403 SESSION_LOCKED`); yêu cầu `overrideReason` bắt buộc với Giáo vụ/Admin khi ngoại lệ và ghi `audit_logs` (`CREATE_SESSION_LOG`, `UPDATE_SESSION_LOG`, `OVERRIDE_SESSION_LOG`).
  - `PATCH /staff/courses/{course_id}/session-log-policy`: Cho phép Giáo vụ/Admin thay đổi hạn sửa (1–720 giờ) và đồng bộ `edit_deadline_at`.

### Frontend (`src/`)

- **[sessionLogs.types.ts](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/attendance/types/sessionLogs.types.ts)**, **[sessionLogsApi.ts](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/attendance/services/sessionLogsApi.ts)**, **[SessionLogsPanel.tsx](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/attendance/components/SessionLogsPanel.tsx)**, export tại [index.ts](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/attendance/index.ts).
- Tích hợp mục **Sổ buổi học (KQ02)** vào [TeacherWorkspacePage.tsx](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/pages/TeacherWorkspacePage.tsx) cho Giáo viên, Giáo vụ và Quản trị viên.

---

## 2. Kiểm thử tự động

- **[test_kq02_session_logs_qa.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/tests/test_kq02_session_logs_qa.py)** (đã đăng ký trong `run-qa-tests.ps1`): Kiểm thử RBAC, cô lập học viên & giáo viên dạy thay, kiểm tra buổi tương lai/hủy, khóa hạn sửa 48h, cấu hình động 96h/24h, buổi khóa `LH07`, ngoại lệ có lý do bắt buộc và `audit_logs`.
