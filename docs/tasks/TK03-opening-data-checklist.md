# TK03 · Quy trình Chuẩn bị Dữ liệu, Số dư Đầu kỳ và Tài khoản theo Vai trò

- **Mã công việc:** `TK03`
- **Tệp thực thi chuẩn hóa:**
  - Danh mục đầu kỳ (idempotent): `docs/database/seeds/opening_catalog_seed.sql`
  - Khởi tạo Admin duy nhất: `backend-py/scripts/bootstrap_admin.py`
  - Nạp danh mục, tạo tài khoản đầu kỳ & kiểm toán đối soát: `backend-py/scripts/init_opening_data.py`
  - Kiểm thử tự động: `backend-py/tests/test_tk03_opening_data_qa.py`

---

## 1. Quy trình Khởi tạo Vận hành Chính thức (4 bước an toàn)

### Bước 1 — Tạo Schema chuẩn 37 bảng

```bash
mariadb -u <user> -p <db_name> < docs/database/schema.sql
```

> Không sử dụng `dev_seed.sql` trên môi trường Production (chỉ dùng cho phát triển cục bộ).

### Bước 2 — Khởi tạo Tài khoản Quản trị viên duy nhất (`admin`)

```bash
IFBBPRO_ADMIN_EMAIL="admin@ifbbpro.edu.vn" \
IFBBPRO_ADMIN_PASSWORD="<MatKhauManh_8+_CoChuHoa_KyTuDacBiet>" \
IFBBPRO_ADMIN_FULLNAME="Quản trị viên Trung tâm IFBBPRO" \
python3 backend-py/scripts/bootstrap_admin.py
```

- Script đảm bảo toàn hệ thống chỉ có **01 tài khoản `admin` duy nhất** và từ chối ghi đè nếu đã tồn tại.

### Bước 3 — Nạp Danh mục đầu kỳ & Tài khoản theo 3 vai trò vận hành

```bash
IFBBPRO_INIT_STAFF_EMAIL="giaovu@ifbbpro.edu.vn" \
IFBBPRO_INIT_STAFF_PASSWORD="<MatKhauManh>" \
IFBBPRO_INIT_TEACHER_EMAIL="gv.chinh@ifbbpro.edu.vn" \
IFBBPRO_INIT_TEACHER_PASSWORD="<MatKhauManh>" \
IFBBPRO_INIT_STUDENT_EMAIL="hv.demo@ifbbpro.edu.vn" \
IFBBPRO_INIT_STUDENT_PASSWORD="<MatKhauManh>" \
python3 backend-py/scripts/init_opening_data.py --apply-catalog --create-role-accounts
```

- Danh mục được nạp idempotent gồm:
  - **2 cơ sở:** `CS1` (Nguyễn Văn Cừ), `CS2` (Điện Biên Phủ) với `travel_minutes = 20`.
  - **6 phòng học:** `P.201`, `P.204`, `P.302`, `LAB-01`, `B.101`, `B.202` đủ sức chứa & thiết bị chuẩn.
  - **6 khung giờ học:** Ca sáng (`08:00–10:00`), ca chiều (`14:00–16:00`), ca tối (`18:30–20:30`, `19:00–21:00`).
  - **4 mốc ngày lễ quốc gia** toàn trung tâm (`01/01`, `30/04`, `01/05`, `02/09`).
  - **6 chương trình ngoại ngữ chuẩn** (IELTS, TOEIC, Giao tiếp, Tiếng Nhật, Tiếng Hàn, Tiếng Trung).
- Tài khoản Giáo viên tự động gắn hồ sơ `teachers` + chứng chỉ `teacher_qualifications`; tài khoản Học viên tự động gắn hồ sơ `students`.

### Bước 4 — Nhập số dư đầu kỳ & Chạy kiểm toán đối soát (`--verify`)

- Học viên đầu kỳ có thể nhập hàng loạt qua mẫu Excel `GET /students/import-template` → `POST /students/import` (`HS06`).
- Mọi khoản công nợ học phí đầu kỳ đều phải có bút toán tương ứng trong `tuition_payments` (không sửa tay `amount_paid` bỏ qua sổ cái).
- Chạy lệnh kiểm toán trước khi mở cửa vận hành:

```bash
python3 backend-py/scripts/init_opening_data.py --verify
```

---

## 2. Checklist Nghiệm thu Dữ liệu Đầu kỳ (`TK03`)

| STT | Hạng mục kiểm tra      | Tiêu chí đạt                                                                                                 | Cách kiểm chứng                                  |
| :-: | :--------------------- | :----------------------------------------------------------------------------------------------------------- | :----------------------------------------------- |
|  1  | Lược đồ CSDL           | Đủ chính xác **37 bảng** InnoDB UTF8MB4                                                                      | `init_opening_data.py --verify`                  |
|  2  | Tài khoản Admin        | Đúng **01** tài khoản `admin` hoạt động, mật khẩu Argon2 mạnh                                                | `bootstrap_admin.py` & `--verify`                |
|  3  | Phân quyền 4 vai trò   | Đủ tài khoản `admin`, `staff`, `teacher` (có hồ sơ), `student` (có hồ sơ) đăng nhập thành công               | `test_tk03_opening_data_qa.py`                   |
|  4  | Danh mục đầu kỳ        | ≥ 2 cơ sở, ≥ 6 phòng học, ≥ 6 khung giờ, ≥ 4 ngày lễ, ≥ 6 khóa học, chạy lại không trùng                     | `--apply-catalog` & `--verify`                   |
|  5  | Đối soát số dư học phí | `0` phiếu thu lệch giữa `tuition_invoices.amount_paid / amount_refunded` và sổ cái `tuition_payments`        | `--verify` (phát hiện & chặn ngay nếu lệch ≥ 1đ) |
|  6  | An toàn bí mật         | Không commit mật khẩu Production vào Git; đặt `IFBBPRO_APP_ENV=production` & `IFBBPRO_JWT_SECRET` ≥ 32 ký tự | `app/config.py` fail-fast check                  |
