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

-- 31. Bang placement_tests (TS01: Kiem tra dau vao va goi y trinh do / lop hoc)
CREATE TABLE IF NOT EXISTS `placement_tests` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `student_id` INT UNSIGNED NOT NULL,
  `language_group` VARCHAR(64) NOT NULL,
  `test_date` DATE NOT NULL,
  `listening_score` DECIMAL(5,2) NULL,
  `reading_score` DECIMAL(5,2) NULL,
  `writing_score` DECIMAL(5,2) NULL,
  `speaking_score` DECIMAL(5,2) NULL,
  `overall_score` DECIMAL(5,2) NOT NULL,
  `recommended_level` VARCHAR(64) NOT NULL,
  `recommended_course_id` INT UNSIGNED NULL,
  `evaluated_by_user_id` INT UNSIGNED NULL,
  `notes` VARCHAR(500) NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_pt_student_date` (`student_id`, `test_date`),
  KEY `idx_pt_language` (`language_group`),
  KEY `idx_pt_rec_course` (`recommended_course_id`),
  KEY `idx_pt_evaluator` (`evaluated_by_user_id`),
  CONSTRAINT `fk_pt_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_pt_rec_course` FOREIGN KEY (`recommended_course_id`) REFERENCES `courses` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_pt_evaluator` FOREIGN KEY (`evaluated_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 32. Bang waitlist_entries (TS03: Danh sach cho theo khoa va ca — chua giu cho, chua tinh phi)
CREATE TABLE IF NOT EXISTS `waitlist_entries` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `student_id` INT UNSIGNED NOT NULL,
  `course_id` INT UNSIGNED NOT NULL,
  `campus_id` INT UNSIGNED NULL,
  `preferred_time_slot_id` INT UNSIGNED NULL,
  `preferred_shift` ENUM('morning', 'afternoon', 'evening', 'weekend', 'flexible') NOT NULL DEFAULT 'evening',
  `preferred_days` VARCHAR(64) NULL,
  `status` ENUM('waiting', 'notified', 'enrolled', 'cancelled') NOT NULL DEFAULT 'waiting',
  `priority_order` SMALLINT UNSIGNED NOT NULL DEFAULT 100,
  `notified_at` DATETIME NULL,
  `notified_class_id` INT UNSIGNED NULL,
  `enrolled_class_id` INT UNSIGNED NULL,
  `enrollment_id` INT UNSIGNED NULL,
  `created_by_user_id` INT UNSIGNED NULL,
  `updated_by_user_id` INT UNSIGNED NULL,
  `notes` VARCHAR(500) NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_waitlist_queue` (`course_id`, `preferred_shift`, `status`, `priority_order`, `created_at`, `id`),
  KEY `idx_waitlist_student_status` (`student_id`, `status`),
  KEY `idx_waitlist_campus` (`campus_id`),
  KEY `idx_waitlist_time_slot` (`preferred_time_slot_id`),
  KEY `idx_waitlist_enrollment` (`enrollment_id`),
  CONSTRAINT `fk_waitlist_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_waitlist_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_waitlist_campus` FOREIGN KEY (`campus_id`) REFERENCES `campuses` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_waitlist_time_slot` FOREIGN KEY (`preferred_time_slot_id`) REFERENCES `time_slots` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_waitlist_notified_class` FOREIGN KEY (`notified_class_id`) REFERENCES `classes` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_waitlist_enrolled_class` FOREIGN KEY (`enrolled_class_id`) REFERENCES `classes` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_waitlist_enrollment` FOREIGN KEY (`enrollment_id`) REFERENCES `enrollments` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_waitlist_created_by` FOREIGN KEY (`created_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_waitlist_updated_by` FOREIGN KEY (`updated_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 33. Bang class_transfers (TS05: Lich su chuyen lop, giu lich su va xu ly chenh lech phi)
CREATE TABLE IF NOT EXISTS `class_transfers` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `student_id` INT UNSIGNED NOT NULL,
  `from_enrollment_id` INT UNSIGNED NOT NULL,
  `to_enrollment_id` INT UNSIGNED NOT NULL,
  `from_class_id` INT UNSIGNED NOT NULL,
  `to_class_id` INT UNSIGNED NOT NULL,
  `source_invoice_id` INT UNSIGNED NULL,
  `target_invoice_id` INT UNSIGNED NULL,
  `excess_refund_request_id` INT UNSIGNED NULL,
  `from_fee` INT UNSIGNED NOT NULL DEFAULT 0,
  `to_fee` INT UNSIGNED NOT NULL DEFAULT 0,
  `fee_delta` INT NOT NULL DEFAULT 0,
  `transferable_credit` INT UNSIGNED NOT NULL DEFAULT 0,
  `credit_applied` INT UNSIGNED NOT NULL DEFAULT 0,
  `additional_due` INT UNSIGNED NOT NULL DEFAULT 0,
  `excess_credit` INT UNSIGNED NOT NULL DEFAULT 0,
  `settlement_type` ENUM('no_invoice', 'even', 'additional_due', 'credit_excess') NOT NULL DEFAULT 'even',
  `reason` VARCHAR(500) NOT NULL,
  `transferred_by_user_id` INT UNSIGNED NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_class_transfers_from_enrollment` (`from_enrollment_id`),
  KEY `idx_class_transfers_student` (`student_id`, `created_at`),
  KEY `idx_class_transfers_classes` (`from_class_id`, `to_class_id`),
  KEY `idx_class_transfers_to_enrollment` (`to_enrollment_id`),
  KEY `idx_class_transfers_source_inv` (`source_invoice_id`),
  KEY `idx_class_transfers_target_inv` (`target_invoice_id`),
  CONSTRAINT `fk_ct_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_ct_from_enrollment` FOREIGN KEY (`from_enrollment_id`) REFERENCES `enrollments` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_ct_to_enrollment` FOREIGN KEY (`to_enrollment_id`) REFERENCES `enrollments` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_ct_from_class` FOREIGN KEY (`from_class_id`) REFERENCES `classes` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_ct_to_class` FOREIGN KEY (`to_class_id`) REFERENCES `classes` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_ct_source_inv` FOREIGN KEY (`source_invoice_id`) REFERENCES `tuition_invoices` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_ct_target_inv` FOREIGN KEY (`target_invoice_id`) REFERENCES `tuition_invoices` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_ct_excess_refund` FOREIGN KEY (`excess_refund_request_id`) REFERENCES `refund_requests` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_ct_actor` FOREIGN KEY (`transferred_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 34. Bang enrollment_reserves (TS07 & T16: Bao luu, han bao luu va quay lai hoc - so du chi chuyen 1 lan)
CREATE TABLE IF NOT EXISTS `enrollment_reserves` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `student_id` INT UNSIGNED NOT NULL,
  `source_enrollment_id` INT UNSIGNED NOT NULL,
  `source_class_id` INT UNSIGNED NOT NULL,
  `source_invoice_id` INT UNSIGNED NULL,
  `reserved_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `expires_at` DATE NOT NULL,
  `preserved_balance` INT UNSIGNED NOT NULL DEFAULT 0,
  `credit_consumed` TINYINT(1) NOT NULL DEFAULT 0,
  `credit_applied_amount` INT UNSIGNED NOT NULL DEFAULT 0,
  `additional_due` INT UNSIGNED NOT NULL DEFAULT 0,
  `excess_credit` INT UNSIGNED NOT NULL DEFAULT 0,
  `status` ENUM('active', 'returned', 'expired', 'cancelled') NOT NULL DEFAULT 'active',
  `returned_enrollment_id` INT UNSIGNED NULL,
  `returned_class_id` INT UNSIGNED NULL,
  `returned_invoice_id` INT UNSIGNED NULL,
  `returned_at` DATETIME NULL,
  `reason` VARCHAR(500) NOT NULL,
  `return_note` VARCHAR(500) NULL,
  `created_by_user_id` INT UNSIGNED NULL,
  `returned_by_user_id` INT UNSIGNED NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_reserves_source_enrollment` (`source_enrollment_id`),
  UNIQUE KEY `uq_reserves_returned_enrollment` (`returned_enrollment_id`),
  KEY `idx_reserves_student_status` (`student_id`, `status`, `expires_at`),
  KEY `idx_reserves_source_class` (`source_class_id`),
  KEY `idx_reserves_returned_class` (`returned_class_id`),
  CONSTRAINT `fk_res_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_res_source_enrollment` FOREIGN KEY (`source_enrollment_id`) REFERENCES `enrollments` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_res_source_class` FOREIGN KEY (`source_class_id`) REFERENCES `classes` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_res_source_invoice` FOREIGN KEY (`source_invoice_id`) REFERENCES `tuition_invoices` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_res_returned_enrollment` FOREIGN KEY (`returned_enrollment_id`) REFERENCES `enrollments` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_res_returned_class` FOREIGN KEY (`returned_class_id`) REFERENCES `classes` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_res_returned_invoice` FOREIGN KEY (`returned_invoice_id`) REFERENCES `tuition_invoices` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_res_created_by` FOREIGN KEY (`created_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_res_returned_by` FOREIGN KEY (`returned_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 35. Bang certificates (CC01: Xac nhan hoan thanh khoa hoc va tra cuu chung chi)
CREATE TABLE IF NOT EXISTS `certificates` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `certificate_code` VARCHAR(40) NOT NULL,
  `enrollment_id` INT UNSIGNED NOT NULL,
  `student_id` INT UNSIGNED NOT NULL,
  `class_id` INT UNSIGNED NOT NULL,
  `course_id` INT UNSIGNED NOT NULL,
  `attendance_rate` DECIMAL(5,2) NOT NULL,
  `min_attendance_percent` TINYINT UNSIGNED NOT NULL,
  `midterm_score` DECIMAL(5,2) NULL,
  `final_score` DECIMAL(5,2) NULL,
  `overall_score` DECIMAL(5,2) NOT NULL,
  `passing_score` DECIMAL(4,2) NOT NULL,
  `grade_classification` VARCHAR(32) NOT NULL,
  `status` ENUM('issued', 'revoked') NOT NULL DEFAULT 'issued',
  `issued_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `issued_by_user_id` INT UNSIGNED NULL,
  `revoked_at` DATETIME NULL,
  `revoked_by_user_id` INT UNSIGNED NULL,
  `revoke_reason` VARCHAR(255) NULL,
  `notes` VARCHAR(500) NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_certificates_code` (`certificate_code`),
  UNIQUE KEY `uq_certificates_enrollment` (`enrollment_id`),
  KEY `idx_certificates_student_status` (`student_id`, `status`),
  KEY `idx_certificates_class` (`class_id`),
  KEY `idx_certificates_course` (`course_id`),
  CONSTRAINT `fk_cert_enrollment` FOREIGN KEY (`enrollment_id`) REFERENCES `enrollments` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_cert_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_cert_class` FOREIGN KEY (`class_id`) REFERENCES `classes` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_cert_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_cert_issued_by` FOREIGN KEY (`issued_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_cert_revoked_by` FOREIGN KEY (`revoked_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 36. Bang schedule_generation_jobs (LH13: Bo toi uu lich theo ky & bao cao lop chua xep duoc)
CREATE TABLE IF NOT EXISTS `schedule_generation_jobs` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `job_code` VARCHAR(36) NOT NULL,
  `scope_type` ENUM('term', 'campus', 'classes') NOT NULL DEFAULT 'term',
  `term_label` VARCHAR(120) NOT NULL,
  `campus_id` INT UNSIGNED NULL,
  `start_date` DATE NOT NULL,
  `end_date` DATE NULL,
  `status` ENUM('completed', 'applied', 'failed') NOT NULL DEFAULT 'completed',
  `total_classes` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  `scheduled_classes` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  `unscheduled_classes` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  `total_target_sessions` INT UNSIGNED NOT NULL DEFAULT 0,
  `scheduled_sessions` INT UNSIGNED NOT NULL DEFAULT 0,
  `duration_ms` INT UNSIGNED NOT NULL DEFAULT 0,
  `config_json` JSON NOT NULL,
  `result_json` JSON NOT NULL,
  `created_by_user_id` INT UNSIGNED NULL,
  `applied_by_user_id` INT UNSIGNED NULL,
  `applied_at` DATETIME NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_sgj_code` (`job_code`),
  KEY `idx_sgj_status_created` (`status`, `created_at`),
  KEY `idx_sgj_campus` (`campus_id`),
  CONSTRAINT `fk_sgj_campus` FOREIGN KEY (`campus_id`) REFERENCES `campuses` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_sgj_created_by` FOREIGN KEY (`created_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_sgj_applied_by` FOREIGN KEY (`applied_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 37. Bang ai_coordinator_proposals (LH14: AI Agent dieu phoi dao tao, de xuat & xac nhan co kiem tra xung dot - Quy tac 15)
CREATE TABLE IF NOT EXISTS `ai_coordinator_proposals` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `proposal_code` VARCHAR(40) NOT NULL,
  `intent_type` ENUM('term_reschedule', 'substitute_or_makeup', 'conflict_analysis', 'leave_impact') NOT NULL,
  `prompt_text` TEXT NOT NULL,
  `context_json` JSON NOT NULL,
  `analysis_summary` TEXT NOT NULL,
  `options_json` JSON NOT NULL,
  `policy_warnings_json` JSON NOT NULL,
  `selected_option_id` VARCHAR(64) NULL,
  `status` ENUM('proposed', 'confirmed', 'rejected', 'conflict_blocked') NOT NULL DEFAULT 'proposed',
  `decision_note` VARCHAR(255) NULL,
  `execution_result_json` JSON NULL,
  `created_by_user_id` INT UNSIGNED NOT NULL,
  `decided_by_user_id` INT UNSIGNED NULL,
  `decided_at` DATETIME NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_ai_prop_code` (`proposal_code`),
  KEY `idx_ai_prop_status_created` (`status`, `created_at`),
  KEY `idx_ai_prop_intent` (`intent_type`),
  KEY `idx_ai_prop_creator` (`created_by_user_id`),
  CONSTRAINT `fk_ai_prop_creator` FOREIGN KEY (`created_by_user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_ai_prop_decider` FOREIGN KEY (`decided_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 38. Bảng thông báo đổi lịch cá nhân (LH08)
CREATE TABLE IF NOT EXISTS `schedule_notifications` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `schedule_id` INT UNSIGNED NOT NULL,
  `teacher_id` INT UNSIGNED NULL,
  `student_id` INT UNSIGNED NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `read_at` DATETIME NULL,
  PRIMARY KEY (`id`),
  CONSTRAINT `chk_notice_recipient` CHECK ((`student_id` IS NULL) <> (`teacher_id` IS NULL)),
  UNIQUE KEY `uq_notice_teacher` (`schedule_id`, `teacher_id`),
  UNIQUE KEY `uq_notice_student` (`schedule_id`, `student_id`),
  KEY `idx_notice_teacher` (`teacher_id`, `read_at`, `id`),
  KEY `idx_notice_student` (`student_id`, `read_at`, `id`),
  CONSTRAINT `fk_notice_schedule` FOREIGN KEY (`schedule_id`) REFERENCES `schedules` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_notice_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teachers` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_notice_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 39. HP02: Miễn giảm và học bổng. Chỉ cho phép một đề nghị đang chờ trên mỗi hóa đơn.
CREATE TABLE IF NOT EXISTS `tuition_discounts` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `invoice_id` INT UNSIGNED NOT NULL,
  `discount_category` ENUM('scholarship', 'sibling', 'early_bird', 'policy', 'special') NOT NULL,
  `discount_type` ENUM('percent', 'fixed') NOT NULL,
  `discount_value` INT UNSIGNED NOT NULL,
  `computed_amount` INT UNSIGNED NOT NULL,
  `amount_due_before` INT UNSIGNED NOT NULL,
  `amount_due_after` INT UNSIGNED NOT NULL,
  `reason` VARCHAR(255) NOT NULL,
  `requested_by_user_id` INT UNSIGNED NOT NULL,
  `approved_by_user_id` INT UNSIGNED NULL,
  `decision_note` VARCHAR(255) NULL,
  `status` ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `decided_at` DATETIME NULL,
  `pending_invoice_id` INT UNSIGNED GENERATED ALWAYS AS (IF(`status` = 'pending', `invoice_id`, NULL)) STORED,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_discount_pending_invoice` (`pending_invoice_id`),
  KEY `idx_discount_invoice_status` (`invoice_id`, `status`),
  KEY `idx_discount_status_created` (`status`, `created_at`),
  CONSTRAINT `fk_discount_invoice` FOREIGN KEY (`invoice_id`) REFERENCES `tuition_invoices` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_discount_requester` FOREIGN KEY (`requested_by_user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_discount_approver` FOREIGN KEY (`approved_by_user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `chk_discount_value` CHECK (`discount_value` > 0 AND (`discount_type` = 'fixed' OR `discount_value` <= 100)),
  CONSTRAINT `chk_discount_amount` CHECK (`computed_amount` > 0 AND `amount_due_before` = `amount_due_after` + `computed_amount`),
  CONSTRAINT `chk_discount_decision` CHECK (
    (`status` = 'pending' AND `approved_by_user_id` IS NULL AND `decided_at` IS NULL)
    OR (`status` IN ('approved', 'rejected') AND `approved_by_user_id` IS NOT NULL
        AND `approved_by_user_id` <> `requested_by_user_id` AND `decided_at` IS NOT NULL)
  )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 40. HP04: Hủy từng lần thu, giữ nguyên chứng từ gốc
CREATE TABLE IF NOT EXISTS `tuition_payment_voids` (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  payment_id INT UNSIGNED NOT NULL,
  requested_by_user_id INT UNSIGNED NOT NULL,
  reason VARCHAR(255) NOT NULL,
  status ENUM('pending','approved','rejected') NOT NULL DEFAULT 'pending',
  decided_by_user_id INT UNSIGNED NULL,
  decision_note VARCHAR(255) NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  decided_at DATETIME NULL,
  active_payment_id INT UNSIGNED GENERATED ALWAYS AS (IF(status='rejected', NULL, payment_id)) STORED,
  UNIQUE KEY uq_active_void (active_payment_id),
  KEY idx_void_payment_status (payment_id,status),
  CONSTRAINT fk_void_payment FOREIGN KEY (payment_id) REFERENCES tuition_payments(id) ON DELETE RESTRICT,
  CONSTRAINT fk_void_requester FOREIGN KEY (requested_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  CONSTRAINT fk_void_reviewer FOREIGN KEY (decided_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  CONSTRAINT chk_void_reason CHECK (CHAR_LENGTH(TRIM(reason)) > 0),
  CONSTRAINT chk_void_decision CHECK (
    (status='pending' AND decided_by_user_id IS NULL AND decided_at IS NULL) OR
    (status IN ('approved','rejected') AND decided_by_user_id IS NOT NULL
      AND decided_by_user_id <> requested_by_user_id AND decided_at IS NOT NULL)
  )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
