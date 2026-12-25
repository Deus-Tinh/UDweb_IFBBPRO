# BRAND01 — Logo Trung tâm Ngoại ngữ IFBBPRO

- **Mã việc** `BRAND01`
- **Phụ trách** Trần Đình Tình, có Codex hỗ trợ
- **Nhánh** `feat/brand01-ifbbpro-logo-refresh`, đã cập nhật theo `origin/develop` tại `0b55a06`
- **Worktree** `ifbbpro-brand01/UDweb_IFBBPRO`
- **Trạng thái** In Review
- **Cập nhật** 2026-12-24

## 1. Mục tiêu

Dùng mẫu 01 đã chọn, với chim én xanh cam bay lên từ trang sách, chữ IFBBPRO và dòng “TRUNG TÂM NGOẠI NGỮ”. Nhận diện được trung tâm trên trang, trên tab và khi chia sẻ liên kết.

## 2. Phạm vi

Thay ô “IF” ở đầu trang, chân trang và thanh điều hướng. Thêm biểu tượng cho trình duyệt, điện thoại và ảnh xem trước liên kết. Giữ nguyên menu, banner và chức năng tài khoản.

## 3. Phụ thuộc

Dùng tên thương hiệu hiện có và tài nguyên tĩnh trong `public/`. Cả hai phiên bản đều có thanh bên cho các cổng theo vai trò.

## 4. Tệp dự kiến

Các tệp nhận diện trong `public/`, các layout có logo và CSS liên quan, `index.html`, `vite.config.ts` và `.env.example`.

## 5. Triển khai

- Dùng chung một logo SVG cho đầu và chân trang. Biến thể `#inverse` dùng chữ trắng trên nền tối. Cả hai ảnh có tên thay thế và liên kết về trang chủ.
- Biểu tượng nhỏ chỉ giữ chim và sách. URL SVG có tham số phiên bản để trình duyệt tải lại. Tệp ICO chứa các cỡ 16, 32 và 48 px.
- Khai báo Open Graph và Twitter Card trong HTML ban đầu. Khi có `VITE_SITE_URL`, Vite lấy phần giao thức, tên miền và cổng để tạo URL ảnh đầy đủ. Khi để trống, ảnh dùng đường dẫn từ gốc trang.

## 6. Tệp đã thay đổi

- `public/images/ifbbpro-logo.svg` chứa logo đầy đủ. `public/favicon.svg`, `public/favicon.ico`, `public/images/ifbbpro-icon-32.png` và `public/apple-touch-icon.png` cung cấp biểu tượng nhỏ.
- `public/images/ifbbpro-share.png` chứa ảnh chia sẻ 1200 × 630 px.
- `index.html` khai báo biểu tượng và ảnh chia sẻ. `vite.config.ts` và `.env.example` hỗ trợ cấu hình địa chỉ công khai.
- `src/layouts/static/components/StaticHeader.tsx`, `src/layouts/static/components/StaticFooter.tsx` và `src/layouts/static/styles/portal.css` hiển thị logo theo kích thước màn hình.
- `src/layouts/WorkspaceLayout.tsx` và `src/styles/rbac.css` thay ô chữ trong khu quản lý.
- `src/layouts/RolePortalShell.tsx` và `src/styles/role-portal.css` áp dụng cùng biểu tượng cho các cổng theo vai trò.

## 7. API và dữ liệu

Giữ nguyên API, dữ liệu, quyền truy cập và các gói phụ thuộc của dự án.

## 8. Kiểm tra

- `npm run typecheck`, `npm run lint`, `npm run format:check` và `npm run build` đều trả mã 0 trên BRAND01 và PORTAL01. Vite có cảnh báo kích thước gói JavaScript trên 500 kB.
- Trên PORTAL01 ở cổng 5173, kiểm tra logo và chiều rộng trang tại 320, 390, 774 và 1280 px. Ảnh đầu và chân trang tải được, không tràn ngang. Sau khi tải lại tab, trình duyệt nhận SVG và ICO với HTTP 200.
- Kiểm tra HTML trả về cho trang chủ, trang giới thiệu và trang chi tiết khóa học. Sáu tệp hình trả HTTP 200 và khớp nội dung nguồn. Đã đối chiếu kích thước các ảnh PNG và ba cỡ trong ICO.
- Build thử với tên miền kiểm thử có dấu gạch chéo cuối. Cả hai thẻ ảnh chia sẻ đều có URL tuyệt đối đúng.

## 9. Giới hạn kiểm tra

Chưa xác minh thẻ xem trước trên ứng dụng bên ngoài vì trang đang chạy tại `localhost`. Chưa kiểm thử các màn hình yêu cầu đăng nhập theo từng vai trò.

## 10. Bàn giao

Đặt `VITE_SITE_URL` theo địa chỉ công khai của website trước khi build để ứng dụng chia sẻ truy cập được ảnh. Bản PORTAL01 đã được cập nhật cục bộ để xem trực tiếp. Nhánh BRAND01 giữ riêng phần thay đổi dựa trên `develop` để review. Chưa push, mở PR hay merge.
