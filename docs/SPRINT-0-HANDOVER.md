# Bàn giao Nền tảng Dự án — IFBBPRO Sprint 0 Handover

Tài liệu bàn giao kỹ thuật tổng hợp sau khi hoàn thành **Sprint 0 (Phiên 1 → Phiên 3)** trên nhánh `feat/AUTH03-auth-modal-register`, nhằm giúp các thành viên trong nhóm nắm rõ trạng thái nền tảng, các lỗi đã khắc phục, cấu trúc database 17 bảng, quy trình cài đặt/nâng cấp an toàn và những hạng mục còn tồn đọng trước khi bắt đầu phát triển song song từ Sprint 1.

---

## 1. Trạng thái tổng thể & Git Baseline

- **Repository:** `https://github.com/Deus-Tinh/UDweb_IFBBPRO.git`
- **Nhánh chứa code Sprint 0:** `feat/AUTH03-auth-modal-register` (đang chứa toàn bộ thay đổi `AUTH03` + Sprint 0 Phiên 1–3; **chưa push lên remote / chưa tạo PR / chưa merge vào `develop` hay `main`**).
- **Nhánh `develop` (`b896801`) & `main` (`ea75059`):** Giữ nguyên sạch, không bị commit đè trực tiếp.
- **Worktree riêng `docs/DOCS01-plan-tracking` (`c016a73`):** Giữ nguyên, không xâm phạm.
- **Môi trường lưu ý:** Toàn bộ migration & kiểm thử Sprint 0 Phiên 2–3 đã được chạy và xác minh thực tế trên **database QA cô lập `ifbbpro_center_qa`** (từ bản backup `D:\xampp\tmp\ifbbpro_backups\ifbbpro_center_pre_sprint0.sql`) và **database cài mới tạm `ifbbpro_center_fresh_test`** (đã dọn sau kiểm thử). Database dev local chính **`ifbbpro_center`** và thư mục Apache **`D:\xampp\htdocs\ifbbpro-api`** cố ý được giữ nguyên chưa đè tự động (xem Mục 5 bên dưới để áp dụng có kiểm soát khi sẵn sàng).

---

## 2. Các lỗi nền tảng đã sửa (`BUG-01` .. `BUG-07`)

| Mã lỗi       | Mô tả ngắn                                                                                     | Cách xử lý đã triển khai                                                                                                                                                                                                                                                                                                                                                         |
| ------------ | ---------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`BUG-01`** | `attendance.session_date` không khớp ngày buổi học                                             | Chặn frontend gửi ngày lệch buổi (`400 SESSION_DATE_MISMATCH`), backend luôn trích `session_date` và `class_id` từ `schedules` trên DB; sửa dữ liệu `dev_seed.sql`; bổ sung script chẩn đoán `20261218_bug01_attendance_remediation_check.sql`.                                                                                                                                  |
| **`BUG-02`** | Giáo viên dễ chấm nhầm buổi ở tương lai (`schedules[length - 1]`)                              | Bổ sung `pickDefaultAttendanceSchedule()` (ưu tiên buổi đang diễn ra / mở check-in, không bao giờ tự chọn buổi tương lai) + dropdown chọn đúng buổi học cụ thể trong `TeacherWorkspacePage`.                                                                                                                                                                                     |
| **`BUG-03`** | Buổi quá hạn / chưa bắt đầu / bị hủy vẫn mở check-in theo cờ `checkin_open`                    | Chuẩn hóa múi giờ `Asia/Ho_Chi_Minh` (`+07:00`) ở PHP & PDO; tạo `schedule_helpers.php` tính `effectiveCheckinOpen`, `canTeacherMarkAttendance`, `canTeacherOpenCheckin` theo `[start_at, end_at]`; chặn mở check-in ngoài khung giờ; Admin ngoại lệ bắt buộc `overrideReason` + `audit_logs`.                                                                                   |
| **`BUG-04`** | `attendance` khóa theo `(class_id, student_id, session_date)` làm ghi đè khi có >= 2 buổi/ngày | Mở rộng bảng `schedules` (`start_at`, `end_at`, `session_status`, `is_locked`, `makeup_for_schedule_id`), nâng `attendance.schedule_id` lên `NOT NULL` (`ON DELETE RESTRICT`) và chuyển khóa duy nhất sang `UNIQUE(schedule_id, student_id)`.                                                                                                                                    |
| **`BUG-05`** | Hoàn một phần đánh dấu hóa đơn `refunded` và khóa các lần hoàn sau                             | Giữ nguyên `amount_due`, `amount_paid`; thêm `tuition_invoices.amount_refunded` & trạng thái `partially_refunded`; tạo sổ cái thu-chi bất biến **`tuition_payments`** (`payment` / `refund`, `pending_payout` → `disbursed` qua `POST /admin/refunds/:id/disburse`), khóa dòng đơn điệu `tuition_invoices -> refund_requests` và giữ nguyên nguyên tắc Maker-Checker (`AUTH02`). |
| **`BUG-06`** | `schema.sql` cũ có `ON DUPLICATE KEY UPDATE` đè Admin                                          | Tách `schema.sql` thành thuần DDL; tách dữ liệu mẫu sang `docs/database/seeds/dev_seed.sql` (không chứa Admin); tạo Admin duy nhất qua CLI an toàn `backend-php/scripts/bootstrap-admin.php`.                                                                                                                                                                                    |
| **`BUG-07`** | Đổi vai trò trong `PATCH /admin/users/:id/role` không kiểm tra hồ sơ & không thu hồi JWT cũ    | Bổ sung `users.session_version` đưa vào JWT (`ver`) trả `401 SESSION_INVALIDATED` ngay khi đổi quyền/khóa; nâng `teachers.user_id` lên `UNIQUE`; chuyển API đổi quyền sang Transaction `FOR UPDATE` bắt buộc có hoặc gắn hồ sơ `teachers`/`students` có sẵn (không tạo hồ sơ giả, giữ nguyên lịch sử cũ).                                                                        |

---

## 3. Cơ sở dữ liệu hiện tại (**17 bảng** — InnoDB, `utf8mb4_unicode_ci`)

17 bảng đã triển khai trong `docs/database/schema.sql`:

1. `users` _(thêm `account_status`, `verification_expires_at`, `session_version`)_
2. `students` _(`UNIQUE(user_id)`)_
3. `teachers` _(`UNIQUE(user_id)`)_
4. `courses`
5. `classes`
6. `schedules` _(thêm `start_at`, `end_at`, `session_status`, `is_locked`, `makeup_for_schedule_id`)_
7. `enrollments`
8. `tuition_invoices` _(thêm `amount_refunded`, trạng thái `partially_refunded`)_
9. `refund_requests` _(thêm `refund_category`, `disbursed_at`, `fk_refund_invoice ON DELETE RESTRICT`)_
10. **`tuition_payments`** _(mới — sổ cái thu-chi bất biến theo từng giao dịch)_
11. `attendance` _(`schedule_id NOT NULL`, `UNIQUE(schedule_id, student_id)`)_
12. `grades`
13. `announcements`
14. `consultation_requests`
15. `audit_logs`
16. `student_link_requests`
17. `auth_rate_limits`

> Thiết kế các bảng mở rộng cho Sprint 1–7 (`academic_terms`, `intakes`, `campuses`, `rooms`, `time_slots`, `holidays`, `teacher_availability`, `teacher_qualifications`, `session_assignments`, `teacher_leave_requests`, `substitution_requests`, `teacher_timesheets`, `session_logs`, `notifications`, `schedule_versions`, `schedule_generation_jobs`) đã chốt tại `docs/database/ERD.md`, `DATA-DICTIONARY.md` và `BUSINESS-RULES.md`.

---

## 4. Hướng dẫn cài đặt mới cho thành viên (Fresh Install)

1. **Clone & cài Frontend:**
   ```powershell
   git clone -b develop https://github.com/Deus-Tinh/UDweb_IFBBPRO.git
   cd UDweb_IFBBPRO
   npm install
   Copy-Item .env.example .env
   npm run dev
   ```
2. **Bật Apache + MySQL trong XAMPP** (`D:\xampp`), tạo DB 17 bảng từ `docs/database/schema.sql`:
   ```powershell
   D:\xampp\mysql\bin\mysql.exe --default-character-set=utf8mb4 -u root -e "SOURCE docs/database/schema.sql;"
   ```
3. **Khởi tạo Admin duy nhất qua CLI:**
   ```powershell
   $env:IFBBPRO_ADMIN_EMAIL = "admin@ifbbpro.edu.vn"
   $env:IFBBPRO_ADMIN_PASSWORD = "<MatKhau_8Den128KyTu_1Hoa_1DacBiet>"
   D:\xampp\php\php.exe backend-php\scripts\bootstrap-admin.php
   ```
4. **(Chỉ môi trường dev) Nạp dữ liệu mẫu:**
   ```powershell
   D:\xampp\mysql\bin\mysql.exe --default-character-set=utf8mb4 -u root -e "SOURCE docs/database/seeds/dev_seed.sql;"
   ```
5. **Đồng bộ Backend PHP vào Apache XAMPP:**
   ```powershell
   .\backend-php\sync-to-xampp.ps1
   ```
   Kiểm tra `http://localhost/ifbbpro-api/health` trả HTTP `200`.

---

## 5. Quy trình nâng cấp Database local cũ (`ifbbpro_center`) & Sync XAMPP

Khi người phụ trách duyệt áp dụng Sprint 0 từ QA sang `ifbbpro_center` local:

1. **Sao lưu ngoài repo:**
   ```powershell
   New-Item -ItemType Directory -Force D:\xampp\tmp\ifbbpro_backups | Out-Null
   D:\xampp\mysql\bin\mysqldump.exe --default-character-set=utf8mb4 --routines --triggers --single-transaction -u root ifbbpro_center --result-file=D:\xampp\tmp\ifbbpro_backups\ifbbpro_center_before_upgrade.sql
   ```
2. **Chạy 2 script chẩn đoán trước (`read-only`) để kiểm tra dữ liệu cũ:**
   ```powershell
   $mysql = 'D:\xampp\mysql\bin\mysql.exe'
   (Get-Content -Raw -Encoding UTF8 'docs\database\migrations\20261218_bug01_attendance_remediation_check.sql') | & $mysql -u root --default-character-set=utf8mb4 ifbbpro_center
   (Get-Content -Raw -Encoding UTF8 'docs\database\migrations\20261218_bug05_tuition_reconciliation_check.sql') | & $mysql -u root --default-character-set=utf8mb4 ifbbpro_center
   ```
   _(Lưu ý `KI-008` và `KI-010`: kiểm tra và đối soát thủ công nếu còn 2 dòng `attendance.id = 1, 2` lệch ngày hoặc `tuition_invoices.id = 1` lệch `payment_status = 'refunded'` theo mẫu ghi chú trong 2 file pre-check.)_
3. **Áp dụng migration theo đúng thứ tự (`20261217` nếu chưa chạy -> `20261218_schedules` -> `20261218_tuition`):**
   ```powershell
   (Get-Content -Raw -Encoding UTF8 'docs\database\migrations\20261218_sprint0_schedules_attendance_profiles.sql') | & $mysql -u root --default-character-set=utf8mb4 ifbbpro_center
   (Get-Content -Raw -Encoding UTF8 'docs\database\migrations\20261218_sprint0_tuition_partial_refund.sql') | & $mysql -u root --default-character-set=utf8mb4 ifbbpro_center
   ```
4. **Đồng bộ `backend-php/` sang `D:\xampp\htdocs\ifbbpro-api`:**
   ```powershell
   .\backend-php\sync-to-xampp.ps1
   ```

---

## 6. Hướng dẫn chạy kiểm thử (QA) cô lập

- **Backend QA (3 bộ test trên `ifbbpro_center_qa` + PHP built-in server cổng `18080`, KHÔNG đụng `ifbbpro_center`):**
  ```powershell
  .\backend-php\tests\run-qa-tests.ps1
  ```
- **Kiểm tra cú pháp PHP toàn bộ backend:**
  ```powershell
  Get-ChildItem -Path backend-php -Recurse -Filter *.php | ForEach-Object { D:\xampp\php\php.exe -l $_.FullName }
  ```
- **Frontend Unit Tests (Vite SSR Node 24) & Quality Gates:**
  ```powershell
  npm run typecheck
  npm run lint
  npm run format:check
  npm run build
  ```

---

## 7. Những phần còn tồn đọng & Lưu ý phối hợp

- **Danh mục tồn đọng chính thức:** Xem chi tiết tại `docs/known-issues/KNOWN-ISSUES.md` (`KI-001`..`KI-010`), trong đó trọng tâm Sprint 1 là **`AUTH04` (`KI-004`)**, **`AUTH05` (`KI-006`)**, xác minh email Production (`KI-005`), tách `WorkspaceShellPage` (`KI-007`), chốt ngưỡng phút check-in chính thức (`KI-009`) và đối soát dữ liệu local cũ (`KI-008`, `KI-010`).
- **Google Sheets Master Plan (`1GJ9gFG3_NC-c2vDFVSfrBf9gmbZjo8zwCpQEYmU-nlc`):** Do môi trường CLI không có MCP Google Sheets, cần người phụ trách đồng bộ trạng thái hoàn thành Sprint 0 & nhận task Sprint 1 trên sheet trước khi chia việc.
- **File dùng chung cần phối hợp trước khi sửa (`AGENTS.md`):**
  - `src/app/router.tsx`, `src/layouts/WorkspaceLayout.tsx`, `src/styles/global.css`, `src/shared/*`, `package.json`, `docs/api/API-CONTRACT.md`, `docs/database/schema.sql`.
- **Module sẵn sàng bắt đầu phát triển ngay sau khi merge `feat/AUTH03-auth-modal-register` vào `develop`:**
  - `AUTH04` (duyệt `student_link_requests`), `AUTH05` (hồ sơ cá nhân), `students`, `teachers`, `courses`, `classes`, `tuition` (đã có `tuition_payments`), `attendance`/`schedules` (đã chuẩn theo buổi).
