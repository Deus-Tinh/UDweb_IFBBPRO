-- ============================================================================
-- Migration: 20261223_step02_foundation_py.sql
-- Scope: Bo sung cot mo rong tuong thich nguoc cho HS01-04 (phu huynh, ghi chu),
--        DT01-03 (cau hinh chuyen can & trong so diem theo khoa) va DT04 (hoc phi rieng cua lop).
-- Giu nguyen 26 bang hien co, idempotent tren MariaDB 10.4+ va MySQL 8.0+.
-- Note: Khong chua USE / CREATE DATABASE cung; chon DB muc tieu qua CLI (-D <db_name>).
-- ============================================================================

SET NAMES utf8mb4;

-- 1. students: guardian_name, guardian_phone, notes (HS01-HS02)
SET @col_exists := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'students' AND COLUMN_NAME = 'guardian_name'
);
SET @sql_stmt := IF(
  @col_exists = 0,
  'ALTER TABLE `students` ADD COLUMN `guardian_name` VARCHAR(120) NULL AFTER `address`',
  'SELECT 1'
);
PREPARE stmt FROM @sql_stmt; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @col_exists := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'students' AND COLUMN_NAME = 'guardian_phone'
);
SET @sql_stmt := IF(
  @col_exists = 0,
  'ALTER TABLE `students` ADD COLUMN `guardian_phone` VARCHAR(24) NULL AFTER `guardian_name`',
  'SELECT 1'
);
PREPARE stmt FROM @sql_stmt; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @col_exists := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'students' AND COLUMN_NAME = 'notes'
);
SET @sql_stmt := IF(
  @col_exists = 0,
  'ALTER TABLE `students` ADD COLUMN `notes` VARCHAR(500) NULL AFTER `guardian_phone`',
  'SELECT 1'
);
PREPARE stmt FROM @sql_stmt; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 2. courses: min_attendance_percent, passing_score, midterm_weight, final_weight (DT03)
SET @col_exists := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'courses' AND COLUMN_NAME = 'min_attendance_percent'
);
SET @sql_stmt := IF(
  @col_exists = 0,
  'ALTER TABLE `courses` ADD COLUMN `min_attendance_percent` TINYINT UNSIGNED NOT NULL DEFAULT 80 AFTER `required_equipment`',
  'SELECT 1'
);
PREPARE stmt FROM @sql_stmt; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @col_exists := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'courses' AND COLUMN_NAME = 'passing_score'
);
SET @sql_stmt := IF(
  @col_exists = 0,
  'ALTER TABLE `courses` ADD COLUMN `passing_score` DECIMAL(4,2) NOT NULL DEFAULT 5.00 AFTER `min_attendance_percent`',
  'SELECT 1'
);
PREPARE stmt FROM @sql_stmt; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @col_exists := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'courses' AND COLUMN_NAME = 'midterm_weight'
);
SET @sql_stmt := IF(
  @col_exists = 0,
  'ALTER TABLE `courses` ADD COLUMN `midterm_weight` TINYINT UNSIGNED NOT NULL DEFAULT 40 AFTER `passing_score`',
  'SELECT 1'
);
PREPARE stmt FROM @sql_stmt; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @col_exists := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'courses' AND COLUMN_NAME = 'final_weight'
);
SET @sql_stmt := IF(
  @col_exists = 0,
  'ALTER TABLE `courses` ADD COLUMN `final_weight` TINYINT UNSIGNED NOT NULL DEFAULT 60 AFTER `midterm_weight`',
  'SELECT 1'
);
PREPARE stmt FROM @sql_stmt; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 3. classes: tuition_fee (DT04 — tuy chon ghi de hoc phi rieng theo lop)
SET @col_exists := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'classes' AND COLUMN_NAME = 'tuition_fee'
);
SET @sql_stmt := IF(
  @col_exists = 0,
  'ALTER TABLE `classes` ADD COLUMN `tuition_fee` INT UNSIGNED NULL AFTER `max_students`',
  'SELECT 1'
);
PREPARE stmt FROM @sql_stmt; EXECUTE stmt; DEALLOCATE PREPARE stmt;
