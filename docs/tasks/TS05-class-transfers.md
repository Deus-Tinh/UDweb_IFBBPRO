# TS05 — Chuyển lớp và chênh lệch học phí

## 1. Mục tiêu nghiệp vụ

- Cho phép Giáo vụ / Admin chuyển học viên từ một lượt ghi danh hiệu lực (`confirmed` hoặc `pending`) sang lớp đích (`open`/`ongoing`) cùng khóa hoặc khác khóa.
- Cập nhật sĩ số hai bên nguyên tử (lớp cũ nhả chỗ, lớp đích tăng sĩ số) và **bảo toàn toàn bộ lịch sử cũ** (`enrollments.status = 'transferred'`, giữ nguyên điểm danh và phiếu thu cũ).
- Thực thi nghiêm **Quy tắc 06**: cấn trừ nội bộ số tiền đã đóng (`credit_applied = min(transferable_credit, to_fee)`), tạo phiếu lớp mới `PT-TRF-xxxxxx` với `amount_due = additional_due` và **`amount_paid = 0`** để **không tính tiền chuyển nội bộ thành doanh thu thu mới**.
- Hỗ trợ chuyển nhiều chặng (`A -> B -> C`) bằng cách cộng dồn `prior_credit_in + source_refundable`, và hỗ trợ Giáo vụ lập tự động đề nghị hoàn khoản dư `excess_credit` (`refund_category = 'course_transfer'`) gửi Admin phê duyệt theo nguyên tắc Maker-Checker.
- Kiểm tra trùng lịch `LH04` sau khi đánh dấu lớp cũ `transferred` trong transaction nên **cho phép chuyển sang lớp khác cùng ca**, đồng thời vẫn chặn xung đột lịch với các lớp khác học viên đang học song song.

## 2. Cơ sở dữ liệu

- Migration: `docs/database/migrations/20261225_ts05_class_transfers.sql` (idempotent, nâng tổng schema lên **33 bảng**).
- Đồng bộ vào `docs/database/schema.sql`, `backend-py/tests/provision_qa_db.py`, `backend-py/tests/test_legacy_migration_qa.py`.

## 3. Backend Python (`backend-py/app/routes/class_transfers.py`)

- `GET /class-transfers/eligible-enrollments`: liệt kê các lượt ghi danh đủ điều kiện chuyển lớp.
- `GET /class-transfers/preview`: xem trước sĩ số lớp đích, `feeDelta`, `creditApplied`, `additionalDue`, `excessCredit`, `settlementType`.
- `GET /class-transfers`: lịch sử chuyển lớp (chống IDOR cho học viên).
- `POST /class-transfers`: thực hiện chuyển lớp nguyên tử dưới `schedule_mutex` + khóa hai lớp theo thứ tự ID tăng dần, ghi `CLASS_TRANSFER` vào `audit_logs`.

## 4. Frontend (`src/features/enrollments/`)

- `types/classTransfers.types.ts`, `services/classTransfersApi.ts`, `components/ClassTransferPanel.tsx`, export qua `index.ts`.
- Tích hợp tại `StaffWorkspacePage.tsx` (mục **Mở lớp & Ghi danh**).

## 5. Kiểm thử

- Backend QA: `backend-py/tests/test_ts05_class_transfers_qa.py`, `test_ts03_waitlist_qa.py`, `test_legacy_migration_qa.py` (14 → 33 bảng), `test_endpoints_smoke.py`.
- Frontend: `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build`.
