# Task Information

- **Task ID:** `LH10`
- **Task Name:** Chấm công & điểm danh giáo viên theo buổi dạy (`teacher_timesheets`)
- **Assignee:** Nhóm phát triển IFBBPRO
- **Branch:** `feat/LH10-teacher-timesheets` (tách từ `develop` cục bộ `0860c1d` để tránh revert nhầm ở `PR #20` `af28001`)
- **Worktree:** `d:\TranDinhTinh\CD_NAM2\HOCKY2\UD_Web\UDweb_IFBBPRO_LH10`
- **Status:** In Review
- **Last Updated:** `2026-12-23`

## 1. Objective

Triển khai luồng điểm danh / chấm công giáo viên đi làm theo đúng nguyên tắc kiểm soát chéo **Maker-Checker** và tách riêng khỏi điểm danh học viên:

1. **Giáo viên (`teacher`):** tự check-in buổi dạy mình trực tiếp phụ trách (`submitted`), xem tổng hợp phút đã duyệt / chờ duyệt.
2. **Giáo vụ (`staff`):** đối soát thực tế, xác nhận có mặt / đi trễ / vắng và số phút thực dạy (`confirmed`). Buổi hủy/dời chỉ ghi nhận `0` phút; dạy thay chỉ ghi công cho giáo viên thực dạy hiệu lực.
3. **Admin (`admin`):** duyệt chốt hoặc từ chối bảng công (bắt buộc nhập lý do khi từ chối), xem tổng hợp phút dạy theo giáo viên.

## 2. Scope

- **Trong phạm vi:** Bảng `teacher_timesheets` (migration + `schema.sql`), API backend `timesheets`, giao diện trên 3 cổng (`/teacher`, `/staff`, `/admin`), kiểm thử QA cô lập `test_lh10_timesheets_qa.py`, cập nhật `docs/api/API-CONTRACT.md`.
- **Ngoài phạm vi:** Chưa triển khai sổ đầu bài (`session_logs`) và chưa áp migration trực tiếp lên DB local chính `ifbbpro_center` (chờ người phụ trách duyệt).

## 3. Dependencies

- `docs/database/schema.sql` (`schedules`, `classes`, `teachers`, `session_assignments`, `users`, `audit_logs`).
- `backend-py/app/core/auth.py` (`assert_can_write_teacher_session`), `schedule_helpers.py`, `audit.py`.

## 4. Planned Files

- `docs/database/migrations/20261223_lh10_teacher_timesheets.sql`
- `docs/database/schema.sql`
- `backend-py/app/core/timesheets.py`
- `backend-py/app/routes/timesheets.py`
- `backend-py/app/main.py`
- `backend-py/tests/provision_qa_db.py`
- `backend-py/tests/run-qa-tests.ps1`
- `backend-py/tests/test_lh10_timesheets_qa.py`
- `src/features/teachers/types/timesheets.ts`
- `src/features/teachers/services/timesheets.ts`
- `src/features/teachers/components/TeacherTimesheetsPanel.tsx`
- `src/features/teachers/components/StaffTimesheetsPanel.tsx`
- `src/features/teachers/components/AdminTimesheetsPanel.tsx`
- `src/features/teachers/index.ts`
- `src/pages/TeacherWorkspacePage.tsx`
- `src/pages/StaffWorkspacePage.tsx`
- `src/pages/AdminWorkspacePage.tsx`
- `docs/api/API-CONTRACT.md`
- `docs/tasks/LH10-teacher-timesheets.md`

## 5. Implementation

- Tạo bảng `teacher_timesheets` với `UNIQUE(schedule_id, teacher_id)` và `CHECK (taught_minutes <= 1440)`.
- Backend xử lý trong transaction có `FOR UPDATE`, kiểm tra quyền RBAC, khung giờ check-in (`start_at - 30m`), chặn buổi khóa/hủy/dời, khóa cứng Maker-Checker (`staff` xác nhận, `admin` duyệt chốt/từ chối), chặn ghi công cho GV chính đã bị thay bởi GV dạy thay, idempotent retry và ghi `audit_logs`.
- Frontend tách gọn trong `src/features/teachers/` (gọi API qua `httpClient`), gắn 1 mục điều hướng trên mỗi cổng `/teacher`, `/staff`, `/admin`.

## 6. Changed Files

- Xem danh sách tại Mục 4.

## 7. API & Data Changes

- DB: thêm bảng thứ **27** (`teacher_timesheets`).
- API: thêm 6 endpoint trong mục `2.13` của `docs/api/API-CONTRACT.md`.

## 8. Testing

- `py_compile` (`timesheets.py` core/routes, `main.py`, `test_lh10_timesheets_qa.py`, `provision_qa_db.py`): **PASS** (exit code `0`).
- QA cô lập trên DB 27 bảng tạm (`ifbbpro_lh10_fe899c08_qa`, đã tự dọn):
  - `test_lh10_timesheets_qa.py`: **30/30 PASS** (RBAC, Maker-Checker, khung giờ, khóa/hủy `0` phút, dạy thay, gửi lại sau từ chối, idempotent, audit logs).
  - `test_endpoints_smoke.py`: **21/21 PASS**.
- `npm run typecheck`: **PASS** (exit code `0`).
- `npm run lint`: **PASS** (exit code `0`).
- `npm run format:check`: **PASS** (exit code `0`).
- `npm run build`: **PASS** (exit code `0`, cảnh báo kích thước bundle cũ `KI-012`).
- Chưa kiểm thử UI thủ công trên trình duyệt (cần áp migration `20261223_lh10_teacher_timesheets.sql` lên DB dev nếu muốn test trên `localhost:5173`).

## 9. Known Issues

- **Quan trọng (Git):** Nhánh `origin/develop` (`af28001`, sau `PR #20` revert `PR #19`) hiện đã bị revert mất 153 file bao gồm `LH01–LH07`, `AUTH05`, `BE02`, `CHORE01`. Nhánh `feat/LH10-teacher-timesheets` được tách từ `develop` cục bộ (`0860c1d`) còn nguyên vẹn 26 bảng; cần xử lý lại `origin/develop` trước khi mở PR.
- Chưa áp migration `20261223_lh10_teacher_timesheets.sql` lên DB dev `ifbbpro_center`.

## 10. Handover

- Để chạy trên DB cũ `ifbbpro_center`, sao lưu trước rồi chạy `SOURCE docs/database/migrations/20261223_lh10_teacher_timesheets.sql;`.
