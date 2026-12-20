# Thiết kế Cơ sở Dữ liệu & ERD — IFBBPRO (`ifbbpro_center`)

Tài liệu mô tả mô hình thực thể liên kết (ERD) của hệ thống Quản lý Trung tâm Ngoại ngữ IFBBPRO trên **MariaDB 10.4+ / MySQL 8.0+ (InnoDB, `utf8mb4_unicode_ci`)**, gồm **25 bảng đã triển khai** và **9 bảng đề xuất mở rộng (chưa triển khai)**.

---

## 1. Trạng thái triển khai các bảng

| Nhóm                        | Danh sách bảng                                                                                                                                                                                                                                                            | Trạng thái                              | Nguồn định nghĩa                                                                                                                                                         |
| :-------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | :-------------------------------------- | :----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Đã triển khai (17 bảng)** | `users`, `students`, `teachers`, `courses`, `classes`, `schedules`, `enrollments`, `tuition_invoices`, `refund_requests`, `tuition_payments`, `attendance`, `grades`, `announcements`, `consultation_requests`, `audit_logs`, `student_link_requests`, `auth_rate_limits` | **ĐÃ TRIỂN KHAI**                       | `docs/database/schema.sql`, `20261217_auth03_register_security.sql`, `20261218_sprint0_schedules_attendance_profiles.sql`, `20261218_sprint0_tuition_partial_refund.sql` |
| **LH01 (3 bảng)**           | `campuses`, `rooms`, `room_closures`                                                                                                                                                                                                                                      | **ĐÃ TRIỂN KHAI**                       | `20261219_lh01_rooms.sql`                                                                                                                                                |
| **LH02 (2 bảng)**           | `time_slots`, `holidays`                                                                                                                                                                                                                                                  | **ĐÃ TRIỂN KHAI**                       | `20261219_lh02_calendar.sql`                                                                                                                                             |
| **LH04 (2 bảng)**           | `teacher_availability`, `teacher_qualifications`                                                                                                                                                                                                                          | **ĐÃ TRIỂN KHAI**                       | `20261220_lh04_conflicts.sql`                                                                                                                                            |
| **LH05 (1 bảng)**           | `session_assignments`                                                                                                                                                                                                                                                     | **ĐÃ TRIỂN KHAI**                       | `20261220_lh05_session_adjustments.sql`                                                                                                                                  |
| **Đề xuất P0 (2 bảng)**     | `academic_terms`, `intakes`                                                                                                                                                                                                                                               | **CHƯA TRIỂN KHAI** (Thiết kế Sprint 0) | Tài liệu này (triển khai ở Sprint 1–3)                                                                                                                                   |
| **Đề xuất P1 (5 bảng)**     | `teacher_leave_requests`, `substitution_requests`, `teacher_timesheets`, `session_logs`, `notifications`                                                                                                                                                                  | **CHƯA TRIỂN KHAI**                     | Tài liệu này (Sprint 3–6)                                                                                                                                                |
| **Đề xuất P2 (2 bảng)**     | `schedule_versions`, `schedule_generation_jobs`                                                                                                                                                                                                                           | **CHƯA TRIỂN KHAI**                     | Tài liệu này (Sprint 3 & Sprint 7)                                                                                                                                       |

---

## 2. Mô hình 25 bảng hiện tại (ĐÃ TRIỂN KHAI)

```mermaid
erDiagram
    users ||--o| students : "1-0..1 (uq_students_user)"
    users ||--o| teachers : "1-0..1 (uq_teachers_user)"
    users ||--o{ student_link_requests : "user_id"
    users ||--o{ student_link_requests : "reviewed_by_user_id"
    users ||--o{ refund_requests : "requested_by_user_id"
    users ||--o{ refund_requests : "approved_by_user_id"
    users ||--o{ audit_logs : "actor_user_id (SET NULL)"

    students ||--o{ student_link_requests : "candidate_student_id"
    students ||--o{ enrollments : "student_id"
    students ||--o{ attendance : "student_id"

    courses ||--o{ classes : "course_id"
    teachers ||--o{ classes : "teacher_id"
    teachers ||--o{ teacher_availability : "teacher_id"
    teachers ||--o{ teacher_qualifications : "teacher_id"
    courses ||--o{ teacher_qualifications : "course_id"

    classes ||--o{ schedules : "class_id"
    classes ||--o{ enrollments : "class_id"
    classes ||--o{ attendance : "class_id"

    schedules ||--o{ attendance : "schedule_id"
    schedules ||--o{ session_assignments : "schedule_id"
    teachers ||--o{ session_assignments : "teacher_id"
    users ||--o{ session_assignments : "assigned_by_user_id (SET NULL)"

    enrollments ||--o| grades : "1-0..1 (uq_grades_enrollment)"
    enrollments ||--o{ tuition_invoices : "enrollment_id"

    tuition_invoices ||--o{ refund_requests : "invoice_id"
    tuition_invoices ||--o{ tuition_payments : "invoice_id"
    refund_requests ||--o| tuition_payments : "refund_request_id"
    users ||--o{ tuition_payments : "actor_user_id (SET NULL)"

    users {
        int id PK
        varchar email UK
        varchar password_hash
        varchar full_name
        enum role
        tinyint is_active
        enum account_status
        datetime verification_expires_at
        int session_version
    }

    students {
        int id PK
        int user_id UK,FK
        varchar student_code UK
        varchar full_name
        varchar phone
        varchar email
        date date_of_birth
        enum status
    }

    teachers {
        int id PK
        int user_id UK,FK
        varchar teacher_code UK
        varchar full_name
        varchar phone
        varchar email
        varchar specialization
        smallint max_daily_minutes
        smallint max_weekly_minutes
        tinyint is_active
    }

    teacher_availability {
        int id PK
        int teacher_id FK
        tinyint day_of_week
        time start_time
        time end_time
        enum availability_type
    }
    teacher_qualifications {
        int id PK
        int teacher_id FK
        int course_id FK
    }

    courses {
        int id PK
        varchar course_code UK
        varchar language_group
        varchar title
        varchar required_equipment
        int original_fee
        int promo_fee
        enum enrollment_status
    }

    campuses ||--o{ rooms : "campus_id"
    rooms ||--o{ room_closures : "room_id"
    rooms |o--o{ classes : "room_id"
    rooms |o--o{ schedules : "room_id"

    campuses ||--o{ time_slots : "campus_id"
    campuses |o--o{ holidays : "campus_id (NULL=toàn hệ thống)"
    time_slots |o--o{ schedules : "time_slot_id"

    time_slots {
        int id PK
        int campus_id FK
        varchar slot_code UK
        tinyint is_active
        time start_time
        time end_time
    }
    holidays {
        int id PK
        int campus_id FK
        date holiday_date
        varchar title
    }
    campuses {
        tinyint study_days
        smallint travel_minutes
        int id PK
        varchar campus_code UK
        varchar name
        tinyint is_active
    }
    rooms {
        int id PK
        int campus_id FK
        varchar room_code
        smallint capacity
        varchar equipment
        tinyint is_active
    }
    room_closures {
        int id PK
        int room_id FK
        datetime start_at
        datetime end_at
        varchar reason
    }

    classes {
        int id PK
        int course_id FK
        int teacher_id FK
        varchar class_code UK
        varchar campus
        varchar room
        int room_id FK
        date start_date
        smallint max_students
        enum status
    }

    session_assignments {
        int id PK
        int schedule_id FK
        int teacher_id FK
        enum assignment_role
        enum status
        int assigned_by_user_id FK
        varchar reason
        int active_schedule_id UK
    }

    schedules {
        int id PK
        int class_id FK
        int room_id FK
        enum schedule_type
        varchar schedule_code UK
        varchar title
        date event_date
        varchar time_slot
        int time_slot_id FK
        datetime start_at
        datetime end_at
        varchar location
        enum session_status
        tinyint checkin_open
        tinyint is_locked
        int makeup_for_schedule_id UK,FK
    }

    enrollments {
        int id PK
        int student_id FK
        int class_id FK
        enum status
    }

    attendance {
        int id PK
        int class_id FK
        int schedule_id UK,FK
        int student_id UK,FK
        date session_date
        enum status
        enum marked_by_role
        datetime checked_in_at
    }

    grades {
        int id PK
        int enrollment_id UK,FK
        decimal midterm_score
        decimal final_score
        decimal overall_score
        varchar result_label
    }

    tuition_invoices {
        int id PK
        int enrollment_id FK
        varchar invoice_code UK
        int amount_due
        int amount_paid
        int amount_refunded
        enum payment_status
        date due_date
        datetime paid_at
    }

    refund_requests {
        int id PK
        int invoice_id FK
        int requested_by_user_id FK
        int approved_by_user_id FK
        int amount
        enum refund_category
        enum status
        datetime decided_at
        datetime disbursed_at
    }

    tuition_payments {
        int id PK
        int invoice_id FK
        int refund_request_id UK,FK
        enum entry_type
        int amount
        enum payment_method
        enum disbursement_status
        int actor_user_id FK
        varchar reference_code
        datetime transacted_at
    }

    student_link_requests {
        int id PK
        int user_id FK
        varchar requested_email
        int candidate_student_id FK
        enum match_case
        enum status
        tinyint password_discarded
        datetime expires_at
        int reviewed_by_user_id FK
    }

    audit_logs {
        int id PK
        int actor_user_id FK
        varchar actor_name
        enum actor_role
        varchar action
        varchar target_table
        int target_id
        varchar detail
    }

    announcements {
        int id PK
        enum category
        varchar slug UK
        date published_at
    }

    consultation_requests {
        int id PK
        varchar full_name
        varchar phone
        varchar target_program
        enum status
    }

    auth_rate_limits {
        char bucket_key PK
        varchar action
        int attempts
        datetime window_started_at
        datetime blocked_until
    }
```

---

## 3. Mô hình mở rộng dự kiến — Lịch học, Phân công buổi, Nghỉ/Dạy thay & Tài chính (CHƯA TRIỂN KHAI)

```mermaid
erDiagram
    academic_terms ||--o{ intakes : "term_id"
    intakes ||--o{ classes : "intake_id"
    classes ||--o{ schedules : "class_id"
    schedule_versions ||--o{ schedules : "version_id"
    schedule_generation_jobs ||--o{ schedule_versions : "job_id"

    teachers ||--o{ teacher_leave_requests : "teacher_id"
    schedules ||--o{ substitution_requests : "schedule_id"
    teacher_leave_requests ||--o{ substitution_requests : "leave_request_id"
    teachers ||--o{ substitution_requests : "substitute_teacher_id"

    schedules ||--o| session_logs : "schedule_id"
    schedules ||--o{ teacher_timesheets : "schedule_id"
    teachers ||--o{ teacher_timesheets : "teacher_id"

    users ||--o{ notifications : "user_id"

    academic_terms {
        int id PK
        varchar term_code UK
        date start_date
        date end_date
        enum status
    }
    intakes {
        int id PK
        int term_id FK
        varchar intake_code UK
        date open_date
    }
    teacher_leave_requests {
        int id PK
        int teacher_id FK
        datetime start_at
        datetime end_at
        enum status
    }
    substitution_requests {
        int id PK
        int leave_request_id FK
        int schedule_id FK
        int substitute_teacher_id FK
        enum status
    }
    teacher_timesheets {
        int id PK
        int schedule_id FK
        int teacher_id FK
        smallint taught_minutes
        enum status
    }
    session_logs {
        int id PK
        int schedule_id UK,FK
        int teacher_id FK
        text lesson_summary
    }
    notifications {
        int id PK
        int user_id FK
        varchar type
        tinyint is_read
    }
    schedule_versions {
        int id PK
        int term_id FK
        int version_no
        enum status
    }
    schedule_generation_jobs {
        int id PK
        int term_id FK
        enum status
    }
```

---

## 4. Phân tích quyết định kiến trúc: Mở rộng `schedules` vs Tách `class_sessions`

Quy tắc dự án yêu cầu **không tạo hai mô hình buổi học trùng chức năng**. Hiện tại toàn bộ endpoint (`/teacher/classes/:id`, `/teacher/classes/:id/schedules`, `/teacher/schedules/:id/checkin-toggle`, `/teacher/classes/:id/attendance`, `/student/dashboard`, `/student/attendance/check-in`) và cột `attendance.schedule_id` đều đang gắn với bảng `schedules`.

| Phương án                                               | Cách làm                                                                                                                                                                                                                                                                           | Ưu điểm                                                                                                                                                                     | Nhược điểm                                                                                                                                                             |
| :------------------------------------------------------ | :--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | :-------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | :--------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Phương án A (Khuyến nghị): Mở rộng bảng `schedules`** | Giữ nguyên `schedules` làm bảng buổi học chính (`schedule_type = 'class_session'` \| `'exam'`); bổ sung cột `room_id`, `time_slot_id`, `start_at`, `end_at`, `session_status` (`scheduled` \| `cancelled` \| `rescheduled` \| `completed`), `is_locked`, `makeup_for_schedule_id`. | Tương thích ngược 100% với `attendance.schedule_id` và toàn bộ API hiện tại; không có 2 bảng buổi học song song; dễ chuẩn hóa `UNIQUE(schedule_id, student_id)` ở `BUG-04`. | Dữ liệu kỳ thi công khai (`schedule_type = 'exam'`) nằm chung bảng với buổi học (`class_id IS NULL`), cần lọc `schedule_type = 'class_session'` trong truy vấn học vụ. |
| **Phương án B: Tách bảng `class_sessions` mới**         | Chuyển buổi học sang `class_sessions`; `schedules` chỉ giữ lịch thi / khai giảng công khai; đổi `attendance.schedule_id` sang `session_id`.                                                                                                                                        | Tách rạch ròi lịch marketing công khai với buổi học nội bộ.                                                                                                                 | Phá vỡ tương thích ngược toàn bộ route `teacher.php`, `student.php`, `staff.php` và `schema.sql` hiện tại; phải viết migration đổi FK + dữ liệu đồng thời ở nhiều nơi. |

> **Khuyến nghị chốt trước Phiên 2:** Chọn **Phương án A (mở rộng `schedules`)** cho Sprint 0–2 để sửa nhanh `BUG-01..04` mà không gãy tương thích ngược, đồng thời bổ sung `start_at` / `end_at` / `session_status` chuẩn hóa thời gian buổi học theo múi giờ `Asia/Ho_Chi_Minh`.
