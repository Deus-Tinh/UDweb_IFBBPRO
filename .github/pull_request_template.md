## Thông tin Task

- **Task ID:** `<TASK-ID>`
- **Tài liệu task:** `docs/tasks/<TASK-ID>-<task-name>.md`
- **Nhánh nguồn → đích:** `<branch-name>` → `develop`

## Tóm tắt thay đổi

- Mô tả ngắn gọn mục tiêu và các thay đổi chính.

## Phạm vi file ảnh hưởng

- [ ] Chỉ thay đổi trong phạm vi module được phân công
- [ ] Có chỉnh sửa file dùng chung (`router.tsx`, `shared/*`, `package.json`, `docs/*`) — đã thống nhất với team

## Kiểm tra xung đột & kiến trúc

- [ ] Đã cập nhật/rebase từ nhánh `develop` mới nhất
- [ ] Không ghi đè hoặc xóa code của thành viên khác
- [ ] Không gọi API trực tiếp trong UI component
- [ ] Không import trực tiếp file nội bộ của feature khác (chỉ dùng `index.ts`)
- [ ] Đã cập nhật `docs/decisions/DECISIONS.md` (nếu có thay đổi kiến trúc)

## Kết quả kiểm thử

- [ ] `npm run typecheck` — Pass
- [ ] `npm run lint` — Pass
- [ ] `npm run format:check` — Pass
- [ ] `npm run build` — Pass
- [ ] Đã kiểm tra thực tế trên trình duyệt (`npm run dev`)
