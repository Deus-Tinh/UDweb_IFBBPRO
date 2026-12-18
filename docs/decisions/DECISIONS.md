# Nhật ký quyết định kỹ thuật (Architecture Decision Records)

Mọi quyết định quan trọng về công nghệ, kiến trúc, thư viện hoặc quy trình nhóm đều phải được ghi nhận tại đây.

---

## ADR-001: Chọn React + TypeScript (Strict) + Vite + React Router cho Frontend

- **Ngày:** 2026-12-16
- **Trạng thái:** Accepted
- **Bối cảnh:** Dự án cần một nền tảng SPA nhẹ, khởi động nhanh, kiểm tra lỗi kiểu dữ liệu sớm để nhiều thành viên và AI Agents cùng code ổn định.
- **Quyết định:** Sử dụng React 19, TypeScript (`strict: true`), Vite, React Router, ESLint (flat config) và Prettier; bật alias `@/*` → `src/*`.
- **Hệ quả:** Giảm lỗi runtime do sai kiểu dữ liệu; bắt buộc chạy `typecheck`, `lint`, `format:check`, `build` trước khi gửi PR.

## ADR-002: Áp dụng Feature-based Architecture kèm thư mục `src/layouts/static/`

- **Ngày:** 2026-12-16
- **Trạng thái:** Accepted
- **Bối cảnh:** Dự án có 11 nghiệp vụ độc lập cần phát triển song song, đồng thời nhóm cần một khu vực riêng để dựng các giao diện tĩnh trước khi ghép dữ liệu động.
- **Quyết định:**
  - Tổ chức mã nguồn theo 11 thư mục feature trong `src/features/*`, chỉ giao tiếp với nhau qua `index.ts`.
  - Tạo thư mục `src/layouts/static/` (kèm `StaticLayout`) chuyên lưu trữ các bố cục và thành phần giao diện tĩnh.
  - Chỉ khởi tạo `index.ts` làm ranh giới cho mỗi feature ban đầu; tạo thư mục con (`components/`, `hooks/`, `services/`, `types/`, `utils/`, `tests/`) khi triển khai nghiệp vụ thật để tránh tạo code giả.
- **Hệ quả:** Hạn chế xung đột merge giữa các thành viên và giữ ranh giới rõ giữa UI tĩnh và logic nghiệp vụ động.

## ADR-003: Chiến lược nhánh Git `main` + `develop` trên `Deus-Tinh/UDweb_IFBBPRO`

- **Ngày:** 2026-12-16
- **Trạng thái:** Accepted
- **Bối cảnh:** Cần giữ nhánh `main` luôn ổn định/đúng trong khi cả nhóm phát triển liên tục.
- **Quyết định:**
  - `main`: nhánh ổn định, không commit trực tiếp.
  - `develop`: nhánh tích hợp chung cho nhóm phát triển.
  - Mỗi task phát triển trên nhánh riêng tách từ `develop` (`feat/`, `fix/`, `docs/`, `refactor/`, `chore/`) và merge vào `develop` qua PR.
- **Hệ quả:** Bảo vệ lịch sử `main`, kiểm soát xung đột và review tập trung trên `develop`.

## ADR-004: Quy chuẩn giao diện tĩnh phẳng (`0px`, không `box-shadow`) & Cơ sở dữ liệu MySQL trên XAMPP

- **Ngày:** 2026-12-16
- **Trạng thái:** Accepted
- **Bối cảnh:** Nhóm cần dựng cổng thông tin Trung tâm Ngoại ngữ IFBBPRO tham khảo nhịp bố cục cổng giáo dục nhưng hoàn toàn tách biệt hình ảnh/ngữ liệu để tránh vấn đề bản quyền, đồng thời thống nhất phong cách phẳng sắc nét và cơ sở dữ liệu cục bộ dễ triển khai cho cả nhóm.
- **Quyết định:**
  - Giao diện tuân thủ nghiêm 2 nguyên tắc hình học: `border-radius: 0px` toàn bộ thành phần và `box-shadow: none` toàn trang (dùng đường kẻ `1px`, tương phản bề mặt và typography để phân tầng).
  - Toàn bộ chữ viết, dữ liệu khóa học/lịch thi/thông báo và hình ảnh minh họa trong `public/images/` được tạo mới hoàn toàn cho thương hiệu IFBBPRO.
  - Cơ sở dữ liệu chính thức sử dụng **MySQL / MariaDB chạy qua XAMPP** với lược đồ khởi tạo tại `docs/database/schema.sql`. Frontend React kết nối thông qua Backend REST API (`src/shared/services/httpClient.ts`), không kết nối trực tiếp tới MySQL từ trình duyệt.
- **Hệ quả:** Giao diện phẳng đồng bộ, dễ tái sử dụng từng khối component và cấu trúc mock data khớp sẵn với các bảng MySQL khi nhóm triển khai Backend.

## ADR-005: Phân quyền 4 vai trò (`admin` > `staff` > `teacher` > `student`) & Backend PHP 8.2 thuần trên XAMPP

- **Ngày:** 2026-12-17
- **Trạng thái:** Accepted
- **Bối cảnh:** Trung tâm Ngoại ngữ cần tách biệt rõ vai trò vận hành hằng ngày (Giáo vụ lập hồ sơ, mở lớp, lập phiếu thu) với vai trò quản trị phê duyệt (Admin duyệt hoàn tiền, quản lý phân quyền), đồng thời khóa chặt phạm vi dữ liệu theo lớp cho Giáo viên và Học viên.
- **Quyết định:**
  - Áp dụng hệ thống 4 vai trò: `admin` (cấp 4 — duy nhất 1 tài khoản, toàn quyền cả 4 khu vực `/admin`, `/staff`, `/teacher`, `/student` **trừ** quyền lập yêu cầu hoàn tiền nhằm đảm bảo tách biệt Maker-Checker, đồng thời bị khóa cứng không cho tạo thêm Admin hoặc hạ quyền) > `staff` / Giáo vụ (cấp 3 — toàn quyền vận hành tại `/staff`, là vai trò duy nhất được lập yêu cầu hoàn tiền `POST /staff/refunds`, kèm quyền **chỉ xem** tại `/teacher`, chặn `403` thao tác ghi `/teacher/*`, `/admin`, `/student`) > `teacher` / Giáo viên (cấp 2 — chỉ lớp được phân công) > `student` / Học viên (cấp 1 — chỉ lớp đã ghi danh).
  - Kiểm soát tài chính chặt chẽ trên MySQL (`SELECT ... FOR UPDATE`): chặn thu học phí vượt công nợ còn lại (`400 PAYMENT_EXCEEDS_BALANCE`) để `audit_logs` luôn khớp 100% biến động số dư, và chặn người lập tự phê duyệt yêu cầu hoàn tiền của chính mình (`403 SELF_APPROVAL_FORBIDDEN`).
  - Thực thi kiểm tra quyền **2 lớp**: Frontend (`ProtectedRoute`, `PermissionGate`, thanh điều hướng lọc theo vai trò) để điều hướng UX, và Backend PHP 8.2 (`require_roles`, `assert_can_view_teacher_class`, `assert_can_write_teacher_class`, `assert_student_enrolled_class`) đối chiếu trực tiếp trên MySQL XAMPP để chặn triệt để truy cập trái phép (`HTTP 403`).
  - Bổ sung bảng `audit_logs` (và `middleware/audit.php`) tự động ghi lại toàn bộ thao tác ghi dữ liệu, hiển thị tại tab **Nhật ký hoạt động** của `/admin` để truy vết minh bạch mọi hành động của Admin và nhân sự.
  - Dùng PHP 8.2 thuần + PDO + Bearer Token HS256 (không phụ thuộc Composer) đặt trong `backend-php/` và đồng bộ sang `xampp/htdocs/ifbbpro-api`.
- **Hệ quả:** Mọi thành viên dùng XAMPP đều có thể chạy Backend thật sau 1 bước copy + import SQL; mọi module nghiệp vụ sau này kế thừa trực tiếp middleware `auth.php` và `src/features/auth/`.
