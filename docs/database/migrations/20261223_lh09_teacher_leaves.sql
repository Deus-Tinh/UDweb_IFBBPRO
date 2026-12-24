-- ============================================================================
-- Migration: 20261223_lh09_teacher_leaves.sql
-- Scope: LH09 (Xin nghỉ dạy, duyệt đơn, xác định buổi ảnh hưởng & chặn phân công mới)
-- Safe & idempotent: no USE / CREATE DATABASE statements.
-- ============================================================================

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS `teacher_leave_requests` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `teacher_id` INT UNSIGNED NOT NULL,
  `leave_type` ENUM('personal', 'sick', 'annual', 'emergency', 'other') NOT NULL DEFAULT 'personal',
  `start_at` DATETIME NOT NULL,
  `end_at` DATETIME NOT NULL,
  `reason` VARCHAR(500) NOT NULL,
  `status` ENUM('pending', 'approved', 'rejected', 'cancelled') NOT NULL DEFAULT 'pending',
  `reviewed_by_user_id` INT UNSIGNED NULL,
  `reviewed_at` DATETIME NULL,
  `review_note` VARCHAR(255) NULL,
  `affected_sessions_count` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_tlr_teacher_status` (`teacher_id`, `status`),
  KEY `idx_tlr_teacher_range` (`teacher_id`, `start_at`, `end_at`),
  KEY `idx_tlr_reviewed_by` (`reviewed_by_user_id`),
  CONSTRAINT `chk_tlr_time_range` CHECK (`end_at` > `start_at`),
  CONSTRAINT `fk_tlr_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teachers` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_tlr_reviewed_by` FOREIGN KEY (`reviewed_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
