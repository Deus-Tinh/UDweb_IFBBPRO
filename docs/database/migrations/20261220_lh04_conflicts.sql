-- LH04. Sau LH02 (LH03 khong thay doi schema). Khong thay doi cac buoi da xep.
SET NAMES utf8mb4;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'teachers' AND COLUMN_NAME = 'max_daily_minutes') = 0,
  'ALTER TABLE `teachers` ADD COLUMN `max_daily_minutes` SMALLINT UNSIGNED NULL, ADD CONSTRAINT `chk_teachers_max_daily_minutes` CHECK (`max_daily_minutes` BETWEEN 1 AND 1440)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'teachers' AND COLUMN_NAME = 'max_weekly_minutes') = 0,
  'ALTER TABLE `teachers` ADD COLUMN `max_weekly_minutes` SMALLINT UNSIGNED NULL, ADD CONSTRAINT `chk_teachers_max_weekly_minutes` CHECK (`max_weekly_minutes` BETWEEN 1 AND 10080)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'courses' AND COLUMN_NAME = 'required_equipment') = 0,
  'ALTER TABLE `courses` ADD COLUMN `required_equipment` VARCHAR(500) NOT NULL DEFAULT ''''',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'campuses' AND COLUMN_NAME = 'travel_minutes') = 0,
  'ALTER TABLE `campuses` ADD COLUMN `travel_minutes` SMALLINT UNSIGNED NOT NULL DEFAULT 0, ADD CONSTRAINT `chk_campuses_travel_minutes` CHECK (`travel_minutes` <= 1440)',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

CREATE TABLE IF NOT EXISTS `teacher_qualifications` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `teacher_id` INT UNSIGNED NOT NULL,
  `course_id` INT UNSIGNED NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_teacher_course` (`teacher_id`, `course_id`),
  CONSTRAINT `fk_qualification_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teachers` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_qualification_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `teacher_availability` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `teacher_id` INT UNSIGNED NOT NULL,
  `day_of_week` TINYINT UNSIGNED NOT NULL,
  `start_time` TIME NOT NULL,
  `end_time` TIME NOT NULL,
  `availability_type` ENUM('available','unavailable') NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_teacher_availability` (`teacher_id`, `day_of_week`, `start_time`, `end_time`, `availability_type`),
  CONSTRAINT `chk_availability_weekday` CHECK (`day_of_week` BETWEEN 1 AND 7),
  CONSTRAINT `chk_availability_times` CHECK (`start_time` >= '00:00:00' AND `start_time` < `end_time` AND `end_time` < '24:00:00'),
  CONSTRAINT `fk_availability_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teachers` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
