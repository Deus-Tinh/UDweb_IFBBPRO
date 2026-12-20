# LH03 — Tạo lịch học tự động theo buổi

- **Phụ trách:** Tran Dinh Tinh (Deus-Tinh), Codex hỗ trợ theo yêu cầu
- **Nhánh:** `feat/LH03-generate-class-schedules`, từ `develop@c2fdd95` và kế thừa LH01, LH02 đến `ca1ebed`
- **Worktree:** Thư mục làm việc chính
- **Trạng thái:** In Review (chờ nghiệm thu)
- **Cập nhật:** 2026-12-20

## 1. Mục tiêu

Giáo vụ nhập ngày khai giảng, số buổi, thời lượng, ca và các thứ học một lần. Sinh đủ buổi và tính ngày kết thúc sau khi bỏ ngày nghỉ, thời gian phòng ngừng hoạt động. [Master Plan](https://docs.google.com/spreadsheets/d/1GJ9gFG3_NC-c2vDFVSfrBf9gmbZjo8zwCpQEYmU-nlc/edit#gid=1585360531) ghi LH03 chờ xác nhận, chưa gán người. Không thấy nhánh hoặc PR trùng khi bắt đầu.

## 2. Phạm vi

Xem trước và lưu lịch cho từng lớp. Không ghi đè lịch hiện có, không tự đổi phòng, giáo viên hay ca. Kiểm tra xung đột chéo ở LH04.

## 3. Phụ thuộc

Danh mục và lịch ngừng phòng LH01, ca học và ngày nghỉ LH02, lớp có giáo viên và phòng liên kết.

## 4. Tệp dự kiến

`src/features/schedules/`, kiểu lớp của auth, trang Giáo vụ, nghiệp vụ FastAPI và QA backend, tài liệu API và hướng dẫn.

## 5. Triển khai

Danh sách ngày học được tính từ thứ đã chọn và giờ thực tế. Khi lưu, máy chủ khóa dữ liệu liên quan, tính lại các ngày và giờ, chỉ ghi nếu trùng bản xem trước. Lưu toàn bộ buổi, ngày khai giảng, ngày kết thúc và nhật ký trong một giao dịch. Buổi đã tạo không tự mở điểm danh.

## 6. Tệp thay đổi

- `backend-py/app/core/{calendar,schedule_helpers,schedule_generation}.py` dùng chung cách đọc ngày học, ghi buổi và tính lịch. `app/routes/staff.py` cung cấp API. `tests/test_lh03_generation_qa.py` và runner kiểm thử nghiệp vụ.
- `src/features/schedules/` thêm biểu mẫu, xử lý bản xem trước, kiểu, API và kiểm tra. `src/features/auth/types/auth.types.ts` bổ sung dữ liệu lớp. `src/pages/StaffWorkspacePage.tsx` cho chọn xếp từng buổi hoặc tự động.
- README và hợp đồng API hướng dẫn thao tác.

## 7. API và dữ liệu

Xem [mục 2.8](../api/API-CONTRACT.md). Không có migration. Cả buổi lẻ và tự động dùng mã `SCH-` với 20 ký tự hex để giảm khả năng trùng mã.

## 8. Kiểm thử

- `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build`, `git diff --check` đạt. Vite cảnh báo gói JS chính 712,44 kB. Kiểm tra Vite SSR `verifyGeneration`, `verifyRooms`, `verifyCalendar` đạt.
- `backend-py/tests/run-qa-tests.ps1` đạt 339/339 trên MariaDB tạm, gồm 54 kiểm tra LH03. Hai yêu cầu đồng thời chỉ một lần lưu, lỗi ghi nhật ký hoàn tác toàn bộ. Có cảnh báo Starlette TestClient.
- Chrome với API thật trên DB QA, cả chiều rộng 390 px. Lớp 36 buổi, 90 phút, thứ 2/4/6, bắt đầu 04/01/2027. Bỏ ngày 06/01 và 08/01, kết thúc 31/03. Sau khi thêm nghỉ 11/01, bản cũ bị chặn, bản mới đủ 36 buổi kết thúc 02/04.

## 9. Giới hạn

Một ca cố định cho các thứ đã chọn. Tối đa 366 buổi trong 3.660 ngày tìm kiếm. Lớp chưa gắn phòng hoặc đã có lịch hiệu lực không thể tạo tự động.

## 10. Bàn giao

Review sau LH02. Kiểm tra tại `/staff?section=schedules`. Lịch xác nhận có hiệu lực ngay theo cơ chế hiện tại, quy trình duyệt bản nháp thuộc LH07.
