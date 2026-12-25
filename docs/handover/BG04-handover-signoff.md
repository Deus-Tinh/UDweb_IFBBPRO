# BG04 · Biên bản Xác nhận Bàn giao Hệ thống (`UDweb_IFBBPRO`)

- **Mã công việc:** `BG04`
- **Tên hạng mục:** Xác nhận bàn giao mã nguồn, dữ liệu, tài liệu và quyền quản trị
- **Dự án:** Hệ thống Web Quản lý Trung tâm Ngoại ngữ (`UDweb_IFBBPRO`)
- **Phụ trách bàn giao:** Lê Duy Khánh (cùng nhóm phát triển IFBBPRO)
- **Ngày lập hồ sơ:** `2026-12-25`
- **Cổng kiểm chứng tự động bàn giao:** `backend-py/tests/test_bg04_handover_gate_qa.py`

---

## 1. Xác nhận Bàn giao Mã nguồn (Source Code)

| Hạng mục bàn giao             | Vị trí / Nhánh bàn giao                                                                        | Chi tiết kỹ thuật đã nghiệm thu                                                                                                                                                                                                  | Trạng thái |
| :---------------------------- | :--------------------------------------------------------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | :--------: |
| Kho mã nguồn Git              | `https://github.com/Deus-Tinh/UDweb_IFBBPRO` (nhánh phát triển `develop`)                      | Tuân thủ quy ước nhánh `CI01` (không push trực tiếp `main`), lịch sử commit sạch, cấu trúc thư mục theo `docs/architecture/DIRECTORY-MAP.md`.                                                                                    |   ✅ Đạt   |
| Giao diện Web (Frontend SPA)  | `src/` (`React 19.3`, `TypeScript 5.9`, `Vite 8.4`, `React Router v7`)                         | 12 feature modules (`attendance`, `auth`, `certificates`, `classes`, `courses`, `enrollments`, `grades`, `reports`, `schedules`, `students`, `teachers`, `tuition`), `typecheck` / `lint` / `format:check` / `build` sạch 0 lỗi. |   ✅ Đạt   |
| Máy chủ API (Backend FastAPI) | `backend-py/` (`Python 3.11+`, `FastAPI 0.165`, `Uvicorn 0.55`, `PyMySQL`, `Argon2`, `Bcrypt`) | 24 route modules (`backend-py/app/routes/`) và 20 core engines (`backend-py/app/core/`), cung cấp đầy đủ REST API theo `docs/api/API-CONTRACT.md`.                                                                               |   ✅ Đạt   |
| Bộ kiểm thử tự động QA/UAT    | `backend-py/tests/` (`run-qa-tests.ps1`, 38 kịch bản `test_*.py`)                              | Chạy cô lập hoàn toàn trên CSDL `*_qa` / `*_test` (chặn tuyệt đối thao tác trên CSDL `ifbbpro_center`), bao phủ UAT 4 vai trò và benchmark hiệu năng.                                                                            |   ✅ Đạt   |

---

## 2. Xác nhận Bàn giao Cơ sở dữ liệu & Dữ liệu Đầu kỳ (Database & Opening Data)

| Hạng mục bàn giao            | Đường dẫn tệp / Công cụ                        | Nội dung kiểm chứng                                                                                                                                                                                                                  | Trạng thái |
| :--------------------------- | :--------------------------------------------- | :----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | :--------: |
| Lược đồ CSDL chuẩn (37 bảng) | `docs/database/schema.sql`                     | Đầy đủ **37 bảng** InnoDB `utf8mb4` (từ nền tảng `users`..`audit_logs` đến `placement_tests`, `waitlist_entries`, `class_transfers`, `enrollment_reserves`, `certificates`, `schedule_generation_jobs`, `ai_coordinator_proposals`). |   ✅ Đạt   |
| Chuỗi Migration nâng cấp     | `docs/database/migrations/` (24 tệp `.sql`)    | Đã kiểm chứng nâng cấp idempotent từ CSDL cũ (14 bảng) lên đủ **37 bảng** qua `test_legacy_migration_qa.py`.                                                                                                                         |   ✅ Đạt   |
| Danh mục đầu kỳ Idempotent   | `docs/database/seeds/opening_catalog_seed.sql` | Khởi tạo an toàn không ghi đè: 2 cơ sở hoạt động, 6 phòng học, 6 khung giờ, 4 mốc lễ, 6 khóa học đầu kỳ.                                                                                                                             |   ✅ Đạt   |
| Công cụ khởi tạo & đối soát  | `backend-py/scripts/init_opening_data.py`      | Hỗ trợ `--apply-catalog`, `--create-role-accounts` (đọc từ biến môi trường, không hardcode mật khẩu), và `--verify` đối soát **0 phiếu thu lệch sổ cái**.                                                                            |   ✅ Đạt   |
| CSDL vận hành thử nghiệm     | `ifbbpro_center` (MariaDB)                     | Đã áp dụng đủ 37 bảng, nạp danh mục đầu kỳ và vượt qua lệnh kiểm toán `init_opening_data.py --verify` (`drifted_invoices = 0`).                                                                                                      |   ✅ Đạt   |

---

## 3. Xác nhận Bàn giao Tài liệu & Hồ sơ Kiểm thử (Documentation & Test Evidence)

| Nhóm tài liệu                 | Các tệp bàn giao chính                                                                                                                                                  | Mục đích sử dụng sau bàn giao                                                                                                                      | Trạng thái |
| :---------------------------- | :---------------------------------------------------------------------------------------------------------------------------------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------- | :--------: |
| Đặc tả yêu cầu & Kiến trúc    | `docs/requirements/SRS.md`, `docs/architecture/ARCHITECTURE.md`, `docs/architecture/DIRECTORY-MAP.md`, `docs/decisions/DECISIONS.md`                                    | Tài liệu gốc về phạm vi nghiệp vụ, thiết kế phân tầng và các quyết định kiến trúc (ADR).                                                           |   ✅ Đạt   |
| Hợp đồng API & Thiết kế CSDL  | `docs/api/API-CONTRACT.md` (§2.1 – §2.26), `docs/database/ERD.md`, `docs/database/DATA-DICTIONARY.md`, `docs/database/BUSINESS-RULES.md`                                | Chuẩn hóa toàn bộ request/response, mã lỗi, ràng buộc toàn vẹn và 15 quy tắc nghiệp vụ cốt lõi.                                                    |   ✅ Đạt   |
| Hồ sơ UAT, Hiệu năng & Đầu kỳ | `docs/tasks/NT01-uat-staff-teacher.md`, `docs/tasks/NT02-uat-student-admin.md`, `docs/tasks/TK01-performance-benchmark.md`, `docs/tasks/TK03-opening-data-checklist.md` | Minh chứng nghiệm thu đầu-cuối 4 vai trò (`NT01` 51/51, `NT02` 55/55), hiệu năng tải (`TK01` 24/24, P95 < 44ms) và đối soát đầu kỳ (`TK03` 11/11). |   ✅ Đạt   |
| Nhật ký chi tiết từng tác vụ  | `docs/tasks/*.md` (bao gồm `HS06`, `KQ02`, `KQ03`, `LH09`, `LH12`, `LH13`, `LH14`, `TS01`, `TS03`, `TS05`, `TS07/T16`, `CC01`, `QT02`, `QT03`, `QT05`)                  | Truy vết thay đổi, quy tắc kiểm thử và cách vận hành từng phân hệ chức năng.                                                                       |   ✅ Đạt   |
| Tài liệu đào tạo thực hành    | `docs/handover/BG02-role-training-guide.md` (`test_bg02_training_walkthrough_qa.py` 29/29 PASS)                                                                         | Bộ bài tập thực hành trực tiếp theo 4 vai trò (`Admin`, `Staff`, `Teacher`, `Student`) & FAQ xử lý lỗi.                                            |   ✅ Đạt   |

---

## 4. Xác nhận Bàn giao Quyền Quản trị & An ninh Vận hành (Admin Access & Security)

### 4.1. Cơ chế Bảo mật & Quản trị Đã Bàn giao

1. **Quản trị viên đơn nhất (`Single-Admin Governance`):**
   - Khởi tạo duy nhất qua CLI nội bộ `backend-py/scripts/bootstrap_admin.py` (không mở đường đăng ký Admin công khai qua web/API).
   - Hệ thống từ chối ghi đè/tạo mới nếu đã tồn tại tài khoản `admin`; đồng thời chặn Admin tự khóa hoặc tự hạ quyền chính mình (`403`).
2. **Bảo vệ Phiên & Mật khẩu:**
   - Băm mật khẩu bằng **Argon2id** (tương thích ngược xác thực Bcrypt) với chính sách độ mạnh `8..128` ký tự, bắt buộc chữ hoa và ký tự đặc biệt.
   - Cơ chế **`session_version`** tích hợp trong JWT: ngay khi Quản trị viên khóa tài khoản (`isActive = false`) hoặc đổi mật khẩu, mọi token cũ bị vô hiệu hóa tức thì (`401`).
3. **Fail-Closed trên Môi trường Production:**
   - Khi chạy với `IFBBPRO_APP_ENV=production`, máy chủ từ chối khởi động nếu `IFBBPRO_JWT_SECRET` còn dùng khóa mặc định phát triển hoặc thiếu cấu hình (`backend-py/app/config.py`).
4. **Kiểm soát Nghiệp vụ & Truy vết Kiểm toán:**
   - **Maker-Checker hoàn tiền (`Quy tắc 06`):** Giáo vụ lập đề nghị hoàn; chỉ Quản trị viên được duyệt và xác nhận giải ngân; sổ cái chỉ ghi giảm thực thu khi đã giải ngân.
   - **Chống Formula Injection (OWASP):** Toàn bộ tệp xuất báo cáo `CSV`/`XLSX` (`QT05`) trung hòa tiền tố công thức nguy hiểm (`=`, `+`, `-`, `@`).
   - **Nhật ký kiểm toán (`audit_logs`):** Ghi nhận bắt buộc các hành động nhạy cảm (khởi tạo Admin, phân quyền, khóa tài khoản, duyệt/giải ngân hoàn tiền, thu hồi chứng chỉ, duyệt đề xuất AI, xuất báo cáo).

### 4.2. Danh mục Bắt buộc Thực hiện Ngay Sau Khi Tiếp nhận Quyền Quản trị

> [!IMPORTANT]
> Đại diện Quản trị viên phía Trung tâm cần hoàn tất 5 bước xoay vòng bí mật (Secret Rotation) dưới đây ngay sau khi ký biên bản bàn giao để đảm bảo toàn quyền kiểm soát độc lập:

- [ ] **Đổi mật khẩu tài khoản Quản trị viên duy nhất (`Admin`)** thông qua chức năng đổi mật khẩu trên hệ thống để vô hiệu hóa mọi phiên đăng nhập cũ từ quá trình cài đặt/kiểm thử.
- [ ] **Sinh mới `IFBBPRO_JWT_SECRET`** (tối thiểu 64 ký tự ngẫu nhiên an toàn mật mã) và cập nhật trong biến môi trường Production (`IFBBPRO_APP_ENV=production`).
- [ ] **Đổi mật khẩu kết nối CSDL MariaDB** (`IFBBPRO_DB_USER` / `IFBBPRO_DB_PASS`) với quyền tối thiểu (`SELECT`, `INSERT`, `UPDATE`, `DELETE` trên `ifbbpro_center`, không dùng `root` khi vận hành).
- [ ] **Cấu hình `IFBBPRO_CORS_ORIGINS`** chỉ cho phép tên miền chính thức HTTPS của trung tâm.
- [ ] **Chạy kiểm toán xác nhận sau đổi cấu hình:**
  ```bash
  python3 backend-py/scripts/init_opening_data.py --verify
  ```

---

## 5. Xác nhận Bàn giao & Ký Nghiệm thu Đóng Dự án (`BG04`)

Hai bên thống nhất xác nhận toàn bộ 04 hạng mục bàn giao (**Mã nguồn**, **Cơ sở dữ liệu & Dữ liệu đầu kỳ**, **Tài liệu & Hồ sơ kiểm thử**, và **Quyền quản trị hệ thống**) đã được chuyển giao đầy đủ, đúng phạm vi và vượt qua cổng kiểm chứng tự động (`test_bg04_handover_gate_qa.py`).

| Hạng mục xác nhận                     | Tình trạng nghiệm thu | Ghi chú                                                                          |
| :------------------------------------ | :-------------------: | :------------------------------------------------------------------------------- |
| 1. Mã nguồn (Frontend + Backend + QA) |    ☐ Đã tiếp nhận     | Kho Git `UDweb_IFBBPRO` nhánh `develop`, đủ 12 feature FE & 24 route modules BE. |
| 2. CSDL (37 bảng) & Dữ liệu đầu kỳ    |    ☐ Đã tiếp nhận     | Đủ 24 migrations, `opening_catalog_seed.sql`, đối soát `drifted_invoices = 0`.   |
| 3. Tài liệu & Biên bản kiểm thử       |    ☐ Đã tiếp nhận     | Đủ SRS, API Contract, ERD, báo cáo UAT `NT01`/`NT02`, `TK01`, `TK03`, `BG02`.    |
| 4. Quyền quản trị & Bảo mật vận hành  |    ☐ Đã tiếp nhận     | Đã bàn giao tài khoản Admin duy nhất & danh mục xoay vòng khóa bí mật mục 4.2.   |

| Vai trò ký xác nhận                   | Họ và tên            | Chức vụ / Đơn vị                  | Ngày ký      | Chữ ký               |
| :------------------------------------ | :------------------- | :-------------------------------- | :----------- | :------------------- |
| **Đại diện Bên bàn giao**             | Lê Duy Khánh         | Thành viên phát triển (IFBBPRO)   | `2026-12-25` | ____________________ |
| **Đại diện Nhóm phát triển**          | Trần Đình Tình       | Trưởng nhóm phát triển (IFBBPRO)  | `2026-12-25` | ____________________ |
| **Đại diện Bên tiếp nhận (Quản trị)** | ____________________ | Quản trị viên Trung tâm Ngoại ngữ | `____-__-__` | ____________________ |
