-- ============================================================================
-- UDweb_IFBBPRO — MySQL / MariaDB Schema for XAMPP (phpMyAdmin)
-- Database: ifbbpro_center
-- Roles (4 cap): admin > staff (Giao vu) > teacher (Giao vien) > student (Hoc vien)
-- Charset: utf8mb4_unicode_ci | Engine: InnoDB
-- ============================================================================

SET NAMES utf8mb4;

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
  `account_status` ENUM('active', 'pending_verification', 'disabled') NOT NULL DEFAULT 'active',
  `verification_expires_at` DATETIME NULL,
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
  `schedule_type` ENUM('class_session', 'exam') NOT NULL DEFAULT 'class_session',
  `schedule_code` VARCHAR(32) NOT NULL,
  `title` VARCHAR(180) NOT NULL,
  `event_date` DATE NOT NULL,
  `time_slot` VARCHAR(64) NOT NULL,
  `location` VARCHAR(160) NOT NULL,
  `registration_status` ENUM('open', 'closing_soon', 'closed') NOT NULL DEFAULT 'open',
  `checkin_open` TINYINT(1) NOT NULL DEFAULT 0,
  `summary` TEXT NOT NULL,
  `thumbnail_url` VARCHAR(255) NOT NULL DEFAULT '/images/hero-campus.jpg',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_schedules_code` (`schedule_code`),
  KEY `idx_schedules_type_date` (`schedule_type`, `event_date`),
  KEY `idx_schedules_class` (`class_id`),
  CONSTRAINT `fk_schedules_class` FOREIGN KEY (`class_id`) REFERENCES `classes` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Ghi danh (feature: enrollments)
CREATE TABLE IF NOT EXISTS `enrollments` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `student_id` INT UNSIGNED NOT NULL,
  `class_id` INT UNSIGNED NOT NULL,
  `enrolled_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `status` ENUM('pending', 'confirmed', 'transferred', 'reserved', 'cancelled') NOT NULL DEFAULT 'confirmed',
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
  `payment_status` ENUM('unpaid', 'partial', 'paid', 'refunded') NOT NULL DEFAULT 'unpaid',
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
  `status` ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `decided_at` DATETIME NULL,
  PRIMARY KEY (`id`),
  KEY `idx_refund_status` (`status`),
  CONSTRAINT `fk_refund_invoice` FOREIGN KEY (`invoice_id`) REFERENCES `tuition_invoices` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_refund_requester` FOREIGN KEY (`requested_by_user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_refund_approver` FOREIGN KEY (`approved_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. Diem danh (feature: attendance — ho tro GV cham & HV tu check-in)
CREATE TABLE IF NOT EXISTS `attendance` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `class_id` INT UNSIGNED NOT NULL,
  `schedule_id` INT UNSIGNED NULL,
  `student_id` INT UNSIGNED NOT NULL,
  `session_date` DATE NOT NULL,
  `status` ENUM('present', 'late', 'absent_excused', 'absent_unexcused') NOT NULL DEFAULT 'present',
  `marked_by_role` ENUM('admin', 'staff', 'teacher', 'student') NOT NULL DEFAULT 'teacher',
  `checked_in_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `note` VARCHAR(255) NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_attendance_session` (`class_id`, `student_id`, `session_date`),
  KEY `idx_attendance_schedule` (`schedule_id`),
  CONSTRAINT `fk_attendance_class` FOREIGN KEY (`class_id`) REFERENCES `classes` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_attendance_schedule` FOREIGN KEY (`schedule_id`) REFERENCES `schedules` (`id`) ON DELETE SET NULL,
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

-- ============================================================================
-- Seed du lieu mau (chi dung cho moi truong dev cuc bo XAMPP)
-- ============================================================================

-- Tai khoan Admin duy nhat cua he thong (cap nhat neu id=1 da ton tai)
INSERT INTO `users` (`id`, `email`, `password_hash`, `full_name`, `role`, `is_active`) VALUES
  (1, 'admin123@gmail.com', '$2y$10$28en8J7EnFry.iD5jSxWnO3ssyAVJgUvuIFZm4ti.rPogND2WoU1q', 'Quản trị viên IFBBPRO (Admin)', 'admin', 1)
ON DUPLICATE KEY UPDATE
  `email` = VALUES(`email`),
  `password_hash` = VALUES(`password_hash`),
  `full_name` = VALUES(`full_name`),
  `role` = 'admin',
  `is_active` = 1;

-- Cac tai khoan mau cho Giao vu, Giao vien va Hoc vien (mat khau dev: Ifbbpro@2026)
INSERT IGNORE INTO `users` (`id`, `email`, `password_hash`, `full_name`, `role`, `is_active`) VALUES
  (2, 'giaovu@ifbbpro.edu.vn', '$2y$10$eTzK47AxMtLjijPTAGoP/.fojyoOPBx.UYfxw89rANO8LhRH2ir56', 'Trần Thị Minh Thư (Giáo vụ)', 'staff', 1),
  (3, 'gv.anh@ifbbpro.edu.vn', '$2y$10$eTzK47AxMtLjijPTAGoP/.fojyoOPBx.UYfxw89rANO8LhRH2ir56', 'ThS. Trần Lan Anh', 'teacher', 1),
  (4, 'gv.minh@ifbbpro.edu.vn', '$2y$10$eTzK47AxMtLjijPTAGoP/.fojyoOPBx.UYfxw89rANO8LhRH2ir56', 'ThS. Phạm Đức Minh', 'teacher', 1),
  (5, 'hv.an@ifbbpro.edu.vn', '$2y$10$eTzK47AxMtLjijPTAGoP/.fojyoOPBx.UYfxw89rANO8LhRH2ir56', 'Nguyễn Gia An', 'student', 1),
  (6, 'hv.binh@ifbbpro.edu.vn', '$2y$10$eTzK47AxMtLjijPTAGoP/.fojyoOPBx.UYfxw89rANO8LhRH2ir56', 'Lê Thanh Bình', 'student', 1);

INSERT IGNORE INTO `teachers` (`id`, `user_id`, `teacher_code`, `full_name`, `phone`, `email`, `specialization`, `is_active`) VALUES
  (1, 3, 'GV-001', 'ThS. Trần Lan Anh', '0908111222', 'gv.anh@ifbbpro.edu.vn', 'IELTS Academic 7.5+', 1),
  (2, 4, 'GV-002', 'ThS. Phạm Đức Minh', '0908333444', 'gv.minh@ifbbpro.edu.vn', 'TOEIC 4 Kỹ Năng', 1);

INSERT IGNORE INTO `students` (`id`, `user_id`, `student_code`, `full_name`, `phone`, `email`, `date_of_birth`, `status`) VALUES
  (1, 5, 'HV-001', 'Nguyễn Gia An', '0912000111', 'hv.an@ifbbpro.edu.vn', '2005-04-12', 'active'),
  (2, 6, 'HV-002', 'Lê Thanh Bình', '0912000222', 'hv.binh@ifbbpro.edu.vn', '2004-09-25', 'active');

INSERT IGNORE INTO `courses`
  (`id`, `course_code`, `language_group`, `title`, `summary`, `level_label`, `duration_weeks`, `sessions_count`, `original_fee`, `promo_fee`, `discount_percent`, `enrollment_status`, `thumbnail_url`, `is_featured`)
VALUES
  (1, 'IFB-IEL-65', 'IELTS', 'IELTS Academic 5.5 -> 6.5+', 'Luyện chuyên sâu 4 kỹ năng với bộ đề cập nhật, chấm chữa Writing 1-1 và thi thử phòng máy hằng tuần.', 'Trung cấp', 10, 30, 5800000, 4060000, 30, 'open', '/images/course-academic.jpg', 1),
  (2, 'IFB-TOE-70', 'TOEIC', 'TOEIC 4 Kỹ Năng Mục Tiêu 700+', 'Củng cố ngữ pháp trọng tâm, phản xạ nghe hiểu Part 1-4 và luyện Speaking/Writing chuẩn công sở.', 'Cơ bản -> Khá', 8, 24, 3900000, 2925000, 25, 'open', '/images/hero-campus.jpg', 1),
  (3, 'IFB-COM-01', 'Giao tiếp', 'Tiếng Anh Giao Tiếp Ứng Dụng', 'Thực hành tình huống phỏng vấn, thuyết trình và hội thoại nhóm nhỏ tối đa 14 học viên/lớp.', 'Mọi trình độ', 8, 24, 3400000, 2720000, 20, 'open', '/images/about-students.jpg', 1),
  (4, 'IFB-JPN-N4', 'Tiếng Nhật', 'Tiếng Nhật Sơ Cấp JLPT N5 - N4', 'Xây dựng nền tảng bảng chữ cái, mẫu câu giao tiếp thực tế và giải đề đọc hiểu JLPT theo lộ trình.', 'Sơ cấp', 12, 36, 4600000, 3680000, 20, 'open', '/images/gallery-workshop.jpg', 1),
  (5, 'IFB-KOR-T2', 'Tiếng Hàn', 'Tiếng Hàn Tổng Hợp TOPIK I - II', 'Phát âm chuẩn ngay từ buổi đầu, luyện viết đoạn ngắn và hệ thống từ vựng giao tiếp doanh nghiệp.', 'Sơ - Trung cấp', 10, 30, 4400000, 3520000, 20, 'open', '/images/support-desk.jpg', 1),
  (6, 'IFB-CHN-H4', 'Tiếng Trung', 'Tiếng Trung Thương Mại HSK 3 - 4', 'Tập trung phản xạ nghe nói, nhận diện Hán tự theo bộ thủ và từ vựng giao dịch thương mại thực tế.', 'Trung cấp', 10, 30, 4500000, 3600000, 20, 'open', '/images/exam-center.jpg', 1);

INSERT IGNORE INTO `classes` (`id`, `course_id`, `teacher_id`, `class_code`, `campus`, `room`, `start_date`, `end_date`, `max_students`, `status`) VALUES
  (1, 1, 1, 'IEL65-26A', 'Cơ sở 1 - 128 Nguyễn Văn Cừ', 'P.204', '2026-12-01', '2027-02-15', 16, 'ongoing'),
  (2, 2, 2, 'TOE70-26B', 'Cơ sở 1 - 128 Nguyễn Văn Cừ', 'P.302', '2026-12-05', '2027-01-30', 18, 'ongoing');

INSERT IGNORE INTO `enrollments` (`id`, `student_id`, `class_id`, `status`) VALUES
  (1, 1, 1, 'confirmed'),
  (2, 2, 2, 'confirmed');

INSERT IGNORE INTO `schedules`
  (`id`, `class_id`, `schedule_type`, `schedule_code`, `title`, `event_date`, `time_slot`, `location`, `registration_status`, `checkin_open`, `summary`, `thumbnail_url`)
VALUES
  (1, 1, 'class_session', 'SCH-IEL-01', 'Buổi 05: Writing Task 2 — Cấu trúc lập luận', '2026-12-17', '18:30 - 20:30', 'P.204 - Cơ sở 1', 'open', 1, 'Buổi học đang mở điểm danh trực tuyến cho học viên lớp IEL65-26A.', '/images/course-academic.jpg'),
  (2, 1, 'class_session', 'SCH-IEL-02', 'Buổi 06: Speaking Part 2 & Sửa phát âm 1-1', '2026-12-19', '18:30 - 20:30', 'P.204 - Cơ sở 1', 'open', 0, 'Luyện phản xạ Speaking theo bộ chủ đề quý 4.', '/images/hero-campus.jpg'),
  (3, 2, 'class_session', 'SCH-TOE-01', 'Buổi 04: Listening Part 3 - 4 chiến thuật bắt từ khóa', '2026-12-17', '19:00 - 21:00', 'P.302 - Cơ sở 1', 'open', 1, 'Buổi học đang mở điểm danh trực tuyến cho học viên lớp TOE70-26B.', '/images/about-students.jpg'),
  (4, 2, 'class_session', 'SCH-TOE-02', 'Buổi 05: Reading Part 5 - 6 ngữ pháp tốc độ', '2026-12-20', '19:00 - 21:00', 'P.302 - Cơ sở 1', 'open', 0, 'Tổng hợp bẫy ngữ pháp thường gặp trong đề TOEIC.', '/images/exam-center.jpg');

INSERT IGNORE INTO `tuition_invoices` (`id`, `enrollment_id`, `invoice_code`, `amount_due`, `amount_paid`, `payment_status`, `due_date`, `paid_at`) VALUES
  (1, 1, 'PT-2026-001', 4060000, 4060000, 'paid', '2026-12-05', '2026-12-01 09:30:00'),
  (2, 2, 'PT-2026-002', 2925000, 1500000, 'partial', '2026-12-25', '2026-12-05 14:15:00');

INSERT IGNORE INTO `refund_requests` (`id`, `invoice_id`, `requested_by_user_id`, `approved_by_user_id`, `amount`, `reason`, `status`) VALUES
  (1, 1, 2, NULL, 1000000, 'Học viên bảo lưu học phần do trùng lịch thi học kỳ, đề nghị hoàn phần dư.', 'pending');

INSERT IGNORE INTO `attendance` (`id`, `class_id`, `schedule_id`, `student_id`, `session_date`, `status`, `marked_by_role`, `note`) VALUES
  (1, 1, 2, 1, '2026-12-15', 'present', 'teacher', 'Có mặt đúng giờ'),
  (2, 2, 4, 2, '2026-12-15', 'late', 'teacher', 'Đi trễ 10 phút');

INSERT IGNORE INTO `grades` (`id`, `enrollment_id`, `midterm_score`, `final_score`, `overall_score`, `result_label`) VALUES
  (1, 1, 6.50, NULL, 6.50, 'Đang học'),
  (2, 2, 7.20, NULL, 7.20, 'Đang học');
