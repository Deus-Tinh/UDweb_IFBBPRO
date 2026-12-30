# HP02 — Miễn giảm và học bổng

- **Phụ trách** Trần Đình Tình
- **Nhánh** `feat/HP02-tuition-discounts-scholarships` tại checkout chính, nền `origin/develop` ở `2d41ca0`
- **Trạng thái** In Review. Đã tích hợp vào `feat/HP04-integrate-lh08-hs05-hp02` cùng LH08 và HS05. Xem [biên bản tích hợp](HP04-payment-voids.md).
- **Cập nhật** 2026-12-29

## 1. Mục tiêu

Ghi nhận học bổng và các ưu đãi theo phần trăm hoặc số tiền. Mỗi quyết định có người lập, người duyệt, lý do và lịch sử học phí.

## 2. Phạm vi

Giáo vụ lập tại `/staff?section=tuition`, Admin duyệt hoặc từ chối tại `/admin?section=discounts`. Học viên tra cứu tại `/student?section=tuition`. Không thay đổi cách thu, chi hoàn hoặc phân quyền chung.

## 3. Phụ thuộc

[Master Plan dòng 52](https://docs.google.com/spreadsheets/d/1GJ9gFG3_NC-c2vDFVSfrBf9gmbZjo8zwCpQEYmU-nlc/edit#gid=1585360531) ghi Chờ Xác nhận, giao Trần Đình Tình. Không có PR mở khi bắt đầu. Quyền tách người lập và người duyệt dựa trên API hoàn phí trong `staff.py` và `admin.py`.

## 4. Kế hoạch file

Tách công việc theo schema và nâng cấp, API FastAPI, giao diện tuition và kiểm thử. Giữ nguyên các worktree của Antigravity. Không sửa router React, shared, global.css hoặc package.json.

## 5. Triển khai

Tỷ lệ tính trên học phí hiện tại, làm tròn nửa đồng lên. Mỗi hóa đơn có tối đa một yêu cầu đang chờ. Khi duyệt, khóa hóa đơn rồi khóa đề nghị, tính lại mức giảm và đối chiếu công nợ. Nếu có khoản thu mới khiến số tiền đề nghị vượt dư nợ, Admin từ chối để Giáo vụ lập lại. Khi giảm hết dư nợ, hóa đơn chuyển sang `paid`. Không phát sinh chứng từ thu tiền.

## 6. File thay đổi

- `docs/database/schema.sql`, migration HP02, từ điển dữ liệu và README mô tả bảng thứ 38 và đường nâng cấp.
- `backend-py/app/main.py`, `app/routes/tuition_discounts.py` và `app/core/tuition_discounts.py` đăng ký API, kiểm tra quyền, khóa dòng và ghi audit.
- `backend-py/scripts/init_opening_data.py` cùng `tests/provision_qa_db.py`, các bài TK03, BG04 và legacy kiểm tra số bảng, migration và dữ liệu đầu kỳ.
- `backend-py/tests/test_hp02_discounts_qa.py` và `tests/run-qa-tests.ps1` bổ sung hồi quy nghiệp vụ.
- `src/features/tuition/` chứa kiểu, dịch vụ, hook, biểu mẫu, danh sách, CSS, hàm tính và test. Ba trang Workspace của Staff, Admin và Student gắn giao diện theo quyền.

## 7. API và dữ liệu

Xem [hợp đồng API](../api/API-CONTRACT.md#hp02--miễn-giảm-và-học-bổng). Bảng `tuition_discounts` lưu số tiền trước và sau cho từng đề nghị. Khi từ chối, số tiền sau chỉ là dự tính. Ghi chú nội bộ và lý do không được gửi cho học viên.

## 8. Kiểm thử

- `npm run typecheck`, `npm run lint`, `npm run build` đạt. Vite có cảnh báo chunk trên 500 kB.
- `node src/features/tuition/tests/preview.check.ts` kiểm tra làm tròn và giới hạn công nợ.
- API HP02 trên DB QA riêng đạt 36/36, gồm tranh chấp lập và duyệt, đổi vai trò, thu thêm, hoàn phí, từ chối, học bổng 100%, nhật ký và quyền riêng tư.
- Chrome trên bản build nối API QA, phiếu PT-2026-002 có học phí 2.925.000 đồng và đã thu 1.500.000 đồng. Giáo vụ xem trước 10%, Admin duyệt. Học viên ở chiều rộng 390 px thấy giảm 292.500 đồng, học phí còn 2.632.500 đồng và không thấy ghi chú nội bộ.

- Trên Chrome 390 px, Admin từ chối đề nghị giảm cố định 150.000 đồng. Học viên chỉ nhìn thấy học bổng đã duyệt trước đó.
- `npm run format:check` và `git diff --check` đạt. Test preview trả mã 0.
- Runner UTF-8 đạt 39/40 bộ, ghi nhận 1.567 dòng PASS và một FAIL ở smoke tạo lịch. Lượt này dùng 30 kiểm tra HP02 trước khi bổ sung 6 ca. Migration chạy hai lần, đạt 38 bảng và giữ nguyên hóa đơn.

- Lượt cuối trên DB QA mới chạy lần lượt HP02 36/36, smoke 24/24 và migration 33/33. Tổng 93/93. DB tạm đã được dọn.

## 9. Lưu ý kiểm thử

Xem [KI-013](../known-issues/KNOWN-ISSUES.md). Trên bản develop 2d41ca0 tách riêng, smoke đạt 24/24 trước nhóm LH05–LH10 và 23/24 sau nhóm này. Buổi do LH10 tạo theo thời gian chạy trùng với lịch cố định ngày 29/12/2026 của smoke. API trả 409 TEACHER_CONFLICT. Không sửa phân hệ lịch trong HP02.

Khi chuyển hướng log trên Windows, đặt `$env:PYTHONUTF8='1'` và `$env:PYTHONIOENCODING='utf-8'` trước khi chạy `backend-py/tests/run-qa-tests.ps1` để in tiếng Việt.

## 10. Bàn giao

Cài mới dùng schema hiện tại. Với nền 37 bảng, áp dụng [migration HP02](../database/migrations/20261229_hp02_tuition_discounts.sql) trước khi dùng tính năng. Chỉ kiểm thử QA, chưa triển khai DB thật. Chưa push hay merge.
