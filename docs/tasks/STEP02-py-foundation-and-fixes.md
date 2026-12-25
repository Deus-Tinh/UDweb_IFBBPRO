# Task Information

- **Task ID:** `STEP02-PY`
- **Task Name:** Chuyển đổi toàn bộ Backend Bước 02 sang Python FastAPI (`AUTH04`, `HS01–04`, `GV01`, `DT01–05`) & xử lý các điểm tồn đọng
- **Branch:** `feat/STEP02-py-foundation-and-fixes` (tách từ `main` `c05f906` do `origin/develop` đang bị ảnh hưởng bởi PR #20 revert)
- **Status:** Implemented & Verified Locally
- **Last Updated:** `2026-12-23`

## 1. Objective

Chuyển toàn bộ phần backend nền tảng còn thiếu từ PHP sang **Python 3.11 + FastAPI + PyMySQL** (`backend-py/app/routes/foundation.py`) trên nền codebase mới nhất (`BE01`, `BE02`, `AUTH05`, `LH01`–`LH07`, `PORTAL01`), không trùng lặp với phần đồng đội đã làm, tích hợp vào `RolePortalShell` (`5px`) của `/staff` và xử lý các điểm cần lưu ý (CI workflow cho Python, đóng `KI-004`, sửa lỗi overlap footer).

## 2. Scope

- **Database (giữ nguyên 26 bảng):**
  - `docs/database/migrations/20261223_step02_foundation_py.sql` (idempotent, không chứa `USE`/`CREATE DATABASE`).
  - Đồng bộ 8 cột mở rộng tương thích ngược vào `docs/database/schema.sql`: `students` (`guardian_name`, `guardian_phone`, `notes`), `courses` (`min_attendance_percent`, `passing_score`, `midterm_weight`, `final_weight`), `classes` (`tuition_fee`).
- **Backend Python FastAPI (`backend-py/app/routes/foundation.py`, đăng ký trong `app/main.py`):**
  - `AUTH04` (`KI-004`): `GET /staff/student-link-requests`, `POST /staff/student-link-requests/{id}/approve` (`FOR UPDATE`, kiểm tra `expires_at <= NOW()` bằng SQL, cấp mật khẩu tạm 12 ký tự hash Argon2id, tăng `session_version`, `record_audit_log_strict`), `POST /staff/student-link-requests/{id}/reject` (giải phóng email).
  - `HS01`–`HS04`: `GET /students` (tìm kiếm + lọc trạng thái, lớp, khóa, công nợ), `POST /students/check-duplicate` (cảnh báo trùng SĐT hoặc họ tên + ngày sinh), `POST /students`, `PATCH /students/{id}`.
  - `GV01`: `GET /teachers` (cô lập dữ liệu theo vai trò `teacher`, kèm chuyên môn & lịch rảnh `LH04`), `POST /teachers`, `PATCH /teachers/{id}`.
  - `DT01`–`DT05`: `GET/POST/PATCH /courses` (kiểm tra tổng trọng số `midtermWeight + finalWeight === 100`, `promoFee <= originalFee`), `GET/POST /classes` (kiểm tra phòng & sức chứa qua `lock_available_room`), `PATCH /classes/{id}/status` (kiểm soát vòng đời `open -> ongoing -> completed | cancelled`).
- **Frontend (`RolePortalShell` 5px):**
  - `src/features/students/`: `StudentDirectoryPanel` (`HS01–04` + hàng đợi duyệt `AUTH04`).
  - `src/features/teachers/`: `TeacherCatalogPanel` (`GV01`).
  - `src/features/courses/`: `CourseCatalogPanel` (`DT01–03`).
  - `src/features/classes/`: `ClassLifecyclePanel` (`DT04–05`).
  - Tích hợp vào `src/pages/StaffWorkspacePage.tsx` (giữ nguyên toàn bộ `PendingEnrollmentsCard`, `LH01`–`LH07` và `tuition`).
- **Điểm cần lưu ý đã xử lý:**
  - Sửa overlap nút cuộn lên đầu trang ở góc phải footer trong `src/layouts/static/styles/portal.css`.
  - Bổ sung `.github/workflows/ci.yml` kiểm tra tự động Frontend + Python FastAPI.
  - Cập nhật đóng `KI-004` trong `docs/known-issues/KNOWN-ISSUES.md`.
  - Bổ sung bộ test QA cô lập `backend-py/tests/test_foundation_step02_qa.py` và thêm vào `backend-py/tests/run-qa-tests.ps1`.
