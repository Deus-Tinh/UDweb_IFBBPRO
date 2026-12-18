# Task Information

- **Task ID:** `AUTH03`
- **Task Name:** Chuyển đổi luồng xác thực sang Auth Modal (Đăng nhập & Đăng ký học viên) giữa màn hình, chống chiếm quyền hồ sơ học viên cũ & bảo mật phiên
- **Assignee:** Nhóm phát triển IFBBPRO
- **Branch:** `feat/AUTH03-auth-modal-register` → `develop`
- **Worktree:** Không dùng
- **Status:** In Review
- **Last Updated:** `2026-12-17`

## 1. Objective

Hoàn thiện Chặng 1 của luồng tài khoản người dùng trên cổng thông tin và hệ thống quản lý IFBBPRO:

- Chuyển trải nghiệm **Đăng nhập** và **Đăng ký tài khoản học viên** sang hộp thoại **Auth Modal căn chính giữa màn hình** điều khiển qua URL (`/?auth=login`, `/?auth=register`), giữ nguyên ranh giới kiến trúc `src/layouts/static/` không phụ thuộc `src/features/*` và bảo toàn 100% chức năng **Đăng ký tư vấn** (`#consultation-register`) trên cả Desktop lẫn Mobile Drawer.
- Bổ sung endpoint đăng ký công khai `POST /auth/register` khóa cứng `role = 'student'`, chính sách mật khẩu mạnh `8..128` ký tự (ít nhất 1 chữ cái in hoa và 1 ký tự đặc biệt; `PASSWORD_ARGON2ID`, chặn cắt ngầm 72 byte nếu fallback `bcrypt`), chuẩn hóa số điện thoại Việt Nam (`0` / `+84` → `0xxxxxxxxx[x]`), giới hạn tần suất (`auth_rate_limits`), ghi `audit_logs` bắt buộc trong Transaction (`record_audit_log_strict`) và **ngăn chặn tuyệt đối tự động liên kết tài khoản mới vào hồ sơ học viên cũ chưa xác minh** (`PENDING_VERIFICATION` trên bảng `student_link_requests`, thời hạn 72 giờ, hủy mật khẩu chưa xác minh, tự giải phóng email khi hết hạn/từ chối).

## 2. Scope

- **Trong phạm vi (`AUTH03-A` & `AUTH03-B`):**
  - `docs/database/schema.sql`, `docs/database/migrations/20261217_auth03_register_security.sql`
  - `backend-php/{index.php,sync-to-xampp.ps1,config/config.example.php,middleware/{auth,audit,rate_limit}.php,routes/{auth,admin}.php,tests/auth03_backend_test.php}`
  - `src/layouts/static/{StaticLayout.tsx,components/StaticHeader.tsx,styles/portal.css}` (chỉ mở rộng render slots, không import `features/*`)
  - `src/pages/{PortalShellPage,LoginPage,AdminWorkspacePage}.tsx`, `src/layouts/WorkspaceLayout.tsx`, `src/app/router.tsx`
  - `src/features/auth/{index.ts,types/auth.types.ts,utils/{authRedirect,authValidation}.ts,services/authService.ts,components/{AuthContext.ts,AuthProvider.tsx,AuthModal.tsx,LoginForm.tsx,RegisterForm.tsx,PortalAuthActions.tsx,ProtectedRoute.tsx},tests/authRedirectAndValidation.check.ts}`
  - `src/styles/rbac.css`, `docs/{api/API-CONTRACT.md,decisions/DECISIONS.md,known-issues/KNOWN-ISSUES.md,tasks/AUTH03-auth-modal-register.md}`
- **Ngoài phạm vi:**
  - Giao diện & API Giáo vụ phê duyệt liên kết hồ sơ học viên (`AUTH04`), gửi email OTP qua SMTP Production, quên mật khẩu, OAuth (Google/Facebook), và trang chỉnh sửa Profile cá nhân (Chặng 2).
  - Không chỉnh sửa `package.json`, `src/styles/global.css` hay `src/shared/*`.

## 3. Dependencies

- XAMPP chạy cục bộ (Apache + PHP 8.2.12 có hỗ trợ `PASSWORD_ARGON2ID` + MariaDB/MySQL `ifbbpro_center`).
- Kế thừa hệ thống RBAC 4 vai trò từ `AUTH01` và kiểm soát hoàn tiền Maker-Checker từ `AUTH02`.

## 4. Planned Files

- Database: `docs/database/schema.sql`, `docs/database/migrations/20261217_auth03_register_security.sql`
- Backend PHP: `backend-php/config/config.example.php`, `backend-php/index.php`, `backend-php/sync-to-xampp.ps1`, `backend-php/middleware/{auth,audit,rate_limit}.php`, `backend-php/routes/{auth,admin}.php`, `backend-php/tests/{.htaccess,auth03_backend_test.php}`
- Frontend React: `src/layouts/static/{StaticLayout.tsx,components/StaticHeader.tsx,styles/portal.css}`, `src/pages/{PortalShellPage,LoginPage,AdminWorkspacePage}.tsx`, `src/layouts/WorkspaceLayout.tsx`, `src/app/router.tsx`, `src/features/auth/**`, `src/styles/rbac.css`
- Docs: `docs/api/API-CONTRACT.md`, `docs/decisions/DECISIONS.md`, `docs/known-issues/KNOWN-ISSUES.md`, `docs/tasks/AUTH03-auth-modal-register.md`

## 5. Implementation

- **Database & Transaction (`AUTH03-B`):**
  - Kiểm tra dữ liệu thực tế trước migration (0 bản ghi trùng `students.user_id`), nâng `students.user_id` lên `UNIQUE KEY uq_students_user`, thêm `KEY idx_students_email`, bổ sung `users.account_status` (`active` | `pending_verification` | `disabled`) + `users.verification_expires_at`, mở `audit_logs.actor_user_id` cho phép `NULL` + `ON DELETE SET NULL`, và thêm 2 bảng `student_link_requests` + `auth_rate_limits`.
  - Khóa đơn điệu theo thứ tự `users` (`uq_users_email`) → `students` (`FOR UPDATE`) bên trong Transaction để triệt tiêu 100% InnoDB gap-lock deadlock khi có nhiều request đăng ký đồng thời cùng email.
  - Bổ sung `record_audit_log_strict()` không nuốt ngoại lệ để mọi lỗi ghi `audit_logs` trong quá trình đăng ký đều kích hoạt `rollBack()`.
  - Vòng đời `pending_verification` (Trường hợp B & C): không cấp JWT, không tự động liên kết `students.user_id`, không tạo dòng `students` trùng, khóa `users.password_hash` bằng khóa ngẫu nhiên 256-bit (hủy mật khẩu của người chưa xác minh), đặt hạn 72 giờ, chặn kích hoạt qua `PATCH /admin/users/:id/role` (`403 PENDING_VERIFICATION_LOCKED`), và tự động giải phóng `users.email` khi yêu cầu hết hạn hoặc bị từ chối trong khi vẫn giữ nguyên lịch sử tại `student_link_requests` & `audit_logs`.
- **Frontend URL-driven Modal & A11y (`AUTH03-A`):**
  - Tách slot `headerActions`, `renderMobileActions`, `modalSlot` trên `StaticLayout`/`StaticHeader` và ghép nối tại `PortalShellPage`.
  - Bảo toàn đầy đủ các query parameter khác, `#hash` và vị trí cuộn trang khi mở/đóng/chuyển tab Modal; mở mới push history (nút Back đóng Modal), chuyển tab dùng `replace: true`; không mở lại Modal khi đã có phiên đăng nhập; đăng xuất từ Workspace đưa về trang chủ sạch `/`.
  - Thực thi Focus Trap (`Tab`/`Shift+Tab`), tự focus ô đầu tiên, trả focus về nút mở sau khi đóng, khóa đóng Modal (`X`, `Escape`, backdrop) trong lúc đang gửi request, timeout `12s` qua `AbortController`, và hiển thị lỗi trực tiếp dưới từng trường nhập.

## 6. Changed Files

- `docs/database/schema.sql`, `docs/database/migrations/20261217_auth03_register_security.sql`: Cập nhật lược đồ 16 bảng và script migration idempotent giữ nguyên 100% dữ liệu hiện có.
- `backend-php/middleware/{auth,audit,rate_limit}.php`, `backend-php/routes/{auth,admin}.php`, `backend-php/{index.php,sync-to-xampp.ps1,config/config.example.php}`, `backend-php/tests/{.htaccess,auth03_backend_test.php}`: API `POST /auth/register`, rate limiting, Argon2id, vòng đời `pending_verification` và bộ kiểm thử tích hợp 35 kịch bản.
- `src/layouts/static/{StaticLayout.tsx,components/StaticHeader.tsx,styles/portal.css}`, `src/pages/{PortalShellPage,LoginPage,AdminWorkspacePage}.tsx`, `src/layouts/WorkspaceLayout.tsx`, `src/app/router.tsx`: Kết nối slot xác thực, bảo toàn nút `Đăng ký tư vấn`, điều hướng sau đăng nhập/đăng xuất.
- `src/features/auth/**`, `src/styles/rbac.css`: `AuthModal`, `RegisterForm`, `LoginForm`, `PortalAuthActions`, `authRedirect`, `authValidation`, timeout `12s` và bộ unit test TypeScript.
- `docs/{api/API-CONTRACT.md,decisions/DECISIONS.md,known-issues/KNOWN-ISSUES.md,tasks/AUTH03-auth-modal-register.md}`: Cập nhật tài liệu API, `ADR-006`, `KI-004..KI-006` và hồ sơ task.

## 7. API & Data Changes

- Thêm `POST /auth/register` (`201 ACTIVE` hoặc `202 PENDING_VERIFICATION`, `400 VALIDATION_ERROR` kèm `details`, `409 EMAIL_ALREADY_EXISTS` / `EMAIL_PENDING_VERIFICATION`, `429 TOO_MANY_ATTEMPTS`, `503 EMAIL_VERIFICATION_REQUIRED` nếu chạy ngoài `localhost` khi chưa bật xác minh email).
- Cập nhật `POST /auth/login` phân biệt `403 ACCOUNT_PENDING_VERIFICATION` với `403 ACCOUNT_DISABLED` và áp dụng rate limit `429`.
- Cập nhật `GET /admin/overview` trả thêm `accountStatus`, `verificationExpiresAt` và `PATCH /admin/users/:id/role` chặn `403 PENDING_VERIFICATION_LOCKED`.

## 8. Testing

- **Database Migration:** Chạy `20261217_auth03_register_security.sql` 2 lần liên tiếp + nạp lại `schema.sql` trên MariaDB 10.4 XAMPP (`exit 0`, giữ nguyên toàn bộ dữ liệu hiện có).
- **Backend PHP & MySQL (`auth03_backend_test.php`):** `php -l` pass toàn bộ 13 file PHP; `35/35` bài kiểm thử tích hợp & bảo mật pass (Argon2id >72 bytes, chuẩn hóa SĐT, rollback khi `record_audit_log_strict` lỗi, Case A/B/C, hết hạn & từ chối giải phóng email, đăng ký đồng thời `curl_multi` trả `[201, 409]`, rate limit `429`, khóa kích hoạt Admin `403`, hồi quy `AUTH01` & `AUTH02`).
- **Frontend Unit & Build:** Chạy thực thi `verifyRbacMatrix()` + `verifyAuthRedirectAndValidation()` trên Node 24 (`exit 0`); `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build` đều pass (`exit 0`).
- **Browser E2E (Desktop & Mobile):** Kiểm tra thực tế mở/đóng Modal, chuyển tab Login/Register, giữ vị trí cuộn & query/hash, Back/Refresh không lưu mật khẩu, Focus Trap, bảo toàn nút `Đăng ký tư vấn`, đăng nhập/đăng xuất và điều hướng 4 vai trò + `/403`.

## 9. Known Issues

- Xem `KI-004` (UI & API Giáo vụ phê duyệt liên kết hồ sơ học viên tách sang `AUTH04`), `KI-005` (bật SMTP/OTP xác minh email trước khi mở đăng ký trên Production) và `KI-006` (giao diện chỉnh sửa Profile ở Chặng 2) trong `docs/known-issues/KNOWN-ISSUES.md`.

## 10. Handover

- Nếu database XAMPP đã được tạo từ bản `AUTH01`, nạp file migration chuẩn UTF-8 bằng `mysql.exe --default-character-set=utf8mb4 -u root -e "SOURCE docs/database/migrations/20261217_auth03_register_security.sql"` (hoặc Import trực tiếp trong phpMyAdmin, tránh dùng pipe `Get-Content | mysql.exe` trên Windows PowerShell 5.1 dễ làm hỏng dấu tiếng Việt) và chạy `.\backend-php\sync-to-xampp.ps1` để cập nhật API trước khi kiểm thử trên trình duyệt.
