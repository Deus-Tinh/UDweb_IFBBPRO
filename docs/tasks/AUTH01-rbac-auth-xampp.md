# Task Information

- **Task ID:** `AUTH01`
- **Task Name:** Hệ thống xác thực & phân quyền 4 vai trò (`admin` > `staff` > `teacher` > `student`) + Backend PHP REST API nối MySQL XAMPP
- **Assignee:** Nhóm phát triển IFBBPRO
- **Branch:** `feat/AUTH01-login-password-toggle` → `develop`
- **Worktree:** Không dùng
- **Status:** In Review
- **Last Updated:** `2026-12-17`

## 1. Objective

Xây dựng nền tảng xác thực và phân quyền 4 vai trò chuẩn nghiệp vụ Trung tâm Ngoại ngữ trên cả **Frontend React** lẫn **Backend PHP 8.2 + MySQL XAMPP** làm tiền đề cho toàn bộ các module nghiệp vụ tiếp theo:

- **`admin` (Cấp 4 — Duy nhất 1 tài khoản):** Toàn quyền hệ thống trên cả 4 khu vực (`/admin`, `/staff`, `/teacher`, `/student`): quản trị & phân quyền (`staff`, `teacher`, `student`), phê duyệt hoàn tiền, xem & chỉnh sửa tất cả lớp/lịch/điểm danh/điểm số, xem & điểm danh hộ mọi học viên, và giám sát `Nhật ký hoạt động (audit_logs)`. Tài khoản Admin duy nhất bị khóa cứng không cho hạ quyền hay phong thêm Admin thứ 2.
- **`staff` — Giáo vụ (Cấp 3):** Quản lý hồ sơ học viên, mở lớp, phân công giáo viên, xếp lịch học, thu học phí, lập đề nghị hoàn tiền chuyển Admin duyệt (tách biệt maker vs checker). Có thêm quyền **chỉ xem (read-only)** tại `/teacher` để theo dõi lịch dạy, điểm danh và bảng điểm tất cả các lớp; chặn `HTTP 403` mọi thao tác ghi tại `/teacher/*`, cũng như `/admin` và `/student`.
- **`teacher` — Giáo viên (Cấp 2):** Chỉ truy cập đúng lớp được phân công (`teacher_id = me`), chặn tuyệt đối `HTTP 403` khi trỏ sang lớp khác hoặc quyền khác; quản lý lịch buổi dạy, bật/tắt cổng check-in & chấm điểm danh, nhập điểm.
- **`student` — Học viên (Cấp 1):** Chỉ truy cập lớp mình đã ghi danh; xem lịch học, xem & tự bấm điểm danh (check-in) khi buổi học mở cổng, xem điểm số và học phí.

## 2. Scope

- **Trong phạm vi:** `docs/database/schema.sql`, `backend-php/`, `src/features/auth/`, `src/shared/services/httpClient.ts`, `src/layouts/WorkspaceLayout.tsx`, `src/pages/{LoginPage,ForbiddenPage,AdminWorkspacePage,StaffWorkspacePage,TeacherWorkspacePage,StudentWorkspacePage}.tsx`, `src/app/{router,providers/AppProviders}.tsx`, `src/styles/rbac.css`, tài liệu kiến trúc & API.
- **Ngoài phạm vi:** Không trộn logic động vào `src/layouts/static/` (chỉ nối nút `Đăng nhập` tới `/login`).

## 3. Dependencies

- XAMPP (Apache + MySQL/MariaDB + PHP 8.2) chạy cục bộ với database `ifbbpro_center`.

## 4. Planned Files

- `docs/database/schema.sql`
- `backend-php/{index.php,.htaccess,sync-to-xampp.ps1,config/*,middleware/*,routes/*}`
- `src/features/auth/{types,utils,services,hooks,components,tests,index.ts}`
- `src/layouts/WorkspaceLayout.tsx`, `src/styles/rbac.css`
- `src/pages/{LoginPage,ForbiddenPage,AdminWorkspacePage,StaffWorkspacePage,TeacherWorkspacePage,StudentWorkspacePage}.tsx`

## 5. Implementation

- **Backend PHP 8.2 thuần (không cần Composer):** ký và xác thực Bearer JWT HS256 bằng `hash_hmac('sha256')`, kiểm tra mật khẩu bằng `password_verify()` (bcrypt), kiểm tra `require_roles()`, đối chiếu phạm vi lớp (`assert_can_view_teacher_class`, `assert_can_write_teacher_class`, `assert_student_enrolled_class`), khóa cứng tài khoản Admin duy nhất (`ADMIN_ROLE_LOCKED` / `ADMIN_ACCOUNT_LOCKED`) và tự động ghi lịch sử thay đổi vào bảng `audit_logs` qua `middleware/audit.php`.
- **Frontend React RBAC:** `AuthProvider` hydrate phiên qua `GET /auth/me`, `ProtectedRoute` chặn chưa đăng nhập (`-> /login`) và sai vai trò (`-> /403`), `WorkspaceLayout` chỉ hiển thị menu đúng phạm vi vai trò, `httpClient.ts` tự gắn `Authorization: Bearer <token>` thông qua provider đăng ký từ `auth` để không phá vỡ quy tắc phụ thuộc của `shared/`.

## 6. Changed Files

- `docs/database/schema.sql`: Chuẩn hóa 4 role (14 bảng, thêm `refund_requests` và `audit_logs`), cột `checkin_open`, `marked_by_role`, `checked_in_at`, 1 tài khoản Admin duy nhất (`admin123@gmail.com`, chỉ lưu bcrypt hash) cùng 5 tài khoản dev mẫu (`staff`, `teacher`, `student`).
- `backend-php/*`: Toàn bộ REST API `/auth/*`, `/admin/*`, `/staff/*`, `/teacher/*`, `/student/*` và middleware `audit.php`.
- `src/features/auth/*`: Toàn bộ module xác thực và phân quyền RBAC (`ASSIGNABLE_ROLES`, `AuditLogRow`, kiểm tra phân quyền, nút con mắt ẩn/hiện mật khẩu tại `LoginForm.tsx`).
- `src/pages/*`, `src/layouts/WorkspaceLayout.tsx`, `src/styles/rbac.css`, `src/app/router.tsx`: 4 không gian làm việc theo vai trò (kèm tab `Nhật ký hoạt động` cho Admin, chế độ chỉ xem `/teacher` cho Giáo vụ, bộ chọn học viên cho Admin tại `/student`), trang `/login` sạch (không lộ tài khoản mẫu, có nút bật/tắt xem mật khẩu & tắt icon trùng trên Edge) và `/403` (giữ nghiêm chuẩn `0px`, `box-shadow: none`).

## 7. API & Data Changes

- Cập nhật `docs/api/API-CONTRACT.md` với danh sách endpoint xác thực và phân quyền 4 vai trò (bao gồm `auditLogs`, khóa Admin duy nhất, `staff` chỉ xem `/teacher`, `admin` toàn quyền 4 khu vực).
- Bổ sung & cập nhật `ADR-005` trong `docs/decisions/DECISIONS.md`.

## 8. Testing

- Đã chạy `php -l` toàn bộ 11 file PHP và kiểm thử toàn diện MySQL XAMPP (`40/40` pass): nạp lại `docs/database/schema.sql` 2 lần liên tiếp (idempotent), xác nhận đủ 14 bảng chuẩn `utf8mb4_unicode_ci`, `>= 15` khóa ngoại, duy nhất 1 Admin (`admin123@gmail.com`), CRUD 4 vai trò, chặn học viên tự ghi đè điểm danh GV/Admin (`409`), khóa giao dịch `FOR UPDATE` cho thu học phí/hoàn tiền, kiểm tra hợp lệ `scheduleId`/điểm `0..10`/ngày `YYYY-MM-DD`, và lưu vết `audit_logs`.
- Đã chạy Code Review độc lập và khắc phục toàn bộ 3 lỗi Critical cùng các mục Important trước khi merge vào `develop`.
- Đã chạy `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build` (tất cả exit code `0`).

## 9. Known Issues

- `jwt_secret` mặc định trong `backend-php/config/config.example.php` chỉ dùng cho môi trường dev cục bộ XAMPP; cần cấu hình secret riêng qua `backend-php/config/config.php` hoặc biến môi trường khi triển khai thật.

## 10. Handover

- Chạy `.\backend-php\sync-to-xampp.ps1` để đồng bộ API vào `xampp/htdocs/ifbbpro-api`, bật Apache + MySQL trên XAMPP và nạp `docs/database/schema.sql` qua phpMyAdmin trước khi đăng nhập.
