-- LH14: AI Agent dieu phoi dao tao (de xuat phuong an, so sanh day thay/hoc bu, nguoi co quyen duyet, luu lich su)
-- Rule 15: Chi dung du lieu theo quyen - Agent de xuat, nguoi phu trach duyet - kiem tra lai xung dot truoc khi luu - khong tu cong bo hay duyet cong.

CREATE TABLE IF NOT EXISTS `ai_coordinator_proposals` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `proposal_code` VARCHAR(40) NOT NULL,
  `intent_type` ENUM('term_reschedule', 'substitute_or_makeup', 'conflict_analysis', 'leave_impact') NOT NULL,
  `prompt_text` TEXT NOT NULL,
  `context_json` JSON NOT NULL,
  `analysis_summary` TEXT NOT NULL,
  `options_json` JSON NOT NULL,
  `policy_warnings_json` JSON NOT NULL,
  `selected_option_id` VARCHAR(64) NULL,
  `status` ENUM('proposed', 'confirmed', 'rejected', 'conflict_blocked') NOT NULL DEFAULT 'proposed',
  `decision_note` VARCHAR(255) NULL,
  `execution_result_json` JSON NULL,
  `created_by_user_id` INT UNSIGNED NOT NULL,
  `decided_by_user_id` INT UNSIGNED NULL,
  `decided_at` DATETIME NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_ai_prop_code` (`proposal_code`),
  KEY `idx_ai_prop_status_created` (`status`, `created_at`),
  KEY `idx_ai_prop_intent` (`intent_type`),
  KEY `idx_ai_prop_creator` (`created_by_user_id`),
  CONSTRAINT `fk_ai_prop_creator` FOREIGN KEY (`created_by_user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_ai_prop_decider` FOREIGN KEY (`decided_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
