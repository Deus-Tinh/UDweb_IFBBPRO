# Backend PHP 8.2 REST API (`backend-php/`)

Backend REST API viết bằng PHP 8.2 thuần + PDO kết nối MySQL/MariaDB trên XAMPP (`ADR-005`), không phụ thuộc Composer để mọi thành viên trong nhóm dễ cài đặt và chạy cục bộ.

## 1. Cấu trúc thư mục

```text
backend-php/
├── .htaccess                  # Rewrite mọi request về index.php trên Apache/XAMPP
├── index.php                  # Front controller, route /health và điều phối routes/*
├── config/
│   ├── config.example.php     # Mẫu cấu hình DB, JWT secret và CORS origins
│   ├── config.php             # (Gitignored) Ghi đè cấu hình cục bộ hoặc production
│   └── database.php           # Khởi tạo PDO Singleton & helpers phản hồi JSON chuẩn
├── middleware/
│   ├── cors.php               # Xử lý CORS & OPTIONS preflight
│   ├── auth.php               # Ký/kiểm tra Bearer JWT HS256 (có session_version), require_roles & scope check
│   ├── audit.php              # Ghi nhật ký thao tác (audit_logs, record_audit_log_strict)
│   ├── rate_limit.php         # Giới hạn tần suất đăng nhập/đăng ký (auth_rate_limits)
│   └── schedule_helpers.php   # Chuẩn hóa khung giờ check-in & điểm danh theo Asia/Ho_Chi_Minh
├── routes/
│   ├── auth.php               # /auth/login, /auth/register, /auth/me, /auth/logout
│   ├── admin.php              # /admin/* (overview, role, refunds decision & disburse)
│   ├── staff.php              # /staff/*
│   ├── teacher.php            # /teacher/*
│   └── student.php            # /student/*
├── scripts/
│   └── bootstrap-admin.php    # CLI tạo tài khoản Admin duy nhất an toàn (BUG-06)
├── tests/
│   ├── auth03_backend_test.php
│   ├── sprint0_phase2_qa_test.php
│   ├── sprint0_phase3_tuition_qa_test.php
│   └── run-qa-tests.ps1       # Chạy toàn bộ QA backend trên DB cô lập ifbbpro_center_qa
├── sync-to-xampp.ps1          # Đồng bộ sang XAMPP trên Windows (PowerShell)
└── sync-to-xampp.sh           # Đồng bộ sang XAMPP trên Linux/macOS (Bash)
```

## 2. Chạy cục bộ

### Bước 1: Nạp cơ sở dữ liệu (17 bảng thuần DDL + Admin CLI + Dev Seed)

```bash
# 1. Tạo cấu trúc 17 bảng (thuần DDL, không ghi đè Admin)
mysql --default-character-set=utf8mb4 -u root < docs/database/schema.sql

# 2. Tạo tài khoản Admin duy nhất qua CLI
IFBBPRO_ADMIN_EMAIL="admin@ifbbpro.edu.vn" IFBBPRO_ADMIN_PASSWORD="<MatKhauManh>" php backend-php/scripts/bootstrap-admin.php

# 3. (Chỉ môi trường dev) Nạp dữ liệu mẫu 3 vai trò staff/teacher/student
mysql --default-character-set=utf8mb4 -u root < docs/database/seeds/dev_seed.sql
```

> Xem thêm quy trình nâng cấp DB cũ an toàn với script pre-check & migrations tại [docs/SPRINT-0-HANDOVER.md](../docs/SPRINT-0-HANDOVER.md).

### Bước 2: Chạy API

- **Windows (XAMPP):**
  ```powershell
  .\backend-php\sync-to-xampp.ps1
  ```
- **Linux / macOS (XAMPP):**
  ```bash
  ./backend-php/sync-to-xampp.sh
  # Hoặc truyền đường dẫn tùy chỉnh:
  # ./backend-php/sync-to-xampp.sh /opt/lampp
  ```
- **Hoặc chạy nhanh không cần copy vào `htdocs` (PHP built-in server):**
  ```bash
  php -S 127.0.0.1:8000 -t backend-php backend-php/index.php
  ```
  _(Khi chạy cổng `8000`, đặt `VITE_API_BASE_URL=http://127.0.0.1:8000` trong file `.env`.)_

Kiểm tra kết nối tại `http://localhost/ifbbpro-api/health` (hoặc `http://127.0.0.1:8000/health`).

## 3. Sao lưu & Khôi phục cơ sở dữ liệu (`HT01` / `TK02`)

```bash
# Sao lưu toàn bộ database ifbbpro_center
mysqldump -u root --single-transaction --routines --triggers ifbbpro_center > backup_ifbbpro_$(date +%Y%m%d_%H%M%S).sql

# Khôi phục vào môi trường thử nghiệm
mysql -u root -e "CREATE DATABASE IF NOT EXISTS ifbbpro_center_restore CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
mysql -u root ifbbpro_center_restore < backup_ifbbpro_YYYYMMDD_HHMMSS.sql
```

## 4. Quy ước khi thêm Endpoint mới

1. Cập nhật hợp đồng dữ liệu vào [docs/api/API-CONTRACT.md](../docs/api/API-CONTRACT.md) trước khi viết code.
2. Mọi truy vấn SQL phải dùng **PDO prepared statements**; thao tác nhạy cảm (xếp chỗ cuối, thu học phí, hoàn tiền, duyệt/khóa lịch) bắt buộc nằm trong **transaction + `SELECT ... FOR UPDATE`**.
3. Kiểm tra vai trò bằng `require_roles(...)` và kiểm tra quyền sở hữu dữ liệu trực tiếp từ MySQL (không tin dữ liệu client gửi lên).
4. Ghi nhật ký qua `write_audit_log(...)` cho mọi thao tác tạo/sửa/duyệt/hủy quan trọng.
5. Kiểm tra cú pháp PHP trước khi tạo PR:
   ```bash
   find backend-php -name '*.php' -print0 | xargs -0 -n1 php -l
   ```
