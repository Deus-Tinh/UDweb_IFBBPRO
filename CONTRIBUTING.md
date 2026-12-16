# Hướng dẫn đóng góp (CONTRIBUTING)

Tài liệu quy định quy trình Git, tiêu chuẩn tạo Pull Request và cách tránh xung đột code trong dự án **UDweb_IFBBPRO**.

## 1. Chiến lược nhánh

- **`main`**: Nhánh ổn định, luôn chạy được và đã qua review. Không commit trực tiếp.
- **`develop`**: Nhánh tích hợp chính để team phát triển hằng ngày.
- **Nhánh task**: Luôn tạo mới từ `develop` mới nhất:
  - `feat/<task-id>-<feature-name>` — Tính năng mới
  - `fix/<task-id>-<bug-name>` — Sửa lỗi
  - `docs/<task-id>-<document-name>` — Tài liệu
  - `refactor/<task-id>-<module-name>` — Tái cấu trúc code
  - `chore/<task-id>-<task-name>` — Cấu hình, hạ tầng, bảo trì

```bash
git checkout develop
git pull origin develop
git checkout -b feat/HS01-create-student
```

Chỉ dùng `git worktree` khi bạn cần làm song song nhiều nhánh cùng lúc mà không muốn chuyển đổi trạng thái thư mục hiện tại.

## 2. Quy trình trước khi code

1. Đọc `AGENTS.md` và `docs/architecture/DIRECTORY-MAP.md`.
2. Kiểm tra bảng phân công chung của nhóm (Google Sheets / Jira) để xác nhận task đã có người phụ trách chưa.
3. Tạo file theo dõi task tại `docs/tasks/<TASK-ID>-<task-name>.md` dựa trên `docs/tasks/TASK-TEMPLATE.md`.
4. Kiểm tra các PR đang mở để tránh sửa chồng chéo các file dùng chung (`src/app/router.tsx`, `src/shared/*`, `package.json`).

## 3. Tiêu chuẩn commit & Pull Request

- Commit ngắn gọn, rõ mục đích theo kiểu Conventional Commits (`feat:`, `fix:`, `docs:`, `refactor:`, `chore:`).
- Mọi PR chức năng bắt buộc:
  - Target vào nhánh `develop` (chỉ merge `develop` → `main` khi chốt mốc phát hành/báo cáo).
  - Điền đầy đủ mẫu `.github/pull_request_template.md`.
  - Đính kèm file tài liệu task tương ứng.
  - Chạy pass toàn bộ: `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build`.
- Không tự ý xóa code người khác khi gặp merge conflict — trao đổi trực tiếp với tác giả nhánh liên quan.
