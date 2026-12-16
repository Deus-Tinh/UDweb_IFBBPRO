# Nhật ký quyết định kỹ thuật (Architecture Decision Records)

Mọi quyết định quan trọng về công nghệ, kiến trúc, thư viện hoặc quy trình nhóm đều phải được ghi nhận tại đây.

---

## ADR-001: Chọn React + TypeScript (Strict) + Vite + React Router cho Frontend

- **Ngày:** 2026-12-16
- **Trạng thái:** Accepted
- **Bối cảnh:** Dự án cần một nền tảng SPA nhẹ, khởi động nhanh, kiểm tra lỗi kiểu dữ liệu sớm để nhiều thành viên và AI Agents cùng code ổn định.
- **Quyết định:** Sử dụng React 19, TypeScript (`strict: true`), Vite, React Router, ESLint (flat config) và Prettier; bật alias `@/*` → `src/*`.
- **Hệ quả:** Giảm lỗi runtime do sai kiểu dữ liệu; bắt buộc chạy `typecheck`, `lint`, `format:check`, `build` trước khi gửi PR.

## ADR-002: Áp dụng Feature-based Architecture kèm thư mục `src/layouts/static/`

- **Ngày:** 2026-12-16
- **Trạng thái:** Accepted
- **Bối cảnh:** Dự án có 11 nghiệp vụ độc lập cần phát triển song song, đồng thời nhóm cần một khu vực riêng để dựng các giao diện tĩnh trước khi ghép dữ liệu động.
- **Quyết định:**
  - Tổ chức mã nguồn theo 11 thư mục feature trong `src/features/*`, chỉ giao tiếp với nhau qua `index.ts`.
  - Tạo thư mục `src/layouts/static/` (kèm `StaticLayout`) chuyên lưu trữ các bố cục và thành phần giao diện tĩnh.
  - Chỉ khởi tạo `index.ts` làm ranh giới cho mỗi feature ban đầu; tạo thư mục con (`components/`, `hooks/`, `services/`, `types/`, `utils/`, `tests/`) khi triển khai nghiệp vụ thật để tránh tạo code giả.
- **Hệ quả:** Hạn chế xung đột merge giữa các thành viên và giữ ranh giới rõ giữa UI tĩnh và logic nghiệp vụ động.

## ADR-003: Chiến lược nhánh Git `main` + `develop` trên `Deus-Tinh/UDweb_IFBBPRO`

- **Ngày:** 2026-12-16
- **Trạng thái:** Accepted
- **Bối cảnh:** Cần giữ nhánh `main` luôn ổn định/đúng trong khi cả nhóm phát triển liên tục.
- **Quyết định:**
  - `main`: nhánh ổn định, không commit trực tiếp.
  - `develop`: nhánh tích hợp chung cho nhóm phát triển.
  - Mỗi task phát triển trên nhánh riêng tách từ `develop` (`feat/`, `fix/`, `docs/`, `refactor/`, `chore/`) và merge vào `develop` qua PR.
- **Hệ quả:** Bảo vệ lịch sử `main`, kiểm soát xung đột và review tập trung trên `develop`.
