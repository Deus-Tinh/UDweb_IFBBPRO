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

### Chuẩn bị cơ sở dữ liệu & Backend Python FastAPI (`backend-py/`)

1. Mở **XAMPP Control Panel** và bật **MySQL** (Apache chỉ cần nếu muốn dùng phpMyAdmin).
2. **Cài đặt mới (Fresh Install) trên môi trường trống:**
   - Nạp cấu trúc 17 bảng chuẩn UTF-8 từ `docs/database/schema.sql` (chỉ chứa DDL, không ghi đè dữ liệu):
     ```powershell
     D:\xampp\mysql\bin\mysql.exe --default-character-set=utf8mb4 -u root -e "SOURCE docs/database/schema.sql;"
     ```
   - Tạo môi trường ảo Python 3.11+ & cài dependencies trong `backend-py/`:
     ```powershell
     python -m venv --system-site-packages backend-py\.venv
     backend-py\.venv\Scripts\python.exe -m pip install -r backend-py\requirements.txt
     ```
   - Khởi tạo tài khoản Admin duy nhất qua CLI (không lưu mật khẩu trong Git, không chạy lại khi đã có Admin):
     ```powershell
     $env:IFBBPRO_ADMIN_EMAIL = "admin@ifbbpro.edu.vn"
     $env:IFBBPRO_ADMIN_PASSWORD = "<MatKhauManh_8KyTu+Hoa+KyTuDacBiet>"
     backend-py\.venv\Scripts\python.exe backend-py\scripts\bootstrap_admin.py
     ```
   - _(Tùy chọn cho môi trường dev cục bộ)_ Nạp dữ liệu mẫu (`staff`, `teacher`, `student`, lớp, khóa học) từ `docs/database/seeds/dev_seed.sql` (**tuyệt đối không chạy trên Production**):
     ```powershell
     D:\xampp\mysql\bin\mysql.exe --default-character-set=utf8mb4 -u root -e "SOURCE docs/database/seeds/dev_seed.sql;"
     ```
3. **Nâng cấp database cũ (Upgrade):**
   - Sao lưu database ra ngoài thư mục repo trước khi nâng cấp:
     ```powershell
     D:\xampp\mysql\bin\mysqldump.exe --default-character-set=utf8mb4 --single-transaction -u root ifbbpro_center --result-file=D:\xampp\tmp\ifbbpro_backup.sql
     ```
   - Chạy lần lượt các script chẩn đoán & migration trong `docs/database/migrations/` bằng `SOURCE` với `--default-character-set=utf8mb4` theo đúng thứ tự (`20261217_auth03_register_security.sql` → `20261218_sprint0_schedules_attendance_profiles.sql` → `20261218_sprint0_tuition_partial_refund.sql`; tránh pipe `Get-Content | mysql.exe` trên PowerShell 5.1 làm hỏng dấu tiếng Việt nếu chưa dùng UTF-8; **không** chạy lại `dev_seed.sql`).
4. Khởi chạy Backend Python FastAPI tại `http://localhost:8000`:
   ```powershell
   .\backend-py\start-dev.ps1
   ```
   _(Kiểm tra API qua `http://localhost:8000/health` hoặc Swagger UI tại `http://localhost:8000/docs`.)_
5. **Chạy kiểm thử Backend cô lập trên database QA (`ifbbpro_center_qa`):**
   ```powershell
   .\backend-py\tests\run-qa-tests.ps1
   ```
6. Mở `http://localhost:5173/` và bấm **Đăng nhập** / **Đăng ký** trên Header để kiểm thử Modal và phân quyền 4 vai trò (`/admin`, `/staff`, `/teacher`, `/student`).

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
