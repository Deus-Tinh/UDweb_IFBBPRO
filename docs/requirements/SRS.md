# Đặc tả yêu cầu nghiệp vụ — Khung SRS (Software Requirements Specification)

> **Trạng thái:** Khung tài liệu ban đầu (chưa điền chi tiết nghiệp vụ chốt cuối từ nhóm). Các thành viên cập nhật từng mục theo phân công chính thức của team.

## 1. Giới thiệu hệ thống

- **Tên dự án:** Hệ thống Quản lý Trung tâm Ngoại ngữ — IFBBPRO (`UDweb_IFBBPRO`)
- **Mục tiêu:** Số hóa quy trình quản lý học viên, giảng viên, khóa học, lớp học, lịch học, ghi danh, học phí, điểm danh, điểm số và báo cáo thống kê cho trung tâm ngoại ngữ.

## 2. Nhóm người dùng chính thức (4 vai trò phân quyền)

| Cấp | Vai trò (`users.role`)    | Nhiệm vụ cốt lõi                                                                                            | Phạm vi truy cập                                                               |
| --- | ------------------------- | ----------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| 4   | **Admin (`admin`)**       | Quản trị hệ thống, phân quyền tài khoản, phê duyệt hoàn tiền/yêu cầu quan trọng                             | Toàn hệ thống (`/admin`, `/staff`)                                             |
| 3   | **Giáo vụ (`staff`)**     | Quản lý hồ sơ học viên, ghi danh, mở lớp, xếp lịch, phân công giáo viên, thu học phí, lập đề nghị hoàn tiền | Vận hành trung tâm (`/staff`), không tự duyệt hoàn tiền hay đổi quyền hệ thống |
| 2   | **Giáo viên (`teacher`)** | Giảng dạy, quản lý lịch buổi dạy, mở/chấm điểm danh, nhập điểm                                              | Chỉ lớp mình phụ trách (`/teacher`)                                            |
| 1   | **Học viên (`student`)**  | Xem lịch học, xem & tự bấm điểm danh (check-in) buổi đang mở, xem điểm số và học phí                        | Chỉ dữ liệu & lớp mình đã ghi danh (`/student`)                                |

## 3. Danh mục 11 phân hệ nghiệp vụ

| Mã gợi ý | Module                         | Thư mục mã nguồn           | Mô tả phạm vi ban đầu                          |
| -------- | ------------------------------ | -------------------------- | ---------------------------------------------- |
| AUTH     | Authentication & Authorization | `src/features/auth`        | Đăng nhập, đăng xuất, phân quyền theo vai trò  |
| HS       | Students                       | `src/features/students`    | Quản lý hồ sơ học viên                         |
| GV       | Teachers                       | `src/features/teachers`    | Quản lý hồ sơ giảng viên & phân công           |
| KH       | Courses                        | `src/features/courses`     | Quản lý chương trình / khóa học                |
| LH       | Classes                        | `src/features/classes`     | Mở lớp, quản lý danh sách & trạng thái lớp     |
| TKB      | Schedules                      | `src/features/schedules`   | Xếp lịch học, phòng học, ca học                |
| TS       | Enrollments                    | `src/features/enrollments` | Đăng ký khóa học, xếp lớp, chuyển lớp, bảo lưu |
| HP       | Tuition                        | `src/features/tuition`     | Quản lý khoản thu, hóa đơn, công nợ học phí    |
| DD       | Attendance                     | `src/features/attendance`  | Điểm danh theo từng buổi học                   |
| DIEM     | Grades                         | `src/features/grades`      | Quản lý điểm kiểm tra & kết quả cuối khóa      |
| BC       | Reports                        | `src/features/reports`     | Báo cáo sĩ số, doanh thu, chuyên cần           |

## 4. Yêu cầu phi chức năng (cơ bản)

- **Khả năng bảo trì:** TypeScript strict mode, cấu trúc Feature-based, tách rõ UI / logic / API.
- **Bảo mật phía Frontend:** Không lưu cứng bí mật trong mã nguồn, kiểm soát hiển thị theo phân quyền (phân quyền thực thi chính nằm ở Backend).
- **Trải nghiệm người dùng:** Hỗ trợ giao diện responsive trên máy tính và thiết bị di động.
