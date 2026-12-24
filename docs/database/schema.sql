-- ============================================================================
-- UDweb_IFBBPRO — MySQL / MariaDB Schema for XAMPP (phpMyAdmin)
-- Roles (4 cap): admin > staff (Giao vu) > teacher (Giao vien) > student (Hoc vien)
-- Charset: utf8mb4_unicode_ci | Engine: InnoDB
-- Note: Khong chua CREATE DATABASE / USE cung de tranh ghi nham DB khi chay QA/staging.
--       Nguoi chay tao DB va chon DB muc tieu qua CLI (-D <db_name>) hoac phpMyAdmin.
-- ============================================================================

SET NAMES utf8mb4;

-- 1. Tai khoan & phan quyen (feature: auth)
CREATE TABLE IF NOT EXISTS `users` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `email` VARCHAR(160) NOT NULL,
  `password_hash` VARCHAR(255) NOT NULL,
  `full_name` VARCHAR(120) NOT NULL,
  `phone` VARCHAR(24) NULL,
  `department` VARCHAR(120) NULL,
  `address` VARCHAR(255) NULL,
  `bio` VARCHAR(500) NULL,
  `role` ENUM('admin', 'staff', 'teacher', 'student') NOT NULL DEFAULT 'student',
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  `account_status` ENUM('active', 'pending_verification', 'disabled') NOT NULL DEFAULT 'active',
  `verification_expires_at` DATETIME NULL,
  `session_version` INT UNSIGNED NOT NULL DEFAULT 1,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_users_email` (`email`),
  KEY `idx_users_status_expiry` (`account_status`, `verification_expires_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Hoc vien (feature: students)
CREATE TABLE IF NOT EXISTS `students` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `user_id` INT UNSIGNED NULL,
  `student_code` VARCHAR(32) NOT NULL,
  `full_name` VARCHAR(120) NOT NULL,
  `phone` VARCHAR(24) NOT NULL,
  `email` VARCHAR(160) NULL,
  `date_of_birth` DATE NULL,
  `id_card_number` VARCHAR(20) NULL,
  `address` VARCHAR(255) NULL,
  `guardian_name` VARCHAR(120) NULL,
  `guardian_phone` VARCHAR(24) NULL,
  `notes` VARCHAR(500) NULL,
  `status` ENUM('active', 'paused', 'completed', 'inactive') NOT NULL DEFAULT 'active',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_students_code` (`student_code`),
  UNIQUE KEY `uq_students_user` (`user_id`),
  KEY `idx_students_email` (`email`),
  CONSTRAINT `fk_students_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Giang vien (feature: teachers)
CREATE TABLE IF NOT EXISTS `teachers` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `user_id` INT UNSIGNED NULL,
  `teacher_code` VARCHAR(32) NOT NULL,
  `full_name` VARCHAR(120) NOT NULL,
  `phone` VARCHAR(24) NOT NULL,
  `email` VARCHAR(160) NOT NULL,
  `specialization` VARCHAR(120) NOT NULL,
  `qualification` VARCHAR(160) NULL,
  `address` VARCHAR(255) NULL,
  `bio` VARCHAR(500) NULL,
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `max_daily_minutes` SMALLINT UNSIGNED NULL,
  `max_weekly_minutes` SMALLINT UNSIGNED NULL,
  PRIMARY KEY (`id`),
  CONSTRAINT `chk_teachers_max_weekly_minutes` CHECK (`max_weekly_minutes` BETWEEN 1 AND 10080),
  CONSTRAINT `chk_teachers_max_daily_minutes` CHECK (`max_daily_minutes` BETWEEN 1 AND 1440),
  UNIQUE KEY `uq_teachers_code` (`teacher_code`),
  UNIQUE KEY `uq_teachers_user` (`user_id`),
  CONSTRAINT `fk_teachers_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Khoa hoc & chuong trinh dao tao (feature: courses + public portal)
CREATE TABLE IF NOT EXISTS `courses` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `course_code` VARCHAR(32) NOT NULL,
  `language_group` VARCHAR(64) NOT NULL,
  `title` VARCHAR(180) NOT NULL,
  `summary` TEXT NOT NULL,
  `level_label` VARCHAR(64) NOT NULL,
  `duration_weeks` SMALLINT UNSIGNED NOT NULL DEFAULT 8,
  `sessions_count` SMALLINT UNSIGNED NOT NULL DEFAULT 24,
  `original_fee` INT UNSIGNED NOT NULL,
  `promo_fee` INT UNSIGNED NOT NULL,
  `discount_percent` TINYINT UNSIGNED NOT NULL DEFAULT 0,
  `enrollment_status` ENUM('open', 'upcoming', 'closed') NOT NULL DEFAULT 'open',
  `thumbnail_url` VARCHAR(255) NOT NULL,
  `is_featured` TINYINT(1) NOT NULL DEFAULT 0,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `required_equipment` VARCHAR(500) NOT NULL DEFAULT '',
  `min_attendance_percent` TINYINT UNSIGNED NOT NULL DEFAULT 80,
  `passing_score` DECIMAL(4,2) NOT NULL DEFAULT 5.00,
  `midterm_weight` TINYINT UNSIGNED NOT NULL DEFAULT 40,
  `final_weight` TINYINT UNSIGNED NOT NULL DEFAULT 60,
  `session_log_edit_hours` SMALLINT UNSIGNED NOT NULL DEFAULT 48,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_courses_code` (`course_code`),
  KEY `idx_courses_group_featured` (`language_group`, `is_featured`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- LH04. Chuyen mon va lich ranh theo tuan
CREATE TABLE IF NOT EXISTS `teacher_qualifications` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `teacher_id` INT UNSIGNED NOT NULL,
  `course_id` INT UNSIGNED NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_teacher_course` (`teacher_id`, `course_id`),
  CONSTRAINT `fk_qualification_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teachers` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_qualification_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `teacher_availability` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `teacher_id` INT UNSIGNED NOT NULL,
  `day_of_week` TINYINT UNSIGNED NOT NULL,
  `start_time` TIME NOT NULL,
  `end_time` TIME NOT NULL,
  `availability_type` ENUM('available','unavailable') NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_teacher_availability` (`teacher_id`, `day_of_week`, `start_time`, `end_time`, `availability_type`),
  CONSTRAINT `chk_availability_weekday` CHECK (`day_of_week` BETWEEN 1 AND 7),
  CONSTRAINT `chk_availability_times` CHECK (`start_time` >= '00:00:00' AND `start_time` < `end_time` AND `end_time` < '24:00:00'),
  CONSTRAINT `fk_availability_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teachers` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- LH01. Co so, phong hoc va khoang ngung su dung
CREATE TABLE IF NOT EXISTS `campuses` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `campus_code` VARCHAR(32) NOT NULL,
  `name` VARCHAR(120) NOT NULL,
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  `study_days` TINYINT UNSIGNED NOT NULL DEFAULT 127,
  `travel_minutes` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  CONSTRAINT `chk_campuses_travel_minutes` CHECK (`travel_minutes` <= 1440),
  CONSTRAINT `chk_campuses_study_days` CHECK (`study_days` BETWEEN 1 AND 127),
  UNIQUE KEY `uq_campuses_code` (`campus_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `rooms` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `campus_id` INT UNSIGNED NOT NULL,
  `room_code` VARCHAR(32) NOT NULL,
  `capacity` SMALLINT UNSIGNED NOT NULL,
  `equipment` VARCHAR(500) NOT NULL DEFAULT '',
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_rooms_campus_code` (`campus_id`, `room_code`),
  CONSTRAINT `chk_rooms_capacity` CHECK (`capacity` > 0),
  CONSTRAINT `fk_rooms_campus` FOREIGN KEY (`campus_id`) REFERENCES `campuses` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `room_closures` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `room_id` INT UNSIGNED NOT NULL,
  `start_at` DATETIME NOT NULL,
  `end_at` DATETIME NOT NULL,
  `reason` VARCHAR(255) NOT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_room_closures_range` (`room_id`, `start_at`, `end_at`),
  CONSTRAINT `chk_room_closures_range` CHECK (`start_at` < `end_at`),
  CONSTRAINT `fk_room_closures_room` FOREIGN KEY (`room_id`) REFERENCES `rooms` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- LH02. Ca hoc va ngay nghi (campus_scope = 0 cho ngay nghi toan trung tam)
CREATE TABLE IF NOT EXISTS `time_slots` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `campus_id` INT UNSIGNED NOT NULL,
  `slot_code` VARCHAR(32) NOT NULL,
  `start_time` TIME NOT NULL,
  `end_time` TIME NOT NULL,
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_time_slots_code` (`slot_code`),
  KEY `idx_time_slots_campus_time` (`campus_id`, `start_time`, `end_time`, `is_active`),
  CONSTRAINT `chk_time_slots_bounds` CHECK (`start_time` >= '00:00:00' AND `start_time` < `end_time` AND `end_time` < '24:00:00'),
  CONSTRAINT `fk_time_slots_campus` FOREIGN KEY (`campus_id`) REFERENCES `campuses` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `holidays` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `campus_id` INT UNSIGNED NULL,
  `holiday_date` DATE NOT NULL,
  `title` VARCHAR(180) NOT NULL,
  `campus_scope` INT UNSIGNED GENERATED ALWAYS AS (COALESCE(`campus_id`, 0)) VIRTUAL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_holidays_date_scope` (`holiday_date`, `campus_scope`),
  CONSTRAINT `fk_holidays_campus` FOREIGN KEY (`campus_id`) REFERENCES `campuses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Lop hoc (feature: classes)
CREATE TABLE IF NOT EXISTS `classes` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `course_id` INT UNSIGNED NOT NULL,
  `teacher_id` INT UNSIGNED NULL,
  `class_code` VARCHAR(32) NOT NULL,
  `campus` VARCHAR(120) NOT NULL,
  `room` VARCHAR(64) NOT NULL,
  `room_id` INT UNSIGNED NULL,
  `start_date` DATE NOT NULL,
  `end_date` DATE NULL,
  `max_students` SMALLINT UNSIGNED NOT NULL DEFAULT 20,
  `tuition_fee` INT UNSIGNED NULL,
  `status` ENUM('open', 'ongoing', 'completed', 'cancelled') NOT NULL DEFAULT 'open',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_classes_code` (`class_code`),
  KEY `idx_classes_course` (`course_id`),
  KEY `idx_classes_teacher` (`teacher_id`),
  KEY `idx_classes_room` (`room_id`),
  CONSTRAINT `fk_classes_room` FOREIGN KEY (`room_id`) REFERENCES `rooms` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_classes_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_classes_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teachers` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- LH07: one immutable snapshot per class revision. Only published lessons enter schedules.
CREATE TABLE IF NOT EXISTS `schedule_versions` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `class_id` INT UNSIGNED NOT NULL,
  `version_no` INT UNSIGNED NOT NULL,
  `status` ENUM('draft', 'approved', 'published', 'discarded') NOT NULL,
  `snapshot` JSON NOT NULL,
  `actor_user_id` INT UNSIGNED NOT NULL,
  `actor_name` VARCHAR(120) NOT NULL,
  `reason` VARCHAR(255) NOT NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_schedule_versions_class_no` (`class_id`, `version_no`),
  CONSTRAINT `fk_schedule_version_class` FOREIGN KEY (`class_id`) REFERENCES `classes` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_schedule_version_actor` FOREIGN KEY (`actor_user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Lich hoc & ky thi danh gia nang luc (feature: schedules + public portal)
CREATE TABLE IF NOT EXISTS `schedules` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `class_id` INT UNSIGNED NULL,
  `room_id` INT UNSIGNED NULL,
  `schedule_type` ENUM('class_session', 'exam') NOT NULL DEFAULT 'class_session',
  `schedule_code` VARCHAR(32) NOT NULL,
  `title` VARCHAR(180) NOT NULL,
  `event_date` DATE NOT NULL,
  `time_slot` VARCHAR(64) NOT NULL,
  `time_slot_id` INT UNSIGNED NULL,
  `start_at` DATETIME NULL,
  `end_at` DATETIME NULL,
  `location` VARCHAR(160) NOT NULL,
  `registration_status` ENUM('open', 'closing_soon', 'closed') NOT NULL DEFAULT 'open',
  `session_status` ENUM('scheduled', 'ongoing', 'completed', 'cancelled', 'rescheduled') NOT NULL DEFAULT 'scheduled',
  `checkin_open` TINYINT(1) NOT NULL DEFAULT 0,
  `is_locked` TINYINT(1) NOT NULL DEFAULT 0,
  `makeup_for_schedule_id` INT UNSIGNED NULL,
  `summary` TEXT NOT NULL,
  `thumbnail_url` VARCHAR(255) NOT NULL DEFAULT '/images/hero-campus.jpg',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_schedules_code` (`schedule_code`),
  KEY `idx_schedules_type_date` (`schedule_type`, `event_date`),
  KEY `idx_schedules_class` (`class_id`),
  KEY `idx_schedules_class_start` (`class_id`, `start_at`),
  KEY `idx_schedules_room_start` (`room_id`, `start_at`),
  CONSTRAINT `fk_schedules_room` FOREIGN KEY (`room_id`) REFERENCES `rooms` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_schedules_time_slot` FOREIGN KEY (`time_slot_id`) REFERENCES `time_slots` (`id`) ON DELETE RESTRICT,
  KEY `idx_schedules_status` (`session_status`),
  KEY `idx_schedules_makeup` (`makeup_for_schedule_id`),
  UNIQUE KEY `uq_schedules_makeup_parent` (`makeup_for_schedule_id`),
  CONSTRAINT `fk_schedules_class` FOREIGN KEY (`class_id`) REFERENCES `classes` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_schedules_makeup` FOREIGN KEY (`makeup_for_schedule_id`) REFERENCES `schedules` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- LH05. Phan cong giang day / day thay theo tung buoi
CREATE TABLE IF NOT EXISTS `session_assignments` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `schedule_id` INT UNSIGNED NOT NULL,
  `teacher_id` INT UNSIGNED NOT NULL,
  `assignment_role` ENUM('primary', 'substitute') NOT NULL DEFAULT 'substitute',
  `status` ENUM('active', 'replaced', 'cancelled') NOT NULL DEFAULT 'active',
  `assigned_by_user_id` INT UNSIGNED NULL,
  `reason` VARCHAR(255) NOT NULL DEFAULT '',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `active_schedule_id` INT UNSIGNED GENERATED ALWAYS AS (CASE WHEN `status` = 'active' THEN `schedule_id` ELSE NULL END) VIRTUAL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_session_assignment_active` (`active_schedule_id`),
  KEY `idx_session_assignments_schedule` (`schedule_id`, `status`),
  KEY `idx_session_assignments_teacher` (`teacher_id`, `status`),
  CONSTRAINT `fk_session_assignment_schedule` FOREIGN KEY (`schedule_id`) REFERENCES `schedules` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_session_assignment_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teachers` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_session_assignment_actor` FOREIGN KEY (`assigned_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Ghi danh (feature: enrollments)
CREATE TABLE IF NOT EXISTS `enrollments` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `student_id` INT UNSIGNED NOT NULL,
  `class_id` INT UNSIGNED NOT NULL,
  `enrolled_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `status` ENUM('pending', 'confirmed', 'transferred', 'reserved', 'cancelled') NOT NULL DEFAULT 'confirmed',
  `quoted_fee` INT UNSIGNED NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_enrollments_student_class` (`student_id`, `class_id`),
  CONSTRAINT `fk_enrollments_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_enrollments_class` FOREIGN KEY (`class_id`) REFERENCES `classes` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. Hoa don / phieu thu hoc phi (feature: tuition)
CREATE TABLE IF NOT EXISTS `tuition_invoices` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `enrollment_id` INT UNSIGNED NOT NULL,
  `invoice_code` VARCHAR(32) NOT NULL,
  `amount_due` INT UNSIGNED NOT NULL,
  `amount_paid` INT UNSIGNED NOT NULL DEFAULT 0,
  `amount_refunded` INT UNSIGNED NOT NULL DEFAULT 0,
  `payment_status` ENUM('unpaid', 'partial', 'paid', 'partially_refunded', 'refunded') NOT NULL DEFAULT 'unpaid',
  `due_date` DATE NOT NULL,
  `paid_at` DATETIME NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_tuition_invoice_code` (`invoice_code`),
  KEY `idx_tuition_enrollment` (`enrollment_id`),
  CONSTRAINT `fk_tuition_enrollment` FOREIGN KEY (`enrollment_id`) REFERENCES `enrollments` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. Yeu cau phe duyet hoan tien (tach biet Giao vu lap phieu vs Admin phe duyet)
CREATE TABLE IF NOT EXISTS `refund_requests` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `invoice_id` INT UNSIGNED NOT NULL,
  `requested_by_user_id` INT UNSIGNED NOT NULL,
  `approved_by_user_id` INT UNSIGNED NULL,
  `amount` INT UNSIGNED NOT NULL,
  `reason` VARCHAR(255) NOT NULL,
  `refund_category` ENUM('overpayment', 'withdrawal', 'course_transfer', 'reserve', 'other') NOT NULL DEFAULT 'other',
  `status` ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `decided_at` DATETIME NULL,
  `disbursed_at` DATETIME NULL,
  PRIMARY KEY (`id`),
  KEY `idx_refund_status` (`status`),
  CONSTRAINT `fk_refund_invoice` FOREIGN KEY (`invoice_id`) REFERENCES `tuition_invoices` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_refund_requester` FOREIGN KEY (`requested_by_user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_refund_approver` FOREIGN KEY (`approved_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. Diem danh (feature: attendance — ho tro GV cham & HV tu check-in)
CREATE TABLE IF NOT EXISTS `attendance` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `class_id` INT UNSIGNED NOT NULL,
  `schedule_id` INT UNSIGNED NOT NULL,
  `student_id` INT UNSIGNED NOT NULL,
  `session_date` DATE NOT NULL,
  `status` ENUM('present', 'late', 'absent_excused', 'absent_unexcused') NOT NULL DEFAULT 'present',
  `marked_by_role` ENUM('admin', 'staff', 'teacher', 'student') NOT NULL DEFAULT 'teacher',
  `checked_in_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `note` VARCHAR(255) NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_attendance_schedule_student` (`schedule_id`, `student_id`),
  KEY `idx_attendance_class_date` (`class_id`, `session_date`),
  KEY `idx_attendance_schedule` (`schedule_id`),
  KEY `idx_attendance_student` (`student_id`),
  CONSTRAINT `fk_attendance_class` FOREIGN KEY (`class_id`) REFERENCES `classes` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_attendance_schedule` FOREIGN KEY (`schedule_id`) REFERENCES `schedules` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_attendance_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 11. Bang diem (feature: grades)
CREATE TABLE IF NOT EXISTS `grades` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `enrollment_id` INT UNSIGNED NOT NULL,
  `midterm_score` DECIMAL(5,2) NULL,
  `final_score` DECIMAL(5,2) NULL,
  `overall_score` DECIMAL(5,2) NULL,
  `result_label` VARCHAR(32) NULL,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_grades_enrollment` (`enrollment_id`),
  CONSTRAINT `fk_grades_enrollment` FOREIGN KEY (`enrollment_id`) REFERENCES `enrollments` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 12. Thong bao & tin tuc hoc vu (public portal + reports)
CREATE TABLE IF NOT EXISTS `announcements` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `category` ENUM('hoc_vu', 'khai_giang', 'ky_thi', 'uu_dai') NOT NULL DEFAULT 'hoc_vu',
  `title` VARCHAR(200) NOT NULL,
  `slug` VARCHAR(200) NOT NULL,
  `excerpt` TEXT NOT NULL,
  `content` LONGTEXT NOT NULL,
  `thumbnail_url` VARCHAR(255) NOT NULL,
  `published_at` DATE NOT NULL,
  `is_featured` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_announcements_slug` (`slug`),
  KEY `idx_announcements_featured_date` (`is_featured`, `published_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 13. Yeu cau tu van & lien he (public portal consultation forms)
CREATE TABLE IF NOT EXISTS `consultation_requests` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `student_id` INT UNSIGNED NULL,
  `exam_schedule_id` INT UNSIGNED NULL,
  `full_name` VARCHAR(120) NOT NULL,
  `phone` VARCHAR(24) NOT NULL,
  `email` VARCHAR(160) NULL,
  `target_program` VARCHAR(120) NOT NULL,
  `note` TEXT NULL,
  `status` ENUM('new', 'contacted', 'scheduled', 'closed') NOT NULL DEFAULT 'new',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_consultation_student_exam` (`student_id`, `exam_schedule_id`),
  KEY `idx_consultation_student` (`student_id`),
  KEY `idx_consultation_exam` (`exam_schedule_id`),
  KEY `idx_consultation_status` (`status`, `created_at`),
  CONSTRAINT `fk_consultation_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_consultation_exam` FOREIGN KEY (`exam_schedule_id`) REFERENCES `schedules` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 14. Nhat ky hoat dong he thong (Audit Logs — theo doi thao tac Admin/Giao vu/GV/HV)
CREATE TABLE IF NOT EXISTS `audit_logs` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `actor_user_id` INT UNSIGNED NULL,
  `actor_name` VARCHAR(120) NOT NULL,
  `actor_role` ENUM('admin', 'staff', 'teacher', 'student') NOT NULL,
  `action` VARCHAR(80) NOT NULL,
  `target_table` VARCHAR(64) NOT NULL,
  `target_id` INT UNSIGNED NULL,
  `detail` VARCHAR(255) NOT NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_audit_created` (`created_at`),
  KEY `idx_audit_actor` (`actor_user_id`),
  CONSTRAINT `fk_audit_actor` FOREIGN KEY (`actor_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 15. Hang doi xac minh thu cong lien ket ho so hoc vien (AUTH03 — Truong hop B & C)
CREATE TABLE IF NOT EXISTS `student_link_requests` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `user_id` INT UNSIGNED NULL,
  `requested_email` VARCHAR(160) NOT NULL,
  `requested_full_name` VARCHAR(120) NOT NULL,
  `requested_phone` VARCHAR(24) NOT NULL,
  `candidate_student_id` INT UNSIGNED NULL,
  `match_case` ENUM('unlinked_single', 'multiple_or_linked') NOT NULL,
  `status` ENUM('pending', 'approved', 'rejected', 'expired') NOT NULL DEFAULT 'pending',
  `password_discarded` TINYINT(1) NOT NULL DEFAULT 1,
  `expires_at` DATETIME NOT NULL,
  `reviewed_by_user_id` INT UNSIGNED NULL,
  `reviewed_at` DATETIME NULL,
  `note` VARCHAR(255) NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_link_req_email_status` (`requested_email`, `status`),
  KEY `idx_link_req_status_expires` (`status`, `expires_at`),
  KEY `idx_link_req_user` (`user_id`),
  CONSTRAINT `fk_link_req_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_link_req_candidate_student` FOREIGN KEY (`candidate_student_id`) REFERENCES `students` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_link_req_reviewer` FOREIGN KEY (`reviewed_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 16. Gioi han tan suat dang nhap / dang ky (AUTH03 Rate Limiting)
CREATE TABLE IF NOT EXISTS `auth_rate_limits` (
  `bucket_key` CHAR(64) NOT NULL,
  `action` VARCHAR(32) NOT NULL,
  `attempts` INT UNSIGNED NOT NULL DEFAULT 1,
  `window_started_at` DATETIME NOT NULL,
  `blocked_until` DATETIME NULL,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`bucket_key`),
  KEY `idx_rate_limit_blocked` (`blocked_until`),
  KEY `idx_rate_limit_window` (`window_started_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 17. So cai giao dich thu / hoan hoc phi bat bien (BUG-05)
CREATE TABLE IF NOT EXISTS `tuition_payments` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `invoice_id` INT UNSIGNED NOT NULL,
  `refund_request_id` INT UNSIGNED NULL,
  `entry_type` ENUM('payment', 'refund') NOT NULL,
  `amount` INT UNSIGNED NOT NULL,
  `payment_method` ENUM('cash', 'bank_transfer', 'card', 'other') NOT NULL DEFAULT 'bank_transfer',
  `disbursement_status` ENUM('recorded', 'pending_payout', 'disbursed') NOT NULL DEFAULT 'recorded',
  `actor_user_id` INT UNSIGNED NULL,
  `reference_code` VARCHAR(64) NULL,
  `note` VARCHAR(255) NULL,
  `transacted_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_tuition_payments_refund_request` (`refund_request_id`),
  KEY `idx_tuition_payments_invoice_time` (`invoice_id`, `transacted_at`),
  KEY `idx_tuition_payments_type_status` (`entry_type`, `disbursement_status`),
  KEY `idx_tuition_payments_actor` (`actor_user_id`),
  CONSTRAINT `fk_tuition_payments_invoice` FOREIGN KEY (`invoice_id`) REFERENCES `tuition_invoices` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_tuition_payments_refund` FOREIGN KEY (`refund_request_id`) REFERENCES `refund_requests` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_tuition_payments_actor` FOREIGN KEY (`actor_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 27. Cham cong va xac nhan gio thuc day giao vien theo buoi day (LH10 + LH12)
CREATE TABLE IF NOT EXISTS `teacher_timesheets` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `schedule_id` INT UNSIGNED NOT NULL,
  `teacher_id` INT UNSIGNED NOT NULL,
  `assignment_role` ENUM('primary', 'substitute') NOT NULL DEFAULT 'primary',
  `attendance_status` ENUM('present', 'late', 'absent') NOT NULL DEFAULT 'present',
  `check_in_at` DATETIME NULL,
  `check_out_at` DATETIME NULL,
  `scheduled_minutes` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  `taught_minutes` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  `status` ENUM('draft', 'submitted', 'confirmed', 'approved', 'rejected') NOT NULL DEFAULT 'submitted',
  `note` VARCHAR(255) NULL,
  `teacher_note` VARCHAR(255) NULL,
  `submitted_by_user_id` INT UNSIGNED NULL,
  `submitted_at` DATETIME NULL,
  `confirmed_by_user_id` INT UNSIGNED NULL,
  `confirmed_at` DATETIME NULL,
  `approved_by_user_id` INT UNSIGNED NULL,
  `approved_at` DATETIME NULL,
  `reviewed_by_user_id` INT UNSIGNED NULL,
  `reviewed_at` DATETIME NULL,
  `review_note` VARCHAR(255) NULL,
  `decision_reason` VARCHAR(255) NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_teacher_timesheets_schedule_teacher` (`schedule_id`, `teacher_id`),
  KEY `idx_teacher_timesheets_teacher_status` (`teacher_id`, `status`),
  KEY `idx_teacher_timesheets_status` (`status`),
  KEY `idx_tt_reviewed_by` (`reviewed_by_user_id`),
  CONSTRAINT `chk_teacher_timesheets_minutes` CHECK (`taught_minutes` <= 1440),
  CONSTRAINT `chk_tt_time_order` CHECK (`check_in_at` IS NULL OR `check_out_at` IS NULL OR `check_out_at` > `check_in_at`),
  CONSTRAINT `fk_teacher_timesheets_schedule` FOREIGN KEY (`schedule_id`) REFERENCES `schedules` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_teacher_timesheets_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teachers` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_teacher_timesheets_submitted_by` FOREIGN KEY (`submitted_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_teacher_timesheets_confirmed_by` FOREIGN KEY (`confirmed_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_teacher_timesheets_approved_by` FOREIGN KEY (`approved_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_tt_reviewed_by` FOREIGN KEY (`reviewed_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 28. Ho so ung tuyen Giao vien / Giao vu kem CV rieng tu (ADMIN01)
CREATE TABLE IF NOT EXISTS `job_applications` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `user_id` INT UNSIGNED NOT NULL,
  `target_role` ENUM('teacher', 'staff') NOT NULL,
  `specialization` VARCHAR(120) NULL,
  `qualification` VARCHAR(160) NULL,
  `desired_course_ids` JSON NULL,
  `department` VARCHAR(120) NULL,
  `experience_note` VARCHAR(500) NULL,
  `cv_storage_key` VARCHAR(128) NOT NULL,
  `cv_original_name` VARCHAR(180) NOT NULL,
  `cv_mime_type` VARCHAR(80) NOT NULL,
  `cv_size_bytes` INT UNSIGNED NOT NULL,
  `status` ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
  `reviewed_by_user_id` INT UNSIGNED NULL,
  `reviewed_at` DATETIME NULL,
  `decision_reason` VARCHAR(255) NULL,
  `created_teacher_id` INT UNSIGNED NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_job_apps_user_status` (`user_id`, `status`),
  KEY `idx_job_apps_status_created` (`status`, `created_at`),
  CONSTRAINT `chk_job_apps_cv_size` CHECK (`cv_size_bytes` > 0 AND `cv_size_bytes` <= 5242880),
  CONSTRAINT `fk_job_apps_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_job_apps_reviewer` FOREIGN KEY (`reviewed_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_job_apps_teacher` FOREIGN KEY (`created_teacher_id`) REFERENCES `teachers` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 29. Bang session_logs (KQ02: Noi dung buoi hoc va han sua so dau bai)
CREATE TABLE IF NOT EXISTS `session_logs` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `schedule_id` INT UNSIGNED NOT NULL,
  `teacher_id` INT UNSIGNED NULL,
  `lesson_topic` VARCHAR(180) NOT NULL,
  `lesson_summary` TEXT NOT NULL,
  `homework` TEXT NULL,
  `teacher_notes` TEXT NULL,
  `edit_deadline_at` DATETIME NOT NULL,
  `submitted_by_user_id` INT UNSIGNED NULL,
  `updated_by_user_id` INT UNSIGNED NULL,
  `override_reason` VARCHAR(255) NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_session_logs_schedule` (`schedule_id`),
  KEY `idx_session_logs_teacher` (`teacher_id`),
  KEY `idx_session_logs_deadline` (`edit_deadline_at`),
  CONSTRAINT `fk_session_logs_schedule` FOREIGN KEY (`schedule_id`) REFERENCES `schedules` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_session_logs_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teachers` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_session_logs_submitted_by` FOREIGN KEY (`submitted_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_session_logs_updated_by` FOREIGN KEY (`updated_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 30. Bang teacher_leave_requests (LH09: Don xin nghi day va chan phan cong moi)
CREATE TABLE IF NOT EXISTS `teacher_leave_requests` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `teacher_id` INT UNSIGNED NOT NULL,
  `leave_type` ENUM('personal', 'sick', 'annual', 'emergency', 'other') NOT NULL DEFAULT 'personal',
  `start_at` DATETIME NOT NULL,
  `end_at` DATETIME NOT NULL,
  `reason` VARCHAR(500) NOT NULL,
  `status` ENUM('pending', 'approved', 'rejected', 'cancelled') NOT NULL DEFAULT 'pending',
  `reviewed_by_user_id` INT UNSIGNED NULL,
  `reviewed_at` DATETIME NULL,
  `review_note` VARCHAR(255) NULL,
  `affected_sessions_count` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_tlr_teacher_status` (`teacher_id`, `status`),
  KEY `idx_tlr_teacher_range` (`teacher_id`, `start_at`, `end_at`),
  KEY `idx_tlr_reviewed_by` (`reviewed_by_user_id`),
  CONSTRAINT `chk_tlr_time_range` CHECK (`end_at` > `start_at`),
  CONSTRAINT `fk_tlr_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teachers` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_tlr_reviewed_by` FOREIGN KEY (`reviewed_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
