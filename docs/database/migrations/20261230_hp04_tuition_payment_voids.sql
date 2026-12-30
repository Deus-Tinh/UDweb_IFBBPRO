-- 40. HP04: Hủy từng lần thu, giữ nguyên chứng từ gốc
CREATE TABLE IF NOT EXISTS `tuition_payment_voids` (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  payment_id INT UNSIGNED NOT NULL,
  requested_by_user_id INT UNSIGNED NOT NULL,
  reason VARCHAR(255) NOT NULL,
  status ENUM('pending','approved','rejected') NOT NULL DEFAULT 'pending',
  decided_by_user_id INT UNSIGNED NULL,
  decision_note VARCHAR(255) NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  decided_at DATETIME NULL,
  active_payment_id INT UNSIGNED GENERATED ALWAYS AS (IF(status='rejected', NULL, payment_id)) STORED,
  UNIQUE KEY uq_active_void (active_payment_id),
  KEY idx_void_payment_status (payment_id,status),
  CONSTRAINT fk_void_payment FOREIGN KEY (payment_id) REFERENCES tuition_payments(id) ON DELETE RESTRICT,
  CONSTRAINT fk_void_requester FOREIGN KEY (requested_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  CONSTRAINT fk_void_reviewer FOREIGN KEY (decided_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  CONSTRAINT chk_void_reason CHECK (CHAR_LENGTH(TRIM(reason)) > 0),
  CONSTRAINT chk_void_decision CHECK (
    (status='pending' AND decided_by_user_id IS NULL AND decided_at IS NULL) OR
    (status IN ('approved','rejected') AND decided_by_user_id IS NOT NULL
      AND decided_by_user_id <> requested_by_user_id AND decided_at IS NOT NULL)
  )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
