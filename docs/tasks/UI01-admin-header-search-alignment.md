# Task Information

- **Task ID:** `UI01`
- **Task Name:** Căn đều thanh topbar và bộ lọc tìm kiếm trang Admin
- **Assignee:** Trần Đình Tình
- **Branch:** `fix/UI01-admin-header-search-alignment`
- **Worktree:** Không dùng
- **Status:** In Review
- **Last Updated:** 2026-12-25

## 1. Objective

Khắc phục 3 lỗi căn chỉnh giao diện trên cổng Admin (`/admin?section=users`) và dùng chung `RolePortalShell`:

- Các nút trên thanh topbar (`Admin/Giáo vụ/Giáo viên/Học viên`, ô user, **Cổng thông tin**, **Đăng xuất**) lệch chiều cao và bị chồng chữ ở độ rộng màn hình laptop.
- Chữ viết tắt trên avatar bị hiển thị `I(` do hàm `getInitials()` tách vào cụm `(Admin)`.
- Ô tìm kiếm `<input type="search">` ở bảng phân quyền tài khoản thiếu class style nên thấp hơn ô lọc vai trò và cắt mất placeholder.

## 2. Scope

- Trong phạm vi: `src/layouts/RolePortalShell.tsx`, `src/styles/role-portal.css`, `src/pages/AdminWorkspacePage.tsx`.
- Ngoài phạm vi: không thay đổi API, schema database hay logic phân quyền backend.

## 3. Dependencies

- `ADMIN01` (`RolePortalShell` cho `/admin` và tab `Phân quyền tài khoản`).

## 4. Planned Files

- `src/layouts/RolePortalShell.tsx`
- `src/styles/role-portal.css`
- `src/pages/AdminWorkspacePage.tsx`
- `docs/tasks/UI01-admin-header-search-alignment.md`

## 5. Implementation

- `src/layouts/RolePortalShell.tsx`:
  - Làm sạch chuỗi tên trong `getInitials()` bằng cách loại bỏ phần nằm trong ngoặc `(...)` và ký tự không phải chữ/số trước khi tách chữ cái viết tắt (`Quản trị viên IFBBPRO (Admin)` → `VI`).
  - Thêm `title` đầy đủ cho `.rp-topbar__title` và `.rp-user-btn` khi tên bị rút gọn bằng `ellipsis`.
- `src/styles/role-portal.css`:
  - Khóa toàn bộ control trên topbar (`.rp-switcher__link`, `.rp-user-btn`, `.rp-topbar .rp-btn--sm`) ở cùng `height: 36px`, `white-space: nowrap`, `flex-shrink: 0`.
  - Thu gọn avatar trong topbar xuống `26px × 26px`, giới hạn `max-width: 118px` cho tên user trên topbar, giữ 1 hàng thẳng trên màn rộng (`> 1240px`) và tự động wrap 2 hàng gọn gàng tại `@media (max-width: 1240px)`.
  - Bổ sung `.rp-toolbar`, `.rp-search-input` (`280px × 38px`), `.rp-select-toolbar` (`180px × 38px`).
  - Chuẩn hóa `.rp-select-inline` và `.rp-row-actions .rp-btn--sm` cùng `height: 34px` để dropdown và nút hành động trong bảng thẳng hàng.
- `src/pages/AdminWorkspacePage.tsx`:
  - Tách tiêu đề + thanh `.rp-toolbar` thành hàng thẳng rõ ràng ngay trên bảng `Quản lý phân quyền tài khoản`.
  - Áp dụng `.rp-search-input` và `.rp-select-toolbar` cho ô tìm kiếm và lọc vai trò, kèm `aria-label`.

## 6. Changed Files

- `src/layouts/RolePortalShell.tsx`: sửa `getInitials()` và thêm tooltip `title`.
- `src/styles/role-portal.css`: đồng bộ chiều cao topbar, responsive wrap, thêm toolbar/search/select classes.
- `src/pages/AdminWorkspacePage.tsx`: dùng `.rp-toolbar`, `.rp-search-input`, `.rp-select-toolbar`.
- `docs/tasks/UI01-admin-header-search-alignment.md`: tài liệu task.

## 7. API & Data Changes

- Không có.

## 8. Testing

- `npm run typecheck` — Pass (exit 0)
- `npm run lint` — Pass (exit 0)
- `npm run format:check` — Pass (exit 0)
- `npm run build` — Pass (exit 0)
- Đã kiểm tra thực tế trên trình duyệt bởi người phụ trách (`npm run dev:all`, `/admin?section=users`).

## 9. Known Issues

- Không có.

## 10. Handover

- Đã xác nhận giao diện ổn và sẵn sàng merge vào `develop`.
