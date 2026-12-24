SET NAMES utf8mb4;

-- LH10: Chấm công & điểm danh giáo viên theo từng buổi dạy (tách riêng điểm danh học viên).
CREATE TABLE IF NOT EXISTS `teacher_timesheets` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `schedule_id` INT UNSIGNED NOT NULL,
  `teacher_id` INT UNSIGNED NOT NULL,
  `attendance_status` ENUM('present', 'late', 'absent') NOT NULL DEFAULT 'present',
  `taught_minutes` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  `status` ENUM('submitted', 'confirmed', 'approved', 'rejected') NOT NULL DEFAULT 'submitted',
  `note` VARCHAR(255) NULL,
  `submitted_by_user_id` INT UNSIGNED NULL,
  `submitted_at` DATETIME NULL,
  `confirmed_by_user_id` INT UNSIGNED NULL,
  `confirmed_at` DATETIME NULL,
  `approved_by_user_id` INT UNSIGNED NULL,
  `approved_at` DATETIME NULL,
  `decision_reason` VARCHAR(255) NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_teacher_timesheets_schedule_teacher` (`schedule_id`, `teacher_id`),
  KEY `idx_teacher_timesheets_teacher_status` (`teacher_id`, `status`),
  KEY `idx_teacher_timesheets_status` (`status`),
  CONSTRAINT `chk_teacher_timesheets_minutes` CHECK (`taught_minutes` <= 1440),
  CONSTRAINT `fk_teacher_timesheets_schedule` FOREIGN KEY (`schedule_id`) REFERENCES `schedules` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_teacher_timesheets_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teachers` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_teacher_timesheets_submitted_by` FOREIGN KEY (`submitted_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_teacher_timesheets_confirmed_by` FOREIGN KEY (`confirmed_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_teacher_timesheets_approved_by` FOREIGN KEY (`approved_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
