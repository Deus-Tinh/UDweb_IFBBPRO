# LH07 — Duyệt và khóa lịch

- **Phụ trách:** Trần Đình Tình
- **Nhánh:** `feat/LH07-schedule-approval` từ `origin/develop@c2fdd95`, kế thừa sáu commit LH01–LH06 đến `1ce9a96`.
- **Worktree:** Thư mục làm việc chính
- **Trạng thái:** In Review (chờ nghiệm thu)
- **Cập nhật:** 2026-12-21

## 1. Mục tiêu

Giáo vụ xem, sửa, duyệt và công bố lịch. Lưu phiên bản, người thực hiện, lý do và thời điểm. Khóa từng buổi đã chốt, chỉ Admin mở khóa có lý do. [Master Plan, dòng 43](https://docs.google.com/spreadsheets/d/1GJ9gFG3_NC-c2vDFVSfrBf9gmbZjo8zwCpQEYmU-nlc/edit#gid=1585360531&range=D43:I43) đã ghi nhận người phụ trách và trạng thái **Đã xử lý**.

## 2. Phạm vi

Lịch học của lớp, quyền Giáo vụ và Admin, lịch sử. Không xếp lại hàng loạt (LH08), không gửi thông báo, không thay đổi lịch thi.

## 3. Phụ thuộc

LH01–LH06, đặc biệt bộ sinh lịch, kiểm tra xung đột, điều chỉnh và thời khóa biểu.

## 4. Tệp dự kiến

- Backend trong `backend-py/app/core/schedule_*.py` và `routes/staff.py`, kiểm thử trong `backend-py/tests/`.
- Giao diện trong `src/features/schedules/` và hai trang `StaffWorkspacePage`, `AdminWorkspacePage`.
- `docs/database/schema.sql`, migration LH07, `docs/api/API-CONTRACT.md` và `README.md`. Không đổi router, shared, CSS toàn cục hay dependency.

## 5. Triển khai

- Giao diện Giáo vụ lưu nháp một buổi hoặc lịch tự động cả khóa rồi mở đúng lớp ở **Duyệt và công bố**. Có thể sửa tên, ngày, giờ từng buổi, xem lại phiên bản cũ, bỏ nháp, duyệt và công bố. Bản đã duyệt nếu sửa phải duyệt lại.
- Mỗi thao tác tạo một dòng mới theo lớp. Khóa lớp và đối chiếu số phiên bản trong giao dịch dưới `schedule_mutex` để loại yêu cầu cũ và chống công bố trùng. Kiểm tra lại phòng, ca, ngày nghỉ, giáo viên và các ràng buộc của LH04 trước khi ghi cả đợt. Không đưa lý do vào nội dung buổi công khai.
- Khóa buổi đã chốt sẽ đóng check-in và áp dụng các ràng buộc có sẵn của điểm danh và LH05. Chỉ Admin mở khóa. Hai thao tác đều yêu cầu lý do và có nhật ký.

## 6. Tệp thay đổi

- `backend-py/app/core/` gồm `schedule_approval.py` (phiên bản và duyệt), `schedule_generation.py` (sinh nháp), `calendar.py` (đọc khoảng nghỉ chung cho cả đợt), `schedule_helpers.py` (chặn thêm buổi khi chờ duyệt) và `schedule_adjustments.py` (khóa và mở khóa).
- `backend-py/app/routes/staff.py` và `schedule_adjustments.py` bổ sung API và kiểm tra quyền.
- `backend-py/tests/` gồm `provision_qa_db.py`, `run-qa-tests.ps1`, `schedule_qa.py`, `test_legacy_migration_qa.py`, `test_lh03_generation_qa.py`, `test_lh07_approval_qa.py` để kiểm tra nâng cấp, phân quyền, đồng thời và giao dịch.
- `src/features/schedules/` gồm `components/ScheduleReviewPanel.tsx`, `SessionLockButton.tsx`, `CatalogDialog.tsx`, `ScheduleGenerator.tsx`, `SessionAdjustmentsTable.tsx`, `generation.css`, `services/approval.ts`, `types/approval.ts`, `hooks/useGeneration.ts`, `utils/adjustments.ts`, `tests/adjustments.check.ts` và `index.ts`. Kết nối tại `src/pages/StaffWorkspacePage.tsx` và `src/pages/AdminWorkspacePage.tsx`.
- Lược đồ, migration, hợp đồng API, hướng dẫn chạy và tài liệu task này.

## 7. API và dữ liệu

Xem [API mục 2.12](../api/API-CONTRACT.md#212-duyệt-công-bố-và-khóa-lịch-lh07). Chạy [migration LH07](../database/migrations/20261221_lh07_schedule_versions.sql) sau LH05 khi nâng cấp. Tạo thêm bảng `schedule_versions` (26 bảng), không ghi lại lịch cũ. Từ LH07, `POST /staff/schedules/generate` lưu nháp và trả số phiên bản. Ngày kết thúc lớp và các buổi chỉ thay đổi khi công bố.

## 8. Kiểm thử

- `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build` và `git diff --check` đạt, exit code 0. Cả 5 kiểm tra Vite SSR của schedules đạt. Vite cảnh báo dung lượng JS (779,35 kB, gzip 202,58 kB).
- `backend-py/tests/run-qa-tests.ps1` trên MariaDB 10.4.32 cô lập, 14/14 suite, 699/699 kiểm tra đạt, exit code 0. Riêng LH07 102/102, LH03 56/56, nâng cấp DB 19/19. Đã thử công bố đồng thời, sửa bản đã duyệt, dữ liệu lỗi thời, thay đổi ca, ngày nghỉ, phòng bị đặt, hoàn tác khi lỗi audit, khóa điểm danh và kiểm tra quyền cả bốn vai trò.
- Chrome, Vite và FastAPI trên DB QA riêng. Lưu nháp buổi lẻ, sửa, xem lại bản cũ, duyệt, công bố, khóa dưới vai trò Giáo vụ và mở lại bằng Admin. Sinh 6 buổi tự động, duyệt và công bố, lọc lại đủ 6 buổi. Kiểm tra màn hình 390 px và 1440 px.

## 9. Giới hạn

Xem [KI-012](../known-issues/KNOWN-ISSUES.md) về cảnh báo kích thước gói giao diện.

Mỗi lớp xử lý một lịch nháp tại một thời điểm. Các API thêm trực tiếp từng buổi từ trước LH07 vẫn có hiệu lực tức thì nếu lớp không có lịch chờ xử lý. Giao diện Giáo vụ mới luôn đi qua bản nháp. Các buổi đã công bố tiếp tục điều chỉnh theo LH05. Xếp lại nhiều buổi bị ảnh hưởng thuộc LH08.

## 10. Bàn giao

Review sau [PR LH06 #16](https://github.com/Deus-Tinh/UDweb_IFBBPRO/pull/16). Kiểm tra **Giáo vụ → Xếp lịch học → Duyệt và công bố** và **Admin → Tất cả lớp & lịch học**. Sao lưu trước khi nâng cấp DB đang dùng và triển khai đồng bộ backend, frontend. Theo dõi [PR LH07 #17 vào develop](https://github.com/Deus-Tinh/UDweb_IFBBPRO/pull/17).
