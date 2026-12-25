# NT02 · Biên bản Nghiệm thu Học viên và Quản trị (UAT)

- **Mã công việc:** `NT02`
- **Phạm vi:** Đối chiếu quyền xem dữ liệu cá nhân, cách ly anti-IDOR, thu hồi phiên tài khoản bị khóa của **Học viên (`student`)** và toàn bộ quyền quản trị, kiểm soát tài chính Maker-Checker, báo cáo đa định dạng & kiểm toán của **Quản trị viên (`admin`)**.
- **Bộ kiểm thử tự động UAT:** `backend-py/tests/test_nt02_student_admin_uat_qa.py` (đăng ký trong `backend-py/tests/run-qa-tests.ps1`).

---

## Ma trận kịch bản nghiệm thu (6 giai đoạn)

| Giai đoạn                                  | Vai trò             | Kịch bản đối chiếu & Quy tắc nghiệp vụ                                                                                                                                                                                                                                                       | Endpoint kiểm thử                                                                                                                               | Kết quả |
| :----------------------------------------- | :------------------ | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | :---------------------------------------------------------------------------------------------------------------------------------------------- | :------ |
| **1. Cổng cá nhân Học viên**               | Học viên S1         | Xem/cập nhật hồ sơ cá nhân; bảng điều khiển không lộ PII nhạy cảm của GV; tham gia danh sách chờ lớp đầy không sinh công nợ (`Quy tắc 03`); tự điểm danh khi cổng mở và xem chuyên cần cá nhân.                                                                                              | `GET/PATCH /auth/profile`, `GET /student/dashboard`, `POST /waitlist`, `POST /student/attendance/check-in`, `GET /student/attendance-summary`   | PASS    |
| **2. Chống IDOR & Khóa tài khoản**         | Học viên S2 / Admin | S2 bị chặn `403` trên toàn bộ dữ liệu của S1 (dashboard, chứng nhận, waitlist) và mọi endpoint nội bộ (`admin`, `staff`, `reports`, `ai-coordinator`, `teacher-timesheets`); khi Admin khóa tài khoản S2 (`isActive=false`), token cũ của S2 lập tức bị từ chối `401` (`Quy tắc 08`, `T14`). | `GET /student/dashboard?studentId=`, `GET /certificates?studentId=`, `GET /waitlist?studentId=`, `PATCH /admin/users/{id}/role`, `GET /auth/me` | PASS    |
| **3. Quản trị Hệ thống & Cơ sở**           | Quản trị (`admin`)  | Xem `GET /admin/overview` (chặn `staff` `403`); tự bảo vệ chống tự hạ quyền/tự khóa (`SELF_ROLE_CHANGE_FORBIDDEN`) & chống tạo Admin thứ 2 (`ADMIN_ROLE_LOCKED`); tạo cơ sở, phòng học, ngày nghỉ lễ.                                                                                        | `GET /admin/overview`, `PATCH /admin/users/{id}/role`, `POST /admin/campuses`, `/admin/rooms`, `/admin/holidays`                                | PASS    |
| **4. Tài chính Maker-Checker**             | Giáo vụ → Quản trị  | Staff lập đề nghị hoàn `1.000.000đ` trên hóa đơn đã đóng `3.000.000đ`; Staff bị chặn `403` khi tự duyệt; Admin duyệt (chờ chi) rồi giải ngân → sinh bút toán hoàn, `Thực thu = 2.000.000đ`, trạng thái `partially_refunded` (`Quy tắc 06`).                                                  | `POST /staff/refunds`, `POST /admin/refunds/{id}/decision`, `POST /admin/refunds/{id}/disburse`                                                 | PASS    |
| **5. Số liệu Quản trị & Xuất 3 định dạng** | Quản trị (`admin`)  | Đối chiếu `QT02`/`QT03`; xuất báo cáo học phí **CSV** (khớp `Thực thu = 2000000`), báo cáo tuyển sinh **XLSX** (`PK` ZIP) và giờ dạy **PDF** (`%PDF-1.4`) kèm header bảo mật `nosniff`, `no-store` (`QT05`).                                                                                 | `GET /reports/enrollments`, `GET /reports/learning-teaching`, `GET /reports/export`                                                             | PASS    |
| **6. Thu hồi Chứng nhận & Truy vết**       | Học viên / Quản trị | Học viên xem chứng nhận của chính mình; Staff bị chặn `403` khi thu hồi; Admin thu hồi → tra cứu công khai `GET /certificates/verify` lập tức trả `valid=False`, `status='revoked'`; đủ 5 nhóm thao tác quản trị ghi vào `audit_logs` (`T15`).                                               | `GET /certificates`, `POST /certificates/{id}/revoke`, `GET /certificates/verify`, `audit_logs`                                                 | PASS    |

---

## Kết luận nghiệm thu NT02

- Quyền dữ liệu cá nhân của **Học viên** được cô lập chặt chẽ (anti-IDOR 100%, khóa tài khoản thu hồi phiên tức thì).
- Số liệu quản trị, tài chính Maker-Checker và báo cáo xuất file của **Quản trị viên** khớp tuyệt đối với sổ cái giao dịch và nhật ký kiểm toán (`audit_logs`).
- Đạt điều kiện chuyển sang **TK01 · Chạy thử và đo hiệu năng**.
