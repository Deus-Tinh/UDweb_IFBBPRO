# UDweb_IFBBPRO — Web Quản lý Trung tâm Ngoại ngữ

Ứng dụng Frontend React + TypeScript + Vite theo kiến trúc **Feature-based Architecture**, thiết kế cho nhóm phát triển nhiều thành viên làm việc song song.

- **Repository chính thức:** `https://github.com/Deus-Tinh/UDweb_IFBBPRO`

## Công nghệ sử dụng

- **Core:** React 19, TypeScript (`strict: true`), Vite
- **Routing:** React Router
- **Giao diện tĩnh (`src/layouts/static/`):** Phẳng sắc nét `border-radius: 0px`, `box-shadow: none`, font `Be Vietnam Pro` + `JetBrains Mono`, icon `@phosphor-icons/react`, ảnh tạo mới riêng cho IFBBPRO tại `public/images/`
- **Cơ sở dữ liệu dự kiến:** MySQL / MariaDB trên **XAMPP** (lược đồ khởi tạo tại `docs/database/schema.sql`)
- **Chất lượng code:** ESLint (flat config), Prettier
- **Path alias:** `@/*` ánh xạ tới `src/*`

## Sơ đồ cây dự án

```text
UDweb_IFBBPRO/
├── .github/
│   └── pull_request_template.md
├── public/
│   └── favicon.svg
├── src/
│   ├── app/
│   │   ├── App.tsx
│   │   ├── router.tsx
│   │   └── providers/
│   │       └── AppProviders.tsx
│   ├── assets/
│   ├── layouts/
│   │   ├── static/                  # Giao diện tĩnh (StaticLayout & layout tĩnh)
│   │   │   ├── StaticLayout.tsx
│   │   │   └── index.ts
│   │   ├── MainLayout.tsx
│   │   └── index.ts
│   ├── pages/
│   │   ├── HomePage.tsx
│   │   ├── StaticPreviewPage.tsx
│   │   └── NotFoundPage.tsx
│   ├── features/
│   │   ├── auth/
│   │   ├── students/
│   │   ├── teachers/
│   │   ├── courses/
│   │   ├── classes/
│   │   ├── schedules/
│   │   ├── enrollments/
│   │   ├── tuition/
│   │   ├── attendance/
│   │   ├── grades/
│   │   └── reports/
│   ├── shared/
│   │   ├── components/
│   │   ├── hooks/
│   │   ├── services/                # httpClient.ts
│   │   ├── utils/                   # env.ts
│   │   ├── constants/               # routes.ts, modules.ts
│   │   └── types/                   # common.ts
│   ├── styles/
│   │   └── global.css
│   └── main.tsx
├── docs/
│   ├── README.md
│   ├── architecture/
│   │   ├── DIRECTORY-MAP.md
│   │   └── ARCHITECTURE.md
│   ├── requirements/
│   │   └── SRS.md
│   ├── api/
│   │   └── API-CONTRACT.md
│   ├── tasks/
│   │   └── TASK-TEMPLATE.md
│   ├── decisions/
│   │   └── DECISIONS.md
│   └── known-issues/
│       └── KNOWN-ISSUES.md
├── AGENTS.md
├── CONTRIBUTING.md
├── README.md
├── .env.example
├── .gitignore
├── .prettierrc
├── eslint.config.js
├── index.html
├── package.json
├── tsconfig.json
├── tsconfig.app.json
├── tsconfig.node.json
└── vite.config.ts
```

## Khởi chạy cục bộ

```bash
# 1. Cài đặt dependencies
npm install

# 2. Tạo file biến môi trường cục bộ từ mẫu
cp .env.example .env

# 3. Chạy môi trường phát triển
npm run dev
```

## Các lệnh kiểm tra

| Lệnh                   | Mục đích                                        |
| ---------------------- | ----------------------------------------------- |
| `npm run dev`          | Chạy Vite dev server                            |
| `npm run build`        | Kiểm tra TypeScript và build production         |
| `npm run preview`      | Xem trước bản build production                  |
| `npm run typecheck`    | Kiểm tra kiểu dữ liệu TypeScript (`strict`)     |
| `npm run lint`         | Kiểm tra lỗi và quy chuẩn ESLint                |
| `npm run format`       | Tự động định dạng code bằng Prettier            |
| `npm run format:check` | Kiểm tra định dạng Prettier (CI / trước khi PR) |

## Quy trình Git của nhóm

- `main`: Nhánh luôn ổn định/đúng, chỉ nhận code đã được review từ `develop`. **Không commit trực tiếp vào `main`.**
- `develop`: Nhánh tích hợp chung để cả nhóm phát triển.
- Khi nhận task mới, tách nhánh từ `develop` theo hướng dẫn trong `CONTRIBUTING.md` và đọc kỹ `AGENTS.md` + `docs/README.md`.
