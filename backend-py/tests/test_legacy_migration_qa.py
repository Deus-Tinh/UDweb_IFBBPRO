from __future__ import annotations

import os
import secrets
import sys
from pathlib import Path
from typing import Any

import pymysql

_TESTS_DIR = Path(__file__).resolve().parent
_BACKEND_ROOT = _TESTS_DIR.parent
_REPO_ROOT = _BACKEND_ROOT.parent

if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))
if str(_TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(_TESTS_DIR))

from app.core.tuition_helpers import (  # noqa: E402
    INVOICE_AGGREGATE_COLUMNS_SQL,
    compute_invoice_accounting,
    enrich_refund_row,
)
from provision_qa_db import (  # noqa: E402
    assert_safe_qa_db_name,
    connect_server_without_db,
    connect_target_db,
    database_exists,
    execute_sql_file_on_db,
    split_sql_statements,
    strip_sql_comments,
)
from qa_helpers import TestTracker  # noqa: E402

# Exact Pre-Sprint-0 14-table legacy schema captured from commit b896801 (minus USE/CREATE DATABASE).
_LEGACY_PRE_SPRINT0_DDL = """
SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS `users` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `email` VARCHAR(160) NOT NULL,
  `password_hash` VARCHAR(255) NOT NULL,
  `full_name` VARCHAR(120) NOT NULL,
  `role` ENUM('admin', 'staff', 'teacher', 'student') NOT NULL DEFAULT 'student',
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_users_email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `students` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `user_id` INT UNSIGNED NULL,
  `student_code` VARCHAR(32) NOT NULL,
  `full_name` VARCHAR(120) NOT NULL,
  `phone` VARCHAR(24) NOT NULL,
  `email` VARCHAR(160) NULL,
  `date_of_birth` DATE NULL,
  `status` ENUM('active', 'paused', 'completed', 'inactive') NOT NULL DEFAULT 'active',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_students_code` (`student_code`),
  KEY `idx_students_user` (`user_id`),
  CONSTRAINT `fk_students_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `teachers` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `user_id` INT UNSIGNED NULL,
  `teacher_code` VARCHAR(32) NOT NULL,
  `full_name` VARCHAR(120) NOT NULL,
  `phone` VARCHAR(24) NOT NULL,
  `email` VARCHAR(160) NOT NULL,
  `specialization` VARCHAR(120) NOT NULL,
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_teachers_code` (`teacher_code`),
  KEY `idx_teachers_user` (`user_id`),
  CONSTRAINT `fk_teachers_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `courses` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `course_code` VARCHAR(32) NOT NULL,
  `language_group` VARCHAR(64) NOT NULL,
  `title` VARCHAR(180) NOT NULL,
  `summary` TEXT NOT NULL,
  `level_label` VARCHAR(64) NOT NULL,
  `duration_weeks` SMALLINT UNSIGNED NOT NULL DEFAULT 8,
  `sessions_count` SMALLINT UNSIGNED NOT NULL DEFAULT 24,
  `original_fee` INT UNSIGNED NOT NULL,
  `promo_fee` INT UNSIGNED NOT NULL,
  `discount_percent` TINYINT UNSIGNED NOT NULL DEFAULT 0,
  `enrollment_status` ENUM('open', 'upcoming', 'closed') NOT NULL DEFAULT 'open',
  `thumbnail_url` VARCHAR(255) NOT NULL,
  `is_featured` TINYINT(1) NOT NULL DEFAULT 0,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_courses_code` (`course_code`),
  KEY `idx_courses_group_featured` (`language_group`, `is_featured`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `classes` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `course_id` INT UNSIGNED NOT NULL,
  `teacher_id` INT UNSIGNED NULL,
  `class_code` VARCHAR(32) NOT NULL,
  `campus` VARCHAR(120) NOT NULL,
  `room` VARCHAR(64) NOT NULL,
  `start_date` DATE NOT NULL,
  `end_date` DATE NULL,
  `max_students` SMALLINT UNSIGNED NOT NULL DEFAULT 20,
  `status` ENUM('open', 'ongoing', 'completed', 'cancelled') NOT NULL DEFAULT 'open',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_classes_code` (`class_code`),
  KEY `idx_classes_course` (`course_id`),
  KEY `idx_classes_teacher` (`teacher_id`),
  CONSTRAINT `fk_classes_course` FOREIGN KEY (`course_id`) REFERENCES `courses` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_classes_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teachers` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `schedules` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `class_id` INT UNSIGNED NULL,
  `schedule_type` ENUM('class_session', 'exam') NOT NULL DEFAULT 'class_session',
  `schedule_code` VARCHAR(32) NOT NULL,
  `title` VARCHAR(180) NOT NULL,
  `event_date` DATE NOT NULL,
  `time_slot` VARCHAR(64) NOT NULL,
  `location` VARCHAR(160) NOT NULL,
  `registration_status` ENUM('open', 'closing_soon', 'closed') NOT NULL DEFAULT 'open',
  `checkin_open` TINYINT(1) NOT NULL DEFAULT 0,
  `summary` TEXT NOT NULL,
  `thumbnail_url` VARCHAR(255) NOT NULL DEFAULT '/images/hero-campus.jpg',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_schedules_code` (`schedule_code`),
  KEY `idx_schedules_type_date` (`schedule_type`, `event_date`),
  KEY `idx_schedules_class` (`class_id`),
  CONSTRAINT `fk_schedules_class` FOREIGN KEY (`class_id`) REFERENCES `classes` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `enrollments` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `student_id` INT UNSIGNED NOT NULL,
  `class_id` INT UNSIGNED NOT NULL,
  `enrolled_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `status` ENUM('pending', 'confirmed', 'transferred', 'reserved', 'cancelled') NOT NULL DEFAULT 'confirmed',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_enrollments_student_class` (`student_id`, `class_id`),
  CONSTRAINT `fk_enrollments_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_enrollments_class` FOREIGN KEY (`class_id`) REFERENCES `classes` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `tuition_invoices` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `enrollment_id` INT UNSIGNED NOT NULL,
  `invoice_code` VARCHAR(32) NOT NULL,
  `amount_due` INT UNSIGNED NOT NULL,
  `amount_paid` INT UNSIGNED NOT NULL DEFAULT 0,
  `payment_status` ENUM('unpaid', 'partial', 'paid', 'refunded') NOT NULL DEFAULT 'unpaid',
  `due_date` DATE NOT NULL,
  `paid_at` DATETIME NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_tuition_invoice_code` (`invoice_code`),
  KEY `idx_tuition_enrollment` (`enrollment_id`),
  CONSTRAINT `fk_tuition_enrollment` FOREIGN KEY (`enrollment_id`) REFERENCES `enrollments` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `refund_requests` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `invoice_id` INT UNSIGNED NOT NULL,
  `requested_by_user_id` INT UNSIGNED NOT NULL,
  `approved_by_user_id` INT UNSIGNED NULL,
  `amount` INT UNSIGNED NOT NULL,
  `reason` VARCHAR(255) NOT NULL,
  `status` ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `decided_at` DATETIME NULL,
  PRIMARY KEY (`id`),
  KEY `idx_refund_status` (`status`),
  CONSTRAINT `fk_refund_invoice` FOREIGN KEY (`invoice_id`) REFERENCES `tuition_invoices` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_refund_requester` FOREIGN KEY (`requested_by_user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_refund_approver` FOREIGN KEY (`approved_by_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `attendance` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `class_id` INT UNSIGNED NOT NULL,
  `schedule_id` INT UNSIGNED NULL,
  `student_id` INT UNSIGNED NOT NULL,
  `session_date` DATE NOT NULL,
  `status` ENUM('present', 'late', 'absent_excused', 'absent_unexcused') NOT NULL DEFAULT 'present',
  `marked_by_role` ENUM('admin', 'staff', 'teacher', 'student') NOT NULL DEFAULT 'teacher',
  `checked_in_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `note` VARCHAR(255) NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_attendance_session` (`class_id`, `student_id`, `session_date`),
  KEY `idx_attendance_schedule` (`schedule_id`),
  CONSTRAINT `fk_attendance_class` FOREIGN KEY (`class_id`) REFERENCES `classes` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_attendance_schedule` FOREIGN KEY (`schedule_id`) REFERENCES `schedules` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_attendance_student` FOREIGN KEY (`student_id`) REFERENCES `students` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `grades` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `enrollment_id` INT UNSIGNED NOT NULL,
  `midterm_score` DECIMAL(5,2) NULL,
  `final_score` DECIMAL(5,2) NULL,
  `overall_score` DECIMAL(5,2) NULL,
  `result_label` VARCHAR(32) NULL,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_grades_enrollment` (`enrollment_id`),
  CONSTRAINT `fk_grades_enrollment` FOREIGN KEY (`enrollment_id`) REFERENCES `enrollments` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `announcements` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `category` ENUM('hoc_vu', 'khai_giang', 'ky_thi', 'uu_dai') NOT NULL DEFAULT 'hoc_vu',
  `title` VARCHAR(200) NOT NULL,
  `slug` VARCHAR(200) NOT NULL,
  `excerpt` TEXT NOT NULL,
  `content` LONGTEXT NOT NULL,
  `thumbnail_url` VARCHAR(255) NOT NULL,
  `published_at` DATE NOT NULL,
  `is_featured` TINYINT(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_announcements_slug` (`slug`),
  KEY `idx_announcements_featured_date` (`is_featured`, `published_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `consultation_requests` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `full_name` VARCHAR(120) NOT NULL,
  `phone` VARCHAR(24) NOT NULL,
  `email` VARCHAR(160) NULL,
  `target_program` VARCHAR(120) NOT NULL,
  `note` TEXT NULL,
  `status` ENUM('new', 'contacted', 'scheduled', 'closed') NOT NULL DEFAULT 'new',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_consultation_status` (`status`, `created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `audit_logs` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `actor_user_id` INT UNSIGNED NOT NULL,
  `actor_name` VARCHAR(120) NOT NULL,
  `actor_role` ENUM('admin', 'staff', 'teacher', 'student') NOT NULL,
  `action` VARCHAR(80) NOT NULL,
  `target_table` VARCHAR(64) NOT NULL,
  `target_id` INT UNSIGNED NULL,
  `detail` VARCHAR(255) NOT NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_audit_created` (`created_at`),
  KEY `idx_audit_actor` (`actor_user_id`),
  CONSTRAINT `fk_audit_actor` FOREIGN KEY (`actor_user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
"""

_LEGACY_FIXTURE_SQL = """
INSERT INTO `users` (`id`, `email`, `password_hash`, `full_name`, `role`, `is_active`) VALUES
  (1, 'legacy-admin@qa.local', '$2b$10$dummyhash000000000000000000000000000000000000000000', 'Legacy Admin', 'admin', 1),
  (2, 'legacy-staff@qa.local', '$2b$10$dummyhash000000000000000000000000000000000000000000', 'Legacy Staff', 'staff', 1),
  (3, 'legacy-teacher@qa.local', '$2b$10$dummyhash000000000000000000000000000000000000000000', 'Legacy Teacher', 'teacher', 1),
  (4, 'legacy-student@qa.local', '$2b$10$dummyhash000000000000000000000000000000000000000000', 'Legacy Student', 'student', 1),
  (5, 'legacy-disabled@qa.local', '$2b$10$dummyhash000000000000000000000000000000000000000000', 'Legacy Disabled', 'student', 0);

INSERT INTO `teachers` (`id`, `user_id`, `teacher_code`, `full_name`, `phone`, `email`, `specialization`, `is_active`) VALUES
  (1, 3, 'GV-LEG-01', 'Legacy Teacher', '0901000003', 'legacy-teacher@qa.local', 'IELTS', 1);

INSERT INTO `students` (`id`, `user_id`, `student_code`, `full_name`, `phone`, `email`, `status`) VALUES
  (1, 4, 'HV-LEG-01', 'Legacy Student 1', '0902000004', 'legacy-student@qa.local', 'active'),
  (2, NULL, 'HV-LEG-02', 'Legacy Student 2', '0902000005', 'legacy-student2@qa.local', 'active');

INSERT INTO `courses` (`id`, `course_code`, `language_group`, `title`, `summary`, `level_label`, `original_fee`, `promo_fee`, `discount_percent`, `enrollment_status`, `thumbnail_url`) VALUES
  (1, 'CR-LEG-01', 'IELTS', 'IELTS Legacy Fixture', 'Legacy course fixture', '5.5', 4500000, 3510000, 22, 'open', '/images/course-ielts.jpg');

INSERT INTO `classes` (`id`, `course_id`, `teacher_id`, `class_code`, `campus`, `room`, `start_date`, `status`) VALUES
  (1, 1, 1, 'CL-LEG-01', 'CS1', 'P101', '2026-12-01', 'ongoing');

INSERT INTO `schedules` (`id`, `class_id`, `schedule_type`, `schedule_code`, `title`, `event_date`, `time_slot`, `location`, `registration_status`, `checkin_open`, `summary`) VALUES
  (1, 1, 'class_session', 'LH-LEG-01', 'Buoi hop le', '2026-12-18', '18:30 - 20:30', 'CS1 - P101', 'open', 0, 'Buoi hop le'),
  (2, 1, 'class_session', 'LH-LEG-02', 'Buoi co attendance lech ngay', '2026-12-19', '18:30 - 20:30', 'CS1 - P101', 'open', 0, 'Buoi co anomaly'),
  (3, NULL, 'exam', 'EX-LEG-01', 'Ky thi thu', '2026-12-20', '09:00 - 11:00', 'CS1 - Hoi truong', 'open', 0, 'Exam fixture');

INSERT INTO `enrollments` (`id`, `student_id`, `class_id`, `status`) VALUES
  (1, 1, 1, 'confirmed'),
  (2, 2, 1, 'confirmed');

INSERT INTO `tuition_invoices` (`id`, `enrollment_id`, `invoice_code`, `amount_due`, `amount_paid`, `payment_status`, `due_date`, `paid_at`) VALUES
  (1, 1, 'PT-LEG-001', 3510000, 3510000, 'refunded', '2026-12-15', '2026-12-15 09:00:00'),
  (2, 2, 'PT-LEG-002', 3510000, 3510000, 'paid', '2026-12-18', '2026-12-18 09:00:00');

INSERT INTO `refund_requests` (`id`, `invoice_id`, `requested_by_user_id`, `approved_by_user_id`, `amount`, `reason`, `status`, `decided_at`) VALUES
  (1, 1, 2, 1, 1000000, 'Legacy fixture missing payout voucher', 'approved', '2026-12-16 10:00:00');

INSERT INTO `attendance` (`id`, `class_id`, `schedule_id`, `student_id`, `session_date`, `status`, `marked_by_role`, `note`) VALUES
  (1, 1, 2, 1, '2026-12-15', 'present', 'teacher', 'Anomaly: session_date 2026-12-15 != schedule 2 event_date 2026-12-19'),
  (2, 1, 1, 1, '2026-12-18', 'late', 'teacher', 'Valid control row');

INSERT INTO `audit_logs` (`id`, `actor_user_id`, `actor_name`, `actor_role`, `action`, `target_table`, `target_id`, `detail`) VALUES
  (1, 1, 'Legacy Admin', 'admin', 'APPROVE_REFUND', 'refund_requests', 1, 'Legacy approve refund without disbursement voucher');
"""


def _execute_sql_statements(
    conn: pymysql.connections.Connection, sql_text: str
) -> None:
    cleaned = strip_sql_comments(sql_text)
    with conn.cursor() as cursor:
        for stmt in split_sql_statements(cleaned):
            cursor.execute(stmt)
    conn.commit()


def _run_diagnostic_sql_file(
    conn: pymysql.connections.Connection, file_path: Path
) -> list[list[dict[str, Any]]]:
    raw_sql = file_path.read_text(encoding="utf-8")
    cleaned = strip_sql_comments(raw_sql)
    results: list[list[dict[str, Any]]] = []
    with conn.cursor() as cursor:
        for stmt in split_sql_statements(cleaned):
            if stmt.upper().startswith("SELECT"):
                cursor.execute(stmt)
                results.append(list(cursor.fetchall()))
            else:
                cursor.execute(stmt)
    return results


def main() -> int:
    t = TestTracker()
    explicit_legacy_db = (os.getenv("IFBBPRO_LEGACY_QA_DB") or "").strip()
    is_ephemeral_db = explicit_legacy_db == ""
    legacy_db = (
        f"ifbbpro_legacy_{secrets.token_hex(4)}_qa"
        if is_ephemeral_db
        else explicit_legacy_db
    )
    allow_reset = os.getenv("IFBBPRO_ALLOW_RESET_QA_DB") == "1"
    assert_safe_qa_db_name(legacy_db)

    print(f"Running BUG-11 legacy migration QA suite on isolated DB '{legacy_db}'...")

    migrations = [
        _REPO_ROOT / "docs" / "database" / "migrations" / "20261217_auth03_register_security.sql",
        _REPO_ROOT / "docs" / "database" / "migrations" / "20261218_sprint0_schedules_attendance_profiles.sql",
        _REPO_ROOT / "docs" / "database" / "migrations" / "20261218_sprint0_tuition_partial_refund.sql",
    ]
    bug01_diag_file = _REPO_ROOT / "docs" / "database" / "migrations" / "20261218_bug01_attendance_remediation_check.sql"
    bug05_diag_file = _REPO_ROOT / "docs" / "database" / "migrations" / "20261218_bug05_tuition_reconciliation_check.sql"

    server_conn = connect_server_without_db()
    target_conn: pymysql.connections.Connection | None = None
    created_or_reset_by_us = False
    try:
        exists = database_exists(server_conn, legacy_db)
        if exists and (is_ephemeral_db or not allow_reset):
            print(
                f"REFUSED: legacy QA database '{legacy_db}' already exists. Set IFBBPRO_ALLOW_RESET_QA_DB=1 to reset an explicit DB or leave IFBBPRO_LEGACY_QA_DB unset for an ephemeral DB.",
                file=sys.stderr,
            )
            return 1

        with server_conn.cursor() as cursor:
            if exists and allow_reset:
                cursor.execute(f"DROP DATABASE IF EXISTS `{legacy_db}`")
            cursor.execute(
                f"CREATE DATABASE `{legacy_db}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        server_conn.commit()
        created_or_reset_by_us = True

        target_conn = connect_target_db(legacy_db)
        with target_conn.cursor() as cursor:
            cursor.execute("SELECT DATABASE() AS db_name")
            selected = str((cursor.fetchone() or {}).get("db_name") or "")
        t.assert_true(
            selected == legacy_db,
            f"Legacy QA connection targets '{legacy_db}' (got '{selected}')",
        )

        # 1. Load pre-Sprint-0 14-table schema & legacy fixture
        _execute_sql_statements(target_conn, _LEGACY_PRE_SPRINT0_DDL)
        _execute_sql_statements(target_conn, _LEGACY_FIXTURE_SQL)

        with target_conn.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) AS cnt FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = %s",
                (legacy_db,),
            )
            pre_tables = int((cursor.fetchone() or {}).get("cnt") or 0)
        t.assert_true(
            pre_tables == 14,
            f"Pre-migration fixture has exact 14 legacy tables (got {pre_tables})",
        )

        # 2. First pass of all 3 upgrade migrations
        for mig in migrations:
            execute_sql_file_on_db(target_conn, legacy_db, mig)

        with target_conn.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) AS cnt FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = %s",
                (legacy_db,),
            )
            post_tables_1 = int((cursor.fetchone() or {}).get("cnt") or 0)
        t.assert_true(
            post_tables_1 == 17,
            f"First migration run upgrades schema to 17 tables (got {post_tables_1})",
        )

        # Verify schema + preservation after pass 1
        with target_conn.cursor() as cursor:
            cursor.execute("SELECT id, account_status, session_version FROM users ORDER BY id ASC")
            user_rows = {int(r["id"]): r for r in cursor.fetchall()}
            t.assert_true(
                user_rows[1]["account_status"] == "active"
                and int(user_rows[1]["session_version"]) == 1
                and user_rows[5]["account_status"] == "disabled",
                "AUTH03/BUG-07 backfill maps active vs disabled account_status and initializes session_version=1",
            )

            cursor.execute("SELECT id, start_at, end_at, session_status FROM schedules ORDER BY id ASC")
            sch_rows = {int(r["id"]): r for r in cursor.fetchall()}
            t.assert_true(
                str(sch_rows[1]["start_at"]) == "2026-12-18 18:30:00"
                and str(sch_rows[1]["end_at"]) == "2026-12-18 20:30:00"
                and sch_rows[1]["session_status"] == "scheduled",
                "Sprint 0 backfill computes schedules.start_at/end_at accurately",
            )

            cursor.execute("SELECT id, session_date, status FROM attendance ORDER BY id ASC")
            att_rows = {int(r["id"]): r for r in cursor.fetchall()}
            t.assert_true(
                str(att_rows[1]["session_date"]) == "2026-12-15"
                and str(att_rows[2]["session_date"]) == "2026-12-18"
                and att_rows[2]["status"] == "late",
                "Migration preserves historical attendance dates without silent overwrite",
            )

            cursor.execute(
                "SELECT id, amount_paid, amount_refunded, payment_status FROM tuition_invoices ORDER BY id ASC"
            )
            inv_rows = {int(r["id"]): r for r in cursor.fetchall()}
            t.assert_true(
                int(inv_rows[1]["amount_refunded"]) == 1000000
                and inv_rows[1]["payment_status"] == "refunded"
                and int(inv_rows[2]["amount_refunded"]) == 0
                and inv_rows[2]["payment_status"] == "paid",
                "Tuition migration backfills approved amount_refunded while preserving existing payment_status and clean invoices",
            )

            cursor.execute("SELECT COUNT(*) AS cnt FROM tuition_payments")
            ledger_cnt_1 = int((cursor.fetchone() or {}).get("cnt") or 0)
            t.assert_true(
                ledger_cnt_1 == 0,
                f"Migration never fabricates missing tuition_payments ledger entries (cnt={ledger_cnt_1})",
            )

            cursor.execute(
                """
                SELECT CONSTRAINT_NAME, DELETE_RULE
                FROM INFORMATION_SCHEMA.REFERENTIAL_CONSTRAINTS
                WHERE CONSTRAINT_SCHEMA = %s
                  AND TABLE_NAME = 'refund_requests'
                  AND CONSTRAINT_NAME = 'fk_refund_invoice'
                """,
                (legacy_db,),
            )
            fk_row = cursor.fetchone() or {}
            t.assert_true(
                fk_row.get("DELETE_RULE") == "RESTRICT",
                "fk_refund_invoice is upgraded to ON DELETE RESTRICT",
            )

        # 3. Second pass of all 3 migrations (idempotency check)
        for mig in migrations:
            execute_sql_file_on_db(target_conn, legacy_db, mig)

        with target_conn.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS cnt FROM tuition_payments")
            ledger_cnt_2 = int((cursor.fetchone() or {}).get("cnt") or 0)
            cursor.execute("SELECT COUNT(*) AS cnt FROM audit_logs")
            audit_cnt_2 = int((cursor.fetchone() or {}).get("cnt") or 0)
            cursor.execute(
                "SELECT id, amount_paid, amount_refunded, payment_status FROM tuition_invoices ORDER BY id ASC"
            )
            inv_rows_2 = {int(r["id"]): r for r in cursor.fetchall()}
        t.assert_true(
            ledger_cnt_2 == 0
            and audit_cnt_2 == 1
            and inv_rows_2 == inv_rows,
            "Re-running all 3 migrations is 100% idempotent with zero ledger/audit duplication or status mutation",
        )

        # 4. Diagnostic SQL script checks (BUG-01 & BUG-05/BUG-11)
        bug01_results = _run_diagnostic_sql_file(target_conn, bug01_diag_file)
        t.assert_true(
            len(bug01_results) == 5
            and len(bug01_results[0]) == 0
            and len(bug01_results[1]) == 0
            and len(bug01_results[2]) == 1
            and int(bug01_results[2][0]["attendance_id"]) == 1
            and str(bug01_results[2][0]["att_session_date"]) == "2026-12-15"
            and str(bug01_results[2][0]["sch_event_date"]) == "2026-12-19"
            and len(bug01_results[3]) == 0
            and len(bug01_results[4]) == 0,
            "20261218_bug01_attendance_remediation_check.sql pinpoints exact date-mismatch row without false positives",
        )

        bug05_results = _run_diagnostic_sql_file(target_conn, bug05_diag_file)
        t.assert_true(
            len(bug05_results) == 6
            and len(bug05_results[0]) == 1
            and bug05_results[0][0]["invoice_code"] == "PT-LEG-001"
            and int(bug05_results[0][0]["unrefunded_paid_gap"]) == 2510000
            and len(bug05_results[1]) == 1
            and int(bug05_results[1][0]["refund_request_id"]) == 1
            and len(bug05_results[2]) == 1
            and bug05_results[2][0]["invoice_code"] == "PT-LEG-001"
            and int(bug05_results[2][0]["disbursed_ledger_sum"]) == 0
            and len(bug05_results[3]) == 2
            and len(bug05_results[4]) == 0
            and len(bug05_results[5]) == 0,
            "20261218_bug05_tuition_reconciliation_check.sql flags PT-LEG-001 unreconciled refund & missing disbursement ledger accurately",
        )

        # 5. Runtime tuition helper reconciliation check on upgraded legacy fixture
        with target_conn.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT
                  ti.id,
                  ti.enrollment_id,
                  ti.invoice_code,
                  ti.amount_due,
                  ti.amount_paid,
                  ti.amount_refunded,
                  ti.payment_status,
                  {INVOICE_AGGREGATE_COLUMNS_SQL}
                FROM tuition_invoices ti
                ORDER BY ti.id ASC
                """
            )
            agg_rows = cursor.fetchall()
            cursor.execute(
                """
                SELECT
                  rr.id, rr.invoice_id, rr.amount, rr.status, rr.disbursed_at,
                  tp.id AS payment_ledger_id,
                  tp.disbursement_status AS ledger_disbursement_status,
                  tp.reference_code AS payout_reference_code,
                  tp.transacted_at AS payout_transacted_at
                FROM refund_requests rr
                LEFT JOIN tuition_payments tp
                  ON tp.refund_request_id = rr.id AND tp.entry_type = 'refund'
                WHERE rr.id = 1
                """
            )
            leg_refund = dict(cursor.fetchone() or {})

        enriched_refund = enrich_refund_row(leg_refund)
        acct_1 = compute_invoice_accounting(agg_rows[0])
        acct_2 = compute_invoice_accounting(agg_rows[1])
        acct_partial_legacy = compute_invoice_accounting(
            {
                "amount_due": 3510000,
                "amount_paid": 3510000,
                "amount_refunded": 1000000,
                "payment_status": "partially_refunded",
                "approvedRefundAmount": 1000000,
                "disbursedRefundAmount": 0,
                "pendingPayoutAmount": 0,
                "unledgeredApprovedAmount": 1000000,
            }
        )
        t.assert_true(
            enriched_refund["payoutStatus"] == "legacy_unreconciled"
            and acct_1["legacyUnreconciledRefundAmount"] == 1000000
            and acct_1["hasLegacyUnreconciledRefund"] is True
            and acct_1["disbursedRefundAmount"] == 0
            and acct_1["pendingPayoutAmount"] == 0
            and acct_1["netPaid"] == 3510000
            and acct_1["refundableBalance"] == 0
            and acct_partial_legacy["legacyUnreconciledRefundAmount"] == 1000000
            and acct_partial_legacy["hasLegacyUnreconciledRefund"] is True
            and acct_partial_legacy["netPaid"] == 3510000
            and acct_partial_legacy["refundableBalance"] == 0
            and acct_2["netPaid"] == 3510000
            and acct_2["refundableBalance"] == 3510000,
            "Runtime accounting treats missing legacy voucher as legacy_unreconciled, preserves Thực thu until verified, and blocks new approvals",
        )

        # AUTH05 migration idempotency check (run twice on DB with legacy consultation_requests rows)
        auth05_mig = (
            _REPO_ROOT
            / "docs"
            / "database"
            / "migrations"
            / "20261219_auth05_profiles_and_registrations.sql"
        )
        with target_conn.cursor() as cursor:
            cursor.execute(
                """INSERT INTO consultation_requests
                   (full_name, phone, email, target_program, note, status)
                   VALUES ('Legacy Consult', '0909000111', 'legacy@test.local', 'IELTS', 'Old row', 'new')"""
            )
        execute_sql_file_on_db(target_conn, legacy_db, auth05_mig)
        execute_sql_file_on_db(target_conn, legacy_db, auth05_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) AS cnt FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = %s",
                (legacy_db,),
            )
            auth05_table_cnt = int((cursor.fetchone() or {}).get("cnt") or 0)
            cursor.execute(
                """SELECT full_name, student_id, exam_schedule_id
                   FROM consultation_requests WHERE email = 'legacy@test.local' LIMIT 1"""
            )
            old_consult = cursor.fetchone() or {}
            cursor.execute(
                """SELECT COUNT(*) AS cnt FROM INFORMATION_SCHEMA.STATISTICS
                   WHERE TABLE_SCHEMA = %s
                     AND TABLE_NAME = 'consultation_requests'
                     AND INDEX_NAME = 'uq_consultation_student_exam'""",
                (legacy_db,),
            )
            uq_exists = int((cursor.fetchone() or {}).get("cnt") or 0)
        t.assert_true(
            auth05_table_cnt == 17
            and old_consult.get("full_name") == "Legacy Consult"
            and old_consult.get("student_id") is None
            and old_consult.get("exam_schedule_id") is None
            and uq_exists > 0,
            "AUTH05 migration runs twice idempotently, keeps 17 tables, preserves legacy consultations, and adds uq_consultation_student_exam",
        )

        facilities_mig = auth05_mig.with_name("20261219_lh01_rooms.sql")
        execute_sql_file_on_db(target_conn, legacy_db, facilities_mig)
        with target_conn.cursor() as cursor:
            cursor.execute("INSERT INTO campuses (campus_code, name) VALUES ('CS1', 'Test')")
            cursor.execute(
                "INSERT INTO rooms (campus_id, room_code, capacity) VALUES (%s, 'P101', 18)",
                (cursor.lastrowid,),
            )
        execute_sql_file_on_db(target_conn, legacy_db, facilities_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """SELECT c.room, c.room_id, s.location, s.room_id AS session_room_id
                   FROM classes c JOIN schedules s ON s.class_id = c.id WHERE s.id = 1"""
            )
            original = cursor.fetchone()
            cursor.execute("SELECT COUNT(*) AS cnt FROM rooms WHERE room_code = 'P101'")
            retained = cursor.fetchone()["cnt"]
            cursor.execute(
                """SELECT COUNT(*) AS cnt FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
                   WHERE TABLE_SCHEMA = %s AND REFERENCED_TABLE_NAME = 'rooms'
                     AND TABLE_NAME IN ('classes', 'schedules', 'room_closures')""",
                (legacy_db,),
            )
            room_fks = cursor.fetchone()["cnt"]
        t.assert_true(
            retained == 1 and room_fks == 3
            and original == {"room": "P101", "room_id": None, "location": "CS1 - P101", "session_room_id": None},
            "LH01 rerun preserves facilities and legacy locations without assuming room identity",
        )

        calendar_mig = facilities_mig.with_name("20261219_lh02_calendar.sql")
        execute_sql_file_on_db(target_conn, legacy_db, calendar_mig)
        with target_conn.cursor() as cursor:
            cursor.execute("SELECT study_days FROM campuses WHERE campus_code='CS1'")
            default_days = cursor.fetchone()["study_days"]
            cursor.execute("UPDATE campuses SET study_days=31 WHERE campus_code='CS1'")
            cursor.execute(
                """INSERT INTO time_slots (campus_id, slot_code, start_time, end_time)
                   SELECT id, 'EVENING', '18:30', '20:30' FROM campuses WHERE campus_code='CS1'"""
            )
            cursor.execute("INSERT INTO holidays (holiday_date, title) VALUES ('2030-01-01','Test')")
        execute_sql_file_on_db(target_conn, legacy_db, calendar_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """SELECT c.study_days, h.campus_scope, s.time_slot, s.time_slot_id
                   FROM campuses c JOIN time_slots t ON t.campus_id = c.id
                   CROSS JOIN holidays h CROSS JOIN schedules s
                   WHERE c.campus_code='CS1' AND t.slot_code='EVENING' AND s.id=1"""
            )
            after_rerun = cursor.fetchone()
        t.assert_true(
            default_days == 127 and after_rerun == {
                "study_days": 31, "campus_scope": 0, "time_slot": "18:30 - 20:30", "time_slot_id": None
            },
            "LH02 rerun preserves edited calendar, global holiday, and original session times",
        )

        conflicts_mig = calendar_mig.with_name("20261220_lh04_conflicts.sql")
        execute_sql_file_on_db(target_conn, legacy_db, conflicts_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """SELECT t.max_daily_minutes, t.max_weekly_minutes, c.required_equipment,
                          a.travel_minutes FROM teachers t CROSS JOIN courses c CROSS JOIN campuses a
                   WHERE t.id=1 AND c.id=1 AND a.campus_code='CS1'"""
            )
            defaults = cursor.fetchone()
            cursor.execute("UPDATE teachers SET max_daily_minutes=360, max_weekly_minutes=1200 WHERE id=1")
            cursor.execute("UPDATE courses SET required_equipment='TV' WHERE id=1")
            cursor.execute("UPDATE campuses SET travel_minutes=30 WHERE campus_code='CS1'")
            cursor.execute("INSERT INTO teacher_qualifications (teacher_id, course_id) VALUES (1,1)")
            cursor.execute(
                """INSERT INTO teacher_availability (teacher_id,day_of_week,start_time,end_time,availability_type)
                   VALUES (1,3,'09:15','10:30','unavailable')"""
            )
        execute_sql_file_on_db(target_conn, legacy_db, conflicts_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """SELECT COUNT(*) AS retained FROM teacher_qualifications q
                   JOIN teachers t ON t.id=q.teacher_id JOIN courses c ON c.id=q.course_id
                   JOIN teacher_availability v ON v.teacher_id=t.id CROSS JOIN campuses a
                   WHERE t.id=1 AND c.id=1 AND a.campus_code='CS1' AND a.travel_minutes=30
                     AND c.required_equipment='TV' AND t.max_daily_minutes=360 AND t.max_weekly_minutes=1200
                     AND v.day_of_week=3 AND v.availability_type='unavailable'"""
            )
            retained = cursor.fetchone()["retained"]
        t.assert_true(
            defaults == {"max_daily_minutes": None, "max_weekly_minutes": None,
                         "required_equipment": "", "travel_minutes": 0} and retained == 1,
            "LH04 preserves legacy defaults and existing rules when rerun",
        )

        adjustments_mig = conflicts_mig.with_name("20261220_lh05_session_adjustments.sql")
        execute_sql_file_on_db(target_conn, legacy_db, adjustments_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """INSERT INTO session_assignments
                   (schedule_id, teacher_id, assignment_role, status, reason)
                   VALUES (1, 1, 'substitute', 'replaced', 'Legacy pass 1'),
                          (1, 1, 'primary', 'active', 'Legacy active')"""
            )
        execute_sql_file_on_db(target_conn, legacy_db, adjustments_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) AS cnt FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = %s",
                (legacy_db,),
            )
            lh05_table_cnt = int((cursor.fetchone() or {}).get("cnt") or 0)
            cursor.execute(
                """SELECT COUNT(*) AS cnt FROM INFORMATION_SCHEMA.STATISTICS
                   WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'schedules'
                     AND INDEX_NAME = 'uq_schedules_makeup_parent' AND NON_UNIQUE = 0""",
                (legacy_db,),
            )
            makeup_uq = int((cursor.fetchone() or {}).get("cnt") or 0)
            cursor.execute("SELECT COUNT(*) AS cnt FROM session_assignments WHERE schedule_id = 1")
            sa_cnt = int((cursor.fetchone() or {}).get("cnt") or 0)
            cursor.execute("SELECT session_status, makeup_for_schedule_id FROM schedules WHERE id = 1")
            sch1 = cursor.fetchone() or {}
        t.assert_true(
            lh05_table_cnt == 25
            and makeup_uq == 1
            and sa_cnt == 2
            and sch1 == {"session_status": "scheduled", "makeup_for_schedule_id": None},
            "LH05 migration runs twice idempotently, reaches 25 tables, adds uq_schedules_makeup_parent, and preserves assignments and schedules",
        )

        versions_mig = adjustments_mig.with_name("20261221_lh07_schedule_versions.sql")
        execute_sql_file_on_db(target_conn, legacy_db, versions_mig)
        with target_conn.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM schedules")
            published = cursor.fetchone()["n"]
            cursor.execute(
                """INSERT INTO schedule_versions
                   (class_id, version_no, status, snapshot, actor_user_id, actor_name, reason)
                   SELECT c.id, 1, 'draft', '{}', u.id, u.full_name, 'QA'
                   FROM classes c CROSS JOIN users u LIMIT 1"""
            )
        execute_sql_file_on_db(target_conn, legacy_db, versions_mig)
        with target_conn.cursor() as cursor:
            cursor.execute("""SELECT (SELECT COUNT(*) FROM schedule_versions) AS versions,
                                     (SELECT COUNT(*) FROM schedules) AS sessions,
                                     (SELECT COUNT(*) FROM information_schema.tables
                                      WHERE table_schema=DATABASE()) AS tables_count""")
            t.assert_true(
                cursor.fetchone() == {"versions": 1, "sessions": published, "tables_count": 26},
                "LH07 rerun keeps both existing published lessons and the new version",
            )

        step02_mig = versions_mig.with_name("20261223_step02_foundation_py.sql")
        execute_sql_file_on_db(target_conn, legacy_db, step02_mig)
        execute_sql_file_on_db(target_conn, legacy_db, step02_mig)

        kq02_mig = versions_mig.with_name("20261223_kq02_session_logs.sql")
        execute_sql_file_on_db(target_conn, legacy_db, kq02_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """INSERT INTO session_logs
                   (schedule_id, teacher_id, lesson_topic, lesson_summary, edit_deadline_at)
                   SELECT s.id, 1, 'Legacy KQ02 Topic', 'Summary', '2030-01-01 23:59:59'
                   FROM schedules s LIMIT 1"""
            )
        execute_sql_file_on_db(target_conn, legacy_db, kq02_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """SELECT (SELECT COUNT(*) FROM session_logs) AS logs_cnt,
                          (SELECT session_log_edit_hours FROM courses ORDER BY id LIMIT 1) AS edit_hours,
                          (SELECT COUNT(*) FROM information_schema.tables
                           WHERE table_schema=DATABASE()) AS tables_count"""
            )
            t.assert_true(
                cursor.fetchone() == {"logs_cnt": 1, "edit_hours": 48, "tables_count": 27},
                "Step02 + KQ02 migrations run twice idempotently, reach 27 tables, default 48h, and preserve session_logs",
            )

        lh09_mig = versions_mig.with_name("20261223_lh09_teacher_leaves.sql")
        execute_sql_file_on_db(target_conn, legacy_db, lh09_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """INSERT INTO teacher_leave_requests
                   (teacher_id, leave_type, start_at, end_at, reason, status)
                   VALUES (1, 'personal', '2030-05-01 08:00:00', '2030-05-02 20:00:00', 'Legacy LH09 check', 'pending')"""
            )
        execute_sql_file_on_db(target_conn, legacy_db, lh09_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """SELECT (SELECT COUNT(*) FROM teacher_leave_requests) AS leaves_cnt,
                          (SELECT COUNT(*) FROM information_schema.tables
                           WHERE table_schema=DATABASE()) AS tables_count"""
            )
            t.assert_true(
                cursor.fetchone() == {"leaves_cnt": 1, "tables_count": 28},
                "LH09 migration runs twice idempotently, reaches 28 tables, and preserves teacher_leave_requests",
            )

        lh10_mig = versions_mig.with_name("20261223_lh10_teacher_timesheets.sql")
        execute_sql_file_on_db(target_conn, legacy_db, lh10_mig)
        admin01_mig = versions_mig.with_name("20261224_admin01_job_applications.sql")
        execute_sql_file_on_db(target_conn, legacy_db, admin01_mig)
        lh12_mig = versions_mig.with_name("20261223_lh12_teacher_timesheets.sql")
        execute_sql_file_on_db(target_conn, legacy_db, lh12_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """INSERT INTO teacher_timesheets
                   (schedule_id, teacher_id, assignment_role, check_in_at, check_out_at, scheduled_minutes, taught_minutes, status)
                   SELECT s.id, 1, 'primary', '2030-05-01 18:00:00', '2030-05-01 19:30:00', 90, 90, 'submitted'
                   FROM schedules s LIMIT 1"""
            )
        execute_sql_file_on_db(target_conn, legacy_db, lh10_mig)
        execute_sql_file_on_db(target_conn, legacy_db, admin01_mig)
        execute_sql_file_on_db(target_conn, legacy_db, lh12_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """SELECT (SELECT COUNT(*) FROM teacher_timesheets) AS ts_cnt,
                          (SELECT COUNT(*) FROM information_schema.tables
                           WHERE table_schema=DATABASE()) AS tables_count"""
            )
            t.assert_true(
                cursor.fetchone() == {"ts_cnt": 1, "tables_count": 30},
                "LH10 + ADMIN01 + LH12 migrations run twice idempotently, reach 30 tables, and preserve teacher_timesheets",
            )

        ts01_mig = versions_mig.with_name("20261224_ts01_placement_tests.sql")
        execute_sql_file_on_db(target_conn, legacy_db, ts01_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """INSERT INTO placement_tests
                   (student_id, language_group, test_date, listening_score, reading_score, overall_score, recommended_level)
                   SELECT s.id, 'IELTS', '2026-12-24', 6.5, 7.0, 6.75, 'Trung cấp (B1-B2)'
                   FROM students s LIMIT 1"""
            )
        execute_sql_file_on_db(target_conn, legacy_db, ts01_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """SELECT (SELECT COUNT(*) FROM placement_tests) AS pt_cnt,
                          (SELECT COUNT(*) FROM information_schema.tables
                           WHERE table_schema=DATABASE()) AS tables_count"""
            )
            t.assert_true(
                cursor.fetchone() == {"pt_cnt": 1, "tables_count": 31},
                "TS01 migration runs twice idempotently, reaches 31 tables, and preserves placement_tests",
            )

        ts03_mig = versions_mig.with_name("20261224_ts03_waitlist_entries.sql")
        execute_sql_file_on_db(target_conn, legacy_db, ts03_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """INSERT INTO waitlist_entries
                   (student_id, course_id, preferred_shift, preferred_days, status, notes)
                   SELECT s.id, c.id, 'evening', 'T2-T4-T6', 'waiting', 'Legacy TS03 check'
                   FROM students s CROSS JOIN courses c LIMIT 1"""
            )
        execute_sql_file_on_db(target_conn, legacy_db, ts03_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """SELECT (SELECT COUNT(*) FROM waitlist_entries) AS wl_cnt,
                          (SELECT COUNT(*) FROM information_schema.tables
                           WHERE table_schema=DATABASE()) AS tables_count"""
            )
            t.assert_true(
                cursor.fetchone() == {"wl_cnt": 1, "tables_count": 32},
                "TS03 migration runs twice idempotently, reaches 32 tables, and preserves waitlist_entries",
            )

        ts05_mig = versions_mig.with_name("20261225_ts05_class_transfers.sql")
        execute_sql_file_on_db(target_conn, legacy_db, ts05_mig)
        execute_sql_file_on_db(target_conn, legacy_db, ts05_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """SELECT (SELECT COUNT(*) FROM information_schema.tables
                           WHERE table_schema=DATABASE() AND table_name='class_transfers') AS has_ct,
                          (SELECT COUNT(*) FROM information_schema.tables
                           WHERE table_schema=DATABASE()) AS tables_count"""
            )
            t.assert_true(
                cursor.fetchone() == {"has_ct": 1, "tables_count": 33},
                "TS05 migration runs twice idempotently and reaches 33 tables",
            )

        ts07_mig = versions_mig.with_name("20261225_ts07_enrollment_reserves.sql")
        execute_sql_file_on_db(target_conn, legacy_db, ts07_mig)
        execute_sql_file_on_db(target_conn, legacy_db, ts07_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """SELECT (SELECT COUNT(*) FROM information_schema.tables
                           WHERE table_schema=DATABASE() AND table_name='enrollment_reserves') AS has_res,
                          (SELECT COUNT(*) FROM information_schema.tables
                           WHERE table_schema=DATABASE()) AS tables_count"""
            )
            t.assert_true(
                cursor.fetchone() == {"has_res": 1, "tables_count": 34},
                "TS07 migration runs twice idempotently and reaches 34 tables",
            )

        cc01_mig = versions_mig.with_name("20261225_cc01_certificates.sql")
        execute_sql_file_on_db(target_conn, legacy_db, cc01_mig)
        execute_sql_file_on_db(target_conn, legacy_db, cc01_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """SELECT (SELECT COUNT(*) FROM information_schema.tables
                           WHERE table_schema=DATABASE() AND table_name='certificates') AS has_cert,
                          (SELECT COUNT(*) FROM information_schema.tables
                           WHERE table_schema=DATABASE()) AS tables_count"""
            )
            t.assert_true(
                cursor.fetchone() == {"has_cert": 1, "tables_count": 35},
                "CC01 migration runs twice idempotently and reaches 35 tables",
            )

        lh13_mig = versions_mig.with_name("20261225_lh13_schedule_generation_jobs.sql")
        execute_sql_file_on_db(target_conn, legacy_db, lh13_mig)
        execute_sql_file_on_db(target_conn, legacy_db, lh13_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """SELECT (SELECT COUNT(*) FROM information_schema.tables
                           WHERE table_schema=DATABASE() AND table_name='schedule_generation_jobs') AS has_sgj,
                          (SELECT COUNT(*) FROM information_schema.tables
                           WHERE table_schema=DATABASE()) AS tables_count"""
            )
            t.assert_true(
                cursor.fetchone() == {"has_sgj": 1, "tables_count": 36},
                "LH13 migration runs twice idempotently and reaches 36 tables",
            )

        lh14_mig = versions_mig.with_name("20261225_lh14_ai_coordinator_proposals.sql")
        execute_sql_file_on_db(target_conn, legacy_db, lh14_mig)
        execute_sql_file_on_db(target_conn, legacy_db, lh14_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """SELECT (SELECT COUNT(*) FROM information_schema.tables
                           WHERE table_schema=DATABASE() AND table_name='ai_coordinator_proposals') AS has_ai,
                          (SELECT COUNT(*) FROM information_schema.tables
                           WHERE table_schema=DATABASE()) AS tables_count"""
            )
            t.assert_true(
                cursor.fetchone() == {"has_ai": 1, "tables_count": 37},
                "LH14 migration runs twice idempotently and reaches 37 tables",
            )

        lh08_mig = versions_mig.with_name("20261228_lh08_schedule_notifications.sql")
        sorted_mig_names = [p.name for p in sorted(versions_mig.parent.glob("*.sql"))]
        date_prefixes = [name.split("_", 1)[0] for name in sorted_mig_names]
        t.assert_true(
            lh08_mig.is_file()
            and date_prefixes == sorted(date_prefixes)
            and sorted_mig_names.index(lh13_mig.name)
            < sorted_mig_names.index(lh14_mig.name)
            < sorted_mig_names.index(lh08_mig.name),
            "Migration filenames are chronologically ordered and LH08 sorts strictly after LH13 & LH14",
        )
        if lh08_mig.is_file():
            execute_sql_file_on_db(target_conn, legacy_db, lh08_mig)
            execute_sql_file_on_db(target_conn, legacy_db, lh08_mig)
        with target_conn.cursor() as cursor:
            cursor.execute(
                """SELECT (SELECT COUNT(*) FROM information_schema.tables
                           WHERE table_schema=DATABASE() AND table_name='schedule_notifications') AS has_sn,
                          (SELECT COUNT(*) FROM information_schema.tables
                           WHERE table_schema=DATABASE()) AS tables_count"""
            )
            t.assert_true(
                cursor.fetchone() == {"has_sn": 1, "tables_count": 38},
                "LH08 migration runs twice idempotently after LH14 and reaches 38 tables",
            )

        hp02_mig = versions_mig.with_name("20261229_hp02_tuition_discounts.sql")
        invoice_snapshot = "SELECT id, amount_due, amount_paid, amount_refunded, payment_status FROM tuition_invoices ORDER BY id"
        with target_conn.cursor() as cursor:
            cursor.execute(invoice_snapshot)
            before_hp02 = cursor.fetchall()
        for _ in range(2):
            execute_sql_file_on_db(target_conn, legacy_db, hp02_mig)
            with target_conn.cursor() as cursor:
                cursor.execute(
                    """SELECT (SELECT COUNT(*) FROM tuition_discounts) AS discount_count,
                              (SELECT COUNT(*) FROM information_schema.tables
                               WHERE table_schema=DATABASE()) AS tables_count"""
                )
                t.assert_true(
                    cursor.fetchone() == {"discount_count": 0, "tables_count": 39},
                    "HP02 reaches 39 tables without inventing historical discounts",
                )
                cursor.execute(invoice_snapshot)
                t.assert_true(cursor.fetchall() == before_hp02, "HP02 preserves existing invoices")

        hp04_mig = versions_mig.with_name("20261230_hp04_tuition_payment_voids.sql")
        for _ in range(2):
            execute_sql_file_on_db(target_conn, legacy_db, hp04_mig)
            with target_conn.cursor() as cursor:
                cursor.execute(invoice_snapshot)
                t.assert_true(cursor.fetchall() == before_hp02, "HP04 preserves legacy balances")
                cursor.execute("SELECT COUNT(*) AS n FROM tuition_payment_voids")
                t.assert_true(cursor.fetchone()["n"] == 0, "HP04 never voids legacy payments")

        with target_conn.cursor() as cursor:
            cursor.execute("SHOW TABLES")
            upgraded_tables = {
                str(next(iter(row.values()))) for row in (cursor.fetchall() or [])
            }

        fresh_check_db = f"ifbbpro_fresh_cmp_{secrets.token_hex(4)}_qa"
        assert_safe_qa_db_name(fresh_check_db)
        with server_conn.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE `{fresh_check_db}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        fresh_conn = None
        try:
            fresh_conn = connect_target_db(fresh_check_db)
            execute_sql_file_on_db(
                fresh_conn,
                fresh_check_db,
                _REPO_ROOT / "docs" / "database" / "schema.sql",
            )
            with fresh_conn.cursor() as cursor:
                cursor.execute("SHOW TABLES")
                fresh_tables = {
                    str(next(iter(row.values()))) for row in (cursor.fetchall() or [])
                }
            t.assert_true(
                len(fresh_tables) == 40 and fresh_tables == upgraded_tables,
                "Fresh schema.sql (40 tables) matches upgraded legacy DB table set identically",
            )
        finally:
            if fresh_conn is not None:
                fresh_conn.close()
            with server_conn.cursor() as cursor:
                cursor.execute(f"DROP DATABASE IF EXISTS `{fresh_check_db}`")
            server_conn.commit()
    finally:
        if target_conn is not None:
            target_conn.close()
        if created_or_reset_by_us:
            with server_conn.cursor() as cursor:
                cursor.execute(f"DROP DATABASE IF EXISTS `{legacy_db}`")
            server_conn.commit()
        server_conn.close()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if t.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
