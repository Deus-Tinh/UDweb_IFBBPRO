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

> Đã kiểm thử thực tế với **Python 3.11.4** (yêu cầu Python `>= 3.11`), MariaDB `10.4.32` (XAMPP), và FastAPI/Uvicorn.

#### Đường cài mới chuẩn trên Windows

1. Mở **XAMPP Control Panel** và bật **MySQL** (cổng mặc định `3306`; Apache chỉ cần nếu muốn dùng phpMyAdmin).
2. Tạo môi trường ảo Python độc lập (không dùng `--system-site-packages`), cài dependencies đã chốt phiên bản và kiểm tra toàn vẹn:
   ```powershell
   python -m venv backend-py\.venv
   .\backend-py\.venv\Scripts\python.exe -m pip install -r backend-py\requirements.txt
   .\backend-py\.venv\Scripts\python.exe -m pip check
   ```
3. Tạo database sạch và nạp lược đồ 38 bảng UTF-8 từ `docs/database/schema.sql` (chọn DB đích qua `-D`, vì file SQL không chứa `USE` hay `CREATE DATABASE` cứng):
   ```powershell
   D:\xampp\mysql\bin\mysql.exe --default-character-set=utf8mb4 -u root -e "CREATE DATABASE IF NOT EXISTS ifbbpro_center CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
   D:\xampp\mysql\bin\mysql.exe --default-character-set=utf8mb4 -u root -D ifbbpro_center -e "SOURCE docs/database/schema.sql;"
   ```
4. Khởi tạo tài khoản Admin duy nhất qua CLI (không lưu mật khẩu trong Git, không chạy lại khi đã có Admin):
   ```powershell
   $env:IFBBPRO_ADMIN_EMAIL = "admin@ifbbpro.edu.vn"
   $env:IFBBPRO_ADMIN_PASSWORD = "<MatKhauManh_8KyTu+Hoa+KyTuDacBiet>"
   .\backend-py\.venv\Scripts\python.exe backend-py\scripts\bootstrap_admin.py
   ```
5. _(Chỉ dùng cho môi trường dev cục bộ)_ Nạp dữ liệu mẫu (`staff`, `teacher`, `student`, lớp, khóa học, sổ cái) từ `docs/database/seeds/dev_seed.sql` (**tuyệt đối không chạy trên Production**):
   ```powershell
   D:\xampp\mysql\bin\mysql.exe --default-character-set=utf8mb4 -u root -D ifbbpro_center -e "SOURCE docs/database/seeds/dev_seed.sql;"
   ```
6. Cấu hình biến môi trường đúng phạm vi (không đưa secret vào Git):
   - **Chỉ dành cho Backend (`backend-py/`):** `IFBBPRO_APP_ENV` (bắt buộc khai báo: `development` | `test` | `production`; khởi động API trực tiếp mà thiếu biến này sẽ chặn fail-closed, còn `start-dev.ps1` tự đặt `development` khi chưa khai báo), `IFBBPRO_DB_HOST`, `IFBBPRO_DB_PORT`, `IFBBPRO_DB_NAME`, `IFBBPRO_DB_USER`, `IFBBPRO_DB_PASS`, `IFBBPRO_JWT_SECRET` (bắt buộc khóa ngẫu nhiên `>= 32` byte ở `production`), `IFBBPRO_CORS_ORIGINS`, `IFBBPRO_EMAIL_VERIFICATION_ENABLED`.
   - **Chỉ dành cho Frontend (`Vite / .env`):** `VITE_API_BASE_URL` (mặc định `http://localhost:8000`).
7. Khởi chạy Backend Python FastAPI (`http://localhost:8000`) và kiểm tra `/health`:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\backend-py\start-dev.ps1
   ```
   Xác nhận phản hồi từ `http://localhost:8000/health` trả `{"success":true,"data":{"status":"ok","database":"connected"}}` (Swagger UI tại `http://localhost:8000/docs`).
8. Mở terminal thứ hai chạy Frontend React (`http://localhost:5173`):
   ```powershell
   npm run dev
   ```
   Mở `http://localhost:5173/` và bấm **Đăng nhập** / **Đăng ký** trên Header để kiểm thử 4 vai trò (`/admin`, `/staff`, `/teacher`, `/student`).

#### Chạy nhanh toàn bộ bằng một lệnh (Windows, sau khi đã cài lần đầu)

Sau khi đã làm xong các bước 2–5 ở trên (tạo `.venv`, nạp `schema.sql`, seed), mỗi lần làm việc chỉ cần:

```powershell
npm run dev:all
```

Script `start-local.ps1` sẽ lần lượt:

1. Kiểm tra MySQL ở cổng `3306`; nếu chưa chạy thì tự bật bằng `mysql_start.bat` của XAMPP (cửa sổ thu nhỏ, **không đóng cửa sổ này**). Thư mục XAMPP được dò theo thứ tự: tham số `-XamppPath`, biến `XAMPP_HOME`, `C:\xampp`, `D:\xampp`, `E:\xampp`.
2. Mở Backend FastAPI (`backend-py/start-dev.ps1`) trong cửa sổ PowerShell riêng và chờ `/health` trả kết quả. Nếu cổng `8000` đã có Backend chạy thì dùng lại.
3. Chạy Frontend Vite ngay trong cửa sổ hiện tại (`http://localhost:5173`). Nếu Vite của dự án đã chạy thì báo và thoát.

Dừng lại: nhấn `Ctrl+C` để tắt Frontend, sau đó chạy `npm run dev:stop` để tắt Backend và tắt MySQL an toàn (dùng `mysqladmin shutdown`, vì `mysql_stop.bat` của một số bản XAMPP bị lỗi).

Tùy chọn nâng cao:

```powershell
powershell -ExecutionPolicy Bypass -File .\start-local.ps1 -XamppPath C:\xampp   # XAMPP cài ở thư mục khác
powershell -ExecutionPolicy Bypass -File .\start-local.ps1 -SkipMySql            # MySQL đã tự bật/không dùng XAMPP
powershell -ExecutionPolicy Bypass -File .\start-local.ps1 -BackendPort 8001     # đổi cổng Backend
```

> Script chỉ khởi động dịch vụ, **không** tạo database hay nạp dữ liệu. macOS/Linux vẫn chạy thủ công theo các bước 7–8.

#### Nâng cấp database cũ bằng migration

> Chỉ áp dụng khi nâng cấp một database đã có dữ liệu từ trước; **không** chạy lại `dev_seed.sql`.

1. Sao lưu database ra ngoài thư mục repo trước khi nâng cấp:
   ```powershell
   D:\xampp\mysql\bin\mysqldump.exe --default-character-set=utf8mb4 --single-transaction -u root ifbbpro_center --result-file=D:\xampp\tmp\ifbbpro_backup.sql
   ```
2. Chạy 2 script chẩn đoán chỉ đọc để kiểm tra dữ liệu lịch sử cần đối soát (`BUG-01`, `BUG-05`/`BUG-11`):
   ```powershell
   D:\xampp\mysql\bin\mysql.exe --default-character-set=utf8mb4 -u root -D ifbbpro_center -e "SOURCE docs/database/migrations/20261218_bug01_attendance_remediation_check.sql;"
   D:\xampp\mysql\bin\mysql.exe --default-character-set=utf8mb4 -u root -D ifbbpro_center -e "SOURCE docs/database/migrations/20261218_bug05_tuition_reconciliation_check.sql;"
   ```
3. Chạy lần lượt các file migration bằng `SOURCE` qua `-D ifbbpro_center` (tránh pipe `Get-Content | mysql.exe` trên PowerShell 5.1 làm sai encoding UTF-8):
   - `docs/database/migrations/20261217_auth03_register_security.sql`
   - `docs/database/migrations/20261218_sprint0_schedules_attendance_profiles.sql`
   - `docs/database/migrations/20261218_sprint0_tuition_partial_refund.sql`
   - `docs/database/migrations/20261219_auth05_profiles_and_registrations.sql`
   - `docs/database/migrations/20261219_lh01_rooms.sql`
   - `docs/database/migrations/20261219_lh02_calendar.sql`
   - `docs/database/migrations/20261220_lh04_conflicts.sql` (LH03 dùng lại lược đồ của LH02)
   - `docs/database/migrations/20261220_lh05_session_adjustments.sql`
   - `docs/database/migrations/20261221_lh07_schedule_versions.sql` (chỉ tạo bảng phiên bản, chạy trước khi dùng API lịch LH07)
   - `docs/database/migrations/20261223_kq02_session_logs.sql`
   - `docs/database/migrations/20261223_lh09_teacher_leaves.sql`
   - `docs/database/migrations/20261223_lh10_teacher_timesheets.sql`
   - `docs/database/migrations/20261223_lh12_teacher_timesheets.sql`
   - `docs/database/migrations/20261223_step02_foundation_py.sql`
   - `docs/database/migrations/20261224_admin01_job_applications.sql`
   - `docs/database/migrations/20261224_ts01_placement_tests.sql`
   - `docs/database/migrations/20261224_ts03_waitlist_entries.sql`
   - `docs/database/migrations/20261225_cc01_certificates.sql`
   - `docs/database/migrations/20261225_lh13_schedule_generation_jobs.sql`
   - `docs/database/migrations/20261225_lh14_ai_coordinator_proposals.sql`
   - `docs/database/migrations/20261225_ts05_class_transfers.sql`
   - `docs/database/migrations/20261225_ts07_enrollment_reserves.sql`
   - `docs/database/migrations/20261228_lh08_schedule_notifications.sql` (tạo bảng thông báo thay đổi lịch `schedule_notifications` trước khi dùng API LH08)
   - `docs/database/migrations/20261229_hp02_tuition_discounts.sql` (HP02, áp dụng trên nền 38 bảng trước khi bật chức năng miễn giảm)
   - `docs/database/migrations/20261230_hp04_tuition_payment_voids.sql` (HP04, nâng từ 39 lên 40 bảng và lưu yêu cầu hủy từng lần thu)

Sau khi nâng cấp, Admin vào **Cơ sở & phòng học** để thêm cơ sở, phòng và lịch ngừng sử dụng. Trong **Ca học & ngày nghỉ**, Admin chọn các ngày được học trong tuần, tạo ca và thêm ngày nghỉ. Giáo vụ chọn phòng khi mở lớp và chọn ca khi xếp buổi. Các lớp cũ giữ nguyên địa điểm dạng chữ, chỉ áp dụng ngày nghỉ toàn trung tâm.

Để tạo lịch cả khóa, vào **Giáo vụ → Xếp lịch học → Tạo lịch tự động**. Chọn lớp có phòng và giáo viên, nhập ngày khai giảng, số buổi, ca, số phút và các thứ học. Xem trước các buổi, ngày bị bỏ qua và ngày kết thúc rồi chọn **Lưu bản nháp**. Để bổ sung một buổi, chọn **Xếp từng buổi** và lưu bản nháp.

Trong **Duyệt và công bố**, kiểm tra lớp và phiên bản, sửa nội dung, ngày hoặc giờ từng buổi nếu cần. Chọn **Duyệt lịch**, sau đó **Công bố lịch** và ghi lý do ở từng bước. Sửa lịch đã duyệt sẽ tạo bản nháp mới cần duyệt lại. Mỗi lớp chỉ có một bản chờ xử lý. Bản nháp chưa giữ phòng, chưa cập nhật ngày kết thúc lớp và chưa xuất hiện trên thời khóa biểu. Khi công bố, hệ thống kiểm tra lại toàn bộ lịch. Nếu có xung đột, sửa bản nháp hoặc bỏ bản nháp và lập lại.

Để dời lịch bị ảnh hưởng, vào **Giáo vụ → Ca học & ngày nghỉ → Xếp lại lịch** tại ngày nghỉ cần xử lý, hoặc **Xếp lịch học → Xếp lại lịch → Chọn từng buổi đã công bố** và tìm theo lớp, giáo viên, phòng hoặc ngày. Chọn **Xem đề xuất** để so sánh lịch cũ với ngày mới và xem lý do giữ nguyên từng buổi. Hệ thống tìm ngày tiếp theo sau buổi cuối theo các thứ lớp đã học (tự động bỏ qua ngày lễ, phòng đóng cửa và thời gian giáo viên nghỉ dạy đã duyệt `LH09`), giữ giờ, phòng và giáo viên thực dạy. Chọn **Duyệt và dời**, nhập lý do nội bộ rồi chọn **Duyệt và thông báo**. Giáo viên thực dạy và học viên đã xác nhận ghi danh thấy ngày cũ, ngày mới, giờ và phòng trong cổng cá nhân và bấm **Đã đọc** cho thông báo của mình.

Sau khi chốt điểm danh, Giáo vụ chọn **Xếp từng buổi → Khóa buổi**. Thao tác này đóng check-in và chặn giáo viên điểm danh, dời, hủy hoặc đổi giáo viên. Chỉ Admin mở lại tại **Tất cả lớp & lịch học → Mở khóa**. Lý do, người thực hiện và thời điểm được lưu trong **Lịch sử**. Mở khóa không tự mở cổng check-in.

Trong **Điều kiện xếp lịch**, Admin đặt khóa được dạy và số phút dạy tối đa cho từng giáo viên, thiết bị bắt buộc cho từng khóa và số phút di chuyển cho từng cơ sở. Giáo vụ có quyền xem. Giáo viên tự khai giờ có thể dạy và giờ bận hằng tuần. Khi khai giờ rảnh, cần nhập đủ các khoảng có thể dạy trong tuần.

Hệ thống kiểm tra xung đột khi xếp buổi lẻ, xem trước và lưu cả khóa. Nếu một buổi bị trùng, toàn bộ lần tạo lịch bị chặn kèm ngày, giờ và lý do. Khi xác nhận ghi danh, hệ thống cũng kiểm tra lịch của học viên trước khi lập hóa đơn. Thay đổi điều kiện không tự dời hoặc hủy lịch đã lưu.

Tại **Giáo vụ → Xếp lịch học**, có thể **Dời buổi**, **Dạy thay**, **Hủy buổi**, **Xếp bù** và xem **Lịch sử** liên kết buổi gốc – buổi bù kèm các lần đổi giáo viên. Mọi điều chỉnh đều kiểm tra lại ràng buộc, khóa buổi đã chốt/đã điểm danh và cập nhật ngày kết thúc lớp. Giáo viên dạy thay chỉ được điểm danh và mở check-in trên đúng buổi được giao; học viên thấy tên giáo viên dạy thay nhưng không thấy lý do nội bộ.

Mục **Thời khóa biểu** có mặt trên cả 4 cổng (`Admin`, `Giáo vụ`, `Giáo viên`, `Học viên`) để tra cứu trực quan theo **Ngày**, **Tuần**, **Tháng** và **Kỳ** (lọc theo cơ sở, phòng, lớp, giáo viên, trạng thái và hiển thị ngày nghỉ lễ). Giáo viên chỉ xem lịch thực dạy của mình; học viên tự nhận lịch từ các lớp ghi danh `confirmed`.

#### Chạy bộ kiểm thử QA cô lập

Runner QA mặc định tự tạo DB tạm riêng cho từng lần chạy (`ifbbpro_qa_<8hex>_qa`, và `ifbbpro_legacy_<8hex>_qa` cho suite nâng cấp legacy) rồi tự dọn khi kết thúc — không ghi lên `ifbbpro_center` và không tự xóa DB dùng chung:

```powershell
# Khuyến nghị: mỗi lần chạy tự dựng DB tạm riêng và tự dọn sau khi pass/fail
powershell -ExecutionPolicy Bypass -File .\backend-py\tests\run-qa-tests.ps1

# Tùy chọn nâng cao: dùng DB QA đặt tên cố định để kiểm tra chạy lặp không reset
powershell -ExecutionPolicy Bypass -File .\backend-py\tests\run-qa-tests.ps1 -QaDbName my_feature_qa
powershell -ExecutionPolicy Bypass -File .\backend-py\tests\run-qa-tests.ps1 -QaDbName my_feature_qa -SkipProvisionFresh
# Chi xóa/dựng lại DB đã tồn tại khi truyền cờ tường minh -AllowResetExisting (hoặc -KeepDb để giữ DB tạm lại xem log)
```

## Các lệnh kiểm tra

| Lệnh                   | Mục đích                                        |
| ---------------------- | ----------------------------------------------- |
| `npm run dev`          | Chạy Vite dev server                            |
| `npm run dev:all`      | Bật MySQL XAMPP + Backend + Frontend (Windows)  |
| `npm run dev:stop`     | Tắt Backend và MySQL do `dev:all` bật (Windows) |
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
