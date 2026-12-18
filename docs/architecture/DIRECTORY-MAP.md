# Bản đồ thư mục (Directory Map)

Tài liệu mô tả chức năng từng thư mục và loại code được phép đặt bên trong để cả nhóm và AI Agents tổ chức code nhất quán.

## 1. Cấu trúc thư mục gốc

| Đường dẫn      | Vai trò                              | Được phép đặt gì                                                                            | Không được đặt gì                             |
| -------------- | ------------------------------------ | ------------------------------------------------------------------------------------------- | --------------------------------------------- |
| `.github/`     | Template PR & CI workflow            | `pull_request_template.md`, `workflows/ci.yml`                                              | Source code ứng dụng                          |
| `backend-php/` | Backend REST API PHP 8.2 trên XAMPP  | `index.php`, `config/`, `middleware/`, `routes/`, `scripts/`, `tests/`, script sync XAMPP   | Bí mật production (`config.php` bị gitignore) |
| `public/`      | Tài nguyên tĩnh phục vụ nguyên trạng | `favicon.svg`, `images/`, static assets không qua bundler                                   | File JS/TS nguồn                              |
| `src/`         | Toàn bộ mã nguồn Frontend React      | App shell, layouts, pages, features, shared, styles                                         | Tài liệu Markdown dài, file cấu hình bí mật   |
| `docs/`        | Hệ thống tài liệu kỹ thuật & task    | Kiến trúc, SRS, RBAC, Design/Print, ERD/SQL/Migrations, Test Plan, API contract, ADR, tasks | Mã nguồn thực thi                             |

## 2. Chi tiết bên trong `src/`

### `src/app/`

- **Chức năng:** Khởi tạo vỏ ứng dụng, cấu hình router trung tâm và cây Providers.
- **File chính:** `App.tsx`, `router.tsx`, `providers/AppProviders.tsx`.
- **Quy định:** Không viết logic nghiệp vụ hoặc UI phức tạp tại đây.

### `src/layouts/`

- **Chức năng:** Chứa các khung bố cục trang dùng chung cho nhiều route.
- **`MainLayout.tsx`:** Khung giao diện cho các trang chung (`/login`, `/403`, `/architecture`).
- **`WorkspaceLayout.tsx`:** Khung không gian làm việc nội bộ lọc điều hướng theo 4 vai trò (`/admin`, `/staff`, `/teacher`, `/student`).
- **`src/layouts/static/`:** Thư mục chuyên chứa **giao diện cổng thông tin tĩnh** — bao gồm `StaticLayout.tsx`, các thành phần khung (`components/`: TopBar, Header + Mega-menu, Footer, FloatingSupportBar), các khối trang chủ (`sections/`), dữ liệu tĩnh khớp bảng MySQL (`data/portalData.ts`) và stylesheet phẳng `0px` không đổ bóng (`styles/portal.css`).
  - **Quy định:** Code trong `src/layouts/static/` chỉ phục vụ trình bày bố cục và tương tác UI tĩnh (tab, slider, dropdown, validate form mẫu), **không** gọi `fetch` trực tiếp hay trộn business logic quản trị của các feature động.

### `src/pages/`

- **Chức năng:** Các màn hình cấp route (page wrapper) kết nối `router.tsx` với các component public từ `src/features/` hoặc `src/layouts/`.
- **Quy định:** Giữ page mỏng — chủ yếu bố cục và ghép nối feature, tránh nhồi business logic trực tiếp trong page.

### `src/features/<feature-name>/`

- **Chức năng:** Mỗi thư mục đại diện cho 1 nghiệp vụ độc lập (`auth`, `students`, `teachers`, `courses`, `classes`, `schedules`, `enrollments`, `tuition`, `attendance`, `grades`, `reports`).
- **Cấu trúc chuẩn khi triển khai một feature:**
  ```text
  feature-name/
  ├── components/   # UI component riêng của feature
  ├── hooks/        # Custom hooks xử lý state/data của feature
  ├── services/     # Hàm gọi API thông qua @/shared/services/httpClient
  ├── types/        # Kiểu dữ liệu TypeScript riêng của feature
  ├── utils/        # Hàm xử lý thuần (format, validate, tính toán)
  ├── tests/        # Unit/integration test của feature
  └── index.ts      # Public exports duy nhất ra bên ngoài feature
  ```
- **Quy định:** Chỉ tạo các thư mục con khi bắt đầu code nghiệp vụ thực tế, không tạo file rỗng hàng loạt. Feature khác chỉ được import qua `index.ts`.

### `src/shared/`

- **Chức năng:** Tài nguyên tái sử dụng trên từ 2 feature trở lên.
  - `components/`: Button, Modal, Table, Input, Badge... dùng chung.
  - `hooks/`: Custom hook không gắn với nghiệp vụ cụ thể (`useDebounce`, `usePagination`...).
  - `services/`: `httpClient.ts` và cấu hình tầng giao tiếp mạng chung.
  - `utils/`: Hàm tiện ích thuần (`env.ts`, format ngày/tiền tệ...).
  - `constants/`: Hằng số toàn cục (`routes.ts`, `modules.ts`).
  - `types/`: Kiểu dữ liệu chung (`ApiResponse`, `PaginatedResponse`, `ApiErrorPayload`).
- **Quy định:** `src/shared/` **không được** import ngược từ `src/features/`.

### `src/styles/`

- **Chức năng:** CSS biến giao diện, reset và style toàn cục (`global.css`, `rbac.css`).
