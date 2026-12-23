# LH01 — Phòng học và sức chứa

- **Phụ trách:** Tran Dinh Tinh (Deus-Tinh), Codex hỗ trợ theo yêu cầu
- **Nhánh:** `feat/LH01-room-capacity`, từ `develop@c2fdd95`
- **Worktree:** Thư mục làm việc chính
- **Trạng thái:** In Review (chờ người phụ trách nghiệm thu)
- **Cập nhật:** 2026-12-19

## 1. Mục tiêu

Quản lý cơ sở, phòng, thiết bị, sức chứa và thời gian ngừng sử dụng. [Master Plan](https://docs.google.com/spreadsheets/d/1GJ9gFG3_NC-c2vDFVSfrBf9gmbZjo8zwCpQEYmU-nlc/edit#gid=1585360531) ghi LH01 chờ xác nhận, chưa gán người. Khi bắt đầu chưa có PR mở hoặc nhánh LH01 trên origin.

## 2. Phạm vi

Admin quản lý danh mục. Giáo vụ tra cứu, chọn phòng và sĩ số khi mở lớp. Áp dụng ràng buộc phòng khi tạo buổi từ Giáo vụ và Giáo viên. Xung đột giữa nhiều lớp thuộc LH04.

## 3. Phụ thuộc

Schema sau AUTH05, phân quyền phiên, API lớp và lịch hiện tại. Không thêm thư viện vào dự án.

## 4. Tệp dự kiến

`src/features/schedules/`, kiểu và dịch vụ lớp bên `auth`, trang Admin và Giáo vụ, route FastAPI, schema, migration, test QA, tài liệu API và dữ liệu.

## 5. Triển khai

Phòng thuộc một cơ sở, có sức chứa và mô tả thiết bị. Admin có thể ngừng dùng toàn cơ sở, tắt từng phòng hoặc đặt nhiều khoảng ngừng có lý do. Không cho giảm sức chứa dưới sĩ số tối đa của lớp đang mở hoặc chèn khoảng ngừng chồng buổi có hiệu lực. Hai khoảng được phép tiếp giáp. Máy chủ khóa phòng khi ghi, kiểm tra lại trong giao dịch và ghi nhật ký.

## 6. Tệp thay đổi

- `backend-py/app/core/{facilities,schedule_helpers}.py` và `routes/{admin,staff,teacher}.py` xử lý danh mục, mở lớp, tạo buổi.
- `src/features/schedules/` chứa giao diện, hook, kiểu, dịch vụ, hàm lọc và kiểm tra. `src/features/auth/{services/workspaceService,types/auth.types}.ts` bổ sung dữ liệu lớp. Hai trang `AdminWorkspacePage`, `StaffWorkspacePage` tích hợp danh mục.
- `backend-py/tests/` bổ sung suite LH01, cập nhật runner, provision và kiểm thử nâng cấp. `README.md`, `docs/api/API-CONTRACT.md`, `docs/database/{ERD,DATA-DICTIONARY}.md` mô tả luồng mới.

## 7. API và dữ liệu

Xem [hợp đồng API mục 2.6](../api/API-CONTRACT.md). `schema.sql` và [migration](../database/migrations/20261219_lh01_rooms.sql) thêm `campuses`, `rooms`, `room_closures`, khóa ngoại phòng tùy chọn ở lớp và buổi.

## 8. Kiểm thử

- `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run build` và `git diff --check` đều đạt. Vite cảnh báo bundle JS chính 691,22 kB.

- QA cô lập qua `backend-py/tests/run-qa-tests.ps1` trên MariaDB 10.4.32 đạt 216/216 (7 suite, 56 kiểm tra LH01), gồm phân quyền, thời gian trùng, yêu cầu đồng thời, kiểm tra sức chứa, chạy migration hai lần và bảo toàn dữ liệu cũ.
- Vite SSR chạy `verifyRooms` đạt. Chrome với API và DB QA riêng đã kiểm tra thêm cơ sở, thêm/sửa phòng, thêm/sửa/xóa lịch ngừng, Giáo vụ chỉ xem, mở lớp, chặn sĩ số vượt sức chứa, chặn buổi trùng và cho phép buổi liền kề. Đã xem giao diện ở chiều rộng 390 px.

## 9. Giới hạn

Chưa suy diễn liên kết từ tên phòng cũ. API còn nhận lớp không có `roomId` để tương thích. UI cho nhập tay khi danh mục phòng trống. Các lớp này chưa có ràng buộc theo phòng. Thiết bị lưu dạng mô tả, chưa đối chiếu tự động với yêu cầu của lớp (LH04).

## 10. Bàn giao

Sao lưu và chạy migration LH01 sau AUTH05 cho DB cũ. Không chạy lại seed. Kiểm tra trên `/admin` và `/staff?section=facilities`. Đích review là `develop`.
