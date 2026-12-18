-- ============================================================================
-- Diagnostic Pre-Check (Read-only): BUG-01 / BUG-04 / BUG-07
-- File: docs/database/migrations/20261218_bug01_attendance_remediation_check.sql
--
-- HUONG DAN SU DUNG:
--   Chay tren dung database muc tieu (khong co USE cung):
--     mysql -u root --default-character-set=utf8mb4 ifbbpro_center_qa < docs/database/migrations/20261218_bug01_attendance_remediation_check.sql
--
-- NGUYEN TAC AN TOAN (BUG-01):
--   1. Script nay CHI DOC DU LIEU de lap danh sach doi soat, TUYET DOI KHONG tu dong
--      ghi de hay xoa lich su diem danh cu khi chua xac minh duoc nguon nghiep vu.
--   2. Neu phat hien ban ghi lech ngay giua attendance.session_date va schedules.event_date
--      (vi du du lieu seed cu id=1, id=2 o local dev), nguoi phu trach can doi chieu
--      so dau bai / GV truoc khi viet cau UPDATE/remediation co dieu kien.
-- ============================================================================

SET NAMES utf8mb4;

-- 1. Ban ghi attendance bi thieu schedule_id (se chan migration BUG-04)
SELECT
  a.id,
  a.class_id,
  a.student_id,
  a.session_date,
  a.status,
  a.marked_by_role,
  a.checked_in_at,
  a.note
FROM `attendance` a
WHERE a.`schedule_id` IS NULL
ORDER BY a.`id` ASC;

-- 2. Cap (schedule_id, student_id) bi trung trong attendance (se chan UNIQUE BUG-04)
SELECT
  a.`schedule_id`,
  a.`student_id`,
  COUNT(*) AS `duplicate_count`,
  GROUP_CONCAT(a.`id` ORDER BY a.`id` ASC) AS `attendance_ids`
FROM `attendance` a
WHERE a.`schedule_id` IS NOT NULL
GROUP BY a.`schedule_id`, a.`student_id`
HAVING COUNT(*) > 1;

-- 3. Ban ghi attendance lech ngay hoac lech lop so voi schedules (BUG-01)
SELECT
  a.`id` AS `attendance_id`,
  a.`class_id` AS `att_class_id`,
  s.`class_id` AS `sch_class_id`,
  a.`schedule_id`,
  a.`student_id`,
  a.`session_date` AS `att_session_date`,
  s.`event_date` AS `sch_event_date`,
  s.`schedule_code`,
  a.`status`,
  a.`marked_by_role`,
  a.`note`
FROM `attendance` a
JOIN `schedules` s ON s.`id` = a.`schedule_id`
WHERE a.`session_date` <> s.`event_date`
   OR s.`class_id` IS NULL
   OR a.`class_id` <> s.`class_id`
ORDER BY a.`id` ASC;

-- 4. Kiem tra teachers.user_id bi trung (se chan UNIQUE uq_teachers_user BUG-07)
SELECT
  t.`user_id`,
  COUNT(*) AS `duplicate_count`,
  GROUP_CONCAT(t.`id` ORDER BY t.`id` ASC) AS `teacher_ids`
FROM `teachers` t
WHERE t.`user_id` IS NOT NULL
GROUP BY t.`user_id`
HAVING COUNT(*) > 1;

-- 5. Kiem tra schedules co time_slot khong dung dinh dang HH:MM - HH:MM (hoac end <= start)
SELECT
  s.`id`,
  s.`schedule_code`,
  s.`schedule_type`,
  s.`event_date`,
  s.`time_slot`
FROM `schedules` s
WHERE s.`time_slot` NOT REGEXP '^([01][0-9]|2[0-3]):[0-5][0-9][[:space:]]*-[[:space:]]*([01][0-9]|2[0-3]):[0-5][0-9]$'
   OR STR_TO_DATE(CONCAT(s.`event_date`, ' ', TRIM(SUBSTRING_INDEX(s.`time_slot`, '-', -1)), ':00'), '%Y-%m-%d %H:%i:%s')
      <= STR_TO_DATE(CONCAT(s.`event_date`, ' ', TRIM(SUBSTRING_INDEX(s.`time_slot`, '-', 1)), ':00'), '%Y-%m-%d %H:%i:%s')
ORDER BY s.`id` ASC;

/*
-- MAU REMEDIATION CO KIEM SOAT (CHI CHAY SAU KHI NGUOI PHU TRACH XAC MINH TUNG ID):
-- Vi du: Neu xac nhan 2 dong seed cu attendance id IN (1, 2) bi sai schedule_id do dev seed cu:
-- UPDATE `attendance` a
-- JOIN `schedules` s ON s.`id` = a.`schedule_id`
-- SET a.`session_date` = s.`event_date`
-- WHERE a.`id` IN (1, 2) AND a.`session_date` <> s.`event_date`;
*/
