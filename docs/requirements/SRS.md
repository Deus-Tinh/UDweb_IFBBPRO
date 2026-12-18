# Đặc tả yêu cầu nghiệp vụ — SRS (Software Requirements Specification)

> **Trạng thái:** Bản chuẩn hóa theo Kế hoạch nhóm (`KẾ HOẠCH 2026 | QUẢN LÝ TRUNG TÂM NGOẠI NGỮ` — `PT01`). Nhóm tiếp tục cập nhật chi tiết công thức tính điểm, thời hạn bảo lưu và chính sách hoàn phí khi chốt nghiệp vụ.

## 1. Giới thiệu và phạm vi hệ thống

- **Tên dự án:** Hệ thống Quản lý Trung tâm Ngoại ngữ — IFBBPRO (`UDweb_IFBBPRO`)
- **Mục tiêu:** Số hóa toàn trình vận hành trung tâm ngoại ngữ từ quản lý hồ sơ học viên, tuyển sinh, đào tạo, lịch giảng dạy (bao gồm nghỉ dạy, dạy thay, học bù, chấm công, tối ưu lịch & AI Agent hỗ trợ), thu học phí, điểm danh, kết quả học tập tới báo cáo quản trị.
- **Phạm vi nghiệp vụ:**
  - **Trong phạm vi chính (`Bản đầu` + `Đợt sau`):** Quản lý trung tâm **Ngoại ngữ** theo 4 vai trò chính thức.
  - **Ngoài phạm vi hiện tại (mở rộng sau nếu cần):** Đào tạo Tin học.

## 2. Nhóm người dùng (4 vai trò chính thức)

| Cấp | Vai trò (`users.role`)    | Nhiệm vụ cốt lõi                                                                                                     | Phạm vi dữ liệu                                                                          |
| --- | ------------------------- | -------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| 4   | **Quản trị (`admin`)**    | Quản trị hệ thống, phân quyền tài khoản, cấu hình ngày nghỉ/tham số, phê duyệt ngoại lệ (giảm/hủy/hoàn phí, mở khóa) | Toàn trung tâm (`/admin`, `/staff`, `/teacher`, `/student`; tách biệt Maker-Checker phí) |
| 3   | **Giáo vụ (`staff`)**     | Hồ sơ học viên, ghi danh, xếp lớp, mở lớp, xếp lịch/phân công, dạy thay/học bù/duyệt công, lập phiếu thu & đề nghị   | Vận hành trung tâm (`/staff` ghi, `/teacher` chỉ xem; không tự duyệt hoàn/hủy phí)       |
| 2   | **Giáo viên (`teacher`)** | Khai báo lịch rảnh/bận, xin nghỉ, nhận/từ chối dạy thay, ghi sổ đầu bài, chấm công, điểm danh và nhập điểm           | Chỉ các lớp/buổi được phân công (`/teacher`)                                             |
| 1   | **Học viên (`student`)**  | Xem hồ sơ cá nhân, thời khóa biểu, điểm danh cá nhân (check-in khi mở cổng), bảng điểm và lịch sử học phí            | Chỉ dữ liệu và các lớp mình đã ghi danh (`/student`)                                     |

> Chi tiết quyền từng nghiệp vụ xem tại [RBAC-MATRIX.md](./RBAC-MATRIX.md).

## 3. Quy chuẩn ánh xạ Mã Task trên Plan ↔ Module mã nguồn

Để tránh lệch mã giữa Kế hoạch Google Sheets và cấu trúc thư mục `src/features/`, toàn nhóm thống nhất bảng ánh xạ sau (khi tạo nhánh và file `docs/tasks/<TASK-ID>-<name>.md`, dùng **đúng Mã việc trên Plan**):

| Mã việc trên Plan      | Nhóm nghiệp vụ trên Plan      | Module mã nguồn (`src/features/*`) |
| ---------------------- | ----------------------------- | ---------------------------------- |
| `HT03`, `HT04`         | Tài khoản, Phiên & Phân quyền | `src/features/auth`                |
| `HS01`–`HS06`          | Hồ sơ học viên                | `src/features/students`            |
| `GV01`                 | Giáo viên (hồ sơ, lịch rảnh)  | `src/features/teachers`            |
| `DT01`–`DT03`          | Danh mục môn & Khóa học       | `src/features/courses`             |
| `DT04`–`DT06`          | Quản lý lớp học               | `src/features/classes`             |
| `LH01`–`LH14`          | Lịch giảng dạy, Dạy thay, AI  | `src/features/schedules`           |
| `TS01`–`TS07`          | Tuyển sinh, Ghi danh, Bảo lưu | `src/features/enrollments`         |
| `HP01`–`HP07`          | Học phí, Công nợ & Hoàn phí   | `src/features/tuition`             |
| `KQ01`–`KQ03`          | Điểm danh & Chuyên cần        | `src/features/attendance`          |
| `KQ04`–`KQ06`          | Kết quả học tập & Xét cấp độ  | `src/features/grades`              |
| `QT01`–`QT07`          | Dashboard, Báo cáo & Quản trị | `src/features/reports` (+ `auth`)  |
| `HV01`, `TB01`, `CC01` | Cổng HV, Thông báo, Chứng chỉ | Tích hợp vào các module liên quan  |

## 4. Đặc tả chức năng chi tiết

### 4.1. Nền tảng, Hạ tầng & Tài khoản (`HT01`–`HT04`) — _Bản đầu_

| Mã   | Tên chức năng                      | Yêu cầu nghiệp vụ chính                                                                        |
| ---- | ---------------------------------- | ---------------------------------------------------------------------------------------------- |
| HT01 | Khởi tạo ứng dụng và cơ sở dữ liệu | Dựng khung Frontend/Backend, kết nối MySQL XAMPP và có quy trình sao lưu/khôi phục dữ liệu.    |
| HT02 | Môi trường thử và dữ liệu mẫu      | Khởi tạo khóa/lớp ngoại ngữ, lịch học và bộ tài khoản mẫu cho đủ 4 vai trò.                    |
| HT03 | Cấp tài khoản và quản lý phiên     | Cấp/đăng ký tài khoản, đăng nhập, đăng xuất, đổi mật khẩu và khóa phiên/tài khoản khi cần.     |
| HT04 | Phân quyền theo vai trò và dữ liệu | Thực thi kiểm tra quyền 2 lớp (UI và API) theo vai trò, lớp được phân công và dữ liệu cá nhân. |

### 4.2. Hồ sơ học viên (`HS01`–`HS06`)

| Mã   | Tên chức năng                        | Đợt     | Yêu cầu nghiệp vụ chính                                                                     |
| ---- | ------------------------------------ | ------- | ------------------------------------------------------------------------------------------- |
| HS01 | Thêm mới và cấp mã học viên          | Bản đầu | Cấp mã duy nhất (`HV-xxx`), lưu thông tin cá nhân, liên hệ và thông tin phụ huynh nếu có.   |
| HS02 | Hồ sơ và trạng thái từng lượt học    | Bản đầu | Cập nhật liên hệ, đính kèm tệp; tổng hợp trạng thái từ từng lượt học độc lập.               |
| HS03 | Cảnh báo hồ sơ có thể trùng          | Bản đầu | Cảnh báo (không chặn cứng) khi trùng SĐT/email hoặc họ tên + ngày sinh để giáo vụ xác minh. |
| HS04 | Tìm kiếm nhanh & Bộ lọc đa tiêu chí  | Bản đầu | Tìm theo mã, họ tên, liên hệ; lọc theo khóa, lớp, trạng thái học tập hoặc công nợ.          |
| HS05 | Hồ sơ học tập 360° theo học viên     | Đợt sau | Xem tổng hợp lịch sử lớp, chuyển lớp, bảo lưu, học phí, chuyên cần và kết quả học tập.      |
| HS06 | Nhập/Xuất danh sách học viên (Excel) | Đợt sau | Nhập danh sách từ file mẫu có báo lỗi chi tiết từng dòng; xuất danh sách theo bộ lọc.       |

### 4.3. Tuyển sinh & Biến động lớp (`TS01`–`TS07`)

| Mã   | Tên chức năng                 | Đợt     | Yêu cầu nghiệp vụ chính                                                                         |
| ---- | ----------------------------- | ------- | ----------------------------------------------------------------------------------------------- |
| TS01 | Kiểm tra đầu vào và gợi ý lớp | Đợt sau | Lưu điểm kỹ năng đầu vào và gợi ý trình độ/lớp phù hợp.                                         |
| TS02 | Ghi danh và kiểm soát trùng   | Bản đầu | Chặn ghi danh trùng lượt đang hiệu lực cùng khóa và đợt; chuyển lớp đi theo luồng riêng.        |
| TS03 | Danh sách chờ theo khóa và ca | Đợt sau | Ghi nhận nhu cầu khóa và ca học; khi chưa xếp lớp thì chưa giữ chỗ và chưa phát sinh học phí.   |
| TS04 | Xác nhận xếp lớp và giữ chỗ   | Bản đầu | Kiểm tra sĩ số, trùng lịch, trạng thái lớp; xác nhận nguyên tử (atomic) cho giữ chỗ và tạo phí. |
| TS05 | Chuyển lớp và chênh lệch phí  | Đợt sau | Kiểm tra điều kiện lớp đích, cập nhật sĩ số 2 lớp, giữ lịch sử và xử lý chênh lệch học phí.     |
| TS06 | Bảo lưu hoặc hủy ghi danh     | Đợt sau | Ghi nhận hạn bảo lưu, nhả chỗ lớp và xử lý số dư của đúng lượt học (không ảnh hưởng lớp khác).  |
| TS07 | Quay lại sau bảo lưu          | Đợt sau | Kiểm tra hạn bảo lưu, chỗ trống, lịch học và số dư (chỉ dùng 1 lần) trước khi xếp học lại.      |

### 4.4. Đào tạo — Khóa học & Lớp học (`DT01`–`DT06`) — _Bản đầu_

| Mã   | Tên chức năng                       | Yêu cầu nghiệp vụ chính                                                                       |
| ---- | ----------------------------------- | --------------------------------------------------------------------------------------------- |
| DT01 | Danh mục ngoại ngữ và chương trình  | Phân loại theo ngôn ngữ (Anh, Nhật, Hàn, Trung...), chương trình và trình độ.                 |
| DT02 | Thiết lập khóa học và trình độ      | Khai báo số buổi, thời lượng mỗi buổi, học phí chuẩn, giáo trình và chuẩn đầu ra.             |
| DT03 | Cấu hình đánh giá theo khóa         | Thiết lập thang điểm, thành phần/trọng số điểm, tỷ lệ chuyên cần tối thiểu và điều kiện đạt.  |
| DT04 | Mở lớp ngoại ngữ theo đợt           | Chọn khóa học, đợt mở, giáo viên chính, thời gian dự kiến, sĩ số tối đa và mức phí áp dụng.   |
| DT05 | Vòng đời và điều kiện nhận học viên | Theo dõi trạng thái lớp (`tuyển sinh` → `đang học` → `kết thúc` / `hủy`); chặn xếp khi đóng.  |
| DT06 | Danh sách học viên và sổ đầu bài    | Quản lý danh sách lớp, hiển thị trạng thái học phí theo quyền và tiến độ giảng dạy từng buổi. |

### 4.5. Lịch giảng dạy, Dạy thay, Chấm công & AI Agent (`LH01`–`LH14`)

| Mã   | Tên chức năng                    | Đợt     | Yêu cầu nghiệp vụ chính                                                                                                              |
| ---- | -------------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| LH01 | Phòng học và sức chứa            | Bản đầu | Quản lý cơ sở, phòng học, thiết bị, sức chứa và khung thời gian phòng bảo trì/ngừng sử dụng.                                         |
| LH02 | Cấu hình ca học & Lịch nghỉ lễ   | Bản đầu | Khai báo khung ca, ngày học và ngày nghỉ theo cơ sở; thêm ngày nghỉ sẽ liệt kê các buổi đã công bố bị ảnh hưởng.                     |
| LH03 | Tạo lịch học tự động theo buổi   | Bản đầu | Nhập khai giảng, số buổi, thời lượng, tần suất → tự sinh đủ buổi theo ca, trừ ngày nghỉ và tính ngày kết thúc.                       |
| LH04 | Kiểm tra xung đột và sức chứa    | Bản đầu | Chặn trùng phòng, lớp, giáo viên, học viên; kiểm tra sức chứa, thiết bị, chuyên môn, lịch rảnh, giới hạn giờ và thời gian di chuyển. |
| LH05 | Dời buổi, dạy thay và học bù     | Bản đầu | Kiểm tra lại toàn bộ ràng buộc khi thay đổi; lưu lịch sử, người thực dạy và liên kết buổi gốc – buổi bù.                             |
| LH06 | Tra cứu thời khóa biểu trực quan | Bản đầu | Xem theo ngày/tuần/tháng/kỳ; lọc theo cơ sở, phòng, lớp, giáo viên; học viên tự nhận lịch từ lớp đã ghi danh.                        |
| LH07 | Duyệt và khóa lịch               | Bản đầu | Giáo vụ duyệt lịch nháp trước khi công bố, khóa buổi đã chốt; lưu phiên bản, người duyệt, lý do và thời điểm.                        |
| LH08 | Xếp lại lịch bị ảnh hưởng        | Bản đầu | Giữ nguyên buổi không liên quan và buổi đã khóa; so sánh lịch cũ – mới; thông báo GV và HV sau khi duyệt.                            |
| LH09 | Xin nghỉ dạy                     | Bản đầu | GV gửi đơn nghỉ; giáo vụ duyệt/từ chối, liệt kê các buổi bị ảnh hưởng và chặn phân công mới trong thời gian nghỉ.                    |
| LH10 | Phân công dạy thay               | Bản đầu | Lọc GV theo chuyên môn, lịch rảnh, cơ sở, tải dạy; GV nhận thay xác nhận rồi Giáo vụ duyệt; quyền chỉ giới hạn theo buổi.            |
| LH11 | Dời buổi và xếp học bù           | Bản đầu | Đề xuất ca bù khi thiếu người thay/trùng lễ; liên kết buổi gốc, tính lại ngày kết thúc; buổi hủy không tính tiến độ.                 |
| LH12 | Xác nhận giờ thực dạy            | Bản đầu | GV ghi giờ vào/ra + sổ đầu bài; giáo vụ đối chiếu và duyệt công cho đúng người thực dạy; tách khỏi điểm danh HV.                     |
| LH13 | Tối ưu lịch theo kỳ              | Đợt sau | Chạy bộ xếp lịch nền theo kỳ/đợt/lớp: đảm bảo hard constraints trước, tối ưu nguyện vọng/cân bằng giờ/giảm đổi phòng.                |
| LH14 | AI Agent điều phối đào tạo       | Đợt sau | Nhận yêu cầu tiếng Việt, gọi bộ xếp lịch, giải thích xung đột, so sánh phương án; dùng đúng quyền người yêu cầu và chờ người duyệt.  |

### 4.6. Học phí & Công nợ (`HP01`–`HP07`)

| Mã   | Tên chức năng                        | Đợt     | Yêu cầu nghiệp vụ chính                                                                                              |
| ---- | ------------------------------------ | ------- | -------------------------------------------------------------------------------------------------------------------- |
| HP01 | Tạo khoản phải thu khi xếp lớp       | Bản đầu | Chỉ tạo đúng 1 khoản phải thu khi xếp lớp thành công; lưu mức phí và hạn đóng.                                       |
| HP02 | Miễn giảm và học bổng                | Bản đầu | Áp dụng ưu đãi theo tỷ lệ hoặc số tiền cố định kèm lý do và phê duyệt (Maker-Checker).                               |
| HP03 | Thu một lần hoặc nhiều đợt           | Bản đầu | Ghi nhận từng phiếu thu theo lượt học và cập nhật công nợ còn lại sau mỗi giao dịch.                                 |
| HP04 | Chặn thu vượt và hủy phiếu sai       | Bản đầu | Chặn thu vượt số dư còn nợ (có khóa đồng thời); hủy phiếu cần lý do, phê duyệt và giữ nguyên chứng từ gốc.           |
| HP05 | Quản lý biên lai & Lịch sử giao dịch | Bản đầu | Cấp mã biên lai duy nhất, in phiếu thu và tra cứu toàn bộ lịch sử thanh toán.                                        |
| HP06 | Theo dõi nợ và hạn đóng              | Bản đầu | Theo dõi tổng phải thu, đã thu, còn nợ, số dư và hạn đóng theo học viên, lớp và khóa.                                |
| HP07 | Hoàn phí và cấn trừ số dư            | Đợt sau | Chỉ hoàn hoặc cấn trừ phần dư đã được duyệt; không ghi nhận 1 khoản hai lần; không tính chuyển nội bộ thành thu mới. |

### 4.7. Theo dõi học tập (`KQ01`–`KQ06`) — _Bản đầu_

| Mã   | Tên chức năng                     | Yêu cầu nghiệp vụ chính                                                                                       |
| ---- | --------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| KQ01 | Điểm danh theo buổi thực dạy      | Ghi nhận trạng thái (`có mặt`, `đi muộn`, `vắng có phép`, `vắng không phép`); hỗ trợ HV check-in khi mở cổng. |
| KQ02 | Nội dung buổi học và hạn sửa      | Lưu bài dạy, bài tập về nhà và áp dụng giới hạn thời gian sửa sau buổi học theo quy định trung tâm.           |
| KQ03 | Tỷ lệ chuyên cần và cảnh báo vắng | Tính chuyên cần trên số buổi thực học trong giai đoạn ghi danh (bỏ buổi hủy) và cảnh báo vắng quá ngưỡng.     |
| KQ04 | Điểm định kỳ và cuối khóa         | Nhập điểm từng kỹ năng/bài thi theo cấu hình trọng số của khóa học.                                           |
| KQ05 | Tổng kết và đề xuất cấp độ tiếp   | Kiểm tra đủ điểm bắt buộc và điều kiện chuyên cần trước khi chốt công bố; gợi ý cấp độ tiếp theo.             |
| KQ06 | Quyền xem và sửa kết quả          | GV chỉ sửa điểm lớp phụ trách (GV dạy thay không sửa điểm cả lớp); HV chỉ xem kết quả cá nhân đã công bố.     |

### 4.8. Quản trị vận hành & Dịch vụ học viên (`QT01`–`QT07`, `GV01`, `HV01`, `TB01`, `CC01`)

| Mã   | Tên chức năng                           | Đợt     | Yêu cầu nghiệp vụ chính                                                                       |
| ---- | --------------------------------------- | ------- | --------------------------------------------------------------------------------------------- |
| GV01 | Hồ sơ, chuyên môn và lịch rảnh GV       | Bản đầu | Lưu chuyên môn, cơ sở, lịch rảnh/bận, ca ưu tiên và giới hạn giờ dạy của giáo viên.           |
| HV01 | Cổng thông tin học viên                 | Đợt sau | Học viên xem lịch học, học phí, chuyên cần và bảng điểm cá nhân đã công bố.                   |
| QT01 | Bảng điều khiển tổng quan               | Đợt sau | Tổng hợp học viên, lượt ghi danh, lớp, phòng, thực thu và công nợ.                            |
| QT02 | Báo cáo tuyển sinh và sĩ số             | Đợt sau | Thống kê tuyển mới, chuyển lớp, bảo lưu và tỷ lệ lấp đầy lớp học.                             |
| QT03 | Kết quả học tập và giờ dạy              | Đợt sau | Tổng hợp chuyên cần, tỷ lệ đạt và giờ thực dạy (bao gồm cả giờ dạy thay đã duyệt).            |
| QT04 | Đối soát học phí và công nợ             | Đợt sau | Đối chiếu thu, giảm, hoàn và nợ khớp chứng từ nguồn; loại trừ chuyển phí nội bộ khỏi thu mới. |
| QT05 | Xuất dữ liệu báo cáo (Excel/PDF)        | Đợt sau | Xuất báo cáo tuyển sinh, học phí, điểm và giờ dạy theo đúng giới hạn quyền của người xuất.    |
| QT06 | Cấu hình hệ thống & Quản lý nhân sự     | Bản đầu | Quản lý nhân sự, phân quyền, thông tin trung tâm và các tham số vận hành chung.               |
| QT07 | Nhật ký thao tác quan trọng (Audit Log) | Bản đầu | Ghi nhận người thực hiện, thời điểm và nội dung thay đổi về ghi danh, phí, điểm, lịch, quyền. |
| TB01 | Thông báo lịch và nhắc học phí          | Đợt sau | Gửi đúng người khi thay đổi lịch hoặc đến hạn đóng học phí; chống gửi lặp.                    |
| CC01 | Xác nhận hoàn thành và chứng chỉ        | Đợt sau | Cấp và tra cứu xác nhận hoàn thành/chứng chỉ cho học viên đủ điều kiện tốt nghiệp khóa.       |

## 5. Lộ trình triển khai 8 bước (theo tab `LỘ TRÌNH`)

1. **01 · Chuẩn bị (`Bản đầu`):** Chốt phạm vi, phân quyền, CSDL, giao diện, công nghệ và quy ước làm chung.
2. **02 · Nền tảng (`Bản đầu`):** Tài khoản, học viên, giáo viên, khóa, lớp, phòng và ca học.
3. **03 · Vận hành (`Bản đầu`):** Sinh lịch theo ca (trừ nghỉ lễ) → ghi danh → xếp lớp → thu phí → nghỉ dạy/dạy thay/học bù/chấm công.
4. **04 · Học tập (`Bản đầu`):** Điểm danh → nhập điểm → tổng kết lớp.
5. **05 · Chạy thử (`Bản đầu`):** Kiểm thử luồng chính, phân quyền, học phí và sao lưu/khôi phục dữ liệu mẫu.
6. **06 · Mở rộng (`Đợt sau`):** Đầu vào, danh sách chờ, chuyển lớp, bảo lưu, học lại, hoàn phí và cổng học viên mở rộng.
7. **07 · Tiện ích (`Đợt sau`):** Tối ưu lịch theo kỳ, AI Agent điều phối, báo cáo, xuất Excel/PDF, thông báo và chứng chỉ.
8. **08 · Bàn giao:** Nghiệm thu UAT (`NT01–NT03`), chạy thử hiệu năng (`TK01–TK03`) và bàn giao tài liệu/mã nguồn (`BG01–BG04`).

## 6. Yêu cầu phi chức năng

- **Khả năng bảo trì:** TypeScript `strict: true`, kiến trúc Feature-based tách UI / Hook / Service, Backend PHP 8.2 + PDO prepared statements.
- **Bảo mật & Toàn vẹn dữ liệu:**
  - Phân quyền bắt buộc ở cả Frontend và Backend API; mọi giao dịch tài chính và xếp chỗ cuối phải khóa giao dịch (`SELECT ... FOR UPDATE`).
  - Không hardcode secret/mật khẩu thật trong mã nguồn; tài khoản bị khóa lập tức mất quyền truy cập.
  - Bắt buộc ghi `audit_logs` cho mọi thao tác thay đổi dữ liệu trọng yếu.
- **Hiệu năng mục tiêu:** Bộ xếp lịch tự động (`LH13`) phải đo được thời gian và tỷ lệ xếp thành công trên quy mô thử nghiệm **50 giáo viên, 1.000 học viên, 100 lớp × 36 buổi (3.600 buổi)** mà không công bố lịch vi phạm ràng buộc cứng.
- **Giao diện & Khả năng truy cập:** Tuân thủ chuẩn thiết kế phẳng `border-radius: 0px`, `box-shadow: none` (`ADR-004`), hỗ trợ responsive trên desktop và thiết bị di động.
