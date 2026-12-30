-- 38. HP02: Miễn giảm và học bổng. Chỉ cho phép một đề nghị đang chờ trên mỗi hóa đơn.
CREATE TABLE IF NOT EXISTS `tuition_discounts` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `invoice_id` INT UNSIGNED NOT NULL,
  `discount_category` ENUM('scholarship', 'sibling', 'early_bird', 'policy', 'special') NOT NULL,
  `discount_type` ENUM('percent', 'fixed') NOT NULL,
  `discount_value` INT UNSIGNED NOT NULL,
  `computed_amount` INT UNSIGNED NOT NULL,
  `amount_due_before` INT UNSIGNED NOT NULL,
  `amount_due_after` INT UNSIGNED NOT NULL,
  `reason` VARCHAR(255) NOT NULL,
  `requested_by_user_id` INT UNSIGNED NOT NULL,
  `approved_by_user_id` INT UNSIGNED NULL,
  `decision_note` VARCHAR(255) NULL,
  `status` ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `decided_at` DATETIME NULL,
  `pending_invoice_id` INT UNSIGNED GENERATED ALWAYS AS (IF(`status` = 'pending', `invoice_id`, NULL)) STORED,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_discount_pending_invoice` (`pending_invoice_id`),
  KEY `idx_discount_invoice_status` (`invoice_id`, `status`),
  KEY `idx_discount_status_created` (`status`, `created_at`),
  CONSTRAINT `fk_discount_invoice` FOREIGN KEY (`invoice_id`) REFERENCES `tuition_invoices` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_discount_requester` FOREIGN KEY (`requested_by_user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_discount_approver` FOREIGN KEY (`approved_by_user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `chk_discount_value` CHECK (`discount_value` > 0 AND (`discount_type` = 'fixed' OR `discount_value` <= 100)),
  CONSTRAINT `chk_discount_amount` CHECK (`computed_amount` > 0 AND `amount_due_before` = `amount_due_after` + `computed_amount`),
  CONSTRAINT `chk_discount_decision` CHECK (
    (`status` = 'pending' AND `approved_by_user_id` IS NULL AND `decided_at` IS NULL)
    OR (`status` IN ('approved', 'rejected') AND `approved_by_user_id` IS NOT NULL
        AND `approved_by_user_id` <> `requested_by_user_id` AND `decided_at` IS NOT NULL)
  )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
