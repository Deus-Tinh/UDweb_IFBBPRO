# LH04 — Kiểm tra xung đột và sức chứa

- **Phụ trách:** Tran Dinh Tinh (Deus-Tinh), Codex hỗ trợ theo yêu cầu
- **Nhánh:** `feat/LH04-schedule-conflicts`, từ `develop@c2fdd95` và kế thừa LH01–LH03 đến `81a2df0`
- **Worktree:** Thư mục làm việc chính
- **Trạng thái:** In Review (chờ nghiệm thu)
- **Cập nhật:** 2026-12-20

## 1. Mục tiêu

Chặn trùng phòng, lớp, giáo viên và học viên. Kiểm tra sức chứa, thiết bị, chuyên môn, giờ rảnh, giới hạn dạy và thời gian di chuyển. [Master Plan](https://docs.google.com/spreadsheets/d/1GJ9gFG3_NC-c2vDFVSfrBf9gmbZjo8zwCpQEYmU-nlc/edit#gid=1585360531) ghi LH04 chờ xác nhận, chưa gán người, chưa có PR hoặc nhánh trùng khi bắt đầu.

## 2. Phạm vi

Xếp lẻ, xem trước, lưu lịch cả khóa và kiểm tra lịch học viên khi xác nhận ghi danh. Chưa gồm dạy thay, dời buổi và tối ưu lịch.

## 3. Phụ thuộc

Lịch phòng, ngày học và luồng tạo buổi LH01–LH03. Phân quyền theo ma trận trong Master Plan.

## 4. Tệp dự kiến

Schema, migration, backend kiểm tra lịch và cấu hình, QA, feature schedules, trang quản trị, giáo vụ, giáo viên, tài liệu dữ liệu và API.

## 5. Triển khai

- Xếp lẻ của Giáo vụ và Giáo viên, xem trước và lưu cả khóa dùng chung phép kiểm tra. Nếu một buổi vướng điều kiện, trả lỗi kèm ngày giờ và lý do, không ghi một phần lịch. Khi duyệt ghi danh, kiểm tra lịch và thời gian di chuyển của học viên trước bước tính phí.
- So sánh khoảng `[start_at, end_at)` của buổi học đang xếp hoặc đang diễn ra, kể cả buổi đã khóa. Các lớp có học viên chung được xác định theo ghi danh `confirmed`. Kiểm tra cả những buổi đang tạo, giờ dạy cộng dồn theo ngày và tuần ISO, khoảng nghỉ giữa hai cơ sở kể cả qua nửa đêm.
- Máy chủ lấy khóa `GET_LOCK` theo database trước giao dịch và trả khóa sau khi ghi hoặc hoàn tác. Nhờ vậy hai yêu cầu khác phòng, khác lớp nhưng cùng giáo viên hoặc học viên vẫn nhìn thấy kết quả của nhau. Không giữ khóa trong thời gian người dùng đọc bản xem trước.
- Admin đặt điều kiện, Giáo vụ tra cứu và Giáo viên tự cập nhật giờ rảnh, bận. Khung giờ thể hiện giờ thực tế để báo bận một phần ca. Mỗi thay đổi thành công ghi nhật ký trong cùng giao dịch.

## 6. Tệp thay đổi

- `backend-py/app/core/schedule_conflicts.py` kiểm tra xung đột. `schedule_helpers.py`, `schedule_generation.py` và `app/routes/staff.py` gọi kiểm tra khi xếp lịch hoặc duyệt ghi danh.
- `backend-py/app/routes/schedule_rules.py` và `app/main.py` cung cấp API cấu hình. `core/calendar.py` dùng chung kiểm tra giờ.
- `backend-py/tests/test_lh04_conflicts_qa.py`, `test_lh04_rules_qa.py`, `test_legacy_migration_qa.py`, `schedule_qa.py`, `provision_qa_db.py` và `run-qa-tests.ps1` kiểm thử và tạo dữ liệu cô lập. `test_lh02_calendar_qa.py` tách giờ của ba lớp cùng giáo viên trên cùng ngày, giữ nguyên kiểm tra ngày nghỉ.
- `src/features/schedules/` thêm `ScheduleRulesPanel`, `TeachingAvailability`, kiểu dữ liệu, dịch vụ, CSS và export. Ba trang `AdminWorkspacePage`, `StaffWorkspacePage`, `TeacherWorkspacePage` hiển thị chức năng theo vai trò.
- `README.md`, hợp đồng API, schema, migration, ERD, từ điển dữ liệu và quy tắc nghiệp vụ mô tả cách nâng cấp và sử dụng.

## 7. API và dữ liệu

Xem [hợp đồng API mục 2.9](../api/API-CONTRACT.md#29-điều-kiện-xếp-lịch-lh04) và [từ điển dữ liệu](../database/DATA-DICTIONARY.md#điều-kiện-xếp-lịch-lh04). Với DB đã có LH02, chạy [migration LH04](../database/migrations/20261220_lh04_conflicts.sql) sau khi sao lưu. Hai bảng mới `teacher_qualifications` và `teacher_availability` cùng các trường giới hạn, thiết bị và thời gian di chuyển nâng tổng số bảng lên 24. Migration giữ nguyên lịch hiện có.

## 8. Kiểm thử

- `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build`, `git diff --check` đạt. Ba kiểm tra Vite SSR `verifyRooms`, `verifyCalendar` và `verifyGeneration` đạt. Vite cảnh báo gói JS chính 726,24 kB.
- `backend-py/tests/run-qa-tests.ps1` trên MariaDB 10.4.32 tạm đạt 450/450, gồm 68 kiểm tra xung đột và 42 kiểm tra cấu hình. Đã thử nâng cấp hai lần, yêu cầu đồng thời, giờ cũ thiếu hoặc không đọc được, xung đột ở buổi cuối, đổi cơ sở sát nửa đêm, tuần giao năm và duyệt ghi danh bị chặn trước lập hóa đơn. Starlette cảnh báo về `httpx` trong TestClient.
- Trên Chrome với API thật, Giáo viên thêm và sửa giờ bận. Admin đặt 240 phút/ngày, 900 phút/tuần, khóa được dạy, thiết bị và di chuyển 30 phút. Giáo vụ chỉ xem, không tạo được lịch vướng giờ bận. Xóa giờ bận cho phép tạo 6 buổi. Thử chèn buổi trùng bị chặn, vẫn còn đúng 6 buổi.
- Thử 100 lớp, 50 giáo viên, 1.000 học viên, 20 phòng và 5 ca. Mỗi lớp 36 buổi 90 phút thứ Hai, Tư, Sáu trong 12 tuần từ 07/01 đến 29/03/2041. SQL kiểm tra độc lập đủ 3.600 buổi và 0 cặp trùng lớp, phòng, giáo viên hoặc học viên. Khi 20 phòng kín, xem trước lớp thứ 101 trả `409 ROOM_CONFLICT`.
- Chạy tuần tự tại hàm `plan_class_schedule`, 100 lần xem trước mất 5,908 giây, 100 lần ghi mất 7,854 giây. Thời gian chỉ bao gồm xử lý nghiệp vụ và database, loại trừ tạo dữ liệu mẫu, HTTP, giao diện và SQL đối chiếu.

## 9. Giới hạn

- Áp dụng cho buổi học `scheduled` hoặc `ongoing`. Các buổi đã kết thúc, hủy hoặc dời và kỳ thi nằm ngoài phép kiểm tra. Đổi điều kiện không tự sửa lịch đã xếp.
- Với lớp cũ chưa liên kết phòng, so tên cơ sở và mã phòng của lớp. Không thể xác nhận thiết bị nếu chưa liên kết phòng. Nếu giờ của buổi cũ không xác định được và có thể ảnh hưởng tới lịch đang kiểm tra, trả `409 SCHEDULE_TIME_UNRESOLVED` kèm ngày cần đối soát. Lớp không liên quan vẫn xếp được.
- Các thao tác xếp lịch đồng thời trên một database chờ khóa tối đa 10 giây, sau đó trả `409 SCHEDULE_BUSY`. Bài thử quy mô trên đo tốc độ xử lý tuần tự.

## 10. Bàn giao

Review sau LH03. Admin mở **Điều kiện xếp lịch**, Giáo vụ vào `/staff?section=rules`, Giáo viên vào `/teacher?section=availability`. Mặc định chưa giới hạn số phút dạy, chưa yêu cầu thiết bị, di chuyển 0 phút và dạy theo phân công lớp. Khi đã khai khóa được dạy hoặc giờ rảnh, phải khai đủ danh sách. Giờ bận được ưu tiên. Khi đổi cơ sở áp dụng thời gian lớn hơn của hai nơi.
