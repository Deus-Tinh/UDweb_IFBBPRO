# LH02 — Cấu hình ca học và lịch nghỉ lễ

- **Phụ trách:** Tran Dinh Tinh (Deus-Tinh), Codex hỗ trợ theo yêu cầu
- **Nhánh:** `feat/LH02-time-slots-holidays`, từ `develop@c2fdd95` và kế thừa commit LH01 `0da0ceb`
- **Worktree:** Thư mục làm việc chính
- **Trạng thái:** In Review (chờ người phụ trách nghiệm thu)
- **Cập nhật:** 2026-12-19

## 1. Mục tiêu

Khai báo ca, ngày học và ngày nghỉ theo cơ sở. Liệt kê các buổi đã công bố cần dời hoặc học bù. [Master Plan](https://docs.google.com/spreadsheets/d/1GJ9gFG3_NC-c2vDFVSfrBf9gmbZjo8zwCpQEYmU-nlc/edit#gid=1585360531) ghi LH02 chờ xác nhận, chưa gán người. Không thấy nhánh hoặc PR trùng khi bắt đầu.

## 2. Phạm vi

Admin cấu hình, Giáo vụ xem và chọn ca. Máy chủ kiểm tra ngày khi tạo buổi. Giữ nguyên các buổi đã có, chưa sinh lịch tự động hay dời buổi.

## 3. Phụ thuộc

Cơ sở, phòng, lớp và luồng tạo buổi của LH01. Dùng các buổi đang xếp hoặc đang diễn ra làm lịch đã công bố trong thời gian chờ LH07.

## 4. Tệp dự kiến

Feature schedules, kiểu lớp, trang Admin và Giáo vụ, route và nghiệp vụ FastAPI, schema, migration, QA, tài liệu API và dữ liệu.

## 5. Triển khai

Chọn ngày học trong tuần và tạo ca theo cơ sở. Khi thêm hoặc sửa ngày nghỉ, tải lại danh sách buổi bị ảnh hưởng, đưa ngày vừa lưu lên đầu và hiển thị lớp, giờ, phòng, nội dung, trạng thái khóa. Giáo vụ có thể chọn ca trong màn hình xếp lịch hoặc nhập giờ riêng. Cả hai đường tạo buổi của Giáo vụ và Giáo viên đều kiểm tra ngày nghỉ trong giao dịch.

## 6. Tệp thay đổi

- `src/features/schedules/` bổ sung màn hình lịch, chọn ca, kiểu và kiểm tra. Dùng chung hộp thoại, trường mã và dịch vụ ghi danh mục với LH01.
- `src/pages/{Admin,Staff}WorkspacePage.tsx` tích hợp giao diện, `src/features/auth/types/auth.types.ts` bổ sung cơ sở của lớp.
- `backend-py/app/core/{calendar,facilities,schedule_helpers}.py` và `routes/{admin,staff}.py` xử lý lịch, khóa và kiểm tra khi ghi.
- `backend-py/tests/` thêm kiểm thử LH02, dùng chung dữ liệu kiểm thử với LH01, cập nhật runner và nâng cấp DB. Cập nhật README, ERD, từ điển dữ liệu và hợp đồng API.

## 7. API và dữ liệu

Xem [hợp đồng API mục 2.7](../api/API-CONTRACT.md). `schema.sql` và [migration LH02](../database/migrations/20261219_lh02_calendar.sql) thêm `time_slots`, `holidays`, `campuses.study_days` và `schedules.time_slot_id`. Các cơ sở cũ mặc định cho học cả tuần.

## 8. Kiểm thử

- `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build` và `git diff --check` đều đạt. Vite cảnh báo bundle JS chính 704,84 kB, Starlette cảnh báo về phiên bản HTTP client cho TestClient.
- QA MariaDB cô lập qua `backend-py/tests/run-qa-tests.ps1` đạt 285/285 trong 8 suite, gồm LH01 (56), LH02 (68) và nâng cấp dữ liệu cũ (16). Đã thử ghi ngày nghỉ đồng thời, chạy migration hai lần và xác nhận thời gian buổi cũ không đổi.
- Vite SSR chạy `verifyRooms` và `verifyCalendar` đạt. Chrome dùng API và DB QA riêng đã kiểm tra ngày học, khung giờ không hợp lệ, ngày nghỉ riêng rồi đổi sang toàn trung tâm, xóa ngày nghỉ, quyền chỉ xem, chặn tạo buổi sai ngày và chọn ca hợp lệ. Đã kiểm tra màn hình 390 px và chạy lại luồng mở lớp, bảo trì phòng LH01.

## 9. Giới hạn

Lớp chưa liên kết phòng chỉ áp dụng ngày nghỉ chung. Danh sách bị ảnh hưởng không gồm buổi hủy, đã dời, đã kết thúc hoặc kỳ thi. Chưa có phê duyệt lịch nháp, vì vậy cần đối chiếu lại bộ lọc khi triển khai LH07.

## 10. Bàn giao

Review LH01 trước, sau đó xem thay đổi riêng của LH02 bằng `git diff feat/LH01-room-capacity..feat/LH02-time-slots-holidays`. Sao lưu DB cũ, chạy migration LH02 sau LH01. Kiểm tra tại `/admin`, `/staff?section=calendar` và `/staff?section=schedules`. Đích tích hợp là `develop`.
