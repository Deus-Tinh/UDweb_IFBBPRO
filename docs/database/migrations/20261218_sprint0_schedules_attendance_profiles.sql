-- ============================================================================
-- Migration: 20261218_sprint0_schedules_attendance_profiles.sql
-- Scope: Sprint 0 Phien 2 — Buoc 6 (DB02 / BUG-01..04) & Buoc 8 (FIX04 / BUG-07)
-- Target: MariaDB 10.4+ (XAMPP), MySQL 8.0+
--
-- TINH AN TOAN:
--   - Khong chua `USE <db>;` — nguoi chay chon DB muc tieu qua CLI/phpMyAdmin.
--   - Khong dung `CREATE PROCEDURE` (tranh loi mysql.proc tren MariaDB 10.4 XAMPP).
--   - Idempotent: chay lai nhieu lan khong loi va khong pha du lieu hien co.
--   - Pre-check chan truoc khi tao UNIQUE neu co du lieu vi pham can xac minh thu cong.
-- ============================================================================

SET NAMES utf8mb4;

-- ============================================================================
-- 1. BUG-07: Bo sung users.session_version de vo hieu hoa JWT cu khi doi role/khoa
-- ============================================================================
SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'session_version') = 0,
  'ALTER TABLE `users` ADD COLUMN `session_version` INT UNSIGNED NOT NULL DEFAULT 1 AFTER `verification_expires_at`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- ============================================================================
-- 2. BUG-07: Nang cap teachers.user_id len UNIQUE (sau pre-check trung lap)
-- ============================================================================
SET @dup_teachers := (
  SELECT COUNT(*) FROM (
    SELECT `user_id`
    FROM `teachers`
    WHERE `user_id` IS NOT NULL
    GROUP BY `user_id`
    HAVING COUNT(*) > 1
  ) AS `dup_t`
);
SET @sql := IF(
  @dup_teachers > 0,
  'SELECT 1 FROM `__abort_duplicate_teachers_user_id__`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'teachers' AND INDEX_NAME = 'uq_teachers_user') = 0,
  'ALTER TABLE `teachers` ADD UNIQUE KEY `uq_teachers_user` (`user_id`)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'teachers' AND INDEX_NAME = 'idx_teachers_user') > 0,
  'ALTER TABLE `teachers` DROP KEY `idx_teachers_user`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- ============================================================================
-- 3. BUG-02 / BUG-03 / BUG-04 (Phuong an A): Mo rong schedules thanh mo hinh buoi hoc chuan
-- ============================================================================
SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'schedules' AND COLUMN_NAME = 'start_at') = 0,
  'ALTER TABLE `schedules` ADD COLUMN `start_at` DATETIME NULL AFTER `time_slot`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'schedules' AND COLUMN_NAME = 'end_at') = 0,
  'ALTER TABLE `schedules` ADD COLUMN `end_at` DATETIME NULL AFTER `start_at`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'schedules' AND COLUMN_NAME = 'session_status') = 0,
  "ALTER TABLE `schedules` ADD COLUMN `session_status` ENUM('scheduled', 'ongoing', 'completed', 'cancelled', 'rescheduled') NOT NULL DEFAULT 'scheduled' AFTER `registration_status`",
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'schedules' AND COLUMN_NAME = 'is_locked') = 0,
  'ALTER TABLE `schedules` ADD COLUMN `is_locked` TINYINT(1) NOT NULL DEFAULT 0 AFTER `checkin_open`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'schedules' AND COLUMN_NAME = 'makeup_for_schedule_id') = 0,
  'ALTER TABLE `schedules` ADD COLUMN `makeup_for_schedule_id` INT UNSIGNED NULL AFTER `is_locked`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'schedules' AND INDEX_NAME = 'idx_schedules_class_start') = 0,
  'ALTER TABLE `schedules` ADD KEY `idx_schedules_class_start` (`class_id`, `start_at`)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'schedules' AND INDEX_NAME = 'idx_schedules_status') = 0,
  'ALTER TABLE `schedules` ADD KEY `idx_schedules_status` (`session_status`)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'schedules' AND INDEX_NAME = 'idx_schedules_makeup') = 0,
  'ALTER TABLE `schedules` ADD KEY `idx_schedules_makeup` (`makeup_for_schedule_id`)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'schedules' AND CONSTRAINT_NAME = 'fk_schedules_makeup') = 0,
  'ALTER TABLE `schedules` ADD CONSTRAINT `fk_schedules_makeup` FOREIGN KEY (`makeup_for_schedule_id`) REFERENCES `schedules` (`id`) ON DELETE SET NULL',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- Backfill start_at & end_at mot cach deterministic cho cac dong dung chuan HH:MM - HH:MM
UPDATE `schedules`
SET
  `start_at` = STR_TO_DATE(
    CONCAT(`event_date`, ' ', TRIM(SUBSTRING_INDEX(`time_slot`, '-', 1)), ':00'),
    '%Y-%m-%d %H:%i:%s'
  ),
  `end_at` = STR_TO_DATE(
    CONCAT(`event_date`, ' ', TRIM(SUBSTRING_INDEX(`time_slot`, '-', -1)), ':00'),
    '%Y-%m-%d %H:%i:%s'
  )
WHERE `start_at` IS NULL
  AND `time_slot` REGEXP '^([01][0-9]|2[0-3]):[0-5][0-9][[:space:]]*-[[:space:]]*([01][0-9]|2[0-3]):[0-5][0-9]$'
  AND STR_TO_DATE(
        CONCAT(`event_date`, ' ', TRIM(SUBSTRING_INDEX(`time_slot`, '-', -1)), ':00'),
        '%Y-%m-%d %H:%i:%s'
      ) > STR_TO_DATE(
        CONCAT(`event_date`, ' ', TRIM(SUBSTRING_INDEX(`time_slot`, '-', 1)), ':00'),
        '%Y-%m-%d %H:%i:%s'
      );

-- ============================================================================
-- 4. BUG-01 & BUG-04: Chuan hoa attendance theo dinh danh buoi hoc (schedule_id, student_id)
-- ============================================================================
SET @null_att_schedule := (
  SELECT COUNT(*) FROM `attendance` WHERE `schedule_id` IS NULL
);
SET @sql := IF(
  @null_att_schedule > 0,
  'SELECT 1 FROM `__abort_attendance_null_schedule_id__`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @dup_att_session := (
  SELECT COUNT(*) FROM (
    SELECT `schedule_id`, `student_id`
    FROM `attendance`
    GROUP BY `schedule_id`, `student_id`
    HAVING COUNT(*) > 1
  ) AS `dup_a`
);
SET @sql := IF(
  @dup_att_session > 0,
  'SELECT 1 FROM `__abort_attendance_duplicate_schedule_student__`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- Them index phu cho class_id va student_id TRUOC khi drop uq_attendance_session de khong anh huong FK
SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'attendance' AND INDEX_NAME = 'idx_attendance_class_date') = 0,
  'ALTER TABLE `attendance` ADD KEY `idx_attendance_class_date` (`class_id`, `session_date`)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'attendance' AND INDEX_NAME = 'idx_attendance_student') = 0,
  'ALTER TABLE `attendance` ADD KEY `idx_attendance_student` (`student_id`)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'attendance' AND INDEX_NAME = 'uq_attendance_schedule_student') = 0,
  'ALTER TABLE `attendance` ADD UNIQUE KEY `uq_attendance_schedule_student` (`schedule_id`, `student_id`)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'attendance' AND INDEX_NAME = 'uq_attendance_session') > 0,
  'ALTER TABLE `attendance` DROP KEY `uq_attendance_session`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- Nang cap attendance.schedule_id thanh NOT NULL va fk_attendance_schedule thanh ON DELETE RESTRICT
SET @att_need_fk_upgrade := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS c
  LEFT JOIN INFORMATION_SCHEMA.REFERENTIAL_CONSTRAINTS rc
    ON rc.CONSTRAINT_SCHEMA = c.TABLE_SCHEMA
   AND rc.TABLE_NAME = c.TABLE_NAME
   AND rc.CONSTRAINT_NAME = 'fk_attendance_schedule'
  WHERE c.TABLE_SCHEMA = DATABASE()
    AND c.TABLE_NAME = 'attendance'
    AND c.COLUMN_NAME = 'schedule_id'
    AND (c.IS_NULLABLE = 'YES' OR COALESCE(rc.DELETE_RULE, '') <> 'RESTRICT')
);

SET @has_fk_att_schedule := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'attendance'
    AND CONSTRAINT_NAME = 'fk_attendance_schedule'
);

SET @sql := IF(
  @att_need_fk_upgrade > 0 AND @has_fk_att_schedule > 0,
  'ALTER TABLE `attendance` DROP FOREIGN KEY `fk_attendance_schedule`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  @att_need_fk_upgrade > 0,
  'ALTER TABLE `attendance` MODIFY COLUMN `schedule_id` INT UNSIGNED NOT NULL, ADD CONSTRAINT `fk_attendance_schedule` FOREIGN KEY (`schedule_id`) REFERENCES `schedules` (`id`) ON DELETE RESTRICT',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
