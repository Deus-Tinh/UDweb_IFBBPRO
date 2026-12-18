-- ============================================================================
-- Diagnostic Pre-Check (Read-only): BUG-05 — Tuition & Partial Refund Reconciliation
-- File: docs/database/migrations/20261218_bug05_tuition_reconciliation_check.sql
--
-- HUONG DAN SU DUNG:
--   Chay tren dung database muc tieu (khong chua USE cung):
--     mysql -u root --default-character-set=utf8mb4 ifbbpro_center_qa < docs/database/migrations/20261218_bug05_tuition_reconciliation_check.sql
--
-- NGUYEN TAC AN TOAN (BUG-05):
--   1. Script CHI DOC DU LIEU de doi soat, TUYET DOI KHONG tu dong sua amount_due,
--      amount_paid hay payment_status cua hoa don cu (vi du Invoice ID 1 o local).
--   2. Neu hoa don co payment_status = 'refunded' nhung tong refund approved < amount_paid,
--      nguoi phu trach phai kiem tra chung tu chi tien thuc te truoc khi chinh tay.
-- ============================================================================

SET NAMES utf8mb4;

-- 1. Hoa don danh dau 'refunded' nhung tong yeu cau hoan duyet < amount_paid (vi du ca lech BUG-05 cu)
SELECT
  ti.`id` AS `invoice_id`,
  ti.`invoice_code`,
  ti.`amount_due`,
  ti.`amount_paid`,
  ti.`payment_status`,
  COALESCE(SUM(CASE WHEN rr.`status` = 'approved' THEN rr.`amount` ELSE 0 END), 0) AS `approved_refund_sum`,
  ti.`amount_paid` - COALESCE(SUM(CASE WHEN rr.`status` = 'approved' THEN rr.`amount` ELSE 0 END), 0) AS `unrefunded_paid_gap`
FROM `tuition_invoices` ti
LEFT JOIN `refund_requests` rr ON rr.`invoice_id` = ti.`id`
GROUP BY ti.`id`, ti.`invoice_code`, ti.`amount_due`, ti.`amount_paid`, ti.`payment_status`
HAVING ti.`payment_status` = 'refunded'
   AND COALESCE(SUM(CASE WHEN rr.`status` = 'approved' THEN rr.`amount` ELSE 0 END), 0) < ti.`amount_paid`
ORDER BY ti.`id` ASC;

-- 2. Kiem tra bat thuong tong hoan approved > amount_paid
SELECT
  ti.`id` AS `invoice_id`,
  ti.`invoice_code`,
  ti.`amount_paid`,
  COALESCE(SUM(CASE WHEN rr.`status` = 'approved' THEN rr.`amount` ELSE 0 END), 0) AS `approved_refund_sum`
FROM `tuition_invoices` ti
LEFT JOIN `refund_requests` rr ON rr.`invoice_id` = ti.`id`
GROUP BY ti.`id`, ti.`invoice_code`, ti.`amount_paid`
HAVING COALESCE(SUM(CASE WHEN rr.`status` = 'approved' THEN rr.`amount` ELSE 0 END), 0) > ti.`amount_paid`
ORDER BY ti.`id` ASC;

-- 3. Kiem tra bat thuong amount_paid > amount_due
SELECT
  ti.`id` AS `invoice_id`,
  ti.`invoice_code`,
  ti.`amount_due`,
  ti.`amount_paid`,
  ti.`payment_status`
FROM `tuition_invoices` ti
WHERE ti.`amount_paid` > ti.`amount_due`
ORDER BY ti.`id` ASC;

/*
-- MAU DOI SOAT CO KIEM SOAT (CHI CHAY SAU KHI XAC MINH CHUNG TU CHI TIEN THUC TE):
-- Vi du: Neu xac nhan PT-2026-001 (id = 1) moi chi hoan dung 1.000.000d / 3.510.000d da thu:
-- UPDATE `tuition_invoices`
-- SET `amount_refunded` = 1000000, `payment_status` = 'partially_refunded'
-- WHERE `id` = 1 AND `payment_status` = 'refunded';
*/
