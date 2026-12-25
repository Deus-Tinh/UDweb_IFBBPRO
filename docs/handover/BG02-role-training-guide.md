# BG02 · Tài liệu Đào tạo Thực hành Trực tiếp Theo 4 Vai trò

- **Mã công việc:** `BG02`
- **Hệ thống:** Web Quản lý Trung tâm Ngoại ngữ `UDweb_IFBBPRO`
- **Đường dẫn thực hành cục bộ / thử nghiệm:**
  - Giao diện Web (Frontend): `http://localhost:5173`
  - Máy chủ API (Backend OpenAPI): `http://127.0.0.1:8000/docs`
- **Kiểm chứng tự động các luồng thực hành:** `backend-py/tests/test_bg02_training_walkthrough_qa.py`

---

## 0. Chuẩn bị Trước Buổi Đào tạo

1. Đảm bảo CSDL đã chạy đủ 37 bảng và nạp danh mục đầu kỳ (`TK03`):
   ```bash
   python3 backend-py/scripts/init_opening_data.py --apply-catalog --verify
   ```
2. Đăng nhập tại trang `/login` bằng tài khoản theo đúng vai trò thực hành (không dùng chung tài khoản giữa các vai trò để kiểm chứng chính xác phân quyền `Quy tắc 08`).
3. Nguyên tắc an toàn chung:
   - Mọi thao tác thay đổi dữ liệu trọng yếu đều tự động lưu vào `audit_logs`.
   - Không tự sửa trực tiếp CSDL bỏ qua giao diện/API (đặc biệt học phí, hoàn tiền, chấm công và lịch học).

---

## 1. Bài Thực hành Vai trò Quản trị viên (`admin` · `/admin`)

| STT | Luồng thực hành trên giao diện `/admin`                     | Thao tác mẫu                                                                                                                                   | Kết quả kỳ vọng                                                                                           |
| :-: | :---------------------------------------------------------- | :--------------------------------------------------------------------------------------------------------------------------------------------- | :-------------------------------------------------------------------------------------------------------- |
| 1.1 | **Tổng quan quản trị** (`Tổng quan`)                        | Kiểm tra KPI toàn trung tâm, danh sách tài khoản, yêu cầu hoàn tiền chờ duyệt, nhật ký kiểm toán.                                              | Hiển thị đủ số liệu; tài khoản `staff` bị chặn `403` khi truy cập.                                        |
| 1.2 | **Phân quyền & Khóa tài khoản** (`Tài khoản & Vai trò`)     | Chuyển vai trò hoặc tạm khóa một tài khoản không phải Admin (`isActive = false`). Thử tự khóa Admin.                                           | Tài khoản bị khóa mất phiên đăng nhập ngay lập tức (`401`); hệ thống chặn tự sửa/tạo Admin thứ 2 (`403`). |
| 1.3 | **Cơ sở vật chất & Lịch năm** (`Cơ sở & Lịch nghỉ`)         | Thêm cơ sở, phòng học (kèm sức chứa & thiết bị), khung giờ học và ngày nghỉ lễ theo cơ sở/toàn trung tâm.                                      | Danh mục mới xuất hiện ngay tại bộ xếp lịch của Giáo vụ (`LH01`, `LH02`).                                 |
| 1.4 | **Duyệt & Giải ngân hoàn tiền** (`Hoàn tiền Maker-Checker`) | Mở đề nghị hoàn tiền do Giáo vụ lập → bấm **Duyệt hoàn tiền** → kiểm tra trạng thái _Chờ chi_ → bấm **Xác nhận giải ngân** kèm mã chứng từ.    | Chỉ sau khi giải ngân mới sinh bút toán hoàn trên sổ cái và giảm _Thực thu_ (`Quy tắc 06`).               |
| 1.5 | **Báo cáo điều hành & Xuất file** (`Báo cáo & Xuất file`)   | Xem `QT02` (Tuyển sinh & Sức chứa), `QT03` (Học tập & Giờ dạy); tải đồng thời 3 định dạng **Excel (.xlsx)**, **CSV (.csv)** và **PDF (.pdf)**. | File mở được sạch lỗi công thức, khớp số liệu sổ cái; ghi log `EXPORT_REPORT`.                            |
| 1.6 | **Thu hồi chứng nhận** (`Chứng chỉ`)                        | Chọn chứng chỉ đã cấp sai thông tin → bấm **Thu hồi** kèm lý do → tra cứu mã tại `/certificates/verify`.                                       | Tra cứu công khai lập tức báo _Đã thu hồi_ (`valid = false`).                                             |

---

## 2. Bài Thực hành Vai trò Giáo vụ (`staff` · `/staff`)

| STT | Luồng thực hành trên giao diện `/staff`           | Thao tác mẫu                                                                                                                                                                                                                                        | Kết quả kỳ vọng                                                                                                                                          |
| :-: | :------------------------------------------------ | :-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 2.1 | **Hồ sơ học viên & Excel (`HS06`)**               | Thêm mới học viên (kiểm tra cảnh báo trùng SĐT phụ huynh `Quy tắc 01`); tải file mẫu Excel → nhập hàng loạt → xuất danh sách.                                                                                                                       | Tạo đúng mã học viên duy nhất; báo lỗi chi tiết từng dòng nếu sai định dạng.                                                                             |
| 2.2 | **Kiểm tra đầu vào (`TS01`)**                     | Nhập điểm 4 kỹ năng đầu vào cho học viên → xem danh sách khóa học gợi ý phù hợp trình độ.                                                                                                                                                           | Tự động phân loại trình độ và đề xuất khóa học đang mở.                                                                                                  |
| 2.3 | **Mở lớp, Ghi danh & Danh sách chờ (`TS03`)**     | Mở lớp mới gắn khóa học, phòng học, GV chính; duyệt đơn ghi danh `confirmed`; đưa học viên vào danh sách chờ khi lớp đầy rồi đôn lớp khi trống chỗ.                                                                                                 | Chỉ đơn `confirmed` mới giữ chỗ & sinh 1 phiếu thu; danh sách chờ không sinh công nợ (`Quy tắc 03`).                                                     |
| 2.4 | **Chuyển lớp (`TS05`) & Bảo lưu (`TS07`)**        | Chuyển lớp cùng khóa và xem trước cấn trừ học phí; bảo lưu 1 khóa học (lớp khác không ảnh hưởng) rồi cho học viên quay lại trong hạn.                                                                                                               | Số dư chỉ cấn trừ **một lần** (`Quy tắc 05`), không tính cấn trừ thành doanh thu thu mới (`Quy tắc 06`).                                                 |
| 2.5 | **Xếp lịch 5 chế độ (`LH04/05/07/13/14`)**        | Thử lập bản nháp `LH07` → duyệt → công bố; hủy 1 buổi → tạo buổi **học bù liên kết** → gán **GV dạy thay**; chạy **Tối ưu cả kỳ (`LH13`)**; nhập yêu cầu tiếng Việt vào **AI Điều phối (`LH14`)** để so sánh dạy thay/học bù rồi bấm duyệt/từ chối. | Mọi lịch đều kiểm tra xung đột phòng/GV/HV thực tế; `LH13` & `LH14` không tự công bố lịch và chặn lưu ngay nếu có phòng bị đặt xen ngang (`Quy tắc 15`). |
| 2.6 | **Thu học phí & Lập đề nghị hoàn (`HP03`)**       | Thu học phí theo 2 đợt trên cùng phiếu thu; thử thu vượt công nợ; lập đề nghị hoàn tiền gửi Admin duyệt.                                                                                                                                            | Chặn thu vượt; Giáo vụ không thể tự duyệt đề nghị hoàn do mình lập.                                                                                      |
| 2.7 | **Duyệt nghỉ phép (`LH09`) & Chấm công (`LH12`)** | Duyệt đơn xin nghỉ của GV (xem danh sách buổi ảnh hưởng & buổi khóa `Quy tắc 11`); đối chiếu sổ đầu bài & giờ vào/ra rồi duyệt công GV.                                                                                                             | Chặn duyệt trùng công (`409`); buổi hủy có giờ thực dạy = `0` (`Quy tắc 14`).                                                                            |
| 2.8 | **Cấp chứng nhận (`CC01`) & Cảnh báo (`KQ03`)**   | Xem danh sách học viên có nguy cơ vắng (`KQ03`); kiểm tra điều kiện đủ chuyên cần + đủ điểm đạt rồi cấp chứng nhận & in bản A4 ngang.                                                                                                               | Chặn cấp nếu thiếu điểm bắt buộc hoặc chưa đạt chuyên cần (`Quy tắc 07`, `T18`).                                                                         |

---

## 3. Bài Thực hành Vai trò Giáo viên (`teacher` · `/teacher`)

| STT | Luồng thực hành trên giao diện `/teacher`     | Thao tác mẫu                                                                                                                           | Kết quả kỳ vọng                                                                                                                     |
| :-: | :-------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------------- | :---------------------------------------------------------------------------------------------------------------------------------- |
| 3.1 | **Lịch rảnh & Đơn xin nghỉ (`LH09`)**         | Khai báo khung rảnh/bận theo tuần; gửi đơn xin nghỉ nêu rõ khung thời gian và lý do.                                                   | Hệ thống liệt kê các buổi học bị ảnh hưởng để Giáo vụ điều phối.                                                                    |
| 3.2 | **Điểm danh & Cổng tự điểm danh**             | Bật cổng tự điểm danh cho buổi đang diễn ra; điểm danh trực tiếp cho học viên (`Có mặt`, `Đi trễ`, `Nghỉ có phép`, `Nghỉ không phép`). | Học viên chỉ tự điểm danh được trong khung giờ buổi học khi cổng đang mở.                                                           |
| 3.3 | **Sổ đầu bài (`KQ02`)**                       | Ghi chủ đề bài giảng, tóm tắt nội dung và bài tập về nhà ngay sau buổi học (trong hạn 48 giờ).                                         | Quá hạn 48 giờ hoặc buổi đã khóa sẽ không cho GV tự sửa, cần Giáo vụ/Admin xử lý ngoại lệ.                                          |
| 3.4 | **Nhập điểm thành phần (`KQ01`)**             | Nhập điểm giữa kỳ & cuối kỳ cho lớp mình làm **Giáo viên chính**; kiểm tra điểm tổng kết trọng số tự tính.                             | Giáo viên dạy thay chỉ thao tác được trên buổi dạy thay, **bị chặn `403`** khi sửa điểm lớp hay điểm danh buổi khác (`Quy tắc 12`). |
| 3.5 | **Chấm công & Xuất giờ dạy (`LH12`, `QT05`)** | Ghi giờ vào/ra thực tế sau buổi học gửi Giáo vụ duyệt; tải bảng tổng hợp giờ dạy cá nhân (Excel/CSV/PDF).                              | Giáo viên chỉ tải được giờ dạy của chính mình (chặn `403` nếu truyền `teacherId` người khác).                                       |

---

## 4. Bài Thực hành Vai trò Học viên (`student` · `/student`)

| STT | Luồng thực hành trên giao diện `/student` | Thao tác mẫu                                                                                                                                   | Kết quả kỳ vọng                                                                       |
| :-: | :---------------------------------------- | :--------------------------------------------------------------------------------------------------------------------------------------------- | :------------------------------------------------------------------------------------ |
| 4.1 | **Hồ sơ cá nhân & Khóa học mở**           | Kiểm tra & cập nhật thông tin liên hệ cá nhân; xem danh mục lớp đang mở tuyển sinh.                                                            | Không lộ thông tin cá nhân của học viên khác hay số điện thoại/lương của GV.          |
| 4.2 | **Đăng ký học, Danh sách chờ & Thi thử**  | Gửi đơn đăng ký lớp mở; đăng ký danh sách chờ nếu lớp đầy; đăng ký kỳ thi thử sắp mở (`AUTH05`).                                               | Chặn đăng ký trùng cùng lớp/khóa (`Quy tắc 02`) và chặn đăng ký trùng kỳ thi thử.     |
| 4.3 | **Thời khóa biểu & Tự điểm danh**         | Xem lịch học tuần (nếu có GV dạy thay, màn hình hiển thị rõ _GV B dạy thay GV A_, không lộ lý do nghỉ); bấm **Tự điểm danh** khi buổi mở cổng. | Trạng thái điểm danh cập nhật tức thì vào tỷ lệ chuyên cần (`KQ03`).                  |
| 4.4 | **Kết quả học tập, Học phí & Chứng nhận** | Tra cứu bảng điểm, lịch sử phiếu thu/công nợ và tải/xác thực mã chứng nhận hoàn thành (`CC01`).                                                | Chỉ xem được dữ liệu cá nhân; mọi truy cập chéo ID đều bị cô lập/chặn (`Quy tắc 08`). |

---

## 5. Xử lý Sự cố Thường gặp Trong Quá trình Sử dụng (FAQ)

| Tình huống gặp phải                                                                             | Nguyên nhân theo Quy tắc nghiệp vụ                                                                               | Cách xử lý đúng                                                                          |
| :---------------------------------------------------------------------------------------------- | :--------------------------------------------------------------------------------------------------------------- | :--------------------------------------------------------------------------------------- |
| Không bấm được duyệt đề xuất trên **AI Điều phối (`LH14`)**, báo lỗi `409 AI_PROPOSAL_CONFLICT` | Có người khác đã đặt phòng/giáo viên trong khoảng thời gian chờ duyệt (`Quy tắc 15`).                            | Tạo yêu cầu phân tích mới để AI cập nhật lịch phòng/GV trống hiện tại.                   |
| Giáo viên không sửa được Sổ đầu bài sau 2 ngày                                                  | Đã hết cửa sổ chỉnh sửa chuẩn `48 giờ` hoặc buổi đã khóa (`KQ02`).                                               | Liên hệ Giáo vụ (khi quá hạn) hoặc Quản trị viên (khi buổi đã khóa) nhập lý do ngoại lệ. |
| Không cấp được chứng nhận hoàn thành (`409 CERTIFICATE_NOT_ELIGIBLE`)                           | Học viên thiếu điểm thành phần bắt buộc hoặc chưa đạt tỷ lệ chuyên cần tối thiểu của khóa (`Quy tắc 07`, `T18`). | Bổ sung điểm thành phần / kiểm tra buổi học bù trước khi cấp lại.                        |
| Giáo vụ không thấy nút duyệt hoàn tiền                                                          | Cơ chế kiểm soát 2 cấp **Maker-Checker** (`Quy tắc 06`).                                                         | Chuyển mã đề nghị hoàn tiền sang Quản trị viên duyệt và xác nhận giải ngân.              |

---

## 6. Phiếu Xác nhận Hoàn thành Đào tạo Trực tiếp (`BG02`)

| Vai trò tham gia đào tạo | Các luồng đã thực hành trực tiếp | Đánh giá đạt | Người hướng dẫn | Đại diện tiếp nhận ký tên |
| :----------------------- | :------------------------------- | :----------: | :-------------- | :------------------------ |
| Quản trị viên (`Admin`)  | Mục 1.1 – 1.6                    |    ☐ Đạt     | Lê Duy Khánh    | ____________________      |
| Giáo vụ (`Staff`)        | Mục 2.1 – 2.8                    |    ☐ Đạt     | Lê Duy Khánh    | ____________________      |
| Giáo viên (`Teacher`)    | Mục 3.1 – 3.5                    |    ☐ Đạt     | Lê Duy Khánh    | ____________________      |
| Học viên (`Student`)     | Mục 4.1 – 4.4                    |    ☐ Đạt     | Lê Duy Khánh    | ____________________      |
