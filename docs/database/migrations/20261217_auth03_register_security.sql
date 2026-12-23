-- ============================================================================
-- Migration: 20261217_auth03_register_security.sql
-- Task: AUTH03 — Auth Modal (Login & Register), Pending Verification Lifecycle,
--       Student Profile Link Protection & Auth Rate Limiting
-- Safe & Idempotent: Preserves 100% of existing data; safe to run multiple times
-- Uses dynamic PREPARE/EXECUTE (avoids mysql.proc stored procedures on MariaDB 10.4)
-- Compatible with MariaDB 10.4+ (XAMPP), MySQL 8.0+, and phpMyAdmin Import
-- ============================================================================

SET NAMES utf8mb4;

-- Note: Khong chua `USE <db>;` — nguoi chay chon DB muc tieu qua CLI (-D <db_name>) hoac phpMyAdmin.

-- 1. Bo sung users.account_status phan biet active / pending_verification / disabled
SET @has_account_status := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'account_status'
);
SET @sql := IF(
  @has_account_status = 0,
  "ALTER TABLE `users` ADD COLUMN `account_status` ENUM('active', 'pending_verification', 'disabled') NOT NULL DEFAULT 'active' AFTER `is_active`",
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  @has_account_status = 0,
  "UPDATE `users` SET `account_status` = CASE WHEN `is_active` = 1 THEN 'active' ELSE 'disabled' END",
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 2. Bo sung users.verification_expires_at va index idx_users_status_expiry
SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'verification_expires_at') = 0,
  'ALTER TABLE `users` ADD COLUMN `verification_expires_at` DATETIME NULL AFTER `account_status`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND INDEX_NAME = 'idx_users_status_expiry') = 0,
  'ALTER TABLE `users` ADD KEY `idx_users_status_expiry` (`account_status`, `verification_expires_at`)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 3. Nang cap students.user_id len UNIQUE (tu dong chan voi loi 1062 neu du lieu co trung user_id khac NULL)
SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'students' AND INDEX_NAME = 'uq_students_user') = 0,
  'ALTER TABLE `students` ADD UNIQUE KEY `uq_students_user` (`user_id`)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'students' AND INDEX_NAME = 'idx_students_user') > 0,
  'ALTER TABLE `students` DROP KEY `idx_students_user`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 4. Bo sung index tra cuu students.email phuc vu khoa dong FOR UPDATE khi dang ky
SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'students' AND INDEX_NAME = 'idx_students_email') = 0,
  'ALTER TABLE `students` ADD KEY `idx_students_email` (`email`)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 5. Cho phep audit_logs.actor_user_id mang NULL + ON DELETE SET NULL
SET @audit_not_null := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'audit_logs'
    AND COLUMN_NAME = 'actor_user_id'
    AND IS_NULLABLE = 'NO'
);

SET @has_fk_audit := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'audit_logs'
    AND CONSTRAINT_NAME = 'fk_audit_actor'
);

SET @sql := IF(
  @audit_not_null > 0 AND @has_fk_audit > 0,
  'ALTER TABLE `audit_logs` DROP FOREIGN KEY `fk_audit_actor`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  @audit_not_null > 0,
  'ALTER TABLE `audit_logs` MODIFY COLUMN `actor_user_id` INT UNSIGNED NULL, ADD CONSTRAINT `fk_audit_actor` FOREIGN KEY (`actor_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 6. Bang hang doi xac minh thu cong lien ket ho so hoc vien (Truong hop B & C)
CREATE TABLE IF NOT EXISTS `student_link_requests` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `user_id` INT UNSIGNED NULL,
  `requested_email` VARCHAR(160) NOT NULL,
  `requested_full_name` VARCHAR(120) NOT NULL,
  `requested_phone` VARCHAR(24) NOT NULL,
  `candidate_student_id` INT UNSIGNED NULL,
  `match_case` ENUM('unlinked_single', 'multiple_or_linked') NOT NULL,
  `status` ENUM('pending', 'approved', 'rejected', 'expired') NOT NULL DEFAULT 'pending',
  `password_discarded` TINYINT(1) NOT NULL DEFAULT 1,
  `expires_at` DATETIME NOT NULL,
  `reviewed_by_user_id` INT UNSIGNED NULL,
  `reviewed_at` DATETIME NULL,
  `note` VARCHAR(255) NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_link_req_email_status` (`requested_email`, `status`),
  KEY `idx_link_req_status_expires` (`status`, `expires_at`),
  KEY `idx_link_req_user` (`user_id`),
  CONSTRAINT `fk_link_req_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_link_req_candidate_student` FOREIGN KEY (`candidate_student_id`) REFERENCES `students` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_link_req_reviewer` FOREIGN KEY (`reviewed_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Bang gioi han tan suat xac thuc (Login / Register / Verification Rate Limiting)
CREATE TABLE IF NOT EXISTS `auth_rate_limits` (
  `bucket_key` CHAR(64) NOT NULL,
  `action` VARCHAR(32) NOT NULL,
  `attempts` INT UNSIGNED NOT NULL DEFAULT 1,
  `window_started_at` DATETIME NOT NULL,
  `blocked_until` DATETIME NULL,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`bucket_key`),
  KEY `idx_rate_limit_blocked` (`blocked_until`),
  KEY `idx_rate_limit_window` (`window_started_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
