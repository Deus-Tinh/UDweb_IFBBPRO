# TB01 — Thông báo đổi lịch và học phí đến hạn

- Phụ trách Trần Đình Tình
- Nhánh `feat/TB01-tuition-reminders`
- Trạng thái In Review · 30/12/2026

## 1. Mục tiêu và phạm vi

Dùng chung luồng dời lịch LH05 và LH08 để báo một lần cho giáo viên thực dạy và học viên ghi danh chính thức. Hiện từng phiếu đến hạn hoặc quá hạn trên trang học viên, ẩn khi hết nợ.

## 2. Phụ thuộc và triển khai

Dùng nền develop đã có LH08, HP02 và HP04. Thêm notificationCount khi dời buổi và reminderDue vào từng phiếu của dashboard. Dùng bảng thông báo LH08 hiện có.

## 3. Tệp liên quan

schedule_adjustments.py, affected_sessions.py, student.py, auth.types.ts, StudentWorkspacePage.tsx, test_lh05_adjustments_qa.py và test_hp02_discounts_qa.py.

## 4. Kiểm thử

Kiểm tra dời cùng lúc, người nhận, hạn tương lai, tải lại hai lần và tất toán. Chạy thêm LH08 để kiểm tra thu hồi quyền và hoàn tác.

## 5. Giới hạn và bàn giao

Nhắc trong ứng dụng khi tải dữ liệu. Không gửi email hoặc SMS. Chạy `backend-py/tests/run-qa-tests.ps1` trên cơ sở dữ liệu QA tạm.
