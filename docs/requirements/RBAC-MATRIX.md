# Ma trận phân quyền 4 vai trò (RBAC Matrix — PT02)

> **Nguồn chuẩn:** Đồng bộ từ tab `PHÂN QUYỀN` trong Kế hoạch dự án (`KẾ HOẠCH 2026 | QUẢN LÝ TRUNG TÂM NGOẠI NGỮ`) và đối chiếu với cài đặt kỹ thuật hiện tại tại `ADR-005`, `src/features/auth/utils/permissions.ts` và `backend-php/middleware/auth.php`.

## 1. Phân cấp 4 vai trò

| Cấp | Vai trò hiển thị | Mã trong hệ thống (`users.role`) | Route mặc định | Nguyên tắc chung                                                           |
| --- | ---------------- | -------------------------------- | -------------- | -------------------------------------------------------------------------- |
| 4   | Quản trị         | `admin`                          | `/admin`       | Quản trị hệ thống, phê duyệt ngoại lệ, đối soát & giám sát `audit_logs`.   |
| 3   | Giáo vụ          | `staff`                          | `/staff`       | Vận hành tuyển sinh, lớp, lịch, học phí, dạy thay/học bù và chấm công.     |
| 2   | Giáo viên        | `teacher`                        | `/teacher`     | Giảng dạy, lịch cá nhân, điểm danh và nhập điểm đúng lớp/buổi được giao.   |
| 1   | Học viên         | `student`                        | `/student`     | Chỉ xem thông tin, lịch học, điểm danh, điểm số và học phí của chính mình. |

## 2. Ma trận phân quyền theo 11 nhóm nghiệp vụ

| STT | Nghiệp vụ             | Quản trị (`admin`)                      | Giáo vụ (`staff`)                           | Giáo viên (`teacher`)                       | Học viên (`student`)              | Giới hạn bắt buộc (Invariants)                                                             |
| --- | --------------------- | --------------------------------------- | ------------------------------------------- | ------------------------------------------- | --------------------------------- | ------------------------------------------------------------------------------------------ |
| 1   | **Tài khoản**         | Cấp, khóa, phân quyền                   | Đề nghị cấp                                 | Quản lý tài khoản cá nhân                   | Quản lý tài khoản cá nhân         | Tài khoản bị khóa (`is_active = 0`) không được tiếp tục truy cập API/UI.                   |
| 2   | **Hồ sơ và ghi danh** | Xem, duyệt ngoại lệ                     | Quản lý hồ sơ, ghi danh, xếp lớp            | Xem lớp phụ trách                           | Xem hồ sơ mình                    | Giáo viên chỉ xem thông tin học viên cần thiết cho việc giảng dạy.                         |
| 3   | **Lớp và lịch**       | Quản lý danh mục                        | Mở lớp, xếp lịch, phân công                 | Khai báo lịch rảnh, xem lịch dạy            | Xem lịch học                      | Mọi thao tác tạo/sửa lịch đều phải kiểm tra lại xung đột trước khi lưu.                    |
| 4   | **Chuyển và bảo lưu** | Duyệt bảo lưu, hủy và điều chỉnh phí    | Xử lý chuyển lớp, bảo lưu và học lại        | Xem danh sách lớp                           | Xem trạng thái của mình           | Lưu lịch sử đầy đủ theo từng lượt học độc lập.                                             |
| 5   | **Học phí**           | Duyệt giảm, hủy phiếu, hoàn, chuyển phí | Lập phiếu, đề nghị và thực hiện sau duyệt   | Không có quyền                              | Xem phí và phiếu của mình         | **Maker-Checker:** Người lập không tự duyệt. Giữ chứng từ gốc, không xóa cứng.             |
| 6   | **Điểm danh và điểm** | Duyệt mở lại (sau hạn khóa)             | Kiểm tra, chốt và công bố                   | Điểm danh buổi dạy, nhập điểm lớp phụ trách | Xem kết quả của mình (+ check-in) | Giáo viên dạy thay 1 buổi **không** được sửa điểm cả lớp hoặc điểm danh buổi khác.         |
| 7   | **Báo cáo**           | Xem toàn trung tâm                      | Xem và xuất theo nhiệm vụ                   | Xem lớp phụ trách                           | Xem dữ liệu cá nhân               | Khi xuất file (Excel/PDF) phải áp dụng đúng giới hạn phạm vi truy cập như trên màn hình.   |
| 8   | **Lịch và nghỉ lễ**   | Quản lý ngày nghỉ, phân quyền mở khóa   | Tạo, sửa, duyệt, công bố và khóa lịch       | Xem lịch dạy, báo lịch bận                  | Xem lịch lớp đã ghi danh          | Kiểm tra xung đột lại khi lưu. Mở khóa lịch đã chốt bắt buộc ghi lý do và người thực hiện. |
| 9   | **Nghỉ và dạy thay**  | Giám sát, xử lý ngoại lệ                | Duyệt nghỉ, phân công và xác nhận thay      | Xin nghỉ, nhận hoặc từ chối dạy thay        | Xem người dạy thay                | Quyền dạy thay chỉ giới hạn theo từng buổi. **Không công khai lý do nghỉ** cho học viên.   |
| 10  | **Học bù và công**    | Đối soát và xem lịch sử                 | Duyệt lịch bù và xác nhận giờ thực dạy      | Ghi sổ, chấm công và xem công của mình      | Xem lịch bù, điểm danh cá nhân    | Giáo viên không tự duyệt công. Buổi hủy = 0 giờ công; buổi bù hoàn thành chỉ tính 1 lần.   |
| 11  | **AI Agent xếp lịch** | Mô phỏng toàn trung tâm, xem lịch sử    | Yêu cầu đề xuất và duyệt trong phạm vi giao | Xem lịch đã công bố                         | Xem lịch cá nhân đã công bố       | Agent chạy dưới quyền người yêu cầu. **Không tự đổi lịch, phân công hay xác nhận công.**   |

## 3. Ràng buộc bảo mật 2 lớp (Frontend + Backend)

- **Lớp Frontend (UX & Điều hướng):**
  - `ProtectedRoute` chặn chưa đăng nhập (chuyển `/login`) và sai vai trò (chuyển `/403`).
  - `PermissionGate` và `WorkspaceLayout` chỉ hiển thị chức năng đúng quyền.
- **Lớp Backend (Nguồn chân lý — Enforcement):**
  - Xác thực Bearer JWT HS256 (có `session_version`) và đối chiếu trực tiếp trạng thái `is_active`, `account_status`, `role` trong MySQL (`backend-php/middleware/auth.php`). Khi đổi quyền/khóa, token cũ lập tức nhận `401 SESSION_INVALIDATED` (`BUG-07`).
  - Kiểm tra vai trò bằng `require_roles(...)` và kiểm tra sở hữu dữ liệu theo lớp/buổi (`assert_can_view_teacher_class`, `assert_can_write_teacher_class`, `assert_student_enrolled_class`).
  - Tự động ghi vết vào `audit_logs` (`record_audit_log_strict` bên trong Transaction); can thiệp ngoại lệ của Admin trên điểm danh/check-in bắt buộc truyền `overrideReason` (`BUG-03`).
  - Khóa cứng duy nhất 1 tài khoản `admin` (`ADMIN_ROLE_LOCKED`, `ADMIN_ACCOUNT_LOCKED`, `SELF_ROLE_CHANGE_FORBIDDEN`), không cho hạ quyền hay tạo thêm Admin qua API quản lý user; khởi tạo Admin chỉ qua CLI `backend-php/scripts/bootstrap-admin.php` (`BUG-06`).

## 4. Điểm cần nhóm thống nhất trước khi nghiệm thu (`T13`)

Trong bản triển khai nền (`AUTH01` & `AUTH02`), quyền của `admin` hiện mở rộng sang thao tác vận hành trực tiếp ở `/staff`, `/teacher` và `/student` (bao gồm tạo hồ sơ, thu phí, chấm điểm danh/nhập điểm hộ và check-in hộ học viên, **chỉ trừ** `POST /staff/refunds` giữ nguyên Maker-Checker).

Trước mốc kiểm thử `T13 · Kiểm tra ma trận bốn vai trò`, nhóm cần chốt rõ 1 trong 2 phương án và cập nhật `DECISIONS.md`:

1. **Giữ mô hình Super-Admin hiện tại** (Admin được phép can thiệp vận hành mọi phân hệ trong tình huống ngoại lệ, mọi thao tác đều ghi `audit_logs` và giữ chặt Maker-Checker cho tài chính).
2. **Thu hẹp chặt theo tab `PHÂN QUYỀN` trên Sheet** (Admin chỉ duyệt ngoại lệ/quản trị/giám sát, không trực tiếp lập phiếu thu hay điểm danh/nhập điểm thay GV/HV).
