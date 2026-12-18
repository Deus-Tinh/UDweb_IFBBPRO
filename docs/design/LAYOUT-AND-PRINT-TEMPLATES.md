# Chuẩn hóa Bố cục Giao diện & Mẫu biểu in (`PT06`)

> **Mục tiêu:** Thống nhất Design System (`ADR-004`), cấu trúc menu theo 4 vai trò, chuẩn bộ lọc/bảng dữ liệu và 3 mẫu biểu in chính thức (**Danh sách lớp**, **Phiếu thu học phí**, **Bảng điểm**) để toàn bộ 11 module nghiệp vụ có giao diện đồng bộ tuyệt đối.

---

## 1. Design System & Quy chuẩn thị giác (`ADR-004`)

### 1.1. Nguyên tắc hình học bắt buộc

- **`border-radius: 0px`** trên toàn bộ thành phần (nút, thẻ, ô nhập, bảng, badge, modal, dropdown).
- **`box-shadow: none`** trên toàn bộ trang — phân tầng thị giác bằng đường viền sắc nét `1px solid` (`#D5E0F0` / `#B7C8E2`) và độ tương phản nền (`#F5F9FF` vs `#FFFFFF`).

### 1.2. Bảng màu chuẩn (Design Tokens)

| Nhóm màu        | Token / Mã Hex                                                                  | Mục đích sử dụng                                                |
| --------------- | ------------------------------------------------------------------------------- | --------------------------------------------------------------- |
| Thương hiệu     | `#0B1933` (Navy), `#132F59` (Navy mid)                                          | Thanh Topbar Workspace, tiêu đề bảng in, khu vực điều hướng tối |
| Hành động chính | `#0D5EF4` (Primary), `#0946BD` (Hover), `#E8F1FF` (Soft)                        | Nút chính, tab active, viền nhấn `2px`, trạng thái liên kết     |
| Nền & Viền      | `#F5F9FF` (Canvas), `#FFFFFF` (Surface), `#D5E0F0` (Border), `#B7C8E2` (Strong) | Nền workspace, thẻ card, lưới bảng dữ liệu                      |
| Văn bản         | `#111827` (Ink chính), `#4B5563` (Muted)                                        | Tiêu đề, nội dung chính, nhãn phụ và chú thích                  |
| Vai trò (Chip)  | Admin `#DC2626`, Staff `#EA580C`, Teacher `#0D5EF4`, Student `#16A34A`          | Gắn trên thanh tài khoản và bảng phân quyền (`JetBrains Mono`)  |
| Trạng thái      | Thành công `#16A34A`, Cảnh báo `#EA580C` / `#FACC15`, Lỗi/Nợ `#DC2626`          | Badge `Đã đóng / Đóng 1 phần / Quá hạn`, `Có mặt / Muộn / Vắng` |

### 1.3. Typography & Responsive Breakpoints

- **Chữ giao diện (UI):** `'Be Vietnam Pro', system-ui, sans-serif` (cỡ chuẩn `14px`–`15px`, line-height `1.5`–`1.6`).
- **Mã định danh & Số liệu:** `'JetBrains Mono', monospace` — bắt buộc dùng cho mã (`HV-001`, `IEL65-26A`, `PT-2026-001`), khung giờ (`18:30 - 20:30`), ngày (`YYYY-MM-DD`), số tiền (`4.060.000đ`) và điểm số (`8.50`) với `font-variant-numeric: tabular-nums`.
- **Breakpoints:**
  - Desktop chuẩn: `>= 1240px` (`max-width: 1240px` cho container nội dung; màn hình Thời khóa biểu/Bảng điểm rộng có thể mở `max-width: 1440px`).
  - Tablet: `768px – 1239px` (lưới 2 cột, bộ lọc tự xuống dòng, bảng cuộn ngang có cột mã cố định).
  - Mobile: `< 768px` (navigation chuyển thành Drawer, bảng chuyển chế độ cuộn ngang rõ ràng hoặc card tóm tắt).

---

## 2. Chuẩn hóa Bố cục Workspace & Menu theo 4 vai trò

### 2.1. Khung bố cục 3 tầng chuẩn (`WorkspaceLayout`)

1. **Topbar (`#0B1933`, viền đáy `2px solid #0D5EF4`, cao `64px`):** Logo `IFBBPRO` + danh sách mục chính theo vai trò + cụm thông tin tài khoản (Họ tên, Chip vai trò, nút Hồ sơ, nút Đăng xuất).
2. **Header trang + Thanh công cụ (Page Header & Filter Bar):**
   - Bên trái: Breadcrumb + Tiêu đề màn hình + mô tả ngắn 1 dòng.
   - Bên phải: Tối đa 1 nút Primary (`+ Tạo mới`), 1–2 nút Secondary (`Xuất Excel`, `In mẫu`).
3. **Vùng nội dung chính:** Thẻ thống kê tóm tắt (tối đa 4–6 thẻ trên 1 hàng) → Thanh tìm kiếm & bộ lọc đa tiêu chí → Bảng dữ liệu có phân trang (`pageSize` mặc định `20`) hoặc Lưới lịch trực quan.

### 2.2. Cấu trúc Menu chính thức theo từng vai trò

| Vai trò       | Nhóm menu hiển thị trên Topbar / Sub-navigation                                                                                                 |
| ------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| **Quản trị**  | `Tổng quan` · `Tài khoản & Quyền` · `Phê duyệt & Hoàn tiền` · `Nghỉ lễ & Khóa lịch` · `Nhật ký (Audit)` · `Báo cáo` · `Khu Giáo vụ`             |
| **Giáo vụ**   | `Học viên` · `Tuyển sinh & Xếp lớp` · `Khóa & Lớp học` · `Thời khóa biểu & Điều phối` · `Học phí & Công nợ` · `Giảng dạy (Chỉ xem)` · `Báo cáo` |
| **Giáo viên** | `Lớp phụ trách` · `Lịch dạy & Lịch rảnh` · `Điểm danh & Sổ đầu bài` · `Bảng điểm` · `Xin nghỉ & Dạy thay` · `Chấm công`                         |
| **Học viên**  | `Tổng quan & Check-in` · `Thời khóa biểu` · `Chuyên cần` · `Bảng điểm` · `Học phí & Phiếu thu` · `Hồ sơ cá nhân`                                |

### 2.3. Chuẩn Thanh tìm kiếm, Bộ lọc & Bảng dữ liệu

- **Thanh bộ lọc chuẩn:** Luôn đặt theo thứ tự `[Ô tìm kiếm từ khóa] → [Bộ lọc chính 1..3] → [Khoảng ngày] → [Nút Xóa bộ lọc]`. Mọi thay đổi bộ lọc phải đồng bộ query URL (để F5 không mất bộ lọc) và reset về `page=1`.
- **Trạng thái bắt buộc cho mọi bảng:**
  - `Loading`: Khung giữ chỗ (skeleton/loading banner) không giật bố cục.
  - `Empty`: Thông báo rõ nguyên nhân ("Chưa có dữ liệu" vs "Không tìm thấy kết quả khớp bộ lọc" kèm nút "Xóa bộ lọc").
  - `Error`: Thanh cảnh báo viền `#DC2626` kèm mã lỗi dễ hiểu và nút "Thử lại".
- **Quy chuẩn căn lề bảng:** Chữ căn trái; mã số & badge trạng thái căn giữa; số tiền, điểm số, sĩ số căn phải (`tabular-nums`).

---

## 3. Chuẩn hóa 3 Mẫu biểu in (`@media print` — Khổ A4/A5)

### Quy tắc in ấn chung

- Ẩn toàn bộ Topbar, Sidebar, thanh bộ lọc, phân trang và nút bấm khi in (`.no-print { display: none !important; }`).
- Nền trắng tuyệt đối (`#FFFFFF`), chữ đen (`#000000`), viền bảng `1px solid #111827`, giữ nguyên `border-radius: 0px`, không đổ bóng.
- Mọi mẫu in đều có **Khối tiêu đề chuẩn góc trái**:
  - `TRUNG TÂM NGOẠI NGỮ IFBBPRO`
  - `Địa chỉ: 128 Nguyễn Văn Cừ — Hotline: 1900 638 240 — Email: tuyensinh@ifbbpro.edu.vn`
- Mọi mẫu in đều ghi **Ngày giờ in** và **Người xuất biểu** ở chân trang để đối soát phân quyền (`RBAC-MATRIX.md`).

---

### Mẫu 01: Danh sách lớp học & Phiếu điểm danh (`A4 Ngang / Dọc`)

- **Người được phép in:** `admin`, `staff` (đủ thông tin lớp + trạng thái học phí theo quyền), `teacher` (chỉ lớp phụ trách — **ẩn hoàn toàn** cột trạng thái học phí).
- **Khối thông tin đầu trang:**
  - Tiêu đề: `DANH SÁCH HỌC VIÊN LỚP HỌC`
  - Lưới 2 cột: `Mã lớp`, `Khóa học`, `Đợt khai giảng`, `Giáo viên chính`, `Cơ sở & Phòng học`, `Ca học`, `Khai giảng – Kết thúc`, `Sĩ số (hiện tại / tối đa)`.
- **Bảng dữ liệu in:**

| STT | Mã HV    | Họ và tên     | Ngày sinh  | SĐT liên hệ | Trạng thái ghi danh | Học phí _(chỉ Admin/Giáo vụ)_ | Buổi 1 | Buổi 2 | ... | Ghi chú |
| --- | -------- | ------------- | ---------- | ----------- | ------------------- | ----------------------------- | ------ | ------ | --- | ------- |
| 1   | `HV-001` | Nguyễn Gia An | 12/04/2005 | 0912000111  | Đang học            | Đã đóng đủ                    |        |        |     |         |

- **Chân trang chữ ký:** `Giáo viên phụ trách` (ký, ghi rõ họ tên) | `Đại diện Giáo vụ` (ký, ghi rõ họ tên).

---

### Mẫu 02: Phiếu thu học phí / Biên lai giao dịch (`A5 Ngang` hoặc `2 liên trên A4`)

- **Người được phép in:** `admin`, `staff`, và `student` (chỉ in biên lai của chính mình).
- **Khối thông tin đầu trang:**
  - Tiêu đề: `PHIẾU THU HỌC PHÍ`
  - Góc phải (font monospace): `Mã hóa đơn: PT-2026-002` | `Mã giao dịch: PAY-20261218-0001` | `Ngày thu: DD/MM/YYYY HH:mm`.
- **Thông tin người nộp:** `Họ tên học viên`, `Mã học viên`, `Số điện thoại`, `Khóa học / Mã lớp`, `Phương thức thanh toán` (`Tiền mặt / Chuyển khoản / Thẻ`).
- **Bảng đối soát số tiền (khớp `tuition_invoices` + `tuition_payments`):**

| Khoản mục                                | Số tiền (VNĐ) |
| ---------------------------------------- | ------------: |
| Học phí niêm yết (`amount_due`)          |     2.925.000 |
| Miễn giảm / Ưu đãi (nếu có)              |             0 |
| Đã thu các đợt trước                     |     1.500.000 |
| **Số tiền thu lần này**                  | **1.425.000** |
| Tổng đã hoàn (nếu có, `amount_refunded`) |             0 |
| **Công nợ còn lại (`remainingBalance`)** |         **0** |

- **Dòng bắt buộc:** `Bằng chữ: Một triệu bốn trăm hai mươi lăm nghìn đồng chẵn.` + `Ghi chú / Hạn đóng đợt tiếp theo (nếu còn nợ)`.
- **Chân trang chữ ký:** `Người nộp tiền` | `Người lập phiếu / Thu ngân` | `Xác nhận Trung tâm`.
- **Quy tắc chống sửa chứng từ:** Nếu giao dịch là phiếu đã hủy hoặc đã hoàn tiền, mẫu in bắt buộc hiển thị dấu đóng chữ ngang đậm `[ĐÃ HỦY]` hoặc `[ĐÃ HOÀN MỘT PHẦN / TOÀN BỘ]` kèm lý do.

---

### Mẫu 03: Bảng điểm & Xác nhận kết quả cuối khóa (`A4 Dọc`)

- **Người được phép in:** `admin`, `staff`, `teacher` (lớp mình dạy — bản nháp chưa đóng dấu nếu chưa công bố), `student` (chỉ in bảng điểm cá nhân **sau khi đã công bố**).
- **Khối thông tin đầu trang:**
  - Tiêu đề: `BẢNG ĐIỂM & KẾT QUẢ HỌC TẬP CUỐI KHÓA`
  - Thông tin: `Họ và tên`, `Mã học viên`, `Ngày sinh`, `Khóa học & Trình độ`, `Mã lớp`, `Thời gian học`, `Giáo viên phụ trách`.
- **Bảng điểm thành phần theo cấu hình khóa (`DT03` + `KQ04`):**

| Thành phần đánh giá         | Trọng số (%) | Điểm đạt được | Ghi chú |
| --------------------------- | -----------: | ------------: | ------- |
| Điểm giữa kỳ / Kỹ năng 1..n |          40% |          7.50 |         |
| Điểm cuối khóa              |          60% |          8.20 |         |
| **Điểm tổng kết**           |     **100%** |      **7.92** |         |

- **Khối Tổng kết điều kiện đạt (`KQ05`):**
  - `Tỷ lệ chuyên cần`: `28 / 30 buổi thực học (93.3%)` _(không tính buổi hủy)_ — Yêu cầu tối thiểu: `>= 80%`.
  - `Kết luận`: **ĐẠT** / **CHƯA ĐẠT**.
  - `Đề xuất lộ trình tiếp theo`: Ví dụ `IELTS Intensive 6.5 -> 7.5+`.
  - `Mã tra cứu xác nhận` (khi cấp `CC01`): `CERT-2026-XXXX`.
- **Chân trang chữ ký:** `Giáo viên phụ trách` | `Phòng Đào tạo / Giáo vụ` | `Giám đốc Trung tâm` (ngày/tháng/năm).
