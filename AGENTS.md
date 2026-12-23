# AGENTS.md — Quy tắc làm việc cho AI Coding Agents & Thành viên

Tài liệu này là bộ quy chuẩn bắt buộc cho tất cả thành viên và AI Coding Agents khi làm việc trên repository **UDweb_IFBBPRO** (`https://github.com/Deus-Tinh/UDweb_IFBBPRO`).

---

## A. Project Context

- **Mục tiêu dự án:** Xây dựng ứng dụng Web Quản lý Trung tâm Ngoại ngữ (IFBBPRO) hỗ trợ nhiều thành viên phát triển song song, dễ bảo trì và mở rộng.
- **Công nghệ cốt lõi:** React, TypeScript (`strict: true`), Vite, React Router, ESLint, Prettier.
- **Kiến trúc:** Feature-based Architecture.
  - `src/app/`: Khởi tạo ứng dụng, router, providers.
  - `src/layouts/`: Khung bố cục chung (`MainLayout`) và `src/layouts/static/` cho các giao diện tĩnh.
  - `src/pages/`: Các trang cấp route ghép nối layout và feature.
  - `src/features/`: 11 module nghiệp vụ độc lập (`auth`, `students`, `teachers`, `courses`, `classes`, `schedules`, `enrollments`, `tuition`, `attendance`, `grades`, `reports`).
  - `src/shared/`: Thành phần, hook, service HTTP, tiện ích, hằng số và kiểu dữ liệu dùng chung.
  - `src/styles/`: Stylesheet toàn cục.

---

## B. Before Coding

Trước khi sửa hoặc tạo bất kỳ dòng code nào, bắt buộc thực hiện theo thứ tự:

1. Đọc kỹ `AGENTS.md` và `README.md`.
2. Đọc các tài liệu kiến trúc liên quan trong `docs/architecture/` và `docs/api/API-CONTRACT.md`.
3. Kiểm tra bảng phân công công việc chung của team (Google Sheets / Jira) và các PR đang mở để xác nhận task chưa bị trùng người làm.
4. Kiểm tra code và component/service đã tồn tại trong `src/shared/` và `src/features/` để tránh viết trùng.
5. Xác định rõ phạm vi file sẽ chỉnh sửa; nếu có nguy cơ đụng file dùng chung (`router.tsx`, `shared/*`, `global.css`, `package.json`), phải thống nhất trước với team.

---

## C. Coding Rules

- Tuân thủ nghiêm sơ đồ thư mục trong `docs/architecture/DIRECTORY-MAP.md`.
- Đặt tên file, thư mục, biến và code bằng **tiếng Anh**; nội dung tài liệu hướng dẫn và giao diện tiếng Việt theo nghiệp vụ.
- Cấu trúc chuẩn bên trong mỗi feature khi bắt đầu triển khai: `components/`, `hooks/`, `services/`, `types/`, `utils/`, `tests/`, `index.ts`.
- **Không** gọi API (`fetch`) trực tiếp trong UI component — luôn đi qua `src/shared/services/httpClient.ts` và `src/features/<feature>/services/`.
- **Không** import trực tiếp file nội bộ của feature khác — chỉ import qua public export `src/features/<feature>/index.ts`.
- Ưu tiên tái sử dụng component/hook/util ở `src/shared/`; không sao chép logic đã có.
- Không tự ý thay đổi kiến trúc, API contract hoặc thêm dependency khi chưa có lý do rõ ràng và thống nhất.
- Không sửa module ngoài phạm vi task được giao.
- Không hardcode secret, token, mật khẩu hay thông tin nhạy cảm trong code (dùng biến môi trường `VITE_*` theo `.env.example`).
- Giao diện tĩnh đặt trong `src/layouts/static/` (hoặc page dùng `StaticLayout`), không trộn lẫn logic nghiệp vụ động vào thư mục `static/`.

---

## D. Collaboration Rules

- **Chiến lược nhánh:**
  - `main`: nhánh chuẩn/ổn định, **không commit trực tiếp vào `main`**.
  - `develop`: nhánh tích hợp chung để cả nhóm phát triển.
  - Mọi PR từ nhánh task bắt buộc chọn đích `develop`. Kiểm tra nhánh đích trước khi mở PR. Nếu sai, đổi đích trước khi review.
  - Chỉ mở PR vào `main` từ chính nhánh `develop` của repo này khi chốt mốc phát hành hoặc báo cáo. Không dùng nhánh cùng tên từ fork.
  - Agent không tự merge khi chưa được người dùng cho phép rõ ràng.
  - Mỗi task tạo nhánh riêng từ `develop` mới nhất theo quy ước:
    - `feat/<task-id>-<feature-name>`
    - `fix/<task-id>-<bug-name>`
    - `docs/<task-id>-<document-name>`
    - `refactor/<task-id>-<module-name>`
    - `chore/<task-id>-<task-name>`
- Chỉ tạo `git worktree` khi thực sự cần làm song song nhiều nhánh.
- Mỗi task có mã định danh riêng (`<TASK-ID>`), người phụ trách rõ ràng và tài liệu riêng tại `docs/tasks/<TASK-ID>-<task-name>.md` (theo `docs/tasks/TASK-TEMPLATE.md`).
- Không ghi đè hoặc xóa code của thành viên khác; không tự ý giải quyết merge conflict bằng cách xóa code.
- Không tự push, merge vào `main` hay tạo PR khi chưa được yêu cầu/review.

---

## E. After Coding

Trước khi báo cáo hoàn thành hoặc gửi review:

1. Chạy đầy đủ lệnh kiểm tra và xác nhận exit code `0`:
   - `npm run typecheck`
   - `npm run lint`
   - `npm run format:check`
   - `npm run build`
2. Kiểm tra lại `git status` và `git diff` để chắc chắn không lọt file rác, secret hay thay đổi ngoài phạm vi.
3. Cập nhật tài liệu task (`docs/tasks/<TASK-ID>-<task-name>.md`); cập nhật `docs/decisions/DECISIONS.md` nếu có thay đổi kiến trúc, hoặc `docs/known-issues/KNOWN-ISSUES.md` nếu còn tồn đọng.
4. Báo cáo rõ ràng kết quả kiểm tra và file thay đổi để người phụ trách review. **Không tự đánh dấu hoàn thành khi chưa kiểm tra thực tế.**
