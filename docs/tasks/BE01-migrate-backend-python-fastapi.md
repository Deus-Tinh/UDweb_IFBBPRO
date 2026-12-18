# Task Information

- **Task ID:** `BE01`
- **Task Name:** Chuyển đổi toàn bộ Backend từ PHP 8.2 sang Python FastAPI (`backend-py/`)
- **Assignee:** Deus-Tinh
- **Branch:** `refactor/BE01-migrate-backend-python-fastapi`
- **Worktree:** Không dùng
- **Status:** `In Review`
- **Last Updated:** `2026-12-18`

## 1. Objective

Chuyển đổi toàn bộ lớp Backend REST API từ PHP 8.2 thuần (`backend-php/`) sang **Python 3.11 + FastAPI + PyMySQL** (`backend-py/`), giữ nguyên 100% giao diện React + TypeScript (`src/`), cơ sở dữ liệu MySQL 17 bảng (`docs/database/schema.sql`), hợp đồng API (`docs/api/API-CONTRACT.md`) và vượt qua toàn bộ kiểm thử QA cô lập trên `ifbbpro_center_qa`.

## 2. Scope

- **Trong phạm vi:**
  - Xây dựng `backend-py/` (`app/config.py`, `app/db.py`, `app/responses.py`, `app/core/*`, `app/routes/*`, `app/main.py`, `scripts/bootstrap_admin.py`, `start-dev.ps1`, `requirements.txt`).
  - Port và mở rộng bộ test QA cô lập sang `backend-py/tests/` (`run-qa-tests.ps1` + 4 test suites).
  - Xóa `backend-php/` sau khi `backend-py/` vượt qua 100% QA test.
  - Cập nhật URL API mặc định sang `http://localhost:8000` (`.env.example`, `src/shared/utils/env.ts`), thông báo lỗi/loading liên quan (`httpClient.ts`, `ProtectedRoute.tsx`), `.gitignore`, `README.md`, `docs/api/API-CONTRACT.md`, và thêm `ADR-010` trong `docs/decisions/DECISIONS.md`.
- **Ngoài phạm vi:**
  - Không thay đổi cấu trúc 17 bảng MySQL (`docs/database/schema.sql`) hay dữ liệu dev `ifbbpro_center`.
  - Không thay đổi logic nghiệp vụ hay giao diện các feature Frontend React.

## 3. Dependencies

- Python 3.11+ (`fastapi`, `uvicorn`, `PyMySQL`, `argon2-cffi`, `bcrypt`, `httpx`, `tzdata`).
- MySQL / MariaDB (XAMPP) với database `ifbbpro_center` / `ifbbpro_center_qa`.

## 4. Planned Files

- Tạo mới `backend-py/**`
- Xóa `backend-php/**`
- Sửa `.env.example`, `.gitignore`, `README.md`, `docs/api/API-CONTRACT.md`, `docs/decisions/DECISIONS.md`, `src/shared/utils/env.ts`, `src/shared/services/httpClient.ts`, `src/features/auth/components/ProtectedRoute.tsx`
- Tạo mới `docs/tasks/BE01-migrate-backend-python-fastapi.md`

## 5. Implementation

- **Kết nối & Giao dịch MySQL (`app/db.py`):** Sử dụng `PyMySQL` (`DictCursor`, `utf8mb4`, `SET time_zone = '+07:00'`), quản lý transaction tường minh (`begin_tx`, `commit_tx`, `rollback_tx`) với khóa dòng đơn điệu `SELECT ... FOR UPDATE` khớp hoàn toàn với `backend-php/`.
- **Bảo mật & Tương thích ngược (`app/core/auth.py`):**
  - Băm mật khẩu mới bằng `Argon2id` (hỗ trợ >72 byte không cắt ngầm), đồng thời xác minh được cả hash `$2y$` bcrypt cũ từ PHP.
  - Triển khai JWT HS256 kèm kiểm tra `session_version` (`401 SESSION_INVALIDATED`), rate limit đăng nhập/đăng ký (`429 TOO_MANY_ATTEMPTS`), và `record_audit_log_strict()` không nuốt lỗi để rollback Transaction.
- **Endpoints & CLI:** Port đủ 5 nhóm router (`/auth`, `/admin`, `/staff`, `/teacher`, `/student`), `GET /health`, và CLI `scripts/bootstrap_admin.py` (từ chối ghi đè Admin hiện có).

## 6. Changed Files

- **Thêm mới:** Toàn bộ `backend-py/` (app, core, routes, scripts, tests, `requirements.txt`, `start-dev.ps1`) và `docs/tasks/BE01-migrate-backend-python-fastapi.md`.
- **Xóa bỏ:** Toàn bộ `backend-php/` (22 files).
- **Cập nhật:** `.env.example`, `.gitignore`, `README.md`, `docs/api/API-CONTRACT.md`, `docs/decisions/DECISIONS.md`, `src/shared/utils/env.ts`, `src/shared/services/httpClient.ts`, `src/features/auth/components/ProtectedRoute.tsx`.

## 7. API & Data Changes

- Giữ nguyên 100% đường dẫn endpoint, HTTP status code, payload `{success, data, message}` / `{code, message, details}` và schema MySQL 17 bảng.
- Thay đổi cổng/Base URL phát triển mặc định từ `http://localhost/ifbbpro-api` (Apache XAMPP) sang `http://localhost:8000` (FastAPI/Uvicorn).

## 8. Testing

- `.\backend-py\tests\run-qa-tests.ps1` trên `ifbbpro_center_qa` (cổng `18080`, sau khi xóa `backend-php/`): **103 passed, 0 failed** (exit code `0`):
  - `test_auth03_backend.py`: 37 passed, 0 failed
  - `test_sprint0_phase2_qa.py`: 33 passed, 0 failed
  - `test_sprint0_phase3_tuition_qa.py`: 14 passed, 0 failed
  - `test_endpoints_smoke.py`: 19 passed, 0 failed
- `npm run typecheck`: Pass (exit code `0`)
- `npm run lint`: Pass (exit code `0`)
- `npm run format:check`: Pass (exit code `0`)
- `npm run build`: Pass (exit code `0`)

## 9. Known Issues

- Thành viên đã có file `.env` cục bộ từ trước cần cập nhật `VITE_API_BASE_URL=http://localhost:8000` và tạo `backend-py\.venv` theo `README.md` trước khi chạy `.\backend-py\start-dev.ps1`.

## 10. Handover

- Khởi chạy Backend: `.\backend-py\start-dev.ps1` (Swagger UI tại `http://localhost:8000/docs`).
- Chạy QA cô lập: `.\backend-py\tests\run-qa-tests.ps1`.
