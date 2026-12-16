# Đặc tả yêu cầu nghiệp vụ — Khung SRS (Software Requirements Specification)

> **Trạng thái:** Khung tài liệu ban đầu (chưa điền chi tiết nghiệp vụ chốt cuối từ nhóm). Các thành viên cập nhật từng mục theo phân công chính thức của team.

## 1. Giới thiệu hệ thống

- **Tên dự án:** Hệ thống Quản lý Trung tâm Ngoại ngữ — IFBBPRO (`UDweb_IFBBPRO`)
- **Mục tiêu:** Số hóa quy trình quản lý học viên, giảng viên, khóa học, lớp học, lịch học, ghi danh, học phí, điểm danh, điểm số và báo cáo thống kê cho trung tâm ngoại ngữ.

## 2. Nhóm người dùng dự kiến (Actors)

- **Quản trị viên (Admin):** Quản lý toàn bộ hệ thống, tài khoản, phân quyền và báo cáo.
- **Nhân viên giáo vụ / Tư vấn viên:** Quản lý hồ sơ học viên, ghi danh, xếp lớp, lịch học và thu học phí.
- **Giảng viên (Teacher):** Xem lịch giảng dạy, điểm danh buổi học và nhập điểm đánh giá.
- **Học viên (Student):** _(Xác nhận phạm vi cùng nhóm)_ Xem lịch học, kết quả học tập và thông tin học phí.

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
