# TS07 & T16 — Bảo lưu, Quay lại sau bảo lưu và Kiểm thử xử lý số dư một lần

## 1. Mục tiêu nghiệp vụ

- **TS07 (Quay lại sau bảo lưu):** Kiểm tra hạn bảo lưu (`expires_at`), chỗ trống lớp đích, trùng khóa (Quy tắc 02), trùng lịch học với các khóa đang học song song (Quy tắc 04 / `LH04`) và cấn trừ số dư bảo lưu khi tiếp nhận học lại.
- **T16 (Kiểm thử học lại và xử lý số dư):** Bảo đảm **Quy tắc 05** (_"Học hai khóa, bảo lưu một khóa rồi quay lại → Lớp còn lại không bị ảnh hưởng. Số dư chỉ được chuyển một lần."_) và **Quy tắc 06** (không tính số dư cấn trừ thành doanh thu thu mới).

## 2. Cơ sở dữ liệu

- Migration: `docs/database/migrations/20261225_ts07_enrollment_reserves.sql` (idempotent, nâng tổng schema lên **34 bảng**).
- Bảng `enrollment_reserves` có cờ `credit_consumed TINYINT(1)`, `UNIQUE(source_enrollment_id)` và `UNIQUE(returned_enrollment_id)` để khóa cứng nguyên tắc chuyển số dư đúng 1 lần ở cả tầng DB lẫn tầng ứng dụng.

## 3. Backend Python (`backend-py/app/routes/enrollment_reserves.py`)

- `GET /reserves?studentId=&status=`: danh sách bảo lưu kèm `isExpired`, `effectiveStatus`, `daysRemaining`, `canReturn` và chống IDOR cho học viên.
- `POST /reserves`: bảo lưu đúng 1 lượt ghi danh `confirmed` (nhả ghế lớp cũ, khóa công nợ chưa thu mà không sửa `amount_paid` thực thu, tuyệt đối không ảnh hưởng các lớp khác của học viên).
- `GET /reserves/{id}/return-preview?targetClassId=`: tính trước sĩ số lớp đích, hạn bảo lưu, cấn trừ 1 lần và khoản thu thêm.
- `POST /reserves/{id}/return`: chạy nguyên tử dưới `schedule_mutex` + khóa dòng `classes -> enrollment_reserves -> enrollments`: chặn quá hạn (`409 RESERVE_EXPIRED`), chặn tái sử dụng số dư (`409 RESERVE_CREDIT_ALREADY_USED`), kiểm tra `CLASS_FULL` & `validate_enrollment`, tạo phiếu `PT-RET-xxxxxx` với `amount_due = additionalDue, amount_paid = 0`, đánh dấu `credit_consumed = 1`, ghi `RETURN_FROM_RESERVE` vào `audit_logs`.

## 4. Frontend (`src/features/enrollments/`)

- `types/reserves.types.ts`, `services/reservesApi.ts`, `components/ReserveReturnPanel.tsx`, export qua `index.ts`.
- Tích hợp tại `StaffWorkspacePage.tsx` (mục **Mở lớp & Ghi danh**).

## 5. Kiểm thử (`T16`)

- Backend QA: `backend-py/tests/test_ts07_reserves_t16_qa.py`, `test_ts05_class_transfers_qa.py`, `test_legacy_migration_qa.py` (14 → 34 bảng), `test_endpoints_smoke.py`.
- Frontend: `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build`.
