-- LH05. Sau LH04. Tao bang phan cong giang day theo buoi va khoa chong re nhanh chuoi hoc bu/doi buoi.
SET NAMES utf8mb4;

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

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'schedules' AND INDEX_NAME = 'uq_schedules_makeup_parent') = 0,
  'ALTER TABLE `schedules` ADD UNIQUE KEY `uq_schedules_makeup_parent` (`makeup_for_schedule_id`)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
