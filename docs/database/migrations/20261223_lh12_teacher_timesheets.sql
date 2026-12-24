-- ============================================================================
-- Migration: 20261223_lh12_teacher_timesheets.sql
-- Scope: LH12 (Xác nhận giờ thực dạy — đối chiếu giờ vào/ra, sổ đầu bài & duyệt công)
-- Safe & idempotent: no USE / CREATE DATABASE statements.
-- ============================================================================

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS `teacher_timesheets` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `schedule_id` INT UNSIGNED NOT NULL,
  `teacher_id` INT UNSIGNED NOT NULL,
  `assignment_role` ENUM('primary', 'substitute') NOT NULL DEFAULT 'primary',
  `check_in_at` DATETIME NOT NULL,
  `check_out_at` DATETIME NOT NULL,
  `scheduled_minutes` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  `taught_minutes` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  `status` ENUM('draft', 'submitted', 'approved', 'rejected') NOT NULL DEFAULT 'submitted',
  `teacher_note` VARCHAR(255) NULL,
  `reviewed_by_user_id` INT UNSIGNED NULL,
  `reviewed_at` DATETIME NULL,
  `review_note` VARCHAR(255) NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_teacher_timesheets_schedule_teacher` (`schedule_id`, `teacher_id`),
  KEY `idx_tt_teacher_status` (`teacher_id`, `status`),
  KEY `idx_tt_schedule` (`schedule_id`),
  KEY `idx_tt_reviewed_by` (`reviewed_by_user_id`),
  CONSTRAINT `chk_tt_time_order` CHECK (`check_out_at` > `check_in_at`),
  CONSTRAINT `fk_tt_schedule` FOREIGN KEY (`schedule_id`) REFERENCES `schedules` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_tt_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teachers` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_tt_reviewed_by` FOREIGN KEY (`reviewed_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
