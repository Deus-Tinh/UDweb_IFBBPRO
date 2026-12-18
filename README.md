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
│   ├── workflows/
│   │   └── ci.yml                   # CI tự động: typecheck, lint, format, build, php -l
│   └── pull_request_template.md
├── backend-php/                     # Backend PHP 8.2 REST API (XAMPP + MySQL PDO)
│   ├── config/                      # config.example.php, database.php
│   ├── middleware/                  # cors.php, auth.php, audit.php
│   ├── routes/                      # auth.php, admin.php, staff.php, teacher.php, student.php
│   ├── index.php
│   ├── .htaccess
│   ├── README.md
│   ├── sync-to-xampp.ps1            # Đồng bộ XAMPP (Windows)
│   └── sync-to-xampp.sh             # Đồng bộ XAMPP (Linux/macOS)
├── public/
│   ├── favicon.svg
│   └── images/
├── src/
│   ├── app/
│   │   ├── App.tsx
│   │   ├── router.tsx
│   │   └── providers/
│   │       └── AppProviders.tsx
│   ├── assets/
│   ├── layouts/
│   │   ├── static/                  # Giao diện cổng thông tin tĩnh (0px, không box-shadow)
│   │   │   ├── StaticLayout.tsx
│   │   │   └── index.ts
│   │   ├── MainLayout.tsx
│   │   ├── WorkspaceLayout.tsx      # Khung làm việc theo vai trò RBAC
│   │   └── index.ts
│   ├── pages/
│   │   ├── HomePage.tsx
│   │   ├── ArchitecturePage.tsx
│   │   ├── LoginPage.tsx
│   │   ├── ForbiddenPage.tsx
│   │   ├── AdminWorkspacePage.tsx
│   │   ├── StaffWorkspacePage.tsx
│   │   ├── TeacherWorkspacePage.tsx
│   │   ├── StudentWorkspacePage.tsx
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
│   │   ├── global.css
│   │   └── rbac.css
│   └── main.tsx
├── docs/
│   ├── README.md
│   ├── architecture/
│   │   ├── DIRECTORY-MAP.md
│   │   └── ARCHITECTURE.md
│   ├── requirements/
│   │   ├── SRS.md
│   │   └── RBAC-MATRIX.md
│   ├── database/
│   │   ├── ERD.md
│   │   └── schema.sql
│   ├── testing/
│   │   └── TEST-PLAN.md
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
├── .gitattributes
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

## Khởi chạy cục bộ (cho thành viên mới clone)

- **Yêu cầu môi trường:** Node.js `>= 20.19` (hoặc `>= 22.12`) và npm `>= 10`.

```bash
# 1. Clone đúng nhánh develop (nhánh chứa mã nguồn phát triển)
git clone -b develop https://github.com/Deus-Tinh/UDweb_IFBBPRO.git
cd UDweb_IFBBPRO

# (Nếu đã lỡ clone nhánh main, chuyển sang develop bằng lệnh:)
# git fetch origin && git checkout -b develop origin/develop

# 2. Cài đặt dependencies
npm install

# 3. (Tùy chọn) Tạo file .env nếu cần đổi URL Backend API
# PowerShell: Copy-Item .env.example .env
# macOS/Linux/Git Bash: cp .env.example .env

# 4. Chạy giao diện cục bộ (không bắt buộc có .env hay XAMPP để xem giao diện tĩnh)
npm run dev
```

Mở trình duyệt tại địa chỉ Vite in ra (mặc định `http://localhost:5173`):

- `/` hoặc `/static`: Giao diện cổng thông tin Trung tâm Ngoại ngữ IFBBPRO (`0px`, không `box-shadow`)
- `/architecture`: Bản đồ 11 module nghiệp vụ

### Chuẩn bị cơ sở dữ liệu & Backend PHP trên XAMPP

1. Mở **XAMPP Control Panel** và bật **Apache** + **MySQL**.
2. Truy cập `http://localhost/phpmyadmin`, chọn **Import** và nạp file `docs/database/schema.sql` để tạo database `ifbbpro_center` (14 bảng bao gồm `audit_logs`, 1 tài khoản Admin duy nhất bị khóa vai trò và 5 tài khoản dev thuộc 3 vai trò `staff`, `teacher`, `student`).
3. Đồng bộ Backend PHP vào `xampp/htdocs/ifbbpro-api`:
   - Windows (PowerShell):
     ```powershell
     .\backend-php\sync-to-xampp.ps1
     ```
   - Linux / macOS (Bash):
     ```bash
     ./backend-php/sync-to-xampp.sh
     ```
   _(Xem thêm tùy chọn chạy bằng `php -S` và lệnh sao lưu/khôi phục MySQL tại `backend-php/README.md`; kiểm tra `http://localhost/ifbbpro-api/health`.)_
4. Mở `http://localhost:5173/login` để đăng nhập và kiểm thử phân quyền 4 vai trò (`/admin`, `/staff`, `/teacher`, `/student`).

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
