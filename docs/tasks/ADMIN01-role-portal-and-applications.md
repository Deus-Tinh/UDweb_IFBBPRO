# Task Information

- **Task ID:** `ADMIN01`
- **Task Name:** Đồng bộ `/admin` sang `RolePortalShell`, hồ sơ đầy đủ GV/Giáo vụ và luồng ứng tuyển CV kín
- **Assignee:** Nhóm phát triển IFBBPRO
- **Branch:** `feat/ADMIN01-role-portal-and-applications` (tách từ `origin/develop` `0b55a06`)
- **Worktree:** `d:\TranDinhTinh\CD_NAM2\HOCKY2\UD_Web\UDweb_IFBBPRO_ADMIN01`
- **Status:** In Review
- **Last Updated:** `2026-12-24`

## 1. Objective

1. Chuyển `/admin` từ `WorkspaceLayout` cũ sang `RolePortalShell` đồng bộ với `/staff`, `/teacher`, `/student` (sidebar trái thu gọn được, bo góc `5px`, có mục **Hồ sơ cá nhân** của Admin).
2. Cho phép **chỉ Admin** xem hồ sơ đầy đủ của cả **Giáo viên** (`qualification`, `courseCodes`, `phone`, `email`, `address`, `bio`, `isActive`) lẫn **Giáo vụ** (`department`, `phone`, `email`, `address`, `bio`, `isActive`).
3. Sửa lỗi cho phép chọn hồ sơ giáo viên ngừng hoạt động (`is_active = 0`) khi gán vai trò thủ công ở cả FE và BE (`409 TEACHER_INACTIVE`).
4. Bổ sung luồng **ứng tuyển Giáo viên / Giáo vụ kèm upload CV riêng tư** (`PDF/PNG/JPG ≤ 5 MB`, kiểm tra magic bytes, lưu ngoài `public/` trong `backend-py/storage/applications/` đã `.gitignore`): chỉ Admin xem/tải CV và duyệt tự tạo hồ sơ `teachers` + `teacher_qualifications` (hoặc cập nhật `department` cho `staff`), tăng `session_version` và ghi `audit_logs`.

## 2. Scope

- **Trong phạm vi:** Migration `20261224_admin01_job_applications.sql`, `schema.sql`, backend `applications.py` + `admin.py`, UI `AdminWorkspacePage.tsx`, `ApplyRolePanel.tsx` (`/student?section=apply`), `AdminApplicationsPanel.tsx`, `httpDownloadBlob`, `API-CONTRACT.md`, QA suite `test_admin01_applications_qa.py`.
- **Ngoài phạm vi:** Không đụng thư mục chính (`BRAND01`/`PORTAL01`), chưa áp migration lên DB dev `ifbbpro_center`.

## 3. Verification

- `py_compile` (`applications.py` core/routes, `admin.py`, `main.py`, `test_admin01_applications_qa.py`, `provision_qa_db.py`): **PASS** (exit code `0`).
- QA cô lập trên DB 27 bảng tạm (`ifbbpro_adm01_e09f51ad_qa`, đã tự dọn):
  - `test_admin01_applications_qa.py`: **19/19 PASS** (magic bytes, đuôi file cấm, chặn Admin tự ứng tuyển, chặn duplicate `pending`, chặn `staff`/`student` xem list & tải CV, Admin tải đúng binary CV kèm `X-Content-Type-Options: nosniff`, duyệt GV tự tạo `teachers` + 2 `teacher_qualifications` + thu hồi JWT cũ + idempotent, từ chối bắt buộc lý do, duyệt Giáo vụ cập nhật `department`, chặn gắn GV ngừng hoạt động `409 TEACHER_INACTIVE`).
  - `test_endpoints_smoke.py`: **21/21 PASS**.
- `npm run typecheck`: **PASS** (exit code `0`).
- `npm run lint`: **PASS** (exit code `0`).
- `npm run format:check`: **PASS** (exit code `0`).
- `npm run build`: **PASS** (exit code `0`, cảnh báo kích thước bundle cũ `KI-012`).
- Chưa áp migration `20261224_admin01_job_applications.sql` lên DB dev `ifbbpro_center` và chưa kiểm thử UI thủ công trên trình duyệt.

## 4. Handover / Merge Note

- **Quan trọng khi merge cùng `PR #22` (`LH10`):** cả `LH10` (`teacher_timesheets`) và `ADMIN01` (`job_applications`) đều tách độc lập từ nền `26` bảng (`0b55a06` / `0860c1d`) và thêm bảng thứ `27`. Khi merge cả hai PR vào `develop`, cần nâng kiểm tra số lượng bảng trong `backend-py/tests/provision_qa_db.py` lên **`28`** và giải quyết phần nối `schema.sql` / `main.py` / `API-CONTRACT.md` / `run-qa-tests.ps1`.
- Nếu muốn mở rộng thêm cho `GV01` (`PR #23`), giữ nguyên phần hiển thị rút gọn cho `/staff` và `/student` từ `PR #23`.
