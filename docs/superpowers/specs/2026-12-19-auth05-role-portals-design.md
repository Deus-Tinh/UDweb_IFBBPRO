# AUTH05 — Cổng cá nhân 3 vai trò (`RolePortalShell` 5px), Hồ sơ cá nhân, Tự ghi danh & Đăng ký thi

- **Ngày:** 2026-12-19
- **Nhánh triển khai:** `feat/AUTH05-role-portals-profiles` (tách từ `develop`)
- **Trạng thái:** Approved for implementation

## 1. Phạm vi & Kiến trúc giao diện (`RolePortalShell`)

- Xây dựng `src/layouts/RolePortalShell.tsx` + `src/styles/role-portal.css` (không import ngược từ `src/features/*`, tuân thủ ranh giới `KI-007`).
- Áp dụng cho **3 cổng cá nhân**:
  - **Học viên** (`/student`): Tổng quan, Hồ sơ cá nhân, Đăng ký học/thi, Thi thử (mini-test Frontend), Thanh toán, Ưu đãi học phí (`HOT`), Lịch học & thi, Chuyên cần, Điểm số.
  - **Giáo viên** (`/teacher`): Tổng quan, Hồ sơ cá nhân, Lớp giảng dạy, Lịch dạy & Check-in, Điểm danh lớp, Nhập điểm. (Giữ nguyên chế độ Chỉ xem cho Giáo vụ và ngoại lệ cho Admin).
  - **Giáo vụ** (`/staff`): Tổng quan, Hồ sơ cá nhân, Hồ sơ học viên, Mở lớp & Ghi danh (kèm duyệt ghi danh `pending`), Xếp lịch học, Thu học phí & Hoàn tiền (giữ nguyên tách quyền Maker-Checker), link nhanh Theo dõi giảng dạy (`/teacher`).
- Giữ nguyên `/admin` trên `WorkspaceLayout` hiện tại để không thay đổi ngoài phạm vi.
- **Phong cách thị giác:** Bảng màu IFBBPRO (`#0b1933`, `#0d5ef4`, nền `#f5f9ff`, card `#ffffff`, viền `1px solid #d5e0f0` / `#b7c8e2`, không `box-shadow` nặng) kèm **`border-radius: 5px`** (cô lập bằng class `.rp-*` để không bị quy tắc `border-radius: 0 !important` trong `rbac.css` ghi đè).
- **Đồng bộ URL:** Dùng query param `?section=overview|profile|...` ngay trong từng trang workspace; bổ sung lối tắt **Hồ sơ cá nhân** vào menu tài khoản trên Header cổng thông tin.

## 2. Ba bất biến nghiệp vụ bắt buộc (giữ nguyên 17 bảng)

### 2.1. Ghi danh `pending` giữ chỗ, chưa cấp quyền học

- Sĩ số lớp (`studentCount`) tính cả `status IN ('confirmed', 'pending')`.
- Quyền học tập (`assignedClassIds`, `assert_student_enrolled_class`, `schedules` & `grades` trên `/student/dashboard`, danh sách học viên / điểm danh / nhập điểm trên `/teacher/classes/:id`) **chỉ mở khi `status = 'confirmed'`**.
- `GET /student/dashboard` trả `classes` gồm cả `confirmed` và `pending` để học viên theo dõi ngay trạng thái chờ duyệt trong Tổng quan & Đăng ký gần đây.
- `openClasses` và `POST /student/enrollments` dùng chung điều kiện mở đăng ký (`classes.status IN ('open', 'ongoing')`, `courses.enrollment_status = 'open'`, còn chỗ). Backend khóa dòng lớp (`FOR UPDATE`) rồi kiểm tra lại sĩ số để 2 yêu cầu tranh chỗ cuối chỉ 1 người thành công.
- Đăng ký lại sau khi bị hủy: cập nhật lại chính dòng `cancelled → pending` (tuân thủ `UNIQUE(student_id, class_id)`). Giữ nguyên ý nghĩa và chặn ghi đè đối với `reserved` và `transferred` (`409 ENROLLMENT_STATUS_LOCKED`).

### 2.2. Đăng ký thi có định danh học viên & khóa chống trùng DB

- Mở rộng `consultation_requests` thêm `student_id INT UNSIGNED NULL`, `exam_schedule_id INT UNSIGNED NULL`, khóa ngoại `ON DELETE SET NULL`, và `UNIQUE KEY uq_consultation_student_exam (student_id, exam_schedule_id)` — các dòng tư vấn cũ giữ `NULL`, nhãn `[EXAM:<code>]` chỉ dùng để hiển thị.
- `POST /student/exam-registrations` lấy `student_id` từ phiên đăng nhập (chỉ Admin mới truyền `studentId` hộ), khóa dòng `schedules FOR UPDATE` kiểm tra `schedule_type = 'exam'`, `registration_status IN ('open', 'closing_soon')`, `session_status NOT IN ('cancelled', 'rescheduled', 'completed')`, và chưa đến giờ bắt đầu (`start_dt > now`, múi giờ `Asia/Ho_Chi_Minh`).
- Giao diện hiển thị rõ trạng thái **"Đã gửi đăng ký"** (do chưa có bước xác nhận suất thi riêng).

### 2.3. Chốt học phí tại thời điểm gửi đơn & duyệt ghi danh idempotent

- Bổ sung `enrollments.quoted_fee INT UNSIGNED NULL` để lưu mức `courses.promo_fee` ngay lúc học viên gửi đơn.
- `POST /staff/enrollments/:id/decision` (`confirmed` | `cancelled`):
  - Khóa dòng `enrollments FOR UPDATE`.
  - **Idempotent:** gửi lại cùng quyết định trả `200` với kết quả đã có (kèm thông tin hóa đơn nếu `confirmed`); quyết định ngược lại trên dòng không còn `pending` trả `409 ENROLLMENT_ALREADY_DECIDED`.
  - Khi duyệt `confirmed`: trong cùng transaction chuyển `pending → confirmed`, tính `amount_due = COALESCE(quoted_fee, courses.promo_fee)`, sinh **duy nhất 1** phiếu thu `tuition_invoices` trạng thái `unpaid` với `due_date = hôm nay + 7 ngày` (`Asia/Ho_Chi_Minh`) và mã ổn định `PT-ENR-<enrollment_id:06d>`, kèm `record_audit_log_strict`.

## 3. Đặc tả `AUTH05` (Hồ sơ cá nhân & Đổi mật khẩu)

- **Nguồn dữ liệu từng trường (`GET /auth/profile`):**
  - Ưu tiên `students.phone` / `teachers.phone` khi `users.phone` là `NULL` (tương tự `address`, `bio` của `teachers`).
  - Khi sửa qua `PATCH /auth/profile`, đồng bộ 2 chiều giữa `users` và `students`/`teachers`.
- **Ngữ nghĩa partial `PATCH /auth/profile`:** Phân biệt bỏ qua khóa với gửi `null`/`""`; với `student`/`teacher` chặn `400 VALIDATION_ERROR` khi gửi `phone: null` (hoặc `""`) và `specialization: null` (do ràng buộc `NOT NULL` trong DB).
- **Tính % hoàn thiện hồ sơ:** Chỉ đếm trường bắt buộc theo vai trò; `idCardNumber` (CCCD/CMND) là tùy chọn và **loại khỏi mẫu số**.
  - `student`: `fullName`, `phone`, `dateOfBirth`, `address` (4 trường).
  - `teacher`: `fullName`, `phone`, `specialization`, `qualification`, `bio` (5 trường).
  - `staff`: `fullName`, `phone`, `department`, `address` (4 trường).
  - `admin`: `fullName`, `phone`, `department` (3 trường).
- **Audit an toàn PII:** Chỉ ghi **tên các trường đã thay đổi** vào `audit_logs`, không ghi giá trị CCCD/địa chỉ/ngày sinh dạng rõ.
- **Đổi mật khẩu (`POST /auth/change-password`):**
  - Tái sử dụng validator `AUTH03` (`8..128` ký tự, 1 chữ hoa + 1 ký tự đặc biệt), `hash_user_password` / `verify_user_password`.
  - Cập nhật có điều kiện theo `session_version` đã xác thực (`WHERE id = %s AND session_version = %s`), kiểm tra `rowcount == 1` (trùng đồng thời trả `409 SESSION_CONFLICT`).
  - Ghi rõ mọi JWT cũ hết hiệu lực (`401 SESSION_INVALIDATED`); frontend lưu JWT mới **trước** khi gọi lại `/auth/me`.

## 4. Migration & Kiểm thử

- Migration idempotent `docs/database/migrations/20261219_auth05_profiles_and_registrations.sql` (không chứa `USE`/`CREATE DATABASE`/`CREATE PROCEDURE`), đồng bộ `docs/database/schema.sql` (đúng **17 bảng**).
- `dev_seed.sql` bổ sung 2 kỳ thi cố định (`EX-IEL-MOCK1`, `EX-TOE-MOCK2`) dùng ngày tương đối (`DATE_ADD(CURDATE(), INTERVAL ... DAY)`).
- Suite kiểm thử mới: `backend-py/tests/test_auth05_profiles_and_enrollment_qa.py`, mở rộng `test_legacy_migration_qa.py` (chạy migration 2 lần), và unit checks Frontend (`profileCompletion.check.ts`, `mockTests.check.ts`).
- `KI-006` chỉ được đóng sau khi đã kiểm tra thực tế luồng chỉnh hồ sơ và đổi mật khẩu trên giao diện.
