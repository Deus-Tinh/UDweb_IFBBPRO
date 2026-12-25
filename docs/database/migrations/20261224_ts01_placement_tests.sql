-- ============================================================================
-- Migration: 20261224_ts01_placement_tests.sql
-- Scope: TS01 (Kiểm tra đầu vào theo kỹ năng và gợi ý trình độ / lớp phù hợp)
-- Safe & idempotent: no USE / CREATE DATABASE statements.
-- ============================================================================

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS `placement_tests` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `student_id` INT UNSIGNED NOT NULL,
  `language_group` VARCHAR(64) NOT NULL,
  `test_date` DATE NOT NULL,
  `listening_score` DECIMAL(5,2) NULL,
  `reading_score` DECIMAL(5,2) NULL,
  `writing_score` DECIMAL(5,2) NULL,
  `speaking_score` DECIMAL(5,2) NULL,
  `overall_score` DECIMAL(5,2) NOT NULL,
  `recommended_level` VARCHAR(64) NOT NULL,
  `recommended_course_id` INT UNSIGNED NULL,
  `evaluated_by_user_id` INT UNSIGNED NULL,
  `notes` VARCHAR(500) NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_pt_student_date` (`student_id`, `test_date`),
  KEY `idx_pt_language` (`language_group`),
  KEY `idx_pt_rec_course` (`recommended_course_id`),
  KEY `idx_pt_evaluator` (`evaluated_by_user_id`),
  CONSTRAINT `fk_pt_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_pt_rec_course` FOREIGN KEY (`recommended_course_id`) REFERENCES `courses` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_pt_evaluator` FOREIGN KEY (`evaluated_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
