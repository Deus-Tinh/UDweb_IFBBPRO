-- ============================================================================
-- Migration: 20261223_kq02_session_logs.sql
-- Scope: KQ02 (Nội dung buổi học và hạn sửa theo quy định trung tâm)
-- - Adds configurable courses.session_log_edit_hours (default 48h after session end)
-- - Creates session_logs table (1-to-1 with schedules via UNIQUE schedule_id)
-- Safe & idempotent: no USE / CREATE DATABASE statements.
-- ============================================================================

SET NAMES utf8mb4;

-- 1. Configurable lesson-log edit window (hours after session end) per course
SET @col_exists := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'courses'
    AND COLUMN_NAME = 'session_log_edit_hours'
);
SET @sql_stmt := IF(
  @col_exists = 0,
  'ALTER TABLE `courses` ADD COLUMN `session_log_edit_hours` SMALLINT UNSIGNED NOT NULL DEFAULT 48 AFTER `final_weight`',
  'SELECT 1'
);
PREPARE stmt FROM @sql_stmt;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 2. Table: session_logs (Sổ đầu bài & nội dung buổi học - KQ02)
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
