# Quy tắc Nghiệp vụ & Dữ liệu (Business Rules) — IFBBPRO

Tài liệu hợp nhất các quy tắc nghiệp vụ bắt buộc tại tầng Database & Backend Python (`backend-py/`) làm chuẩn chung cho toàn bộ thành viên khi phát triển các module.

---

## 1. Phân quyền 4 vai trò & Bảo vệ tài khoản Admin

- Hệ thống áp dụng 4 vai trò phân cấp: **`admin` (Cấp 4) > `staff` / Giáo vụ (Cấp 3) > `teacher` / Giáo viên (Cấp 2) > `student` / Học viên (Cấp 1)**.
- Chỉ tồn tại **duy nhất 1 tài khoản `admin`**: mọi API quản trị (`PATCH /admin/users/:id/role`) đều chặn phong thêm Admin thứ 2 (`403 ADMIN_ROLE_LOCKED`), chặn hạ quyền hoặc khóa Admin duy nhất (`403 ADMIN_ACCOUNT_LOCKED`), và cài đặt mới chỉ tạo Admin qua script CLI `backend-py/scripts/bootstrap_admin.py` (không ghi đè qua `schema.sql`).
- Phân tách **Maker-Checker** tài chính: chỉ `staff` được lập yêu cầu hoàn tiền (`POST /staff/refunds`), chỉ `admin` được phê duyệt/từ chối (`POST /admin/refunds/:id/decision`), và cấm tự duyệt phiếu mình tạo (`403 SELF_APPROVAL_FORBIDDEN`).

---

## 2. Vòng đời tài khoản, Đăng ký & Đồng bộ hồ sơ (`AUTH03`–`AUTH04`, `BUG-07`)

- Đăng ký công khai (`POST /auth/register`) luôn khóa cứng `role = 'student'` ở phía server, yêu cầu mật khẩu `8..128` ký tự (tối thiểu 1 chữ cái in hoa và 1 ký tự đặc biệt, băm `PASSWORD_ARGON2ID`), và chuẩn hóa SĐT Việt Nam (`0` / `+84`) về dạng `0xxxxxxxxx[x]`.
- **Chống chiếm quyền hồ sơ học viên cũ:**
  - Nếu email chưa có trong `users` và chưa có trong `students` (Trường hợp A): tạo `users` (`active`) + `students` mới trong cùng Transaction.
  - Nếu trùng email hồ sơ `students` có sẵn (Trường hợp B/C): tuyệt đối không tự liên kết `students.user_id`, hủy mật khẩu người đăng ký chưa xác minh (`password_discarded = 1`), khóa ở trạng thái `pending_verification` tối đa 72 giờ trong `student_link_requests`, không cấp JWT và chặn kích hoạt qua API quản lý user thông thường (`403 PENDING_VERIFICATION_LOCKED`).
- **Đồng bộ hồ sơ khi đổi vai trò (`BUG-07`):** Khi chuyển `users.role` sang `teacher` hoặc `student`, phải xác minh/liên kết hồ sơ nghiệp vụ tương ứng trong cùng Transaction, không tự tạo hồ sơ rỗng/giả, không xóa lịch sử học tập/giảng dạy cũ.

---

## 3. Buổi học, Điểm danh & Check-in (`BUG-01`..`BUG-04`)

- Múi giờ nghiệp vụ chuẩn toàn hệ thống: **`Asia/Ho_Chi_Minh` (`+07:00`)**.
- **Định danh điểm danh theo từng buổi học:** Mỗi bản ghi `attendance` gắn duy nhất theo buổi học (`UNIQUE(schedule_id, student_id)` thay cho khóa theo ngày), cho phép 1 học viên học 2 buổi sáng/chiều cùng ngày mà không ghi đè nhau.
- Backend luôn tự lấy `session_date` và `class_id` từ bản ghi buổi học thực tế trên DB, xác minh buổi học thuộc lớp và học viên đã ghi danh hợp lệ vào lớp đó — không tin `sessionDate` do Frontend gửi lên.
- **Chặn điểm danh buổi tương lai & quá hạn:** Giáo viên chỉ chấm điểm danh các buổi đã đến thời điểm cho phép; học viên chỉ tự check-in khi buổi học hợp lệ (chưa hủy), giáo viên đã bật cổng (`checkin_open = 1`) **và** thời gian hiện tại của máy chủ nằm trong khung cho phép theo cấu hình.

---

## 4. Ghi danh & Sĩ số lớp (`enrollments`)

- Cần phân biệt rõ trạng thái giữ chỗ/xác nhận (`confirmed`) với trạng thái chờ (`pending`) hoặc đã chuyển/bảo lưu/hủy (`transferred`, `reserved`, `cancelled`).
- Kiểm tra sĩ số `classes.max_students` và ngăn ghi danh trùng học viên vào cùng lớp (`uq_enrollments_student_class`) hoặc cùng khóa học trong cùng một đợt khai giảng (`intakes`).

---

## 5. Học phí & Hoàn tiền (`BUG-05`, `BUG-10`, `BUG-11`)

- Phân biệt rạch ròi 6 đại lượng trên một hóa đơn (`tuition_invoices` + `tuition_payments` + `refund_requests`):
  1. **Phải thu (`amountDue`)**,
  2. **Đã thu (`amountPaid`)**,
  3. **Đã duyệt hoàn (`approvedRefundAmount`)**,
  4. **Chờ chi (`pendingPayoutAmount` — đã duyệt, đã ghi `tuition_payments.disbursement_status = 'pending_payout'`, chưa chi tiền thật)**,
  5. **Đã chi hoàn (`disbursedRefundAmount` — có chứng từ chi `tuition_payments.disbursement_status = 'disbursed'`)**,
  6. **Thực thu (`netPaid = amountPaid - disbursedRefundAmount`)** và **Còn có thể duyệt hoàn (`refundableBalance`)**.
- **Nguyên tắc ghi nhận dòng tiền (`BUG-10`):** Tiền mới ở trạng thái đã duyệt (`pending_payout`) **tuyệt đối không** bị trừ khỏi `Thực thu` (`netPaid`) trước khi Admin xác nhận đã chi (`POST /admin/refunds/:id/disburse`), nhưng phải trừ trước khỏi `refundableBalance` để chặn duyệt vượt số tiền đã thu.
- **Hoàn một phần vs Hoàn toàn bộ:** Chỉ sau khi xác nhận chi thực tế mới cập nhật `tuition_invoices.amount_refunded` và chuyển `payment_status` sang `partially_refunded` (`0 < disbursed < amount_paid`) hoặc `refunded` (`disbursed >= amount_paid`). Khoản hoàn không tự mở lại công nợ `remainingBalance` của hóa đơn.
- **Dữ liệu legacy thiếu chứng từ (`BUG-11`):** Khoản hoàn `approved` từ dữ liệu cũ chưa có dòng `tuition_payments` (`entry_type = 'refund'`) hoặc khoản hoàn lịch sử chỉ ghi trên `tuition_invoices.amount_refunded` được phân loại là `legacy_unreconciled` (chặn chi mù và chặn duyệt/lập đề nghị hoàn mới bằng `409 RECONCILIATION_REQUIRED`, khóa `refundableBalance = 0`). Khi xác nhận chi một khoản có chứng từ hợp lệ trên hóa đơn cùng tồn tại số legacy chưa đối soát, hệ thống bảo toàn phần legacy trong `amount_refunded` thay vì ghi đè bằng riêng tổng sổ cái. Toàn bộ thao tác thu/duyệt/chi dùng khóa dòng đơn điệu `tuition_invoices FOR UPDATE -> refund_requests FOR UPDATE -> tuition_payments FOR UPDATE`. _(Chính sách hủy/chi thất bại đối với khoản `pending_payout` đang ghi nhận ở `KI-011`.)_

---

## 6. Xếp lịch nâng cao, Nghỉ dạy, Dạy thay & Chấm công (Sprint 2–7)

- **Quy mô thiết kế & kiểm thử mục tiêu:** 50 giáo viên, 1.000 học viên, 100 lớp, ~20 phòng học, 3 buổi/tuần × 12 tuần = 3.600 buổi/kỳ.
- **Ràng buộc cứng (bắt buộc 100%):** Không trùng giáo viên, không trùng phòng, không trùng lớp, không trùng lịch học viên; đúng chuyên môn (`teacher_qualifications`), đủ sức chứa phòng (`rooms.capacity >= max_students`) và thiết bị; không xếp vào ngày nghỉ (`holidays`) hoặc giờ giáo viên đã duyệt nghỉ; đủ thời gian di chuyển giữa cơ sở (`campuses`) và không tự sửa lịch đã khóa (`schedule_versions`).
- **Giờ có thể dạy (LH04).** Giáo viên chỉ khai giờ bận thì được xếp ngoài các khoảng bận. Khi khai ít nhất một khoảng rảnh trong tuần, cả buổi phải nằm trong các khoảng rảnh đã khai, ưu tiên loại trừ giờ bận. Giới hạn phút dạy do Admin đặt áp dụng theo ngày và theo tuần từ thứ Hai đến Chủ nhật.
- **Kiểm tra khi xếp lịch (LH04).** So khoảng thời gian từ đầu đến trước cuối của các buổi `scheduled` và `ongoing`, kể cả buổi đã khóa. Tính cả các buổi trong cùng lần tạo. Khi đổi cơ sở, giáo viên và học viên đã ghi danh cần khoảng nghỉ ít nhất bằng số phút di chuyển lớn hơn trong hai cơ sở. Khi xác nhận ghi danh phải kiểm tra lại các buổi của học viên.
- **Dời buổi, dạy thay và học bù (LH05).** Khi dời buổi, phân công dạy thay hoặc xếp học bù đều chạy dưới khóa `schedule_mutex` và kiểm tra lại đầy đủ ràng buộc theo **giáo viên thực dạy hiệu lực** (`COALESCE(session_assignments.teacher_id, classes.teacher_id)`). Buổi đã khóa hoặc đã có điểm danh bị chặn dời/hủy. Mỗi buổi gốc chỉ có tối đa 1 buổi kế tiếp trực tiếp qua `makeup_for_schedule_id` (hỗ trợ dời nhiều lần thành chuỗi tuyến tính) và tự cập nhật lại `classes.end_date`. Giáo viên dạy thay chỉ được điểm danh và bật/tắt check-in trên đúng buổi được giao; không sửa điểm cả lớp hay thêm lịch. Cổng học viên hiển thị tên giáo viên dạy thay nhưng không lộ lý do riêng tư.
- **Ràng buộc mềm (ưu tiên tối ưu).** Ưu tiên giờ giáo viên mong muốn trong các khoảng có thể dạy, hạn chế đổi giáo viên chính và phòng học, giảm khoảng trống giữa ca, cân bằng giờ dạy.
- **Phân biệt 3 vai trò giảng dạy:** (1) Giáo viên phụ trách lớp (`classes.teacher_id`), (2) Giáo viên phân công theo buổi (`session_assignments`), (3) Giáo viên thực tế giảng dạy (`teacher_timesheets`). Giáo viên dạy thay vẫn dùng `role = 'teacher'` nhưng phạm vi quyền bị khóa chặt vào đúng buổi được giao (chỉ xem DS học viên buổi đó, điểm danh buổi đó, ghi sổ đầu bài, chấm công cá nhân — không xem học phí hay sửa điểm cả khóa). Học viên thấy tên người dạy thay nhưng không thấy lý do nghỉ riêng tư của GV.
- **Tách riêng Chấm công GV với Điểm danh HV:** Nếu GV B dạy thay GV A một buổi 90 phút thì B nhận 90 phút thực dạy, A nhận 0 phút thực dạy (nghỉ phép tính riêng); buổi hủy tính 0 phút; buổi học bù tính đúng 1 lần khi hoàn thành.

---

## 7. Biên giới AI Agent & Scheduling Engine (Sprint 7)

- Kiến trúc mục tiêu: `React/TS -> FastAPI Backend (backend-py) -> Scheduling Engine (Python + Google OR-Tools CP-SAT) -> MariaDB`.
- LLM/AI Agent chỉ đóng vai trò giao tiếp tiếng Việt, gọi công cụ tính toán và phân tích/giải thích phương án — **không** gửi toàn bộ hàng nghìn buổi học cho LLM tự suy luận lịch, và **không** cho AI tự công bố lịch, phân công hàng loạt hoặc xác nhận chấm công khi chưa có người có quyền phê duyệt.

---

## 8. Trạng thái quyết định nghiệp vụ Sprint 0

1. **`BUG-03` — Khung giờ cho phép Check-in:** Đã triển khai cấu hình động tại `backend-py/app/config.py` (`attendance.*`, mặc định tạm thời: sớm `15` phút, trễ `0` phút sau `end_at`; GV chấm/mở cổng sớm `30` phút; Admin ngoại lệ bắt buộc `overrideReason` + `audit_logs`) — xem `ADR-008` và `KI-009`.
2. **`BUG-04` / `BUG-09` — Mô hình buổi học & Check-in nguyên tử:** Đã triển khai **Phương án A (mở rộng `schedules`)** với `UNIQUE(schedule_id, student_id)`; nhánh học viên tự check-in chỉ dùng `INSERT` thuần trên khóa buổi-học viên (`409 ALREADY_MARKED` nếu trùng hoặc GV/Admin đã chấm trước) theo `ADR-008` và `ADR-011`.
3. **`BUG-05` / `BUG-10` — Học phí, hoàn một phần & sổ cái theo chứng từ chi:** Đã triển khai `tuition_payments` (thu `recorded`, duyệt hoàn `pending_payout`, xác nhận chi `disbursed`), tách `Thực thu` chỉ trừ khoản `disbursed`, khóa dòng đơn điệu `tuition_invoices -> refund_requests -> tuition_payments` (`ADR-009`, `ADR-011`). Ca dữ liệu cũ `Invoice ID 1` ở local giữ nguyên ở trạng thái chờ đối soát (`legacy_unreconciled`) cùng script kiểm tra `20261218_bug05_tuition_reconciliation_check.sql` (`KI-010`).
4. **Phạm vi bảng P0/P1 tại Sprint 0:** Hoàn tất triển khai 17 bảng lõi (`tuition_payments` đã hoàn thành ở Bước 7); nhóm danh mục nâng cao (`academic_terms`, `intakes`, `campuses`, `rooms`, `time_slots`, `holidays`, ...) được chốt thiết kế ERD/Data Dictionary đầy đủ để các thành viên phát triển từ Sprint 1–3.

## Hủy phiếu thu sai (HP04)

- Giáo vụ lập đề nghị cho một giao dịch thu tiền cụ thể. Admin khác người lập duyệt hoặc từ chối. Không cho hủy phiếu chi hoàn bằng chức năng này.
- Chỉ phê duyệt mới khôi phục công nợ. Từ chối không tác động số dư. Không xóa phiếu gốc, không thay đổi học bổng đã duyệt và không tự sinh khoản hoàn.
- Tổng đã thu bằng tổng các giao dịch thu chưa được duyệt hủy. Nếu số liệu lệch, có hoàn phí đang chờ hoặc đã duyệt, hoặc hóa đơn nguồn đã liên quan đến chuyển lớp hay bảo lưu, cần đối soát trước khi xử lý.
