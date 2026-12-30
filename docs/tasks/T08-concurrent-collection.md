# T08 — Thu đồng thời, thu vượt và hủy phiếu

- Phụ trách Trần Đình Tình
- Nhánh `fix/T08-concurrent-collection`
- Trạng thái In Review · 30/12/2026

## 1. Mục tiêu và phạm vi

Đối chiếu số dư giao diện gửi lên với hóa đơn đã khóa trước khi tạo giao dịch. Giữ quy trình hủy phiếu HP04.

## 2. Phụ thuộc và triển khai

Dùng nền develop đã có LH08, HP02 và HP04. POST collect nhận thêm expectedRemaining. Trả 409 STALE_INVOICE nếu số dư đã thay đổi khi phiếu còn mở.

## 3. Tệp liên quan

staff.py, workspaceService.ts, StaffWorkspacePage.tsx và test_hp04_payment_voids_qa.py.

## 4. Kiểm thử

Hai lần gửi 20.000 đồng trên cùng số nợ 90.000 chỉ tạo một giao dịch. Gửi lại dữ liệu cũ vẫn bị từ chối. Kiểm tra thu vượt, hủy phiếu, duyệt đồng thời và thu lại.

## 5. Giới hạn và bàn giao

Client cũ không gửi số dư sẽ không có kiểm tra này. Số dư không phải mã giao dịch duy nhất nếu công nợ quay lại giá trị cũ. Chạy `backend-py/tests/run-qa-tests.ps1` trên cơ sở dữ liệu QA tạm.
