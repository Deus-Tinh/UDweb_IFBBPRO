-- LH02: chay sau LH01, giu nguyen ca hoc dang chuoi cua lich cu.
SET NAMES utf8mb4;

-- Bit 0: thu Hai, bit 6: Chu nhat. Mac dinh duoc hoc ca tuan.
SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'campuses' AND COLUMN_NAME = 'study_days') = 0,
  'ALTER TABLE `campuses`
     ADD COLUMN `study_days` TINYINT UNSIGNED NOT NULL DEFAULT 127,
     ADD CONSTRAINT `chk_campuses_study_days` CHECK (`study_days` BETWEEN 1 AND 127)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

CREATE TABLE IF NOT EXISTS `time_slots` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `campus_id` INT UNSIGNED NOT NULL,
  `slot_code` VARCHAR(32) NOT NULL,
  `start_time` TIME NOT NULL,
  `end_time` TIME NOT NULL,
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_time_slots_code` (`slot_code`),
  KEY `idx_time_slots_campus_time` (`campus_id`, `start_time`, `end_time`, `is_active`),
  CONSTRAINT `chk_time_slots_bounds` CHECK (`start_time` >= '00:00:00' AND `start_time` < `end_time` AND `end_time` < '24:00:00'),
  CONSTRAINT `fk_time_slots_campus` FOREIGN KEY (`campus_id`) REFERENCES `campuses` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `holidays` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `campus_id` INT UNSIGNED NULL,
  `holiday_date` DATE NOT NULL,
  `title` VARCHAR(180) NOT NULL,
  `campus_scope` INT UNSIGNED GENERATED ALWAYS AS (COALESCE(`campus_id`, 0)) VIRTUAL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_holidays_date_scope` (`holiday_date`, `campus_scope`),
  CONSTRAINT `fk_holidays_campus` FOREIGN KEY (`campus_id`) REFERENCES `campuses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'schedules' AND COLUMN_NAME = 'time_slot_id') = 0,
  'ALTER TABLE `schedules`
     ADD COLUMN `time_slot_id` INT UNSIGNED NULL AFTER `time_slot`,
     ADD CONSTRAINT `fk_schedules_time_slot` FOREIGN KEY (`time_slot_id`) REFERENCES `time_slots` (`id`) ON DELETE RESTRICT',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
