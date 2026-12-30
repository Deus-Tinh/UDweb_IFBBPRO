# T07 — Đóng học phí từng phần sau miễn giảm

- Phụ trách Trần Đình Tình
- Nhánh `chore/T07-discount-installments`
- Trạng thái In Review · 30/12/2026

## 1. Mục tiêu và phạm vi

Đối chiếu số nợ trong hồ sơ và trên thông báo học viên với số tiền đã thu và mức miễn giảm đã duyệt.

## 2. Phụ thuộc và triển khai

Dùng nền develop đã có LH08, HP02 và HP04. Đọc remainingBalance từ dữ liệu học viên. Không đổi lược đồ.

## 3. Tệp liên quan

test_hp02_discounts_qa.py và test_hp04_payment_voids_qa.py trong các thay đổi TB01 và T08.

## 4. Kiểm thử

HP02 đã thu 200.000 trên 1.000.010 đồng. Giảm 25% còn phải thu 550.007, thu thêm 1 còn 550.006. Duyệt miễn đúng phần còn lại thì đóng phiếu. HP04 kiểm tra hai đợt thu bằng nhau sau khi tải lại công nợ.

### Đối chiếu khi nghiệm thu trên giao diện

| Thao tác trên một phiếu thử riêng                | Còn nợ (đồng) | Trạng thái   |
| ------------------------------------------------ | ------------: | ------------ |
| Giáo vụ thu 60.000 trên phiếu 100.000            |        40.000 | Thu một phần |
| Giáo vụ đề nghị giảm 10.000, chờ duyệt           |        40.000 | Thu một phần |
| Admin duyệt giảm                                 |        30.000 | Thu một phần |
| Giáo vụ thu thêm 30.000                          |             0 | Đã thu đủ    |
| Admin duyệt hủy lần thu 30.000                   |        30.000 | Thu một phần |
| Admin duyệt hủy lần thu 60.000                   |        90.000 | Chưa thu     |
| Giáo vụ thu 20.000 hai lần, tải lại giữa hai lần |        50.000 | Thu một phần |
| Giáo vụ thu nốt 50.000                           |             0 | Đã thu đủ    |

Kiểm tra cùng mã phiếu ở màn hình giáo vụ và tài khoản học viên sau mỗi bước. Lịch sử phải giữ cả hai khoản đã hủy.

## 5. Giới hạn và bàn giao

Kiểm thử tự động với dữ liệu QA. Chưa đối chiếu trực tiếp trên trình duyệt. Chạy `backend-py/tests/run-qa-tests.ps1` trên cơ sở dữ liệu QA tạm.
