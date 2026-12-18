# Đặc tả Màn hình & Luồng thao tác theo 4 vai trò (`PT05`)

> **Mục tiêu:** Thống nhất toàn bộ bản đồ màn hình (Sitemap), luồng tương tác chính và nguyên tắc hiển thị dữ liệu cho cả 4 vai trò (`admin`, `staff`, `teacher`, `student`) cùng cổng thông tin công khai, bám sát [SRS.md](../requirements/SRS.md), [RBAC-MATRIX.md](../requirements/RBAC-MATRIX.md) và [BUSINESS-RULES.md](../database/BUSINESS-RULES.md).

---

## 1. Bản đồ Route & Phân vùng màn hình (Sitemap)

| Nhóm màn hình            | Route chính / Sub-route dự kiến                                                                                                               | Layout            | Vai trò được phép                     | Ghi chú triển khai                                                     |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------- | ----------------- | ------------------------------------- | ---------------------------------------------------------------------- |
| Cổng thông tin công khai | `/`, `/static`, `/?auth=login`, `/?auth=register`                                                                                             | `StaticLayout`    | Public                                | Đã có ở `PortalShellPage` + `AuthModal` (`AUTH03`)                     |
| Xác thực & Hệ thống      | `/login`, `/403`, `/architecture`, `/*` (404)                                                                                                 | `MainLayout`      | Public / Đã đăng nhập                 | `/login` đồng bộ `LoginForm`; `/403` hiển thị rõ vai trò & nút quay về |
| Không gian Quản trị      | `/admin` (tabs/routes: `overview`, `users`, `refunds`, `audit-logs`, `holidays`, `settings`, `reports`)                                       | `WorkspaceLayout` | `admin`                               | Đã có nền `/admin`; tách dần sang sub-route ở Sprint 1+                |
| Không gian Giáo vụ       | `/staff` (`students`, `enrollments`, `link-requests`, `courses`, `classes`, `schedules`, `substitutions`, `timesheets`, `tuition`, `reports`) | `WorkspaceLayout` | `staff`, `admin`                      | Đã có nền `/staff`; mở rộng từng module theo Bước 02–07                |
| Không gian Giáo viên     | `/teacher` (`classes`, `classes/:id/attendance`, `classes/:id/grades`, `availability`, `leaves`, `substitutions`, `timesheets`)               | `WorkspaceLayout` | `teacher`, `admin`, `staff` (chỉ xem) | `staff` nhận `canWrite = false` (ẩn toàn bộ nút ghi)                   |
| Cổng Học viên (`HV01`)   | `/student` (`dashboard`, `timetable`, `attendance`, `grades`, `tuition`, `certificates`, `profile`)                                           | `WorkspaceLayout` | `student`, `admin`                    | `admin` có bộ chọn học viên (`availableStudents`) để kiểm tra hộ       |

---

## 2. Luồng xác thực, Đăng ký & Điều hướng phiên (`AUTH01`–`AUTH05`)

```mermaid
flowchart TD
  A["Khách truy cập /"] -->|Bấm Đăng nhập| B["AuthModal (?auth=login)"]
  A -->|Bấm Đăng ký| C["AuthModal (?auth=register)"]

  B -->|POST /auth/login| D{"Kết quả xác thực"}
  D -->|200 OK| E["Lưu JWT + chuyển route theo role"]
  D -->|403 PENDING_VERIFICATION| F["Hiển thị trạng thái chờ Giáo vụ xác minh (72h)"]
  D -->|403 ACCOUNT_DISABLED / 429| G["Hiển thị cảnh báo lỗi rõ ràng"]

  C -->|POST /auth/register| H{"Kiểm tra email hồ sơ students"}
  H -->|Case A: Email mới| E
  H -->|Case B/C: Trùng hồ sơ cũ| I["202 PENDING_VERIFICATION (không cấp JWT, gửi hàng đợi AUTH04)"]

  E --> R1["admin → /admin"]
  E --> R2["staff → /staff"]
  E --> R3["teacher → /teacher"]
  E --> R4["student → /student"]

  R1 & R2 & R3 & R4 -->|Đổi quyền / khóa ở server| J["401 SESSION_INVALIDATED → Xóa phiên & đưa về /?auth=login"]
  R1 & R2 & R3 & R4 -->|Truy cập route sai quyền| K["/403 ForbiddenPage"]
```

---

## 3. Luồng thao tác chi tiết theo từng vai trò

### 3.1. Vai trò Quản trị (`admin` — `/admin`)

| Màn hình / Tab                       | Mã Plan                | Thành phần giao diện chính                                                                                           | Luồng thao tác & Ràng buộc                                                                                                          |
| ------------------------------------ | ---------------------- | -------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| **Tổng quan trung tâm**              | `QT01`–`QT04`          | 6 thẻ KPI (`Học viên`, `Lớp đang học`, `Phòng/Lấp đầy`, `Thực thu`, `Công nợ`, `Phiếu chờ duyệt`), biểu đồ           | Lọc theo kỳ/tháng/cơ sở; số liệu đối chiếu khớp 100% `tuition_payments`.                                                            |
| **Quản lý Tài khoản & Nhân sự**      | `HT03`, `QT06`         | Bảng user 4 vai trò, badge hồ sơ liên kết (`GV-xxx`/`HV-xxx`), nút đổi vai trò & khóa/mở khóa                        | Khóa cứng Admin duy nhất; khi đổi sang `teacher`/`student` mở modal chọn hồ sơ có sẵn (`BUG-07`); thu hồi JWT.                      |
| **Phê duyệt Ngoại lệ & Hoàn tiền**   | `HP02`, `HP04`, `HP07` | Hàng đợi phiếu chờ duyệt (`Hoàn tiền`, `Miễn giảm`, `Hủy phiếu`, `Bảo lưu`) + nút **Duyệt / Từ chối / Xác nhận chi** | Chặn tự duyệt (`SELF_APPROVAL_FORBIDDEN`); duyệt hoàn ghi `pending_payout` → bấm xác nhận chi chuyển `disbursed` kèm mã tham chiếu. |
| **Ngày nghỉ lễ & Mở khóa lịch/điểm** | `LH02`, `LH07`, `KQ02` | Lịch nghỉ theo cơ sở + danh sách buổi đã khóa / điểm đã chốt cần mở lại                                              | Mở khóa bắt buộc mở modal nhập `overrideReason` trước khi xác nhận; tự ghi `audit_logs`.                                            |
| **Nhật ký hoạt động (Audit Logs)**   | `QT07`                 | Bảng log có bộ lọc theo người thực hiện, vai trò, hành động (`CREATE/APPROVE/DISBURSE/OVERRIDE`), thời gian          | Chỉ đọc (bất biến), không cho sửa/xóa; hỗ trợ xuất đối soát.                                                                        |

### 3.2. Vai trò Giáo vụ (`staff` — `/staff`)

#### A. Luồng Hồ sơ Học viên & Tuyển sinh (`HS01`–`HS06`, `TS01`–`TS07`, `AUTH04`)

```mermaid
flowchart LR
  S1["Tạo hồ sơ HV (HS01)"] --> S2{"Trùng SĐT hoặc Tên+NS? (HS03)"}
  S2 -->|Có| S3["Banner cảnh báo vàng + nút Xem hồ sơ trùng / Vẫn tạo mới"]
  S2 -->|Không| S4["Lưu hồ sơ & cấp mã HV-xxx"]
  S3 -->|Giáo vụ xác minh| S4
  S4 --> S5["Kiểm tra đầu vào & Gợi ý lớp (TS01)"]
  S5 --> S6{"Lớp còn chỗ & hợp lệ?"}
  S6 -->|Còn chỗ| S7["Xác nhận xếp lớp (TS04) → Giữ chỗ + Tự tạo 1 khoản phải thu (HP01)"]
  S6 -->|Hết chỗ / Chưa mở| S8["Đưa vào Danh sách chờ (TS03) — Chưa giữ chỗ, chưa tạo nợ"]
  S7 --> S9["Biến động: Chuyển lớp (TS05) / Bảo lưu (TS06) / Học lại (TS07)"]
```

- **Màn hình Danh sách & Hồ sơ 360° học viên:** Thanh tìm kiếm nhanh (mã, tên, SĐT, email) + bộ lọc đa tiêu chí (khóa, lớp, trạng thái, công nợ) + nút Nhập/Xuất Excel (`HS06`). Khi bấm vào 1 học viên mở trang/drawer **Hồ sơ 360°** gồm 5 tab: `Thông tin & Tệp`, `Lịch sử lớp & Chuyển/Bảo lưu`, `Học phí & Phiếu thu`, `Chuyên cần`, `Kết quả học tập`.
- **Hàng đợi Xác minh liên kết tài khoản (`AUTH04`):** Danh sách `student_link_requests` đang `pending` (hiển thị hạn còn lại trong 72h), Giáo vụ đối chiếu hồ sơ rồi bấm **Duyệt liên kết** (cấp quy trình đặt mật khẩu mới) hoặc **Từ chối** (giải phóng email ngay).

#### B. Luồng Đào tạo, Xếp lịch, Dạy thay, Học bù & AI Agent (`DT01`–`DT06`, `LH01`–`LH14`)

```mermaid
flowchart TD
  L1["Cấu hình Cơ sở, Phòng, Ca học, Ngày nghỉ lễ (LH01–LH02)"] --> L2["Mở lớp theo khóa & đợt (DT04)"]
  L2 --> L3["Tạo lịch tự động theo số buổi, trừ ngày nghỉ (LH03)"]
  L3 --> L4{"Kiểm tra xung đột 4 đối tượng (LH04)"}
  L4 -->|Có trùng| L5["Highlight ô xung đột (Phòng/GV/Lớp/HV) + Gợi ý ca/phòng trống"]
  L4 -->|Hợp lệ| L6["Duyệt, Công bố & Khóa lịch (LH07)"]
  L6 --> L7["Phát sinh GV xin nghỉ (LH09) hoặc Thêm ngày nghỉ lễ"]
  L7 --> L8{"Chọn hướng xử lý cho từng buổi bị ảnh hưởng"}
  L8 -->|Có GV thay| L9["Gợi ý GV đủ chuyên môn/rảnh → GV nhận thay xác nhận → Giáo vụ duyệt (LH10)"]
  L8 -->|Thiếu GV / Trùng lễ| L10["Đề xuất ca học bù liên kết buổi gốc → Kiểm tra trùng → Duyệt & cập nhật ngày kết thúc (LH11)"]
  L9 & L10 --> L11["GV ghi sổ đầu bài & giờ vào/ra → Giáo vụ đối chiếu duyệt công thực dạy (LH12)"]
```

- **Màn hình Thời khóa biểu trực quan (`LH06`):** Chuyển chế độ `Ngày / Tuần / Tháng / Kỳ`, lọc theo cơ sở, phòng, lớp, giáo viên. Buổi đã khóa gắn icon ổ khóa (`is_locked = 1`), buổi dạy thay gắn badge `Dạy thay`, buổi học bù gắn liên kết buổi gốc.
- **Drawer AI Agent Điều phối (`LH14` — Đợt sau):** Nút mở bảng bên phải màn hình Thời khóa biểu; Giáo vụ nhập yêu cầu tiếng Việt (ví dụ: _"Đổi 2 buổi tối thứ 5 của lớp IEL65-26A tuần sau do phòng P.204 bảo trì"_) → Agent gọi bộ xếp lịch, hiển thị **bảng so sánh Lịch cũ vs Lịch đề xuất** kèm cảnh báo ảnh hưởng → Giáo vụ bấm **Kiểm tra lại & Duyệt áp dụng** (Agent tuyệt đối không tự lưu).

#### C. Luồng Học phí & Công nợ (`HP01`–`HP07`)

- **Bảng Khoản phải thu & Công nợ:** Cột chuẩn `Mã phiếu | Học viên | Lớp | Phải thu | Miễn giảm | Đã thu | Đã hoàn | Thực thu | Còn nợ | Hạn đóng | Trạng thái | Thao tác`.
- **Modal Thu học phí (`HP03`–`HP04`):** Ô nhập số tiền mặc định bằng `remainingBalance`, validate `1 <= amount <= remainingBalance` (chặn thu vượt ở cả FE & BE), chọn phương thức thanh toán, ghi chú → lưu vào `tuition_payments` → hiện nút **In phiếu thu** ngay sau khi thu thành công.
- **Modal Lập đề nghị Hoàn tiền / Miễn giảm / Hủy phiếu (Maker):** Chỉ hiển thị với `staff`; hiển thị số dư khả hoàn `refundableBalance`, nhập lý do bắt buộc → chuyển sang hàng đợi Admin duyệt.

### 3.3. Vai trò Giáo viên (`teacher` — `/teacher`)

| Màn hình / Tab                     | Mã Plan               | Thành phần chính & Ràng buộc                                                                                                                                                                                                                      |
| ---------------------------------- | --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Lớp phụ trách & Lịch dạy**       | `LH06`, `GV01`        | Danh sách lớp đang dạy + lịch dạy theo tuần; tách rõ buổi lớp chính và buổi nhận dạy thay (chỉ mở đúng buổi đó).                                                                                                                                  |
| **Điểm danh & Sổ đầu bài**         | `KQ01`–`KQ03`, `DT06` | Dropdown chọn buổi học (mặc định buổi hiện tại qua `pickDefaultAttendanceSchedule`, chặn chọn nhầm buổi tương lai); nút **Mở / Đóng cổng check-in** (tự báo lý do nếu ngoài khung giờ); bảng điểm danh 4 trạng thái + form ghi bài dạy & bài tập. |
| **Bảng điểm lớp học**              | `KQ04`–`KQ06`         | Nhập điểm theo từng thành phần/kỹ năng cấu hình của khóa (`0..10`), tự tính tổng kết & xét điều kiện chuyên cần. **Ẩn hoàn toàn** với GV chỉ dạy thay 1 buổi.                                                                                     |
| **Lịch rảnh, Xin nghỉ & Dạy thay** | `GV01`, `LH09`–`LH10` | Lưới chọn ca rảnh / ca ưu tiên; form gửi đơn xin nghỉ (tự liệt kê buổi bị ảnh hưởng); hộp thư lời mời dạy thay có nút **Nhận thay / Từ chối**.                                                                                                    |
| **Chấm công cá nhân**              | `LH12`                | Ghi nhận giờ vào/ra gắn với sổ đầu bài và xem tổng giờ thực dạy đã duyệt trong tháng (GV không tự duyệt công).                                                                                                                                    |

### 3.4. Vai trò Học viên (`student` — `/student`, `HV01`)

| Màn hình / Tab            | Mã Plan               | Thành phần chính & Ràng buộc                                                                                                                                                          |
| ------------------------- | --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Tổng quan & Lịch học**  | `LH06`, `HV01`        | Thẻ buổi học sắp tới + nút **Điểm danh ngay (Check-in)** chỉ bật khi `effectiveCheckinOpen = true`; lịch tuần hiển thị tên GV dạy thay nếu có (**không** hiển thị lý do nghỉ của GV). |
| **Chuyên cần cá nhân**    | `KQ01`, `KQ03`        | Thanh tiến độ % chuyên cần (tính trên buổi thực học, bỏ buổi hủy), cảnh báo khi vắng gần ngưỡng tối thiểu, chi tiết từng buổi.                                                        |
| **Bảng điểm & Chứng chỉ** | `KQ04`–`KQ06`, `CC01` | Xem bảng điểm các khóa đã công bố, cấp độ gợi ý tiếp theo và nút in/tải xác nhận hoàn thành khi đủ điều kiện.                                                                         |
| **Học phí & Biên lai**    | `HP05`–`HP06`         | Danh sách khoản phí theo từng lớp (`Phải thu`, `Đã thu`, `Đã hoàn`, `Còn nợ`, `Hạn đóng`) và lịch sử giao dịch/biên lai cá nhân.                                                      |
| **Hồ sơ & Đổi mật khẩu**  | `HT03`, `AUTH05`      | Xem mã học viên, thông tin liên hệ, cập nhật SĐT/địa chỉ cơ bản và đổi mật khẩu (yêu cầu mật khẩu cũ + chính sách 8–128 ký tự).                                                       |

---

## 4. Quy tắc tương tác bắt buộc trên toàn bộ màn hình

1. **Chống gửi trùng (Double-submit protection):** Mọi nút hành động ghi dữ liệu (`Thu phí`, `Duyệt hoàn tiền`, `Xác nhận xếp lớp`, `Check-in`, `Lưu điểm`) bắt buộc chuyển trạng thái `disabled` + hiển thị nhãn đang xử lý trong suốt thời gian chờ API.
2. **Bảo vệ dữ liệu nhạy cảm theo vai trò:**
   - Giáo viên không thấy cột học phí/công nợ và không thấy lớp của giáo viên khác.
   - Giáo vụ vào `/teacher` thấy thanh thông báo rõ chế độ **Chỉ xem (Read-only)** và không có nút ghi.
   - Học viên không thấy lý do nghỉ dạy của giáo viên và không thấy dữ liệu học viên khác.
3. **Thao tác nhạy cảm luôn có xác nhận + lý do:** Mở khóa lịch/điểm, hủy phiếu thu, duyệt/từ chối hoàn tiền, bảo lưu/hủy ghi danh, Admin override điểm danh đều phải mở hộp thoại xác nhận có ô nhập lý do bắt buộc.
