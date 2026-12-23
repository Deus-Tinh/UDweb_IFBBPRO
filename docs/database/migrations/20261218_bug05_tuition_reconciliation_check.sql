-- ============================================================================
-- Diagnostic Pre-Check (Read-only): BUG-05 / BUG-11 — Tuition & Refund Reconciliation
-- File: docs/database/migrations/20261218_bug05_tuition_reconciliation_check.sql
--
-- HUONG DAN SU DUNG:
--   Chay tren dung database muc tieu (khong chua USE cung):
--     mysql -u root --default-character-set=utf8mb4 ifbbpro_center_qa < docs/database/migrations/20261218_bug05_tuition_reconciliation_check.sql
--
-- NGUYEN TAC AN TOAN (BUG-05 / BUG-10 / BUG-11):
--   1. Script CHI DOC DU LIEU de doi soat, TUYET DOI KHONG tu dong sua amount_due,
--      amount_paid, amount_refunded hay payment_status cua hoa don cu.
--   2. Khong suy ra lich su chi tu rieng status = 'approved' hay disbursed_at IS NULL.
--   3. Moi khoan thieu chung tu chi trong tuition_payments (entry_type = 'refund')
--      phai giu o trang thai cho doi soat cho den khi ke toan/Admin xac minh chung tu.
-- ============================================================================

SET NAMES utf8mb4;

-- 1. Hoa don danh dau 'refunded' nhung tong yeu cau hoan duyet < amount_paid
SELECT
  ti.`id` AS `invoice_id`,
  ti.`invoice_code`,
  ti.`amount_due`,
  ti.`amount_paid`,
  ti.`amount_refunded`,
  ti.`payment_status`,
  COALESCE(SUM(CASE WHEN rr.`status` = 'approved' THEN rr.`amount` ELSE 0 END), 0) AS `approved_refund_sum`,
  ti.`amount_paid` - COALESCE(SUM(CASE WHEN rr.`status` = 'approved' THEN rr.`amount` ELSE 0 END), 0) AS `unrefunded_paid_gap`
FROM `tuition_invoices` ti
LEFT JOIN `refund_requests` rr ON rr.`invoice_id` = ti.`id`
GROUP BY ti.`id`, ti.`invoice_code`, ti.`amount_due`, ti.`amount_paid`, ti.`amount_refunded`, ti.`payment_status`
HAVING ti.`payment_status` = 'refunded'
   AND COALESCE(SUM(CASE WHEN rr.`status` = 'approved' THEN rr.`amount` ELSE 0 END), 0) < ti.`amount_paid`
ORDER BY ti.`id` ASC;

-- 2. Yeu cau hoan da approved nhung chua co dong so cai (legacy_unreconciled — khac voi pending_payout)
SELECT
  rr.`id` AS `refund_request_id`,
  rr.`invoice_id`,
  ti.`invoice_code`,
  rr.`amount`,
  rr.`status`,
  rr.`decided_at`,
  rr.`disbursed_at`,
  ti.`payment_status`,
  ti.`amount_refunded`,
  COUNT(tp.`id`) AS `total_refund_ledger_rows`,
  COALESCE(SUM(CASE WHEN tp.`disbursement_status` = 'pending_payout' THEN 1 ELSE 0 END), 0) AS `pending_payout_rows`,
  COALESCE(SUM(CASE WHEN tp.`disbursement_status` = 'disbursed' THEN 1 ELSE 0 END), 0) AS `disbursed_ledger_rows`
FROM `refund_requests` rr
JOIN `tuition_invoices` ti ON ti.`id` = rr.`invoice_id`
LEFT JOIN `tuition_payments` tp
  ON tp.`refund_request_id` = rr.`id` AND tp.`entry_type` = 'refund'
WHERE rr.`status` = 'approved'
GROUP BY
  rr.`id`, rr.`invoice_id`, ti.`invoice_code`, rr.`amount`, rr.`status`,
  rr.`decided_at`, rr.`disbursed_at`, ti.`payment_status`, ti.`amount_refunded`
HAVING COUNT(tp.`id`) = 0
ORDER BY rr.`id` ASC;

-- 3. Hoa don lech giua amount_refunded / payment_status voi tong chung tu da CHI THUC TE (disbursed)
SELECT
  ti.`id` AS `invoice_id`,
  ti.`invoice_code`,
  ti.`amount_paid`,
  ti.`amount_refunded`,
  ti.`payment_status`,
  COALESCE(
    SUM(CASE WHEN tp.`entry_type` = 'refund' AND tp.`disbursement_status` = 'disbursed' THEN tp.`amount` ELSE 0 END),
    0
  ) AS `disbursed_ledger_sum`
FROM `tuition_invoices` ti
LEFT JOIN `tuition_payments` tp ON tp.`invoice_id` = ti.`id`
GROUP BY ti.`id`, ti.`invoice_code`, ti.`amount_paid`, ti.`amount_refunded`, ti.`payment_status`
HAVING ti.`amount_refunded` <> COALESCE(
         SUM(CASE WHEN tp.`entry_type` = 'refund' AND tp.`disbursement_status` = 'disbursed' THEN tp.`amount` ELSE 0 END),
         0
       )
   OR (
     ti.`payment_status` IN ('partially_refunded', 'refunded')
     AND COALESCE(
           SUM(CASE WHEN tp.`entry_type` = 'refund' AND tp.`disbursement_status` = 'disbursed' THEN tp.`amount` ELSE 0 END),
           0
         ) = 0
   )
ORDER BY ti.`id` ASC;

-- 4. Hoa don da thu (amount_paid > 0) nhung thieu chung tu thu tuong ung trong tuition_payments (du lieu thu truoc ledger)
SELECT
  ti.`id` AS `invoice_id`,
  ti.`invoice_code`,
  ti.`amount_paid`,
  ti.`payment_status`,
  COALESCE(SUM(CASE WHEN tp.`entry_type` = 'payment' THEN tp.`amount` ELSE 0 END), 0) AS `payment_ledger_sum`
FROM `tuition_invoices` ti
LEFT JOIN `tuition_payments` tp ON tp.`invoice_id` = ti.`id`
GROUP BY ti.`id`, ti.`invoice_code`, ti.`amount_paid`, ti.`payment_status`
HAVING ti.`amount_paid` > 0
   AND COALESCE(SUM(CASE WHEN tp.`entry_type` = 'payment' THEN tp.`amount` ELSE 0 END), 0) < ti.`amount_paid`
ORDER BY ti.`id` ASC;

-- 5. Kiem tra bat thuong tong hoan approved > amount_paid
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

-- 6. Kiem tra bat thuong amount_paid > amount_due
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
-- MAU DOI SOAT CO KIEM SOAT (CHI CHAY SAU KHI KE TOAN / ADMIN XAC MINH CHUNG TU):
-- 1. Neu xac nhan khoan hoan approved cu CHUA CHI TIEN:
--    Chuyen trang thai hoa don ve 'paid' voi amount_refunded = 0 va bo sung ban ghi chi khi xac nhan chi.
-- 2. Neu xac nhan khoan hoan approved cu DA CHI TIEN (co so phieu chi & ngay chi):
--    Them ban ghi tuition_payments (entry_type = 'refund', amount = <so_tien>, disbursement_status = 'disbursed', reference_code = '<so_phieu>')
--    cap nhat refund_requests.disbursed_at va cap nhat tuition_invoices.amount_refunded / payment_status.
*/
