# Task Information

- **Task ID:** `AUTH02`
- **Task Name:** Chặn thu học phí vượt công nợ (`BUG-01`) & tách biệt hoàn toàn Maker-Checker hoàn tiền (`BUG-02`)
- **Assignee:** Nhóm phát triển IFBBPRO
- **Branch:** `fix/AUTH02-tuition-refund-validation` → `develop`
- **Worktree:** Không dùng
- **Status:** In Review
- **Last Updated:** `2026-12-17`

## 1. Objective

Khắc phục triệt để 2 lỗi mức độ **High** phát hiện trên nhánh `develop`:

- **BUG-01 (Thu học phí vượt công nợ & ghi sai nhật ký):** Chặn giao dịch khi số tiền thu vượt quá công nợ còn lại (`HTTP 400 PAYMENT_EXCEEDS_BALANCE`), đảm bảo số tiền tăng trong MySQL khớp tuyệt đối với `audit_logs`, đồng thời bỏ hardcode `500.000đ` trên Frontend để nhập đúng số tiền theo công nợ thực tế.
- **BUG-02 (Admin tự lập và tự duyệt yêu cầu hoàn tiền):** Thực thi nghiêm nguyên tắc **Maker-Checker** — chỉ `staff` (Giáo vụ) được phép lập yêu cầu hoàn tiền (`POST /staff/refunds`), `admin` chỉ phê duyệt/từ chối và bị chặn cứng `HTTP 403 SELF_APPROVAL_FORBIDDEN` nếu `requested_by_user_id === user.id`.

## 2. Scope

- **Trong phạm vi:** `backend-php/routes/{staff,admin}.php`, `src/features/auth/{types/auth.types.ts,utils/permissions.ts,tests/permissions.check.ts}`, `src/pages/{StaffWorkspacePage,AdminWorkspacePage}.tsx`, `src/styles/rbac.css`, `docs/{api/API-CONTRACT.md,decisions/DECISIONS.md,tasks/AUTH02-tuition-refund-validation.md}`.
- **Ngoài phạm vi:** Không merge vào `main`; giữ nguyên quyền truy cập của Admin vào các chức năng vận hành khác của Giáo vụ (`GET /staff/overview`, tạo học viên, mở lớp, xếp lịch, thu học phí).

## 3. Dependencies

- `AUTH01` (RBAC 4 vai trò + Backend PHP 8.2 + MySQL XAMPP `ifbbpro_center`).

## 4. Planned Files

- `backend-php/routes/staff.php`
- `backend-php/routes/admin.php`
- `src/features/auth/types/auth.types.ts`
- `src/features/auth/utils/permissions.ts`
- `src/features/auth/tests/permissions.check.ts`
- `src/pages/StaffWorkspacePage.tsx`
- `src/pages/AdminWorkspacePage.tsx`
- `src/styles/rbac.css`
- `docs/api/API-CONTRACT.md`, `docs/decisions/DECISIONS.md`, `docs/tasks/AUTH02-tuition-refund-validation.md`

## 5. Implementation

- **BUG-01:**
  - Backend (`staff.php`): Kiểm tra số nguyên dương cho `amount`, khóa bản ghi `SELECT ... FOR UPDATE` trong transaction, tính `$remaining = amount_due - amount_paid`, từ chối `400 PAYMENT_EXCEEDS_BALANCE` nếu `$addAmount > $remaining` (rollback, không đổi dữ liệu, không ghi log sai), cập nhật `$newPaid = amount_paid + $addAmount` và ghi `audit_logs` khớp chính xác số tiền thực thu + công nợ còn lại.
  - Frontend (`StaffWorkspacePage.tsx`): Bỏ hardcode `500000`, thêm cột **Còn nợ**, ô nhập số tiền thu giới hạn `1..remaining` (mặc định điền sẵn số tiền còn nợ), kiểm tra hợp lệ trước khi gửi và vô hiệu hóa ô nhập + nút thu (`collectingInvoiceId`) trong lúc giao dịch đang xử lý.
- **BUG-02:**
  - Backend (`staff.php`, `admin.php`): Giới hạn `POST /staff/refunds` chỉ cho `['staff']` (`Admin` gọi trả `403 FORBIDDEN`). Tại `POST /admin/refunds/:id/decision`, lấy thêm `requested_by_user_id` trong `SELECT ... FOR UPDATE` và trả `403 SELF_APPROVAL_FORBIDDEN` nếu trùng `user.id`.
  - Frontend (`permissions.ts`, `StaffWorkspacePage.tsx`, `AdminWorkspacePage.tsx`): Gỡ quyền `'refunds:request'` khỏi `ROLE_PERMISSIONS.admin`, ẩn form lập hoàn tiền khi đăng nhập Admin (thay bằng thẻ giải thích Maker-Checker) và khóa nút duyệt trên `AdminWorkspacePage` nếu phát hiện phiếu cũ tự tạo.

## 6. Changed Files

- `backend-php/routes/staff.php`: Kiểm tra công nợ `PAYMENT_EXCEEDS_BALANCE` & khóa `POST /staff/refunds` chỉ cho `staff`.
- `backend-php/routes/admin.php`: Bổ sung `requested_by_user_id` và chặn `SELF_APPROVAL_FORBIDDEN` (`403`).
- `src/features/auth/{types/auth.types.ts,utils/permissions.ts,tests/permissions.check.ts}`: Đồng bộ quyền `refunds:request` chỉ thuộc `staff` và bổ sung assertion kiểm tra.
- `src/pages/{StaffWorkspacePage,AdminWorkspacePage}.tsx`, `src/styles/rbac.css`: Giao diện nhập số tiền thu theo công nợ, cột **Còn nợ**, khóa nút khi đang xử lý và ẩn form lập hoàn tiền đối với Admin.
- `docs/{api/API-CONTRACT.md,decisions/DECISIONS.md,tasks/AUTH02-tuition-refund-validation.md}`: Cập nhật đặc tả API và ADR.

## 7. API & Data Changes

- `POST /staff/invoices/:id/collect`: Trả thêm `collectedAmount`, `remainingBalance`; trả `400 PAYMENT_EXCEEDS_BALANCE` khi `amount > amount_due - amount_paid`.
- `POST /staff/refunds`: Đổi vai trò được phép từ `staff, admin` → chỉ `staff` (`403` với `admin`).
- `POST /admin/refunds/:id/decision`: Trả `403 SELF_APPROVAL_FORBIDDEN` nếu `requested_by_user_id === user.id`.

## 8. Testing

- Áp dụng TDD (`RED` → `GREEN`): Viết bộ test tự động tái hiện đúng 6 điểm fail trên `2d4f2e7`, sau khi sửa đạt **`11/11` pass** (gồm test 2 luồng đồng thời `ThreadPoolExecutor` cùng thu hết 425.000đ → đúng `[200, 400]` và đúng 1 dòng `audit_logs`) + **`40/40` pass** bộ kiểm thử hồi quy MySQL & RBAC.
- Frontend checks: `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build` đều exit code `0`.

## 9. Known Issues

- Không còn tồn đọng trên luồng thu học phí và hoàn tiền.

## 10. Handover

- Nhánh `fix/AUTH02-tuition-refund-validation` chỉ merge vào `develop` sau khi review; **không merge vào `main`** cho tới khi có yêu cầu chốt release của nhóm.
