# Danh sách vấn đề tồn đọng (Known Issues)

Ghi nhận các lỗi, hạn chế hoặc hạng mục kỹ thuật còn chờ nhóm thống nhất.

## Các hạng mục mở cần theo dõi

| ID     | Hạng mục                      | Mô tả                                                                                                                                         | Hướng xử lý dự kiến                                                                                                                       |
| ------ | ----------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| KI-001 | Thư viện UI / Styling         | Hiện dự án dùng CSS thuần (`global.css`, `rbac.css`, `portal.css`) theo chuẩn `0px` không đổ bóng (`ADR-004`).                                | Nhóm thống nhất có giữ CSS thuần hay bổ sung thư viện UI trước khi dựng hàng loạt màn hình Bước 02–04 và cập nhật `DECISIONS.md`.         |
| KI-002 | Hợp đồng API cho 10 feature   | Cơ chế Auth (Bearer JWT HS256) và API workspace nền đã chốt ở `ADR-005`, nhưng 4 endpoint cổng công khai và 10 feature nghiệp vụ chưa đầy đủ. | Bổ sung endpoint vào `docs/api/API-CONTRACT.md` và `backend-php/routes/` theo từng bước của `LỘ TRÌNH`.                                   |
| KI-003 | Unit & Component Testing (FE) | Chưa cài đặt test runner (ví dụ Vitest + React Testing Library); `permissions.check.ts` hiện chỉ là hàm kiểm tra thủ công.                    | Thống nhất cài `vitest` khi bắt đầu Bước 02 và bổ sung lệnh `npm test` vào `.github/workflows/ci.yml`.                                    |
| KI-004 | Tách `workspaceService.ts`    | Các hàm gọi API học viên, lớp, lịch, học phí, điểm danh, điểm số hiện đang nằm chung trong `src/features/auth/services/workspaceService.ts`.  | Tách dần về `src/features/<domain>/services/` khi từng thành viên triển khai module tương ứng để tránh phình to `auth` và tránh conflict. |
| KI-005 | Script kiểm thử hồi quy BE    | Các bài kiểm thử hồi quy MySQL/RBAC (`40/40`, `11/11` trong `AUTH01`/`AUTH02`) chưa được lưu thành script trong repository.                   | Đưa bộ test API/DB tự động vào thư mục `backend-php/tests/` để mọi thành viên chạy lại trước mỗi PR.                                      |
