-- LH13: Term-wide schedule optimization jobs & diagnostics ledger (Rule 10)
-- Idempotent migration: safe to run multiple times on MariaDB 10.11+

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
