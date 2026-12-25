# CC01 — Xác nhận hoàn thành khóa học và Chứng chỉ

## 1. Mục tiêu nghiệp vụ

- Rà soát điều kiện hoàn thành khóa học tự động theo từng khóa (**Quy tắc 07 & T18**):
  - Tỷ lệ chuyên cần thực học từ engine `KQ03` (`load_class_attendance_analytics`, **bỏ qua buổi hủy/dời**) phải đạt `>= courses.min_attendance_percent` (và có ít nhất 1 buổi đã điểm danh).
  - Có đầy đủ điểm thành phần bắt buộc theo trọng số khóa (`midterm_weight > 0` yêu cầu `midterm_score`, `final_weight > 0` yêu cầu `final_score`) — **không chốt khi thiếu điểm bắt buộc**.
  - Điểm tổng kết có trọng số `>= courses.passing_score`.
- Cấp chứng chỉ với mã xác thực duy nhất (`CERT-YYYY-xxxxx-XXXX`), lưu snapshot điểm & chuyên cần tại thời điểm cấp, chặn cấp trùng (`409 CERTIFICATE_ALREADY_ISSUED`).
- Cung cấp tra cứu xác thực công khai không lộ thông tin nhạy cảm (`phone`/`email`), cho phép in chứng chỉ A4 ngang và phân quyền thu hồi chỉ dành cho `admin`.

## 2. Cơ sở dữ liệu

- Migration: `docs/database/migrations/20261225_cc01_certificates.sql` (idempotent, nâng tổng schema lên **35 bảng**).
- Đồng bộ vào `docs/database/schema.sql`, `backend-py/tests/provision_qa_db.py`, `backend-py/tests/test_legacy_migration_qa.py`.

## 3. Backend Python (`backend-py/app/routes/certificates.py`)

- `GET /certificates/verify?code=`: tra cứu xác thực công khai không cần đăng nhập (không lộ SĐT/email).
- `GET /certificates/eligibility?classId=&enrollmentId=`: đối chiếu điều kiện hoàn thành của từng học viên trong lớp (`admin`/`staff`).
- `GET /certificates`: danh sách chứng chỉ (`admin`/`staff`, `student` chỉ xem của chính mình — chống IDOR).
- `POST /certificates`: cấp chứng chỉ sau khi kiểm tra nghiêm ngặt điều kiện đạt (`409 CERTIFICATE_NOT_ELIGIBLE`), ghi `ISSUE_CERTIFICATE`.
- `POST /certificates/{id}/revoke`: thu hồi chứng chỉ bắt buộc có lý do (chỉ `admin`), ghi `REVOKE_CERTIFICATE`.

## 4. Frontend (`src/features/certificates/`)

- `types/certificates.types.ts`, `services/certificatesApi.ts`, `components/CertificatesPanel.tsx` (kèm in A4 & tra cứu mã chứng chỉ), export qua `index.ts`.
- Tích hợp cho Giáo vụ/Admin tại `StaffWorkspacePage.tsx` (mục **Khóa học & Đánh giá**) và cho Học viên tại `StudentWorkspacePage.tsx` (mục **Điểm số**).

## 5. Kiểm thử

- Backend QA: `backend-py/tests/test_cc01_certificates_qa.py`, `test_ts07_reserves_t16_qa.py`, `test_legacy_migration_qa.py` (14 → 35 bảng), `test_endpoints_smoke.py`.
- Frontend: `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build`.
