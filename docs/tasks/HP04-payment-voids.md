# HP04 — Chặn thu vượt và hủy phiếu thu sai

- Phụ trách Trần Đình Tình, [Master Plan dòng 54](https://docs.google.com/spreadsheets/d/1GJ9gFG3_NC-c2vDFVSfrBf9gmbZjo8zwCpQEYmU-nlc/edit#gid=1585360531)
- Nhánh `feat/HP04-integrate-lh08-hs05-hp02`, checkout chính, ngày 30/12/2026
- Trạng thái Đã tích hợp vào develop và main qua PR #30 và #31, chưa xác minh triển khai thực tế

## 1. Mục tiêu

Chặn thu vượt công nợ. Cho phép sửa sai từng lần thu có lý do, phê duyệt và lịch sử.

## 2. Phạm vi

Giáo vụ vào `/staff?section=tuition` tìm giao dịch theo mã, hóa đơn hoặc học viên. Admin vào `/admin?section=voids` xem, duyệt hoặc từ chối. Học viên xem trạng thái trên hồ sơ 360°. Việc trả tiền thực tế cho học viên vẫn dùng quy trình hoàn phí.

## 3. Phụ thuộc

Nhánh bắt đầu từ develop `2d41ca0`, giữ HP02 tại `8f3989b`, tích hợp main `2377679` có HS05 và bản LH08 `afc6911` tại mốc `a4a6090`. Trước HP04, bộ LH08 + HS05 + HP02 + legacy đạt 340/340 trên nền 39 bảng. Bổ sung summary cho 4 buổi học thử HS05 để tương thích SQL strict.

## 4. Kế hoạch file

Dùng lại API thu và khóa hóa đơn hiện có, tách bảng xét duyệt, mở rộng sổ giao dịch và hồ sơ 360°. Không sửa router React hoặc thêm thư viện.

## 5. Triển khai

Giữ nguyên số tiền người dùng nhập để báo lỗi nếu vượt nợ. Backend kiểm tra số dư dưới khóa dòng. Mỗi lần thu chỉ có một đề nghị đang chờ hoặc đã duyệt. Sau từ chối có thể lập lại. Khi duyệt, giữ nguyên giao dịch gốc, điều chỉnh tiền đã thu và ngày thu cuối cùng. Chặn hủy nếu đã chuyển số dư từ hóa đơn, có bảo lưu, có hoàn phí đang chờ hoặc đã duyệt hay sổ thu không khớp.

## 6. File thay đổi

- `backend-py/app/routes/payment_voids.py`, `main.py`, `routes/staff.py`, `core/student_profile_360.py` xử lý quyền, lịch sử và số dư.
- `backend-py/scripts/init_opening_data.py`, runner và các bài HP04, legacy, TK03, BG04, provision kiểm tra sổ thu và cấu trúc DB.
- `src/features/tuition/` gồm panel, hook dùng chung, service và kiểu dữ liệu. Hai trang Admin, Staff và các kiểu auth, students cùng panel 360° hiển thị lịch sử.
- README, API Contract, Business Rules, từ điển dữ liệu, schema và migration mô tả nâng cấp.

## 7. API và dữ liệu

Xem [hợp đồng HP04](../api/API-CONTRACT.md#hp04--chặn-thu-vượt-và-hủy-phiếu-thu-sai) và [quy tắc nghiệp vụ](../database/BUSINESS-RULES.md). Bảng `tuition_payment_voids` giữ lý do và quyết định. Khi đối soát loại các phiếu đã duyệt hủy.

## 8. Kiểm thử

- MariaDB QA riêng tại cổng 33387. Runner `backend-py/tests/run-qa-tests.ps1` đạt 43/43 bộ, 1.898 dòng PASS. LH08 215, HS05 52, HP02 37, HP04 47, smoke 24, legacy 40. Hai kiểm tra chéo xác nhận ngày kết thúc và công nợ mới trên hồ sơ 360°.
- Migration chạy hai lần, giữ nguyên số dư. DB nâng cấp và cài mới khớp danh sách 40 bảng.
- Chrome với dữ liệu QA, Giáo vụ nhập vượt một đồng và giao diện chặn trước khi gửi. Đề nghị hủy PAY-SEED-002 trị giá 1.500.000 đồng, Admin xác nhận, Giáo vụ thấy nợ 2.925.000 đồng và phiếu gốc đã hủy. Panel không tràn ngang ở 390 px. Kiểm toán TK03 sau hủy có 0 hóa đơn lệch.
- Typecheck, lint, format:check, build, kiểm thử hàm frontend LH08, HS05, HP02 và git diff --check đạt.

## 9. Lưu ý

Vite còn cảnh báo dung lượng chunk (KI-012). Danh sách đề nghị và lựa chọn giao dịch HP04 hiện tải một lần, chưa phân trang. Chưa chạy trên dữ liệu thật.

## 10. Bàn giao

Trên nền 37 bảng, áp dụng lần lượt `20261228_lh08_schedule_notifications.sql`, `20261229_hp02_tuition_discounts.sql`, `20261230_hp04_tuition_payment_voids.sql` trong `docs/database/migrations/` trước khi bật backend mới. Cài mới dùng schema hiện tại. Không chạy lại seed khi nâng cấp. PR nhánh tích hợp nhắm develop, sau review phát hành từ develop sang main.

### Kiểm tra lại cùng T07 và T08

Bộ HP04 đạt 52/52 trên dữ liệu QA, gồm thu vượt, duyệt hủy đồng thời, khôi phục số dư sau giảm phí và thu lại. T08 bổ sung kiểm tra số dư cũ khi hai lần thu nhỏ đều nằm trong hạn mức.
