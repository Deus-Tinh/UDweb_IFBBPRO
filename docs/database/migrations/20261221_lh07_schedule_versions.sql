SET NAMES utf8mb4;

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
