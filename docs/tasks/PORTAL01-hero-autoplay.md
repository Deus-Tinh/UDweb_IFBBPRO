# PORTAL01 — Banner tự động trên trang chủ

- **Phụ trách** Trần Đình Tình
- **Nhánh** `fix/PORTAL01-hero-autoplay` từ develop `712f2ca`, checkout chính
- **Trạng thái** In Review, 30/12/2026

## Mục tiêu và phạm vi

Bỏ dãy chỉ báo, cặp nút chuyển slide và đường phân cách dưới hai liên kết chính. Chỉ sửa banner trang chủ. Hai commit cũ `5e65c98` và `4468d89` thuộc nhánh PORTAL01 cục bộ. Giữ nguyên stash `wip-PORTAL01-hero` và các trang công khai khác.

## Triển khai

- `src/layouts/static/sections/HeroAndPromoSection.tsx` dùng ba mục HERO_SLIDES, chuyển tự động mỗi 5 giây kể cả khi rê chuột. Tạm dừng khi liên kết nhận focus, bỏ các slide ẩn khỏi thứ tự Tab.
- `src/layouts/static/styles/portal.css` giữ chiều cao theo slide cao nhất. Nhãn, tiêu đề, mô tả và hai liên kết lần lượt xuất hiện cách nhau 100 ms. Tắt hiệu ứng khi người dùng chọn giảm chuyển động.
- Không đổi API, DB, menu hay liên kết đăng ký.

## Kiểm thử và bàn giao

Chrome ở 390 px và 1440 px chạy đủ CS-01 → LAB-04 → PROMO → CS-01. Cả ba ảnh tải được, không có nút chuyển slide, chiều cao giữ nguyên và không tràn ngang. Typecheck, lint, format:check và build đạt. Cảnh báo dung lượng chunk đã có ở KI-012. Chờ review trước khi tích hợp.
