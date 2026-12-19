-- ============================================================================
-- Migration: 20261219_auth05_profiles_and_registrations.sql
-- Scope: AUTH05 — Ho so ca nhan, chot hoc phi ghi danh & dang ky thi chong trung
-- Target: MariaDB 10.4+ (XAMPP), MySQL 8.0+
--
-- TINH AN TOAN:
--   - Khong chua `USE <db>;` hoac `CREATE DATABASE`.
--   - Khong dung `CREATE PROCEDURE` (tranh loi mysql.proc tren MariaDB 10.4 XAMPP).
--   - Idempotent: chay lai nhieu lan khong loi va khong pha du lieu hien co.
--   - Giu nguyen chinh xac 17 bang.
-- ============================================================================

SET NAMES utf8mb4;

-- ============================================================================
-- 1. users: Bo sung phone, department, address, bio (nullable)
-- ============================================================================
SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'phone') = 0,
  'ALTER TABLE `users` ADD COLUMN `phone` VARCHAR(24) NULL AFTER `full_name`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'department') = 0,
  'ALTER TABLE `users` ADD COLUMN `department` VARCHAR(120) NULL AFTER `phone`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'address') = 0,
  'ALTER TABLE `users` ADD COLUMN `address` VARCHAR(255) NULL AFTER `department`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'bio') = 0,
  'ALTER TABLE `users` ADD COLUMN `bio` VARCHAR(500) NULL AFTER `address`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- ============================================================================
-- 2. students: Bo sung id_card_number (tuy chon) & address (nullable)
-- ============================================================================
SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'students' AND COLUMN_NAME = 'id_card_number') = 0,
  'ALTER TABLE `students` ADD COLUMN `id_card_number` VARCHAR(20) NULL AFTER `date_of_birth`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'students' AND COLUMN_NAME = 'address') = 0,
  'ALTER TABLE `students` ADD COLUMN `address` VARCHAR(255) NULL AFTER `id_card_number`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- ============================================================================
-- 3. teachers: Bo sung qualification, address, bio (nullable)
-- ============================================================================
SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'teachers' AND COLUMN_NAME = 'qualification') = 0,
  'ALTER TABLE `teachers` ADD COLUMN `qualification` VARCHAR(160) NULL AFTER `specialization`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'teachers' AND COLUMN_NAME = 'address') = 0,
  'ALTER TABLE `teachers` ADD COLUMN `address` VARCHAR(255) NULL AFTER `qualification`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'teachers' AND COLUMN_NAME = 'bio') = 0,
  'ALTER TABLE `teachers` ADD COLUMN `bio` VARCHAR(500) NULL AFTER `address`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- ============================================================================
-- 4. enrollments: Bo sung quoted_fee (nullable) chot hoc phi luc gui don
-- ============================================================================
SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'enrollments' AND COLUMN_NAME = 'quoted_fee') = 0,
  'ALTER TABLE `enrollments` ADD COLUMN `quoted_fee` INT UNSIGNED NULL AFTER `status`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- ============================================================================
-- 5. consultation_requests: Dinh danh student_id & exam_schedule_id + UNIQUE
-- ============================================================================
SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'consultation_requests' AND COLUMN_NAME = 'student_id') = 0,
  'ALTER TABLE `consultation_requests` ADD COLUMN `student_id` INT UNSIGNED NULL AFTER `id`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'consultation_requests' AND COLUMN_NAME = 'exam_schedule_id') = 0,
  'ALTER TABLE `consultation_requests` ADD COLUMN `exam_schedule_id` INT UNSIGNED NULL AFTER `student_id`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- Pre-check trung lap (student_id, exam_schedule_id) truoc khi tao UNIQUE KEY
SET @dup_exam_reg := (
  SELECT COUNT(*) FROM (
    SELECT `student_id`, `exam_schedule_id`
    FROM `consultation_requests`
    WHERE `student_id` IS NOT NULL AND `exam_schedule_id` IS NOT NULL
    GROUP BY `student_id`, `exam_schedule_id`
    HAVING COUNT(*) > 1
  ) AS `dup_er`
);
SET @sql := IF(
  @dup_exam_reg > 0,
  'SELECT 1 FROM `__abort_duplicate_consultation_student_exam__`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'consultation_requests' AND INDEX_NAME = 'uq_consultation_student_exam') = 0,
  'ALTER TABLE `consultation_requests` ADD UNIQUE KEY `uq_consultation_student_exam` (`student_id`, `exam_schedule_id`)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'consultation_requests' AND INDEX_NAME = 'idx_consultation_student') = 0,
  'ALTER TABLE `consultation_requests` ADD KEY `idx_consultation_student` (`student_id`)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'consultation_requests' AND INDEX_NAME = 'idx_consultation_exam') = 0,
  'ALTER TABLE `consultation_requests` ADD KEY `idx_consultation_exam` (`exam_schedule_id`)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'consultation_requests' AND CONSTRAINT_NAME = 'fk_consultation_student') = 0,
  'ALTER TABLE `consultation_requests` ADD CONSTRAINT `fk_consultation_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`id`) ON DELETE SET NULL',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'consultation_requests' AND CONSTRAINT_NAME = 'fk_consultation_exam') = 0,
  'ALTER TABLE `consultation_requests` ADD CONSTRAINT `fk_consultation_exam` FOREIGN KEY (`exam_schedule_id`) REFERENCES `schedules` (`id`) ON DELETE SET NULL',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
