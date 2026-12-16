-- ============================================================================
-- UDweb_IFBBPRO — MySQL / MariaDB Schema for XAMPP (phpMyAdmin)
-- Database: ifbbpro_center
-- Charset: utf8mb4_unicode_ci | Engine: InnoDB
-- ============================================================================

CREATE DATABASE IF NOT EXISTS `ifbbpro_center`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `ifbbpro_center`;

-- 1. Tai khoan & phan quyen (feature: auth)
CREATE TABLE IF NOT EXISTS `users` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `email` VARCHAR(160) NOT NULL,
  `password_hash` VARCHAR(255) NOT NULL,
  `full_name` VARCHAR(120) NOT NULL,
  `role` ENUM('admin', 'staff', 'teacher', 'student') NOT NULL DEFAULT 'student',
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_users_email` (`email`)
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
  `status` ENUM('active', 'paused', 'completed', 'inactive') NOT NULL DEFAULT 'active',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_students_code` (`student_code`),
  KEY `idx_students_user` (`user_id`),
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
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_teachers_code` (`teacher_code`),
  KEY `idx_teachers_user` (`user_id`),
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
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_courses_code` (`course_code`),
  KEY `idx_courses_group_featured` (`language_group`, `is_featured`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Lop hoc (feature: classes)
CREATE TABLE IF NOT EXISTS `classes` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `course_id` INT UNSIGNED NOT NULL,
  `teacher_id` INT UNSIGNED NULL,
  `class_code` VARCHAR(32) NOT NULL,
  `campus` VARCHAR(120) NOT NULL,
  `room` VARCHAR(64) NOT NULL,
  `start_date` DATE NOT NULL,
  `end_date` DATE NULL,
  `max_students` SMALLINT UNSIGNED NOT NULL DEFAULT 20,
  `status` ENUM('open', 'ongoing', 'completed', 'cancelled') NOT NULL DEFAULT 'open',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_classes_code` (`class_code`),
  KEY `idx_classes_course` (`course_id`),
  KEY `idx_classes_teacher` (`teacher_id`),
  CONSTRAINT `fk_classes_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_classes_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teachers` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Lich hoc & ky thi danh gia nang luc (feature: schedules + public portal)
CREATE TABLE IF NOT EXISTS `schedules` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `class_id` INT UNSIGNED NULL,
  `schedule_type` ENUM('class_session', 'exam') NOT NULL DEFAULT 'exam',
  `schedule_code` VARCHAR(32) NOT NULL,
  `title` VARCHAR(180) NOT NULL,
  `event_date` DATE NOT NULL,
  `time_slot` VARCHAR(64) NOT NULL,
  `location` VARCHAR(160) NOT NULL,
  `registration_status` ENUM('open', 'closing_soon', 'closed') NOT NULL DEFAULT 'open',
  `summary` TEXT NOT NULL,
  `thumbnail_url` VARCHAR(255) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_schedules_code` (`schedule_code`),
  KEY `idx_schedules_type_date` (`schedule_type`, `event_date`),
  CONSTRAINT `fk_schedules_class` FOREIGN KEY (`class_id`) REFERENCES `classes` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Ghi danh (feature: enrollments)
CREATE TABLE IF NOT EXISTS `enrollments` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `student_id` INT UNSIGNED NOT NULL,
  `class_id` INT UNSIGNED NOT NULL,
  `enrolled_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `status` ENUM('pending', 'confirmed', 'transferred', 'reserved', 'cancelled') NOT NULL DEFAULT 'pending',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_enrollments_student_class` (`student_id`, `class_id`),
  CONSTRAINT `fk_enrollments_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_enrollments_class` FOREIGN KEY (`class_id`) REFERENCES `classes` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. Hoa don hoc phi (feature: tuition)
CREATE TABLE IF NOT EXISTS `tuition_invoices` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `enrollment_id` INT UNSIGNED NOT NULL,
  `invoice_code` VARCHAR(32) NOT NULL,
  `amount_due` INT UNSIGNED NOT NULL,
  `amount_paid` INT UNSIGNED NOT NULL DEFAULT 0,
  `payment_status` ENUM('unpaid', 'partial', 'paid', 'refunded') NOT NULL DEFAULT 'unpaid',
  `due_date` DATE NOT NULL,
  `paid_at` DATETIME NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_tuition_invoice_code` (`invoice_code`),
  KEY `idx_tuition_enrollment` (`enrollment_id`),
  CONSTRAINT `fk_tuition_enrollment` FOREIGN KEY (`enrollment_id`) REFERENCES `enrollments` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. Diem danh (feature: attendance)
CREATE TABLE IF NOT EXISTS `attendance` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `class_id` INT UNSIGNED NOT NULL,
  `student_id` INT UNSIGNED NOT NULL,
  `session_date` DATE NOT NULL,
  `status` ENUM('present', 'late', 'absent_excused', 'absent_unexcused') NOT NULL DEFAULT 'present',
  `note` VARCHAR(255) NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_attendance_session` (`class_id`, `student_id`, `session_date`),
  CONSTRAINT `fk_attendance_class` FOREIGN KEY (`class_id`) REFERENCES `classes` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_attendance_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. Bang diem (feature: grades)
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

-- 11. Thong bao & tin tuc hoc vu (public portal + reports)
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

-- 12. Yeu cau tu van & lien he (public portal consultation forms)
CREATE TABLE IF NOT EXISTS `consultation_requests` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `full_name` VARCHAR(120) NOT NULL,
  `phone` VARCHAR(24) NOT NULL,
  `email` VARCHAR(160) NULL,
  `target_program` VARCHAR(120) NOT NULL,
  `note` TEXT NULL,
  `status` ENUM('new', 'contacted', 'scheduled', 'closed') NOT NULL DEFAULT 'new',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_consultation_status` (`status`, `created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- Seed du lieu mau cho giao dien cong thong tin IFBBPRO
-- ============================================================================
INSERT IGNORE INTO `courses`
  (`course_code`, `language_group`, `title`, `summary`, `level_label`, `duration_weeks`, `sessions_count`, `original_fee`, `promo_fee`, `discount_percent`, `enrollment_status`, `thumbnail_url`, `is_featured`)
VALUES
  ('IFB-IEL-65', 'IELTS', 'IELTS Academic 5.5 -> 6.5+', 'Luyện chuyên sâu 4 kỹ năng với bộ đề cập nhật, chấm chữa Writing 1-1 và thi thử phòng máy hằng tuần.', 'Trung cấp', 10, 30, 5800000, 4060000, 30, 'open', '/images/course-academic.jpg', 1),
  ('IFB-TOE-70', 'TOEIC', 'TOEIC 4 Kỹ Năng Mục Tiêu 700+', 'Củng cố ngữ pháp trọng tâm, phản xạ nghe hiểu Part 1-4 và luyện Speaking/Writing chuẩn công sở.', 'Cơ bản -> Khá', 8, 24, 3900000, 2925000, 25, 'open', '/images/hero-campus.jpg', 1),
  ('IFB-COM-01', 'Giao tiếp', 'Tiếng Anh Giao Tiếp Ứng Dụng', 'Thực hành tình huống phỏng vấn, thuyết trình và hội thoại nhóm nhỏ tối đa 14 học viên/lớp.', 'Mọi trình độ', 8, 24, 3400000, 2720000, 20, 'open', '/images/about-students.jpg', 1),
  ('IFB-JPN-N4', 'Tiếng Nhật', 'Tiếng Nhật Sơ Cấp JLPT N5 - N4', 'Xây dựng nền tảng bảng chữ cái, mẫu câu giao tiếp thực tế và giải đề đọc hiểu JLPT theo lộ trình.', 'Sơ cấp', 12, 36, 4600000, 3680000, 20, 'open', '/images/gallery-workshop.jpg', 1),
  ('IFB-KOR-T2', 'Tiếng Hàn', 'Tiếng Hàn Tổng Hợp TOPIK I - II', 'Phát âm chuẩn ngay từ buổi đầu, luyện viết đoạn ngắn và hệ thống từ vựng giao tiếp doanh nghiệp.', 'Sơ - Trung cấp', 10, 30, 4400000, 3520000, 20, 'open', '/images/support-desk.jpg', 1),
  ('IFB-CHN-H4', 'Tiếng Trung', 'Tiếng Trung Thương Mại HSK 3 - 4', 'Tập trung phản xạ nghe nói, nhận diện Hán tự theo bộ thủ và từ vựng giao dịch thương mại thực tế.', 'Trung cấp', 10, 30, 4500000, 3600000, 20, 'open', '/images/exam-center.jpg', 1);
