-- ============================================================================
-- Migration: 20261218_sprint0_tuition_partial_refund.sql
-- Scope: Sprint 0 Phien 3 — Buoc 7 (FIX02 / BUG-05)
-- Target: MariaDB 10.4+ (XAMPP), MySQL 8.0+
--
-- TINH AN TOAN:
--   - Khong chua `USE <db>;` — nguoi chay chon DB muc tieu qua CLI/phpMyAdmin.
--   - Khong dung `CREATE PROCEDURE`.
--   - Idempotent: chay lai nhieu lan khong loi va khong tu dong ghi de payment_status cu.
-- ============================================================================

SET NAMES utf8mb4;

-- ============================================================================
-- 1. Bo sung amount_refunded va trang thai partially_refunded cho tuition_invoices
-- ============================================================================
SET @has_amount_refunded := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tuition_invoices' AND COLUMN_NAME = 'amount_refunded'
);
SET @sql := IF(
  @has_amount_refunded = 0,
  'ALTER TABLE `tuition_invoices` ADD COLUMN `amount_refunded` INT UNSIGNED NOT NULL DEFAULT 0 AFTER `amount_paid`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @has_partially_refunded := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'tuition_invoices'
    AND COLUMN_NAME = 'payment_status'
    AND COLUMN_TYPE LIKE '%partially_refunded%'
);
SET @sql := IF(
  @has_partially_refunded = 0,
  "ALTER TABLE `tuition_invoices` MODIFY COLUMN `payment_status` ENUM('unpaid', 'partial', 'paid', 'partially_refunded', 'refunded') NOT NULL DEFAULT 'unpaid'",
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- Backfill amount_refunded tu tong refund_requests da approved (KHONG tu y thay doi payment_status cu)
UPDATE `tuition_invoices` ti
SET ti.`amount_refunded` = COALESCE(
  (SELECT SUM(rr.`amount`) FROM `refund_requests` rr WHERE rr.`invoice_id` = ti.`id` AND rr.`status` = 'approved'),
  0
)
WHERE ti.`amount_refunded` = 0
  AND EXISTS (
    SELECT 1 FROM `refund_requests` rr2
    WHERE rr2.`invoice_id` = ti.`id` AND rr2.`status` = 'approved'
  );

-- ============================================================================
-- 2. Mo rong refund_requests: refund_category, disbursed_at, khoa FK ON DELETE RESTRICT
-- ============================================================================
SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'refund_requests' AND COLUMN_NAME = 'refund_category') = 0,
  "ALTER TABLE `refund_requests` ADD COLUMN `refund_category` ENUM('overpayment', 'withdrawal', 'course_transfer', 'reserve', 'other') NOT NULL DEFAULT 'other' AFTER `reason`",
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @sql := IF(
  (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
   WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'refund_requests' AND COLUMN_NAME = 'disbursed_at') = 0,
  'ALTER TABLE `refund_requests` ADD COLUMN `disbursed_at` DATETIME NULL AFTER `decided_at`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @refund_fk_not_restrict := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.REFERENTIAL_CONSTRAINTS
  WHERE CONSTRAINT_SCHEMA = DATABASE()
    AND TABLE_NAME = 'refund_requests'
    AND CONSTRAINT_NAME = 'fk_refund_invoice'
    AND DELETE_RULE <> 'RESTRICT'
);
SET @sql := IF(
  @refund_fk_not_restrict > 0,
  'ALTER TABLE `refund_requests` DROP FOREIGN KEY `fk_refund_invoice`',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @has_refund_fk := (
  SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS
  WHERE TABLE_SCHEMA = DATABASE()
    AND TABLE_NAME = 'refund_requests'
    AND CONSTRAINT_NAME = 'fk_refund_invoice'
);
SET @sql := IF(
  @has_refund_fk = 0,
  'ALTER TABLE `refund_requests` ADD CONSTRAINT `fk_refund_invoice` FOREIGN KEY (`invoice_id`) REFERENCES `tuition_invoices` (`id`) ON DELETE RESTRICT',
  'SELECT 1'
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- ============================================================================
-- 3. Bang thu-chi bat bien tuition_payments (Bang thu 17)
-- ============================================================================
CREATE TABLE IF NOT EXISTS `tuition_payments` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `invoice_id` INT UNSIGNED NOT NULL,
  `refund_request_id` INT UNSIGNED NULL,
  `entry_type` ENUM('payment', 'refund') NOT NULL,
  `amount` INT UNSIGNED NOT NULL,
  `payment_method` ENUM('cash', 'bank_transfer', 'card', 'other') NOT NULL DEFAULT 'bank_transfer',
  `disbursement_status` ENUM('recorded', 'pending_payout', 'disbursed') NOT NULL DEFAULT 'recorded',
  `actor_user_id` INT UNSIGNED NULL,
  `reference_code` VARCHAR(64) NULL,
  `note` VARCHAR(255) NULL,
  `transacted_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_tuition_payments_refund_request` (`refund_request_id`),
  KEY `idx_tuition_payments_invoice_time` (`invoice_id`, `transacted_at`),
  KEY `idx_tuition_payments_type_status` (`entry_type`, `disbursement_status`),
  KEY `idx_tuition_payments_actor` (`actor_user_id`),
  CONSTRAINT `fk_tuition_payments_invoice` FOREIGN KEY (`invoice_id`) REFERENCES `tuition_invoices` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_tuition_payments_refund` FOREIGN KEY (`refund_request_id`) REFERENCES `refund_requests` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_tuition_payments_actor` FOREIGN KEY (`actor_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
