-- ============================================================================
-- Migration: 20261223_lh12_teacher_timesheets.sql
-- Scope: LH12 (Xác nhận giờ thực dạy — tương thích đầy đủ với LH10 teacher_timesheets)
-- Safe & idempotent: no USE / CREATE DATABASE statements.
-- ============================================================================

SET NAMES utf8mb4;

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
  CONSTRAINT `fk_teacher_timesheets_schedule` FOREIGN KEY (`schedule_id`) REFERENCES `schedules` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_teacher_timesheets_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teachers` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Extend existing LH10 teacher_timesheets idempotently with LH12 columns
ALTER TABLE `teacher_timesheets`
  MODIFY COLUMN `status` ENUM('draft', 'submitted', 'confirmed', 'approved', 'rejected') NOT NULL DEFAULT 'submitted';

SET @c := (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'teacher_timesheets' AND COLUMN_NAME = 'assignment_role');
SET @s := IF(@c = 0, "ALTER TABLE `teacher_timesheets` ADD COLUMN `assignment_role` ENUM('primary', 'substitute') NOT NULL DEFAULT 'primary' AFTER `teacher_id`", 'SELECT 1');
PREPARE st FROM @s; EXECUTE st; DEALLOCATE PREPARE st;

SET @c := (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'teacher_timesheets' AND COLUMN_NAME = 'check_in_at');
SET @s := IF(@c = 0, 'ALTER TABLE `teacher_timesheets` ADD COLUMN `check_in_at` DATETIME NULL AFTER `attendance_status`', 'SELECT 1');
PREPARE st FROM @s; EXECUTE st; DEALLOCATE PREPARE st;

SET @c := (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'teacher_timesheets' AND COLUMN_NAME = 'check_out_at');
SET @s := IF(@c = 0, 'ALTER TABLE `teacher_timesheets` ADD COLUMN `check_out_at` DATETIME NULL AFTER `check_in_at`', 'SELECT 1');
PREPARE st FROM @s; EXECUTE st; DEALLOCATE PREPARE st;

SET @c := (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'teacher_timesheets' AND COLUMN_NAME = 'scheduled_minutes');
SET @s := IF(@c = 0, 'ALTER TABLE `teacher_timesheets` ADD COLUMN `scheduled_minutes` SMALLINT UNSIGNED NOT NULL DEFAULT 0 AFTER `check_out_at`', 'SELECT 1');
PREPARE st FROM @s; EXECUTE st; DEALLOCATE PREPARE st;

SET @c := (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'teacher_timesheets' AND COLUMN_NAME = 'teacher_note');
SET @s := IF(@c = 0, 'ALTER TABLE `teacher_timesheets` ADD COLUMN `teacher_note` VARCHAR(255) NULL AFTER `note`', 'SELECT 1');
PREPARE st FROM @s; EXECUTE st; DEALLOCATE PREPARE st;

SET @c := (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'teacher_timesheets' AND COLUMN_NAME = 'reviewed_by_user_id');
SET @s := IF(@c = 0, 'ALTER TABLE `teacher_timesheets` ADD COLUMN `reviewed_by_user_id` INT UNSIGNED NULL AFTER `approved_at`', 'SELECT 1');
PREPARE st FROM @s; EXECUTE st; DEALLOCATE PREPARE st;

SET @c := (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'teacher_timesheets' AND COLUMN_NAME = 'reviewed_at');
SET @s := IF(@c = 0, 'ALTER TABLE `teacher_timesheets` ADD COLUMN `reviewed_at` DATETIME NULL AFTER `reviewed_by_user_id`', 'SELECT 1');
PREPARE st FROM @s; EXECUTE st; DEALLOCATE PREPARE st;

SET @c := (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'teacher_timesheets' AND COLUMN_NAME = 'review_note');
SET @s := IF(@c = 0, 'ALTER TABLE `teacher_timesheets` ADD COLUMN `review_note` VARCHAR(255) NULL AFTER `reviewed_at`', 'SELECT 1');
PREPARE st FROM @s; EXECUTE st; DEALLOCATE PREPARE st;
