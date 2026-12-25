SET NAMES utf8mb4;

-- ADMIN01: Hồ sơ ứng tuyển Giáo viên / Giáo vụ kèm CV riêng tư (chỉ Admin xem & duyệt).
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
