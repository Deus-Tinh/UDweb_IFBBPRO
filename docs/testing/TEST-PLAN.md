# Quy tắc nghiệp vụ & Kế hoạch kiểm thử (`PT04`, `T01`–`T18`, `NT01`–`NT03`)

> **Nguồn chuẩn:** Đồng bộ từ tab `QUY TẮC & KIỂM THỬ` và mục `3 · Kiểm thử và bàn giao` trong tab `TỔNG THỂ DỰ ÁN` của nhóm.

## 1. 15 Quy tắc nghiệp vụ trọng yếu (Business Rules)

| STT | Nghiệp vụ        | Quy tắc chung                                                                   | Tình huống kiểm chứng mẫu                                                              | Kết quả mong đợi                                                                                         |
| --- | ---------------- | ------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| 01  | Hồ sơ            | Trùng thông tin liên hệ chỉ cảnh báo để kiểm tra, không chặn cứng.              | Hai anh em dùng chung số điện thoại phụ huynh.                                         | Vẫn tạo được 2 hồ sơ riêng sau khi giáo vụ xác minh.                                                     |
| 02  | Ghi danh         | Mỗi học viên chỉ có 1 lượt còn hiệu lực cho cùng khóa và đợt.                   | Đăng ký lần 2 cùng khóa/đợt hoặc chuyển sang lớp khác cùng khóa.                       | Chặn đăng ký trùng. Cho phép chuyển lớp hợp lệ và giữ nguyên lịch sử.                                    |
| 03  | Xếp lớp          | Chỉ giữ chỗ và tạo khoản phải thu sau khi xác nhận xếp lớp thành công.          | Lớp còn 1 chỗ, 2 người xác nhận đăng ký cùng lúc.                                      | Chỉ 1 lượt được xếp và tạo khoản phải thu. Người chờ chưa phát sinh nợ.                                  |
| 04  | Lịch học         | Kiểm tra sức chứa, phòng, lớp, giáo viên và học viên theo thời gian thực tế.    | Xếp mới, đổi lịch, dạy thay hoặc xếp học bù.                                           | Không trùng lịch. Giờ dạy chỉ tính cho người thực dạy.                                                   |
| 05  | Bảo lưu          | Quản lý trạng thái độc lập theo từng lượt học; quay lại phải kiểm hạn/chỗ/lịch. | Học viên học 2 khóa, bảo lưu 1 khóa rồi quay lại.                                      | Lớp còn lại không bị ảnh hưởng. Số dư học phí chỉ được chuyển/cấn trừ đúng 1 lần.                        |
| 06  | Học phí          | Tách rõ phải thu, đã thu, giảm, hoàn và cấn trừ.                                | Thu nhiều đợt, hủy phiếu sai hoặc chuyển phí sang lớp khác.                            | Công nợ khớp chứng từ giao dịch. Không thu vượt, không tính chuyển phí nội bộ thành doanh thu mới.       |
| 07  | Học tập          | Mỗi khóa có quy định chuyên cần, trọng số và điều kiện đạt riêng.               | Có buổi hủy, buổi học bù hoặc còn thiếu điểm thành phần bắt buộc.                      | Không tính buổi hủy vào chuyên cần. Không cho chốt tổng kết khi thiếu điểm bắt buộc.                     |
| 08  | Phân quyền       | Giới hạn theo vai trò, lớp, buổi dạy và hồ sơ cá nhân.                          | Giáo viên dạy thay hoặc học viên xem kết quả.                                          | Chỉ thao tác đúng phạm vi được cấp. Mọi thay đổi quan trọng có lưu lịch sử `audit_logs`.                 |
| 09  | Nghỉ lễ          | Tự bỏ ngày nghỉ theo cơ sở khi sinh lịch; rà soát riêng lịch đã công bố.        | Thêm ngày nghỉ giữa khóa 36 buổi tại 1 cơ sở.                                          | Chỉ đề xuất dời các buổi bị ảnh hưởng; sau duyệt vẫn đủ 36 buổi và tự cập nhật ngày kết thúc.            |
| 10  | Xếp lịch tự động | Ràng buộc cứng phải thỏa trước khi xét nguyện vọng tối ưu.                      | Chạy thử 50 GV, 1.000 HV, 100 lớp × 36 buổi (3.600 buổi), gồm cả kịch bản thiếu phòng. | Đo được thời gian chạy và số buổi xếp được; nêu rõ lý do buổi chưa xếp; chặn công bố lịch vi phạm.       |
| 11  | Nghỉ dạy         | Chỉ xử lý các buổi bị ảnh hưởng và giữ nguyên lịch đã khóa.                     | GV nghỉ đột xuất 3 ngày, ảnh hưởng 6 buổi (có buổi đã khóa).                           | Liệt kê đủ 6 buổi; báo người có quyền mở khóa buổi đã chốt; các buổi khác giữ nguyên.                    |
| 12  | Dạy thay         | Người nhận thay xác nhận trước khi Giáo vụ duyệt phân công.                     | GV B nhận thay GV A 1 buổi rồi thử sửa điểm cả lớp và điểm danh buổi khác.             | B chỉ thao tác được đúng buổi nhận thay. Lịch HV hiển thị B dạy thay A, không lộ lý do nghỉ.             |
| 13  | Học bù           | Buổi bù liên kết buổi gốc; kiểm tra trùng lịch trước khi duyệt.                 | Không có GV thay → hủy buổi gốc, buổi bù được đổi giờ 2 lần.                           | Giữ đầy đủ lịch sử; chỉ buổi bù hoàn thành được tính 1 lần; các bên nhận lịch/phòng/GV mới.              |
| 14  | Chấm công        | Đối chiếu giờ vào/ra, sổ đầu bài và xác nhận duyệt công của Giáo vụ.            | B dạy thay A 90 phút; 1 buổi khác bị hủy; thử duyệt công 2 lần.                        | B nhận 90 phút, A = 0; buổi hủy = 0; duyệt lại không cộng trùng giờ công.                                |
| 15  | AI Agent         | Dùng đúng quyền người yêu cầu; Agent đề xuất, người phụ trách duyệt.            | Đề xuất đổi lịch cả kỳ, nhưng trước khi duyệt có người đặt mất phòng.                  | Giải thích rõ phương án & ảnh hưởng; kiểm tra lại trước khi lưu, báo trùng và chặn lưu/không tự công bố. |

## 2. Danh mục ca kiểm thử chức năng & bảo mật (`T01`–`T18`)

| Mã  | Nhóm kiểm thử | Nội dung kiểm thử chính                                                                                                               | Trạng thái hiện tại                       |
| --- | ------------- | ------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------- |
| T01 | Tuyển sinh    | Cảnh báo hồ sơ trùng liên hệ/họ tên+ngày sinh và chặn ghi danh trùng đang hiệu lực.                                                   | Chưa triển khai                           |
| T02 | Tuyển sinh    | Tranh chấp chỗ cuối (2 luồng đồng thời) & danh sách chờ chưa giữ chỗ/tính phí.                                                        | Chưa triển khai                           |
| T03 | Tuyển sinh    | Chuyển lớp, bảo lưu và hủy không làm sai sĩ số, công nợ hay trạng thái lớp khác.                                                      | Chưa triển khai                           |
| T04 | Lịch học      | Chặn xung đột đồng thời của cả 4 đối tượng (phòng, giáo viên, lớp, học viên).                                                         | Chưa triển khai                           |
| T05 | Lịch học      | Ngày lễ trước/sau công bố, đủ số buổi, sức chứa, thiết bị, lịch rảnh, giới hạn giờ, di chuyển.                                        | Chưa triển khai                           |
| T06 | Lịch học      | Nghỉ đột xuất, nhận/từ chối dạy thay, học bù, thông báo 3 bên và chấm công đúng buổi.                                                 | Chưa triển khai                           |
| T07 | Học phí       | Đóng nhiều đợt sau khi áp dụng miễn giảm và cập nhật đúng số còn nợ.                                                                  | Một phần (`AUTH02`)                       |
| T08 | Học phí       | Thu đồng thời (race condition), chặn thu vượt (`400`), hoàn 1 phần/toàn phần (`tuition_payments`) và khôi phục công nợ khi hủy phiếu. | Một phần (`AUTH02` + `BUG-05`)            |
| T09 | Học phí       | Đối soát báo cáo doanh thu/công nợ khớp 100% phiếu thu, miễn giảm và hoàn phí.                                                        | Chưa triển khai                           |
| T10 | Học tập       | Cách tính tỷ lệ chuyên cần (loại trừ buổi hủy) và giới hạn quyền sửa sau hạn khóa.                                                    | Chưa triển khai                           |
| T11 | Học tập       | Trọng số điểm, chặn chốt khi thiếu điểm bắt buộc và xét điều kiện đạt theo khóa.                                                      | Chưa triển khai                           |
| T12 | Học tập       | Giáo viên chỉ thao tác trong lớp/buổi được phân công (`403` lớp khác) và đúng khung giờ buổi học.                                     | Một phần (`AUTH01` + `BUG-01..04`)        |
| T13 | Phân quyền    | Đối chiếu đầy đủ mọi thao tác 4 vai trò theo `RBAC-MATRIX.md`.                                                                        | Một phần (`AUTH01/03`)                    |
| T14 | Phân quyền    | Cô lập dữ liệu cá nhân, chặn tài khoản bị khóa/chờ xác minh (`403`) và thu hồi JWT tức thì (`BUG-07`).                                | Đã hoàn thành (`AUTH03` + `BUG-07`)       |
| T15 | Phân quyền    | Truy vết `audit_logs` bắt buộc (`record_audit_log_strict`), Maker-Checker (`disburse`) và Admin override có lý do.                    | Đã hoàn thành (`AUTH01..03` + `Sprint 0`) |
| T16 | Mở rộng       | Học lại sau bảo lưu, kiểm tra hạn bảo lưu và đảm bảo số dư chỉ dùng 1 lần.                                                            | Chưa triển khai                           |
| T17 | Mở rộng       | Kiểm tra đầu vào, thứ tự danh sách chờ và hiển thị thông tin trên cổng học viên.                                                      | Chưa triển khai                           |
| T18 | Mở rộng       | Thông báo không gửi lặp và chỉ cấp xác nhận/chứng chỉ khi học viên đủ điều kiện.                                                      | Chưa triển khai                           |

## 3. Nghiệm thu UAT & Triển khai thử (`NT01`–`NT03`, `TK01`–`TK03`)

- **NT01:** Chạy thử trọn luồng Giáo vụ & Giáo viên (mở lớp → ghi danh → thu phí → điểm danh → nhập điểm → tổng kết).
- **NT02:** Chạy thử trọn luồng Học viên & Quản trị (phạm vi cá nhân, duyệt ngoại lệ, đối soát báo cáo).
- **NT03:** Khắc phục lỗi UAT và chạy kiểm thử hồi quy (Re-test) các luồng liên quan.
- **TK01:** Chạy thử bản deploy và đo tốc độ phản hồi các chức năng chính (bao gồm bài test xếp lịch 3.600 buổi).
- **TK02:** Kiểm thử sao lưu (`mysqldump`) và khôi phục sang DB riêng, đối chiếu khớp bản ghi trước/sau.
- **TK03:** Khởi tạo danh mục, số dư đầu kỳ và bộ tài khoản chính thức theo 4 vai trò.

## 4. Quy chuẩn kiểm tra tự động trước khi gửi PR

Mọi Pull Request vào `develop` bắt buộc vượt qua toàn bộ cổng kiểm tra sau (cũng được chạy tự động qua `.github/workflows/ci.yml`):

```bash
npm run typecheck
npm run lint
npm run format:check
npm run build
```

Với thay đổi trong `backend-php/`:

```bash
find backend-php -name '*.php' -print0 | xargs -0 -n1 php -l
```

Chạy 3 bộ kiểm thử hồi quy Backend Sprint 0 trên DB cô lập `ifbbpro_center_qa` (Windows PowerShell):

```powershell
.\backend-php\tests\run-qa-tests.ps1
```

> Khi nhóm chốt cài đặt test runner DOM (xem `KI-003` trong [KNOWN-ISSUES.md](../known-issues/KNOWN-ISSUES.md)), bổ sung lệnh `npm test` (Vitest) vào `.github/workflows/ci.yml`.
