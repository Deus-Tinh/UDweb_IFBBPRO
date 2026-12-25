# LH13 — Bộ tối ưu lịch theo kỳ

## 1. Mục tiêu nghiệp vụ (Quy tắc 10)

- Tối ưu lịch đồng loạt cho nhiều lớp theo kỳ, theo cơ sở hoặc theo danh sách lớp đã chọn.
- **Thỏa mãn 100% ràng buộc cứng trước khi xét mục tiêu mềm:** sức chứa phòng, thiết bị khóa học, chuyên môn giáo viên, ngày học cơ sở, ngày nghỉ lễ (`holidays`), khóa phòng (`room_closures`), lịch rảnh/bận (`teacher_availability`), nghỉ phép đã duyệt (`LH09`), giới hạn giờ dạy ngày/tuần (`LH04`), không trùng phòng/giáo viên/học viên, và thời gian di chuyển giữa cơ sở (`travel_minutes`).
- **Mục tiêu mềm (chỉ xếp hạng trong các phương án hợp lệ):** ưu tiên giữ nguyên phòng/giáo viên hiện tại của lớp (giảm đổi phòng), cân bằng tải giờ dạy giữa các giáo viên, chọn phòng vừa khít sức chứa.
- **Minh bạch lớp chưa xếp được & không tự công bố:** liệt kê lý do cụ thể cho từng lớp chưa xếp được; khi áp dụng (`POST /schedule-optimizer/jobs/{id}/apply`), kiểm tra lại toàn bộ ràng buộc cứng `LH04` dưới `schedule_mutex` và chỉ lưu thành bản nháp `LH07` (`schedule_versions.status = 'draft'`).

## 2. Cơ sở dữ liệu

- Migration: `docs/database/migrations/20261225_lh13_schedule_generation_jobs.sql` (idempotent, nâng tổng schema lên **36 bảng**).
- Đồng bộ vào `docs/database/schema.sql`, `backend-py/tests/provision_qa_db.py`, `backend-py/tests/test_legacy_migration_qa.py`.

## 3. Backend Python (`backend-py/`)

- Engine tối ưu & benchmark quy mô lớn: `backend-py/app/core/term_optimizer.py` (`solve_term_schedule`, `run_db_term_optimization`, `run_scale_benchmark`).
- API routes (`backend-py/app/routes/schedule_optimizer.py`):
  - `GET /schedule-optimizer/jobs`, `GET /schedule-optimizer/jobs/{id}` (`admin`, `staff`)
  - `POST /schedule-optimizer/jobs` (`admin`, `staff`)
  - `POST /schedule-optimizer/jobs/{id}/apply` (`admin`, `staff`)

## 4. Frontend (`src/features/schedules/`)

- `types/optimizer.types.ts`, `services/optimizerApi.ts`, `components/TermOptimizerPanel.tsx`, export qua `index.ts`.
- Tích hợp thành tab **Tối ưu cả kỳ (LH13)** trong mục **Xếp lịch học** của `StaffWorkspacePage.tsx`.

## 5. Kiểm thử & Benchmark Quy tắc 10

- Backend QA: `backend-py/tests/test_lh13_term_optimizer_qa.py` (bao gồm benchmark **50 giáo viên, 1.000 học viên, 100 lớp × 36 buổi = 3.600 buổi** ở cả kịch bản đủ 20 phòng và thiếu còn 5 phòng), `test_legacy_migration_qa.py` (14 → 36 bảng), `test_endpoints_smoke.py`.
- Frontend: `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build`.
