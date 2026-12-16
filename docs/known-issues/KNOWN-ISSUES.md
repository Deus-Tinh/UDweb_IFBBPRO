# Danh sách vấn đề tồn đọng (Known Issues)

Ghi nhận các lỗi, hạn chế hoặc hạng mục kỹ thuật còn chờ nhóm thống nhất.

## Các hạng mục mở ở giai đoạn khung dự án

| ID     | Hạng mục                  | Mô tả                                                                                          | Hướng xử lý dự kiến                                                                                                                 |
| ------ | ------------------------- | ---------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| KI-001 | Thư viện UI / Styling     | Hiện bộ khung chỉ dùng CSS thuần trong `src/styles/global.css` để tránh overengineering.       | Nhóm thống nhất có dùng Tailwind CSS / Ant Design / MUI hay CSS Modules trước khi dựng UI nghiệp vụ và ghi nhận vào `DECISIONS.md`. |
| KI-002 | Cơ chế Auth & Backend API | Chưa có đặc tả endpoint cụ thể và cơ chế xác thực (JWT header hay HttpOnly cookie) từ Backend. | Cập nhật `docs/api/API-CONTRACT.md` và `src/shared/services/httpClient.ts` khi Backend chốt contract.                               |
| KI-003 | Unit & Component Testing  | Chưa cài đặt test runner (ví dụ Vitest + React Testing Library) ở giai đoạn khung tối thiểu.   | Cài đặt khi nhóm bắt đầu triển khai các feature đầu tiên để viết test trong `src/features/<name>/tests/`.                           |
