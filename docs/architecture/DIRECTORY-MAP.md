# Bản đồ thư mục (Directory Map)

Tài liệu mô tả chức năng từng thư mục và loại code được phép đặt bên trong để cả nhóm và AI Agents tổ chức code nhất quán.

## 1. Cấu trúc thư mục gốc

| Đường dẫn  | Vai trò                              | Được phép đặt gì                                             | Không được đặt gì                           |
| ---------- | ------------------------------------ | ------------------------------------------------------------ | ------------------------------------------- |
| `.github/` | Template PR & CI workflow            | `pull_request_template.md`, workflow YAML                    | Source code ứng dụng                        |
| `public/`  | Tài nguyên tĩnh phục vụ nguyên trạng | `favicon.svg`, `robots.txt`, static assets không qua bundler | File JS/TS nguồn                            |
| `src/`     | Toàn bộ mã nguồn Frontend React      | App shell, layouts, pages, features, shared, styles          | Tài liệu Markdown dài, file cấu hình bí mật |
| `docs/`    | Hệ thống tài liệu kỹ thuật & task    | Kiến trúc, SRS, API contract, ADR, tài liệu task             | Mã nguồn thực thi                           |

## 2. Chi tiết bên trong `src/`

### `src/app/`

- **Chức năng:** Khởi tạo vỏ ứng dụng, cấu hình router trung tâm và cây Providers.
- **File chính:** `App.tsx`, `router.tsx`, `providers/AppProviders.tsx`.
- **Quy định:** Không viết logic nghiệp vụ hoặc UI phức tạp tại đây.

### `src/layouts/`

- **Chức năng:** Chứa các khung bố cục trang dùng chung cho nhiều route.
- **`MainLayout.tsx`:** Khung giao diện chính cho ứng dụng quản lý (header, navigation, outlet, footer).
- **`src/layouts/static/`:** Thư mục chuyên chứa **giao diện tĩnh** — bao gồm `StaticLayout.tsx` và các thành phần/bố cục giao diện tĩnh (landing page, trang giới thiệu, liên hệ, hoặc bản cắt UI tĩnh trước khi ghép API).
  - **Quy định:** Code trong `src/layouts/static/` chỉ phục vụ trình bày bố cục tĩnh, **không** gọi API trực tiếp hay chứa business logic của các feature nghiệp vụ.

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

- **Chức năng:** CSS biến giao diện, reset và style toàn cục (`global.css`).
