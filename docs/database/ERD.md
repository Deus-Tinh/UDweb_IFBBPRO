# Sơ đồ dữ liệu (ERD) & Từ điển dữ liệu (`PT03`)

> **Database:** `ifbbpro_center` (MySQL / MariaDB trên XAMPP, Engine `InnoDB`, Charset `utf8mb4_unicode_ci`)  
> **File lược đồ thực thi:** [schema.sql](./schema.sql)

## 1. Sơ đồ quan hệ thực thể hiện tại (14 bảng — Giai đoạn Nền tảng)

```mermaid
erDiagram
  users ||--o| students : "user_id"
  users ||--o| teachers : "user_id"
  users ||--o{ refund_requests : "requested_by_user_id"
  users ||--o{ refund_requests : "approved_by_user_id"
  users ||--o{ audit_logs : "actor_user_id"

  courses ||--o{ classes : "course_id"
  teachers ||--o{ classes : "teacher_id"

  classes ||--o{ schedules : "class_id"
  classes ||--o{ enrollments : "class_id"
  classes ||--o{ attendance : "class_id"

  students ||--o{ enrollments : "student_id"
  students ||--o{ attendance : "student_id"
  schedules ||--o{ attendance : "schedule_id"

  enrollments ||--o{ tuition_invoices : "enrollment_id"
  enrollments ||--o| grades : "enrollment_id"
  tuition_invoices ||--o{ refund_requests : "invoice_id"
```

> Ngoài 12 bảng nghiệp vụ có khóa ngoại trên, hệ thống còn 2 bảng cổng thông tin độc lập: `announcements` (thông báo học vụ) và `consultation_requests` (yêu cầu tư vấn).

## 2. Từ điển dữ liệu hiện có (14 bảng trong `schema.sql`)

| STT | Bảng                    | Khóa chính / Khóa duy nhất (`UNIQUE`)                           | Khóa ngoại (`FK`)                                                            | Vai trò & ghi chú chính                                                                          |
| --- | ----------------------- | --------------------------------------------------------------- | ---------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| 1   | `users`                 | `id`, `uq_users_email(email)`                                   | —                                                                            | Tài khoản 4 vai trò (`admin`, `staff`, `teacher`, `student`), `is_active`.                       |
| 2   | `students`              | `id`, `uq_students_code(student_code)`                          | `user_id → users.id` (`SET NULL`)                                            | Hồ sơ học viên (`HV-xxx`), liên hệ, ngày sinh, `status`.                                         |
| 3   | `teachers`              | `id`, `uq_teachers_code(teacher_code)`                          | `user_id → users.id` (`SET NULL`)                                            | Hồ sơ giảng viên (`GV-xxx`), chuyên môn, trạng thái hoạt động.                                   |
| 4   | `courses`               | `id`, `uq_courses_code(course_code)`                            | —                                                                            | Chương trình/khóa học, nhóm ngôn ngữ, số buổi, học phí gốc & ưu đãi.                             |
| 5   | `classes`               | `id`, `uq_classes_code(class_code)`                             | `course_id → courses.id`, `teacher_id → teachers.id`                         | Lớp mở theo khóa, cơ sở/phòng (tạm lưu text), sĩ số tối đa, vòng đời lớp.                        |
| 6   | `schedules`             | `id`, `uq_schedules_code(schedule_code)`                        | `class_id → classes.id` (`SET NULL`)                                         | Buổi học (`class_session`) hoặc kỳ thi (`exam`), cờ `checkin_open`.                              |
| 7   | `enrollments`           | `id`, `uq_enrollments_student_class(student_id,class_id)`       | `student_id → students.id`, `class_id → classes.id`                          | Lượt ghi danh độc lập (`pending`, `confirmed`, `transferred`, `reserved`, `cancelled`).          |
| 8   | `tuition_invoices`      | `id`, `uq_tuition_invoice_code(invoice_code)`                   | `enrollment_id → enrollments.id`                                             | Khoản phải thu theo lượt học (`amount_due`, `amount_paid`, `payment_status`).                    |
| 9   | `refund_requests`       | `id`                                                            | `invoice_id → tuition_invoices.id`, `requested_by`, `approved_by → users.id` | Yêu cầu hoàn tiền tách Maker (`staff`) và Checker (`admin`).                                     |
| 10  | `attendance`            | `id`, `uq_attendance_session(class_id,student_id,session_date)` | `class_id`, `schedule_id`, `student_id`                                      | Điểm danh theo buổi (`present`, `late`, `absent_excused`, `absent_unexcused`), `marked_by_role`. |
| 11  | `grades`                | `id`, `uq_grades_enrollment(enrollment_id)`                     | `enrollment_id → enrollments.id`                                             | Điểm giữa kỳ, cuối kỳ, tổng kết và nhãn kết quả của từng lượt ghi danh.                          |
| 12  | `announcements`         | `id`, `uq_announcements_slug(slug)`                             | —                                                                            | Tin tức/thông báo hiển thị trên cổng thông tin tĩnh.                                             |
| 13  | `consultation_requests` | `id`                                                            | —                                                                            | Đăng ký tư vấn từ khách truy cập trên cổng thông tin tĩnh.                                       |
| 14  | `audit_logs`            | `id`                                                            | `actor_user_id → users.id`                                                   | Nhật ký truy vết toàn bộ thao tác ghi dữ liệu quan trọng.                                        |

## 3. Lộ trình mở rộng bảng theo Kế hoạch nhóm (Các bảng cần bổ sung)

`schema.sql` hiện mới đáp ứng giai đoạn nền tảng (`HT01–HT04`). Để hoàn thiện đầy đủ các nhóm việc trong `TỔNG THỂ DỰ ÁN`, nhóm cần thiết kế bổ sung các nhóm bảng sau khi triển khai từng đợt:

| Nhóm việc trên Plan       | Bảng / Cột dự kiến cần bổ sung                                                                                    | Lý do nghiệp vụ                                                                                         |
| ------------------------- | ----------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| `HS01–HS03`               | Cột thông tin phụ huynh (`guardian_name`, `guardian_phone`), bảng `student_documents`                             | Lưu phụ huynh, tệp đính kèm và index hỗ trợ cảnh báo trùng liên hệ/họ tên + ngày sinh.                  |
| `TS01`, `TS03`, `TS05–07` | `placement_tests`, `waitlists`, `enrollment_transfers`, `enrollment_reservations`                                 | Lưu điểm đầu vào, danh sách chờ chưa giữ chỗ, lịch sử chuyển lớp và hạn bảo lưu/số dư.                  |
| `DT03`, `DT06`            | `course_grade_components`, cột nội dung bài dạy/bài tập (`lesson_logs` / `schedules`)                             | Cấu hình trọng số điểm & ngưỡng chuyên cần theo từng khóa; sổ đầu bài theo từng buổi.                   |
| `LH01–LH02`, `GV01`       | `campuses`, `rooms`, `time_slots`, `holidays`, `teacher_availabilities`                                           | Tách `campus`/`room`/`time_slot` khỏi text tự do để kiểm tra xung đột, sức chứa, nghỉ lễ.               |
| `LH07–LH12`               | `schedule_versions`, `teacher_leave_requests`, `substitute_assignments`, `makeup_sessions`, `teaching_timesheets` | Duyệt/khóa lịch có lý do, xin nghỉ, dạy thay xác nhận 2 bước, liên kết buổi gốc–bù, chấm công thực dạy. |
| `HP02–HP07`               | `tuition_discounts`, `payment_transactions` (kèm `status`, `void_reason`, `approved_by`)                          | Tách phiếu thu nhiều đợt, miễn giảm/học bổng, hủy phiếu giữ chứng từ gốc và cấn trừ số dư.              |
| `KQ04–KQ05`               | `grade_entries` (gắn `component_id`) thay vì chỉ 2 cột `midterm_score`/`final_score`                              | Hỗ trợ nhiều kỹ năng (Nghe/Nói/Đọc/Viết) và kiểm tra thiếu điểm bắt buộc trước khi chốt.                |
| `TB01`, `CC01`, `LH14`    | `notifications`, `certificates`, `ai_schedule_proposals`                                                          | Chống gửi thông báo lặp, cấp/tra cứu chứng chỉ và lưu nhật ký đề xuất của AI Agent.                     |

## 4. Quy ước thay đổi cơ sở dữ liệu (Database Change Rules)

1. Mọi thay đổi lược đồ phải giữ `docs/database/schema.sql` ở trạng thái **idempotent** (nạp lại nhiều lần trên phpMyAdmin không lỗi).
2. Khi bắt đầu mở rộng bảng ở Bước 02 trở đi, tạo thêm thư mục `docs/database/migrations/` đánh số tuần tự (`001_add_rooms_and_slots.sql`, `002_...`) và đồng bộ ngược lại `schema.sql` + tài liệu `ERD.md` này trong cùng PR.
3. Mọi thao tác giữ chỗ cuối (`TS04`), thu học phí (`HP03–HP04`), hoàn/cấn trừ phí (`HP07`) và duyệt lịch (`LH07`) bắt buộc chạy trong **MySQL Transaction** với `SELECT ... FOR UPDATE`.
