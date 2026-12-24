# Task LH09 — Xin nghỉ dạy, duyệt đơn, buổi ảnh hưởng & chặn phân công mới

- **Mã việc:** `LH09`
- **Người thực hiện:** `Lê Duy Khánh`
- **Ngày hoàn thành:** `2026-12-23`
- **Phạm vi:** Migration CSDL (`teacher_leave_requests`, bảng thứ 28) + Tích hợp bộ kiểm tra xung đột `LH04` (`schedule_conflicts.py`) + Backend REST (`teacher_leaves.py`) + Frontend (`TeacherLeaveRequestsPanel`) + QA cô lập DB (`test_lh09_teacher_leaves_qa.py`)

---

## 1. Tóm tắt thay đổi

### Cơ sở dữ liệu (`docs/database/`)

- **[20261223_lh09_teacher_leaves.sql](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/docs/database/migrations/20261223_lh09_teacher_leaves.sql)** (idempotent, đã đồng bộ vào [schema.sql](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/docs/database/schema.sql) và chạy trên MariaDB local `ifbbpro_center` — tổng **28 bảng**):
  - Tạo bảng **`teacher_leave_requests`** (`teacher_id`, `leave_type`, `start_at`, `end_at`, `reason`, `status`, `reviewed_by_user_id`, `reviewed_at`, `review_note`, `affected_sessions_count`, `CHECK (end_at > start_at)`).
- Cập nhật [provision_qa_db.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/tests/provision_qa_db.py) (28 bảng) và [test_legacy_migration_qa.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/tests/test_legacy_migration_qa.py).

### Backend (`backend-py/`)

- **[schedule_conflicts.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/app/core/schedule_conflicts.py):** Bổ sung kiểm tra đơn nghỉ dạy đã duyệt (`status = 'approved'`) trong `validate_sessions(...)` → tự động chặn với **`409 TEACHER_ON_APPROVED_LEAVE`** trên mọi luồng tạo lịch, nháp `LH07`, sinh lịch `LH03`, dời/học bù/dạy thay `LH05`.
- **[teacher_leaves.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/app/routes/teacher_leaves.py)** (đăng ký trong [main.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/app/main.py)):
  - `GET /teacher-leaves?status=&teacherId=` & `GET /teacher-leaves/{id}`: Trả danh sách đơn + danh sách buổi bị ảnh hưởng theo **Quy tắc 11** (chỉ tính buổi GV là người thực dạy hiện tại, phân tách rõ buổi khóa `requires_admin_unlock` và buổi thường `needs_substitute_or_makeup`).
  - `POST /teacher-leaves`: Gửi đơn nghỉ dạy (kiểm tra phạm vi, tối đa 90 ngày, chặn trùng đơn `409 OVERLAPPING_LEAVE_REQUEST`).
  - `POST /teacher-leaves/{id}/decision`: Giáo vụ/Admin duyệt hoặc từ chối (từ chối bắt buộc lý do ≥ 5 ký tự; duyệt không tự sửa/hủy buổi đã khóa hay buổi hiện hữu mà trả đủ danh sách cần xử lý & kích hoạt chặn phân công mới).
  - `POST /teacher-leaves/{id}/cancel`: GV tự hủy khi còn `pending`; Giáo vụ/Admin có thể thu hồi đơn đã `approved` để mở lại lịch phân công.

### Frontend (`src/`)

- [teacherLeaves.types.ts](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/teachers/types/teacherLeaves.types.ts), [teacherLeavesApi.ts](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/teachers/services/teacherLeavesApi.ts), [TeacherLeaveRequestsPanel.tsx](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/teachers/components/TeacherLeaveRequestsPanel.tsx), export tại [index.ts](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/features/teachers/index.ts).
- Tích hợp vào [TeacherWorkspacePage.tsx](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/pages/TeacherWorkspacePage.tsx) (tab **Xin nghỉ dạy (LH09)**) và [StaffWorkspacePage.tsx](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/src/pages/StaffWorkspacePage.tsx) (tab **Danh mục giảng viên**).

---

## 2. Kiểm thử tự động

- **[test_lh09_teacher_leaves_qa.py](file:///home/khanh/MonHoc/ITC/HK2_2/UngDungWeb/UDweb_IFBBPRO/backend-py/tests/test_lh09_teacher_leaves_qa.py)** (đăng ký trong `run-qa-tests.ps1`): Kiểm thử đầy đủ RBAC, Anti-IDOR, Quy tắc 11 (6 buổi ảnh hưởng gồm 2 buổi khóa + loại buổi đã dạy thay & buổi ngoài khoảng), chặn `409 TEACHER_ON_APPROVED_LEAVE` trên `POST /staff/schedules`, `POST /staff/schedules/drafts`, `POST /staff/schedules/{id}/substitute`, thu hồi đơn để mở chặn, tự hủy/từ chối và `audit_logs`.
