-- LH01: danh muc co so, phong va lich ngung su dung (MariaDB 10.4+, MySQL 8).
-- Chay sau AUTH05. Khong suy dien phong cua lop/buoi cu tu chuoi dia diem.
SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS `campuses` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `campus_code` VARCHAR(32) NOT NULL,
  `name` VARCHAR(120) NOT NULL,
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_campuses_code` (`campus_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `rooms` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `campus_id` INT UNSIGNED NOT NULL,
  `room_code` VARCHAR(32) NOT NULL,
  `capacity` SMALLINT UNSIGNED NOT NULL,
  `equipment` VARCHAR(500) NOT NULL DEFAULT '',
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_rooms_campus_code` (`campus_id`, `room_code`),
  CONSTRAINT `chk_rooms_capacity` CHECK (`capacity` > 0),
  CONSTRAINT `fk_rooms_campus` FOREIGN KEY (`campus_id`) REFERENCES `campuses` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `room_closures` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `room_id` INT UNSIGNED NOT NULL,
  `start_at` DATETIME NOT NULL,
  `end_at` DATETIME NOT NULL,
  `reason` VARCHAR(255) NOT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_room_closures_range` (`room_id`, `start_at`, `end_at`),
  CONSTRAINT `chk_room_closures_range` CHECK (`start_at` < `end_at`),
  CONSTRAINT `fk_room_closures_room` FOREIGN KEY (`room_id`) REFERENCES `rooms` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'classes' AND COLUMN_NAME = 'room_id') = 0,
  'ALTER TABLE `classes`
     ADD COLUMN `room_id` INT UNSIGNED NULL AFTER `room`,
     ADD KEY `idx_classes_room` (`room_id`),
     ADD CONSTRAINT `fk_classes_room` FOREIGN KEY (`room_id`) REFERENCES `rooms` (`id`) ON DELETE RESTRICT',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'schedules' AND COLUMN_NAME = 'room_id') = 0,
  'ALTER TABLE `schedules`
     ADD COLUMN `room_id` INT UNSIGNED NULL AFTER `class_id`,
     ADD KEY `idx_schedules_room_start` (`room_id`, `start_at`),
     ADD CONSTRAINT `fk_schedules_room` FOREIGN KEY (`room_id`) REFERENCES `rooms` (`id`) ON DELETE RESTRICT',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
