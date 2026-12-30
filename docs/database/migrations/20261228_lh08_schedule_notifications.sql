-- LH08. One recipient per row, with the approved replacement linked to the original session.
CREATE TABLE IF NOT EXISTS `schedule_notifications` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `schedule_id` INT UNSIGNED NOT NULL,
  `teacher_id` INT UNSIGNED NULL,
  `student_id` INT UNSIGNED NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `read_at` DATETIME NULL,
  PRIMARY KEY (`id`),
  CONSTRAINT `chk_notice_recipient` CHECK ((`student_id` IS NULL) <> (`teacher_id` IS NULL)),
  UNIQUE KEY `uq_notice_teacher` (`schedule_id`, `teacher_id`),
  UNIQUE KEY `uq_notice_student` (`schedule_id`, `student_id`),
  KEY `idx_notice_teacher` (`teacher_id`, `read_at`, `id`),
  KEY `idx_notice_student` (`student_id`, `read_at`, `id`),
  CONSTRAINT `fk_notice_schedule` FOREIGN KEY (`schedule_id`) REFERENCES `schedules` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_notice_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teachers` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_notice_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
