# TS03 — Danh sách chờ theo khóa và ca

## 1. Mục tiêu nghiệp vụ

- Ghi nhận nhu cầu chờ mở lớp / chờ chỗ theo **khóa học** và **ca mong muốn** (`morning`, `afternoon`, `evening`, `weekend`, `flexible`, có thể gắn thêm cơ sở `campus_id`, khung giờ `preferred_time_slot_id` và ngày ưu tiên `preferred_days`).
- Sắp xếp thứ tự ưu tiên **FIFO** (`priority_order ASC, created_at ASC, id ASC`) theo từng cặp `(course_id, preferred_shift)`.
- Thực thi nghiêm **Quy tắc 03**: khi học viên còn ở danh sách chờ (`waiting` hoặc `notified`), hệ thống **không giữ chỗ trong bất kỳ lớp nào và không tạo phiếu thu học phí**.
- Khi Giáo vụ/Admin xếp lớp (`POST /waitlist/{id}/promote`), thực thi nguyên tử dưới khóa `schedule_mutex` + `FOR UPDATE`: kiểm tra trùng khóa (Quy tắc 02), còn chỗ (Quy tắc 03), trùng lịch/di chuyển cơ sở `LH04` (Quy tắc 04) trước khi tạo `enrollments` và `tuition_invoices`.

## 2. Cơ sở dữ liệu

- Migration: `docs/database/migrations/20261224_ts03_waitlist_entries.sql` (idempotent, nâng tổng schema lên **32 bảng**).
- Đồng bộ vào `docs/database/schema.sql`, `backend-py/tests/provision_qa_db.py`, `backend-py/tests/test_legacy_migration_qa.py`.

## 3. Backend Python (`backend-py/app/routes/waitlist.py`)

- `GET /waitlist`: danh sách chờ + vị trí FIFO `queuePosition` + thống kê `summary` + chống IDOR cho học viên.
- `POST /waitlist`: thêm vào hàng chờ (chỉ ghi `waitlist_entries`, `seatHeld=false`, `invoiceCreated=false`), ghi `CREATE_WAITLIST_ENTRY`.
- `PATCH /waitlist/{id}`: cập nhật nguyện vọng, đánh dấu `notified` (GVU/Admin) hoặc `cancelled`; chặn sửa trực tiếp sang `enrolled` (`400 USE_PROMOTE_ENDPOINT`).
- `GET /waitlist/{id}/matching-classes`: gợi ý các lớp `open`/`ongoing` cùng khóa theo sĩ số trống thời gian thực.
- `POST /waitlist/{id}/promote`: xếp học viên vào lớp đích (mặc định `confirmImmediately=true` → `confirmed` + 1 phiếu thu; hoặc `false` → `pending`, 0 phiếu thu).

## 4. Frontend (`src/features/enrollments/`)

- `types/waitlist.types.ts`, `services/waitlistApi.ts`, `components/WaitlistPanel.tsx`, export qua `index.ts`.
- Tích hợp cho Giáo vụ/Admin tại `StaffWorkspacePage.tsx` (mục **Mở lớp & Ghi danh**) và cho Học viên tự đăng ký chờ tại `StudentWorkspacePage.tsx` (mục **Đăng ký học/thi**).

## 5. Kiểm thử

- Backend QA: `backend-py/tests/test_ts03_waitlist_qa.py`, `test_legacy_migration_qa.py` (14 → 32 bảng), `test_endpoints_smoke.py`.
- Frontend: `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build`.
