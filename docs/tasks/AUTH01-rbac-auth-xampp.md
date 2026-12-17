# Task Information

- **Task ID:** `AUTH01`
- **Task Name:** Hệ thống xác thực & phân quyền 4 vai trò (`admin` > `staff` > `teacher` > `student`) + Backend PHP REST API nối MySQL XAMPP
- **Assignee:** Nhóm phát triển IFBBPRO
- **Branch:** `develop`
- **Worktree:** Không dùng
- **Status:** In Review
- **Last Updated:** `2026-12-17`

## 1. Objective

Xây dựng nền tảng xác thực và phân quyền 4 vai trò chuẩn nghiệp vụ Trung tâm Ngoại ngữ trên cả **Frontend React** lẫn **Backend PHP 8.2 + MySQL XAMPP** làm tiền đề cho toàn bộ các module nghiệp vụ tiếp theo:

- **`admin` (Cấp 4):** Quản trị hệ thống, quản lý tài khoản & phân quyền, phê duyệt hoàn tiền, giám sát toàn bộ lớp học, giáo viên, học viên, lịch học.
- **`staff` — Giáo vụ (Cấp 3):** Quản lý hồ sơ học viên, mở lớp, phân công giáo viên, xếp lịch học, thu học phí, lập đề nghị hoàn tiền chuyển Admin duyệt (tách biệt maker vs checker).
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

- **Backend PHP 8.2 thuần (không cần Composer):** ký và xác thực Bearer JWT HS256 bằng `hash_hmac('sha256')`, kiểm tra mật khẩu bằng `password_verify()` (bcrypt), kiểm tra `require_roles()` và đối chiếu quyền sở hữu lớp (`assert_teacher_owns_class`, `assert_student_enrolled_class`) trực tiếp trên MySQL ở mọi endpoint.
- **Frontend React RBAC:** `AuthProvider` hydrate phiên qua `GET /auth/me`, `ProtectedRoute` chặn chưa đăng nhập (`-> /login`) và sai vai trò (`-> /403`), `httpClient.ts` tự gắn `Authorization: Bearer <token>` thông qua provider đăng ký từ `auth` để không phá vỡ quy tắc phụ thuộc của `shared/`.

## 6. Changed Files

- `docs/database/schema.sql`: Chuẩn hóa 4 role, bổ sung bảng `refund_requests`, cột `checkin_open`, `marked_by_role`, `checked_in_at` và seed 6 tài khoản dev (mật khẩu mẫu `Ifbbpro@2026`).
- `backend-php/*`: Toàn bộ REST API `/auth/*`, `/admin/*`, `/staff/*`, `/teacher/*`, `/student/*`.
- `src/features/auth/*`: Toàn bộ module xác thực và phân quyền RBAC.
- `src/pages/*`, `src/layouts/WorkspaceLayout.tsx`, `src/styles/rbac.css`, `src/app/router.tsx`: 4 không gian làm việc theo vai trò, trang `/login` và `/403` (giữ nghiêm chuẩn `0px`, `box-shadow: none`).

## 7. API & Data Changes

- Cập nhật `docs/api/API-CONTRACT.md` với danh sách endpoint xác thực và phân quyền 4 vai trò.
- Bổ sung `ADR-005` trong `docs/decisions/DECISIONS.md`.

## 8. Testing

- Đã chạy `php -l` toàn bộ 10 file PHP, import `docs/database/schema.sql` trực tiếp vào MySQL XAMPP, chạy API thực tế kiểm thử đủ 4 vai trò (gồm test `403` khi Giáo vụ duyệt hoàn tiền, Giáo viên A trỏ sang lớp Giáo viên B, Học viên vào `/admin` & `/teacher` và Học viên tự check-in lớp mình vs lớp người khác).
- Đã chạy `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build` và kiểm tra trực quan trình duyệt.

## 9. Known Issues

- Mật khẩu seed `Ifbbpro@2026` và `jwt_secret` mặc định trong `backend-php/config/config.example.php` chỉ dùng cho môi trường dev cục bộ XAMPP; cần đổi qua `backend-php/config/config.php` hoặc biến môi trường khi triển khai thật.

## 10. Handover

- Chạy `.\backend-php\sync-to-xampp.ps1` để đồng bộ API vào `xampp/htdocs/ifbbpro-api`, bật Apache + MySQL trên XAMPP và nạp `docs/database/schema.sql` qua phpMyAdmin trước khi đăng nhập.
