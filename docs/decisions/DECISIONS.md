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

## ADR-006: Auth Modal điều khiển qua URL (`?auth=login|register`) + Render Slots giữ ranh giới `layouts/static` & Chống chiếm quyền hồ sơ học viên

- **Ngày:** 2026-12-17
- **Trạng thái:** Accepted
- **Bối cảnh:** Hệ thống cần chuyển trải nghiệm Đăng nhập và Đăng ký tài khoản học viên sang hộp thoại Modal ở giữa màn hình ngay trên cổng thông tin mà không vi phạm quy tắc `src/layouts/static/` không phụ thuộc `src/features/*`, không làm mất chức năng `Đăng ký tư vấn` (`#consultation-register`), đồng thời ngăn chặn rủi ro người đăng ký công khai tự động chiếm quyền truy cập hồ sơ học viên cũ do Giáo vụ tạo trước khi chưa xác minh danh tính.
- **Quyết định:**
  - **Ranh giới Frontend:** `StaticLayout` và `StaticHeader` nhận prop giao diện tùy chọn `headerActions`, `renderMobileActions` và `modalSlot`; tầng trang `PortalShellPage` truyền `PortalHeaderActions`, `PortalMobileActions` và `AuthModal` vào. Điều khiển mở/đóng/chuyển tab Modal qua URL query `?auth=login` và `?auth=register` (bảo toàn mọi query khác, `#hash` và vị trí cuộn; chuyển tab dùng `replace: true`, mở mới push history để hỗ trợ nút Back; đăng xuất từ Workspace đưa về trang chủ sạch `/`).
  - **Chống chiếm quyền hồ sơ học viên (`POST /auth/register`):** Chỉ kích hoạt ngay (`201 ACTIVE`) ở môi trường dev `localhost` khi email hoàn toàn chưa có trong `users` lẫn `students` (Trường hợp A). Nếu trùng email với hồ sơ `students` có sẵn (Trường hợp B: 1 hồ sơ `user_id IS NULL`; Trường hợp C: nhiều hồ sơ hoặc đã liên kết), tuyệt đối **không** tự liên kết, **không** tạo hồ sơ trùng, **không** lưu mật khẩu của người chưa xác minh (khóa bằng hash ngẫu nhiên 256-bit, `password_discarded = 1`), chuyển sang `account_status = 'pending_verification'` kèm bản ghi `student_link_requests` có thời hạn `72 giờ` (`202 PENDING_VERIFICATION`). Khi yêu cầu hết hạn hoặc bị từ chối, tự động giải phóng `users.email` nhưng vẫn giữ lịch sử trong `student_link_requests` và `audit_logs` (`ON DELETE SET NULL`). Chặn kích hoạt tài khoản `pending_verification` qua `PATCH /admin/users/:id/role` (`403 PENDING_VERIFICATION_LOCKED`).
  - **Bảo mật mật khẩu, Transaction & Concurrency:** Bắt buộc mật khẩu đăng ký mới từ `8` đến `128` ký tự (gồm ít nhất 1 chữ cái in hoa và 1 ký tự đặc biệt), ưu tiên `PASSWORD_ARGON2ID` (chặn cắt ngầm 72 byte nếu fallback sang `bcrypt`, vẫn tương thích `password_verify` cho tài khoản cũ). Bổ sung `record_audit_log_strict()` không nuốt lỗi bên trong Transaction, khóa thứ tự đơn điệu `users` → `students` để triệt tiêu deadlock khi đăng ký đồng thời, nâng `students.user_id` lên `UNIQUE KEY uq_students_user`, và giới hạn tần suất qua bảng `auth_rate_limits` (`429 TOO_MANY_ATTEMPTS`).
- **Hệ quả:** Giữ nguyên kiến trúc phẳng `0px` và ranh giới module sạch; khóa chặt lỗ hổng chiếm đoạt dữ liệu học tập/học phí của học viên cũ và tạo nền tảng an toàn để triển khai giao diện Giáo vụ duyệt liên kết hồ sơ ở `AUTH04`.

## ADR-007: Tách biệt DDL (`schema.sql`), Migration, Dev Seed (`seeds/dev_seed.sql`) & CLI Admin Bootstrap (`BUG-06`)

- **Ngày:** 2026-12-18
- **Trạng thái:** Accepted
- **Bối cảnh:** Trong thiết kế trước đó (`AUTH01`), `docs/database/schema.sql` chứa lẫn `CREATE TABLE` với dữ liệu mẫu và câu lệnh `INSERT INTO users ... ON DUPLICATE KEY UPDATE` cho tài khoản Admin. Nếu thành viên chạy lại `schema.sql` trên database đang vận hành, mật khẩu và thông tin Admin có nguy cơ bị ghi đè ngoài ý muốn; đồng thời bộ test tích hợp chạy trực tiếp trên `ifbbpro_center` làm biến đổi dữ liệu dev cục bộ.
- **Quyết định:**
  - `docs/database/schema.sql` chỉ giữ thuần DDL (`SET NAMES utf8mb4`, `CREATE DATABASE`, `CREATE TABLE IF NOT EXISTS`).
  - Mọi dữ liệu mẫu dev (`staff`, `teacher`, `student`, khóa học, lớp, lịch, hóa đơn) tách sang `docs/database/seeds/dev_seed.sql` với `INSERT IGNORE` và **không** chứa tài khoản `admin`.
  - Khởi tạo tài khoản Admin duy nhất thực hiện qua script CLI `backend-php/scripts/bootstrap-admin.php` (đọc biến môi trường `IFBBPRO_ADMIN_EMAIL` / `IFBBPRO_ADMIN_PASSWORD`, từ chối thực thi qua web và từ chối ghi đè nếu hệ thống đã có `role = 'admin'`).
  - Bộ test tích hợp Backend chạy cô lập trên database riêng `ifbbpro_center_qa` qua `backend-php/tests/run-qa-tests.ps1` + PHP built-in server; chặn cứng chạy trực tiếp vào `ifbbpro_center` hoặc Apache `/ifbbpro-api`.
- **Hệ quả:** Bảo toàn tuyệt đối tài khoản Admin và dữ liệu thật khi nâng cấp hoặc kiểm thử; chuẩn hóa quy trình cài mới vs nâng cấp cho toàn nhóm.

## ADR-008: Mô hình buổi học mở rộng `schedules`, điểm danh theo buổi & đồng bộ hồ sơ khi đổi vai trò (`BUG-01..04`, `BUG-07`)

- **Ngày:** 2026-12-18
- **Trạng thái:** Accepted
- **Bối cảnh:** Khi vận hành nhiều ca học trong cùng một ngày, khóa duy nhất cũ `UNIQUE(class_id, student_id, session_date)` gây ghi đè điểm danh (`BUG-04`), frontend từng lấy phần tử cuối của danh sách lịch làm buổi mặc định có thể chọn nhầm buổi tương lai (`BUG-02`), API check-in chỉ kiểm tra cờ `checkin_open` bỏ qua giờ bắt đầu/kết thúc (`BUG-03`), `attendance.session_date` cho phép frontend gửi ngày lệch buổi (`BUG-01`), và đổi vai trò trong `PATCH /admin/users/:id/role` không kiểm tra hồ sơ `teachers`/`students` hay vô hiệu hóa JWT cũ (`BUG-07`).
- **Quyết định:**
  - **Mở rộng bảng `schedules` (Phương án A):** Bổ sung `start_at`, `end_at`, `session_status` (`scheduled|ongoing|completed|cancelled|rescheduled`), `is_locked`, `makeup_for_schedule_id` và chuẩn hóa múi giờ `Asia/Ho_Chi_Minh` (`+07:00`) ở cả PHP và MySQL PDO.
  - **Chuyển định danh `attendance` sang theo buổi:** Nâng `attendance.schedule_id` lên `NOT NULL` (`ON DELETE RESTRICT`), thay `uq_attendance_session` bằng `UNIQUE KEY uq_attendance_schedule_student (schedule_id, student_id)` và luôn lấy `session_date` từ `schedules.event_date` (từ chối `400 SESSION_DATE_MISMATCH` nếu client gửi sai ngày).
  - **Khung giờ Check-in cấu hình được (`schedule_helpers.php` & `config.example.php`):** Giá trị mặc định tạm thời có thể chỉnh qua biến môi trường (`IFBBPRO_CHECKIN_EARLY_MINUTES=15`, `IFBBPRO_CHECKIN_GRACE_AFTER_END_MINUTES=0`, `IFBBPRO_TEACHER_MARK_EARLY_MINUTES=30`, `IFBBPRO_TEACHER_TOGGLE_EARLY_MINUTES=30`). Bắt buộc buổi chưa hủy/dời/khóa; Admin ngoại lệ phải truyền `overrideReason` và ghi `audit_logs` (`ADMIN_ATTENDANCE_OVERRIDE` / `ADMIN_STUDENT_CHECKIN_OVERRIDE`).
  - **Đồng bộ hồ sơ & phiên khi đổi vai trò (`BUG-07`):** Bổ sung `users.session_version` đưa vào JWT (`ver`) để vô hiệu hóa ngay phiên cũ (`401 SESSION_INVALIDATED`) khi đổi role/khóa; nâng `teachers.user_id` lên `UNIQUE KEY uq_teachers_user`; chuyển `PATCH /admin/users/:id/role` sang Transaction `FOR UPDATE` bắt buộc có hoặc liên kết hồ sơ `teachers`/`students` có sẵn (cấm tạo hồ sơ rỗng/giả, giữ nguyên lịch sử hồ sơ cũ).
- **Hệ quả:** Hỗ trợ nhiều buổi/ngày an toàn, chặn triệt để check-in quá hạn/tương lai/hủy, đồng bộ nhất quán giữa `users`, `teachers`, `students` và JWT đang hoạt động. Việc chạy migration sang DB chính `ifbbpro_center` và sync XAMPP tách thành bước xác nhận có kiểm soát sau khi kiểm tra pre-check (`20261218_bug01_attendance_remediation_check.sql`).

## ADR-009: Sổ cái thu-chi bất biến (`tuition_payments`), hoàn tiền một phần & phân tách duyệt/chi (`BUG-05`)

- **Ngày:** 2026-12-18
- **Trạng thái:** Accepted
- **Bối cảnh:** Trong thiết kế trước (`AUTH02`), khi Admin duyệt bất kỳ `refund_requests` nào, hệ thống lập tức cập nhật `tuition_invoices.payment_status = 'refunded'` dù số tiền hoàn nhỏ hơn `amount_paid`, khiến các yêu cầu hoàn tiếp theo trên phần tiền còn lại bị chặn; đồng thời chưa có bảng lưu lịch sử từng lần thu tiền và phân tách trạng thái duyệt hoàn (`approved`) với hành động chi tiền thực tế (`disbursed`).
- **Quyết định:**
  - **Bảo toàn chứng từ gốc & tách 4 đại lượng:** Giữ nguyên `amount_due` và `amount_paid` không sửa ngược; bổ sung `tuition_invoices.amount_refunded` và trạng thái `partially_refunded` cho trường hợp `0 < amount_refunded < amount_paid`, chỉ chuyển sang `refunded` khi `amount_refunded >= amount_paid`. Khả hoàn thực tế luôn bằng `amount_paid - MAX(amount_refunded, SUM(approved))`.
  - **Bổ sung bảng sổ cái bất biến `tuition_payments` (bảng thứ 17):** Ghi từng giao dịch thu (`entry_type='payment'`, `disbursement_status='recorded'`), từng giao dịch hoàn được duyệt (`entry_type='refund'`, `UNIQUE(refund_request_id)`, `disbursement_status='pending_payout'`) và chuyển sang `disbursed` qua endpoint `POST /admin/refunds/:id/disburse` kèm `refund_requests.disbursed_at`. Chuyển `fk_refund_invoice` sang `ON DELETE RESTRICT`.
  - **Khóa dòng đơn điệu & bảo toàn dữ liệu cũ:** Cả `POST /staff/refunds` lẫn `POST /admin/refunds/:id/decision` đều khóa `tuition_invoices FOR UPDATE` trước `refund_requests FOR UPDATE` và ghi `record_audit_log_strict` trong Transaction để triệt tiêu deadlock và phê duyệt trùng. Dữ liệu tài chính cũ chưa đối soát (`Invoice ID 1` ở local) không bị sửa tự động khi migrate.
- **Hệ quả:** Hỗ trợ thu nhiều đợt, hoàn tiền nhiều lần theo đúng số dư thực thu, đối soát chặt chẽ giữa hóa đơn, sổ cái `tuition_payments` và `audit_logs`, mà vẫn tương thích 100% với quy tắc Maker-Checker của `AUTH02`.

## ADR-010: Chuyển đổi Backend từ PHP 8.2 sang Python 3.11 + FastAPI (`backend-py/`)

- **Ngày:** 2026-12-18
- **Trạng thái:** Accepted
- **Bối cảnh:** Dự án cần nền tảng Backend dễ mở rộng cho các Sprint tiếp theo (xếp lịch tự động, xử lý dữ liệu và xuất báo cáo), thuận tiện cài đặt cục bộ bằng Python thay vì đồng bộ mã nguồn sang Apache XAMPP, đồng thời giữ nguyên toàn bộ giao diện React + TypeScript (`src/`), lược đồ 17 bảng MySQL (`docs/database/schema.sql`) và hợp đồng API (`docs/api/API-CONTRACT.md`).
- **Quyết định:**
  - Thay thế hoàn toàn `backend-php/` bằng `backend-py/` sử dụng **Python 3.11 + FastAPI + Uvicorn + PyMySQL** (`argon2-cffi` + `bcrypt` tương thích cả hash `$argon2id$` và `$2y$` cũ, HS256 JWT tương thích ngược).
  - Bảo toàn 100% endpoint, mã lỗi, quy tắc phân quyền 4 vai trò (`admin > staff > teacher > student`), khóa dòng đơn điệu (`SELECT ... FOR UPDATE`), sổ cái `tuition_payments` và nhật ký `audit_logs`.
  - Chuyển mặc định `VITE_API_BASE_URL` sang `http://localhost:8000` (`.env.example`, `src/shared/utils/env.ts`) và giữ nguyên toàn bộ bộ kiểm thử QA cô lập trên `ifbbpro_center_qa` qua `backend-py/tests/run-qa-tests.ps1`.
- **Hệ quả:** Loại bỏ bước đồng bộ file sang `xampp/htdocs/ifbbpro-api`; chỉ cần bật MySQL XAMPP và chạy `.\backend-py\start-dev.ps1`; toàn bộ các suite QA tự động (auth, lịch/điểm danh, thu-chi/hoàn tiền, smoke test endpoint, migration legacy) đều chạy trực tiếp trên Python Backend mới.

## ADR-011: Kế toán hoàn tiền theo chứng từ chi thực tế, Check-in nguyên tử & Đóng đăng ký Production (`BUG-08`..`BUG-12`)

- **Ngày:** 2026-12-18
- **Trạng thái:** Accepted
- **Bối cảnh:** Sau khi chuyển Backend sang FastAPI (`ADR-010`), kiểm thử bàn giao phát hiện 5 nhóm vấn đề: bộ test học phí phụ thuộc Invoice ID 1 legacy (`BUG-08`), học viên tự check-in dùng `ON DUPLICATE KEY UPDATE` có thể race/ghi đè bản ghi GV (`BUG-09`), phê duyệt hoàn tiền trừ luôn `Thực thu` trước khi xác nhận chi (`BUG-10`), DB cũ còn bản ghi điểm danh/hóa đơn thiếu chứng từ cần đối soát riêng (`BUG-11`), và logic đăng ký còn phụ thuộc `Host` + cờ đơn lẻ (`BUG-12`), đồng thời `.venv` cần chuẩn hóa sạch bỏ `--system-site-packages` và loại bỏ `USE` cứng trong SQL.
- **Quyết định:**
  - **Sổ cái theo chứng từ chi (`BUG-10`):** Tách `Thực thu` (`netPaid = amountPaid - disbursedRefundAmount`) khỏi `Chờ chi` (`pendingPayoutAmount`); `decision('approved')` giữ nguyên `tuition_invoices.amount_refunded`/`payment_status` và trừ phần giữ chỗ vào `refundableBalance`; chỉ `disburse` mới cập nhật `amount_refunded` (cộng dồn bảo toàn mọi khoản legacy chưa đối soát trên hóa đơn), `payment_status` và `netPaid`. Các ca cũ thiếu dòng `tuition_payments` gắn `legacy_unreconciled`, khóa duyệt/đề nghị hoàn thêm và chặn chi mù (`409 RECONCILIATION_REQUIRED`).
  - **Check-in nguyên tử & khóa đơn điệu (`BUG-09`):** Khóa `schedules ... FOR UPDATE` trên mọi thao tác điểm danh/check-in/mở-đóng cổng; nhánh học viên tự check-in chỉ dùng `INSERT` thuần túy và map lỗi `1062` -> `409 ALREADY_MARKED` để không bao giờ ghi đè điểm danh GV/Admin hay lượt check-in trùng.
  - **Đóng đăng ký tự kích hoạt Production (`BUG-12`):** Phân biệt môi trường hoàn toàn qua `IFBBPRO_APP_ENV` (`development|test|production`), chặn khởi động fail-closed nếu bỏ trống hoặc đặt sai `IFBBPRO_APP_ENV`, kiểm định bí mật JWT ở `production` khi khởi động `FastAPI lifespan`, bỏ tin cậy header `Host`, và chặn tự kích hoạt ở `production` (`503 EMAIL_VERIFICATION_REQUIRED`) tới khi `EMAIL_VERIFICATION_IMPLEMENTED=True`.
  - **Chuẩn hóa Python & QA cô lập (`BUG-08`, `BUG-11`):** Chốt `requirements.txt` phiên bản cố định trong `.venv` sạch, xóa `USE`/`CREATE DATABASE` khỏi file SQL dùng lại, bổ sung `provision_qa_db.py` mặc định tạo DB tạm riêng cho mỗi lần chạy (yêu cầu cờ `--allow-reset` / `-AllowResetExisting` mới được ghi đè DB đặt tên sẵn), kiểm tra handshake `/health` (`qaRunId`, `databaseName`) và suite nâng cấp legacy `test_legacy_migration_qa.py`.
- **Hệ quả:** Toàn bộ suite QA chạy idempotent trên DB cài mới và fixture legacy mà không đụng `ifbbpro_center`; thành viên mới có quy trình cài đặt chuẩn Windows rõ ràng; chính sách hủy khoản `pending_payout` (`KI-011`) và OTP/SMTP thật (`KI-005`) được tách rõ sang phần việc còn mở.

## ADR-012: Cổng cá nhân 3 vai trò (`RolePortalShell`, `5px`), Hồ sơ `AUTH05`, & Bất biến ghi danh/đăng ký thi

- **Ngày:** 2026-12-19
- **Trạng thái:** Accepted
- **Bối cảnh:** Sau khi có trang quản trị `/admin`, hệ thống cần trải nghiệm Cổng cá nhân thống nhất (Sidebar thu gọn được, Tổng quan + Hồ sơ cá nhân + Đổi mật khẩu `AUTH05`) cho Giáo vụ (`/staff`), Giáo viên (`/teacher`) và Học viên (`/student`), đồng thời mở rộng đăng ký học/thi trực tuyến, ưu đãi học phí và thi thử cho học viên mà vẫn giữ nguyên 17 bảng MySQL.
- **Quyết định:**
  - **Shell & thẩm mỹ (`5px` đồng nhất toàn hệ thống):** Xây dựng `src/layouts/RolePortalShell.tsx` (không import ngược từ `src/features/*`) + `src/styles/role-portal.css` (bảng màu IFBBPRO, viền `1px`, không `box-shadow` nặng). Đồng bộ chuẩn **`border-radius: 5px`** (cập nhật ngoại lệ cho `ADR-004`, vẫn giữ `box-shadow: none`) trên toàn bộ giao diện từ cổng thông tin tĩnh (`portal.css`), `global.css`, `rbac.css` (`/admin`, `/login`, `/403`, `AuthModal`) tới `role-portal.css` (`/student`, `/teacher`, `/staff`). Điều hướng mục qua query `?section=`.
  - **Bất biến `pending` vs `confirmed`:** Sĩ số lớp đếm `confirmed + pending`; quyền học tập (`assignedClassIds`, `schedules`, `grades`, check-in, danh sách GV/điểm danh/nhập điểm) **chỉ mở khi `confirmed`**. `cancelled` tái sử dụng dòng khi đăng ký lại; `reserved`/`transferred` bị khóa (`409`).
  - **Đăng ký thi chống trùng DB & Chốt phí ghi danh:** Mở rộng `consultation_requests` với `student_id`, `exam_schedule_id` (`NULL`) và `UNIQUE(student_id, exam_schedule_id)`. Mở rộng `enrollments.quoted_fee` (`NULL`) chốt giá tại thời điểm gửi đơn; duyệt `POST /staff/enrollments/:id/decision` chạy idempotent và sinh duy nhất 1 phiếu `PT-ENR-<id:06d>`.
  - **`AUTH05`:** Nguồn fallback `students.phone`/`teachers.phone` khi `users.phone` là `NULL`; partial `PATCH` kiểm tra ràng buộc `NOT NULL`; CCCD (`idCardNumber`) tùy chọn và loại khỏi mẫu số hoàn thiện; audit chỉ ghi tên trường; đổi mật khẩu dùng cập nhật có điều kiện theo `session_version`.
- **Hệ quả:** Khép kín luồng học viên tự đăng ký → giáo vụ duyệt → sinh phiếu thu; bảo toàn an toàn PII, chống tranh chấp chỗ cuối / đăng ký thi trùng / đổi mật khẩu đồng thời.
