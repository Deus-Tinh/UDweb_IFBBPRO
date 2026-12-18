# Quy ước giao tiếp Frontend & Backend (API Contract)

Tài liệu thống nhất cấu trúc request/response và xử lý lỗi giữa Frontend (`src/shared/services/httpClient.ts` + `src/features/*/services/`) và Backend.

## 1. Cấu hình Base URL & Kiến trúc kết nối XAMPP MySQL

- **Cơ sở dữ liệu:** MySQL / MariaDB trên XAMPP (`localhost:3306`, database `ifbbpro_center`, file lược đồ: `docs/database/schema.sql`).
- **Luồng kết nối:** `React SPA (Vite)` → `src/shared/services/httpClient.ts` → `Backend REST API (PHP trên Apache/XAMPP hoặc Node/Express)` → `MySQL XAMPP`. Trình duyệt **không** kết nối trực tiếp vào MySQL.
- **Biến môi trường:** `VITE_API_BASE_URL` (khai báo mẫu trong `.env.example`, ví dụ `http://localhost/ifbbpro-api` nếu dùng PHP/XAMPP hoặc `http://localhost:3000/api` nếu dùng Node/Express).
- Mọi endpoint trong feature service dùng đường dẫn tương đối (ví dụ: `/courses`, `/schedules`, `/announcements`, `/consultations`), **không** hardcode domain.

### Nhóm endpoint công khai dự kiến cho cổng thông tin tĩnh

| Phương thức | Endpoint                    | Bảng MySQL tương ứng    | Mục đích                                             |
| ----------- | --------------------------- | ----------------------- | ---------------------------------------------------- |
| `GET`       | `/courses?featured=1`       | `courses`               | Lấy danh sách khóa học nổi bật                       |
| `GET`       | `/schedules?type=exam`      | `schedules`             | Lấy lịch thi đánh giá năng lực / khai giảng gần nhất |
| `GET`       | `/announcements?featured=1` | `announcements`         | Lấy danh sách thông báo học vụ nổi bật               |
| `POST`      | `/consultations`            | `consultation_requests` | Gửi yêu cầu tư vấn lộ trình / để lại email liên hệ   |

## 2. Định dạng phản hồi chuẩn (Response Envelope)

Tương ứng với `src/shared/types/common.ts`:

### Thành công (đối tượng đơn)

```json
{
  "success": true,
  "data": {},
  "message": "Optional message"
}
```

### Thành công (danh sách phân trang)

```json
{
  "success": true,
  "data": {
    "items": [],
    "meta": {
      "page": 1,
      "pageSize": 20,
      "totalItems": 0,
      "totalPages": 0
    }
  }
}
```

### Lỗi chuẩn (HTTP 4xx / 5xx)

```json
{
  "code": "VALIDATION_ERROR",
  "message": "Dữ liệu không hợp lệ",
  "details": {
    "email": ["Email không đúng định dạng"]
  }
}
```

## 3. Quy ước phân trang, tìm kiếm và lọc

- Query chuẩn: `?page=1&pageSize=20&search=<keyword>&sortBy=<field>&sortOrder=asc|desc`.
- **Cơ chế xác thực (đã chốt theo `ADR-005`):**
  - Header `Authorization: Bearer <jwt_hs256_token>` do `POST /auth/login` (Backend PHP 8.2) cấp phát.
  - Mọi endpoint bảo vệ trả `HTTP 401` khi thiếu/hết hạn token và `HTTP 403` khi sai vai trò hoặc truy cập lớp không thuộc phạm vi sở hữu.

### Danh mục Endpoint xác thực & phân quyền 4 vai trò (`backend-php/`)

| Nhóm      | Phương thức & Endpoint                                                               | Vai trò được phép           | Chức năng & Kiểm tra sở hữu                                                                                                                                                                                                                                                                                                                                                             |
| --------- | ------------------------------------------------------------------------------------ | --------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Auth      | `POST /auth/login`                                                                   | Public (Rate-limited)       | Xác thực `email` + `password` (`bcrypt` / `argon2id`), trả `token` & `user`; chặn `403 ACCOUNT_PENDING_VERIFICATION` / `403 ACCOUNT_DISABLED` / `429 TOO_MANY_ATTEMPTS`                                                                                                                                                                                                                 |
| Auth      | `POST /auth/register`                                                                | Public (Rate-limited)       | Đăng ký tài khoản học viên (`role = 'student'` khóa cứng, mật khẩu `8..128` ký tự gồm ít nhất 1 chữ cái in hoa và 1 ký tự đặc biệt, SĐT chuẩn hóa `0xxxxxxxxx`). Trả `201 ACTIVE` (kèm `token` + `user`) khi tạo mới hoàn toàn (Case A), hoặc `202 PENDING_VERIFICATION` (không cấp JWT, xếp hàng `student_link_requests` hạn `72h`) khi trùng email hồ sơ `students` có sẵn (Case B/C) |
| Auth      | `GET /auth/me`                                                                       | Đã đăng nhập (`active`)     | Trả thông tin tài khoản hiện tại + `assignedClassIds`                                                                                                                                                                                                                                                                                                                                   |
| Auth      | `POST /auth/logout`                                                                  | Đã đăng nhập (`active`)     | Đăng xuất phiên hiện tại                                                                                                                                                                                                                                                                                                                                                                |
| Admin     | `GET /admin/overview`                                                                | `admin`                     | Tổng quan toàn bộ user (kèm `accountStatus`, `verificationExpiresAt`), lớp, GV, HV, lịch, hoàn tiền và `auditLogs`                                                                                                                                                                                                                                                                      |
| Admin     | `PATCH /admin/users/:id/role`                                                        | `admin`                     | Chỉ đổi vai trò trong nhóm `staff`, `teacher`, `student`; khóa cứng Admin duy nhất (`403`) và chặn kích hoạt tài khoản `pending_verification` (`403 PENDING_VERIFICATION_LOCKED`)                                                                                                                                                                                                       |
| Admin     | `POST /admin/refunds/:id/decision`                                                   | `admin`                     | Phê duyệt (`approved`) hoặc từ chối (`rejected`) hoàn tiền; chặn tự duyệt phiếu tự tạo (`403 SELF_APPROVAL_FORBIDDEN`)                                                                                                                                                                                                                                                                  |
| Giáo vụ   | `GET /staff/overview`                                                                | `staff`, `admin`            | Dữ liệu vận hành (HV, GV, lớp, lịch, phiếu thu, đề nghị hoàn tiền)                                                                                                                                                                                                                                                                                                                      |
| Giáo vụ   | `POST /staff/students`, `/staff/classes`, `/staff/schedules`                         | `staff`, `admin`            | Tạo hồ sơ HV, mở lớp & phân công GV, xếp lịch học + ghi `audit_logs`                                                                                                                                                                                                                                                                                                                    |
| Giáo vụ   | `POST /staff/invoices/:id/collect`                                                   | `staff`, `admin`            | Thu học phí theo công nợ thực tế (`FOR UPDATE`, chặn thu vượt nợ `400 PAYMENT_EXCEEDS_BALANCE`) + ghi `audit_logs`                                                                                                                                                                                                                                                                      |
| Giáo vụ   | `POST /staff/refunds`                                                                | `staff`                     | Chỉ Giáo vụ lập đề nghị hoàn tiền (`pending`) chuyển Admin duyệt (tách biệt Maker-Checker; Admin → `403`)                                                                                                                                                                                                                                                                               |
| Giáo viên | `GET /teacher/classes`, `GET /teacher/classes/:id`                                   | `admin`, `staff`, `teacher` | Admin/Staff xem tất cả lớp (`canWrite: true/false`); Teacher chỉ xem lớp mình dạy (`403` lớp khác)                                                                                                                                                                                                                                                                                      |
| Giáo viên | `POST /teacher/classes/:id/schedules`, `PATCH /teacher/schedules/:id/checkin-toggle` | `admin`, `teacher`          | Thêm lịch học & bật/tắt cổng check-in (Admin mọi lớp, Teacher lớp mình; Staff → `403`) + ghi `audit_logs`                                                                                                                                                                                                                                                                               |
| Giáo viên | `POST /teacher/classes/:id/attendance`, `POST /teacher/classes/:id/grades`           | `admin`, `teacher`          | Chấm điểm danh & nhập điểm (Admin mọi lớp `marked_by_role='admin'`, Teacher lớp mình; Staff → `403`)                                                                                                                                                                                                                                                                                    |
| Học viên  | `GET /student/dashboard[?studentId=:id]`                                             | `admin`, `student`          | Admin xem mọi HV (`availableStudents`); Student chỉ xem lớp, lịch, điểm danh, điểm, học phí của chính mình                                                                                                                                                                                                                                                                              |
| Học viên  | `POST /student/attendance/check-in`                                                  | `admin`, `student`          | Student tự check-in khi `checkin_open = 1`; Admin check-in hộ theo `studentId` (`marked_by_role='admin'`)                                                                                                                                                                                                                                                                               |

## 4. Quy tắc thay đổi API Contract

- Không tự ý đổi tên trường, cấu trúc response hoặc HTTP status code khi chưa thông báo và cập nhật tài liệu này trước.
- Khi có endpoint mới cho từng feature, bổ sung bảng endpoint tương ứng vào mục mới bên dưới hoặc tách file `docs/api/<feature>.md`.
