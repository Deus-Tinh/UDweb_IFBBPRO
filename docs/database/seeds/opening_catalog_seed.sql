-- ============================================================================
-- TK03: Danh muc dau ky chuan hoa (Idempotent — an toan chay lai nhieu lan)
-- File: docs/database/seeds/opening_catalog_seed.sql
-- Pham vi: Co so, Phong hoc, Khung gio chuan, Ngay le quoc gia, Danh muc khoa hoc.
-- KHONG chua mat khau tai khoan hay du lieu giao dich gia; KHONG chua lenh USE.
-- ============================================================================

SET NAMES utf8mb4;

-- 1. Co so dao tao (Campuses)
INSERT IGNORE INTO `campuses` (`campus_code`, `name`, `study_days`, `travel_minutes`, `is_active`) VALUES
  ('CS1', 'Cơ sở 1 - 128 Nguyễn Văn Cừ', 127, 20, 1),
  ('CS2', 'Cơ sở 2 - 45 Điện Biên Phủ', 127, 20, 1);

-- 2. Phong hoc chuan theo tung co so (Rooms)
INSERT IGNORE INTO `rooms` (`campus_id`, `room_code`, `capacity`, `equipment`, `is_active`)
SELECT id, 'P.201', 16, 'projector, audio, whiteboard', 1 FROM `campuses` WHERE `campus_code` = 'CS1'
UNION ALL
SELECT id, 'P.204', 18, 'projector, audio, whiteboard', 1 FROM `campuses` WHERE `campus_code` = 'CS1'
UNION ALL
SELECT id, 'P.302', 20, 'projector, audio, whiteboard', 1 FROM `campuses` WHERE `campus_code` = 'CS1'
UNION ALL
SELECT id, 'LAB-01', 24, 'computer_lab, projector, audio', 1 FROM `campuses` WHERE `campus_code` = 'CS1'
UNION ALL
SELECT id, 'B.101', 16, 'projector, audio, whiteboard', 1 FROM `campuses` WHERE `campus_code` = 'CS2'
UNION ALL
SELECT id, 'B.202', 20, 'projector, audio, whiteboard', 1 FROM `campuses` WHERE `campus_code` = 'CS2';

-- 3. Khung gio chuan (Time Slots)
INSERT IGNORE INTO `time_slots` (`campus_id`, `slot_code`, `start_time`, `end_time`, `is_active`)
SELECT id, 'CA-SANG', '08:00:00', '10:00:00', 1 FROM `campuses` WHERE `campus_code` = 'CS1'
UNION ALL
SELECT id, 'CA-CHIEU', '14:00:00', '16:00:00', 1 FROM `campuses` WHERE `campus_code` = 'CS1'
UNION ALL
SELECT id, 'CA-TOI-1', '18:30:00', '20:30:00', 1 FROM `campuses` WHERE `campus_code` = 'CS1'
UNION ALL
SELECT id, 'CA-TOI-2', '19:00:00', '21:00:00', 1 FROM `campuses` WHERE `campus_code` = 'CS1'
UNION ALL
SELECT id, 'CS2-SANG', '08:30:00', '10:30:00', 1 FROM `campuses` WHERE `campus_code` = 'CS2'
UNION ALL
SELECT id, 'CS2-TOI', '18:30:00', '20:30:00', 1 FROM `campuses` WHERE `campus_code` = 'CS2';

-- 4. Ngay le quoc gia mac dinh toan trung tam (Global Holidays)
INSERT IGNORE INTO `holidays` (`campus_id`, `holiday_date`, `title`) VALUES
  (NULL, '2027-01-01', 'Tết Dương lịch 2027'),
  (NULL, '2027-04-30', 'Ngày Giải phóng miền Nam 30/04'),
  (NULL, '2027-05-01', 'Ngày Quốc tế Lao động 01/05'),
  (NULL, '2027-09-02', 'Ngày Quốc khánh 02/09');

-- 5. Danh muc khoa hoc chuan dau ky (Courses)
INSERT IGNORE INTO `courses`
  (`course_code`, `language_group`, `title`, `summary`, `level_label`, `duration_weeks`, `sessions_count`, `original_fee`, `promo_fee`, `discount_percent`, `enrollment_status`, `thumbnail_url`, `is_featured`)
VALUES
  ('IFB-IEL-65', 'IELTS', 'IELTS Academic 5.5 -> 6.5+', 'Luyện chuyên sâu 4 kỹ năng với bộ đề cập nhật, chấm chữa Writing 1-1 và thi thử phòng máy hằng tuần.', 'Trung cấp', 10, 30, 5800000, 4060000, 30, 'open', '/images/course-academic.jpg', 1),
  ('IFB-TOE-70', 'TOEIC', 'TOEIC 4 Kỹ Năng Mục Tiêu 700+', 'Củng cố ngữ pháp trọng tâm, phản xạ nghe hiểu Part 1-4 và luyện Speaking/Writing chuẩn công sở.', 'Cơ bản -> Khá', 8, 24, 3900000, 2925000, 25, 'open', '/images/hero-campus.jpg', 1),
  ('IFB-COM-01', 'Giao tiếp', 'Tiếng Anh Giao Tiếp Ứng Dụng', 'Thực hành tình huống phỏng vấn, thuyết trình và hội thoại nhóm nhỏ tối đa 14 học viên/lớp.', 'Mọi trình độ', 8, 24, 3400000, 2720000, 20, 'open', '/images/about-students.jpg', 1),
  ('IFB-JPN-N4', 'Tiếng Nhật', 'Tiếng Nhật Sơ Cấp JLPT N5 - N4', 'Xây dựng nền tảng bảng chữ cái, mẫu câu giao tiếp thực tế và giải đề đọc hiểu JLPT theo lộ trình.', 'Sơ cấp', 12, 36, 4600000, 3680000, 20, 'open', '/images/gallery-workshop.jpg', 1),
  ('IFB-KOR-T2', 'Tiếng Hàn', 'Tiếng Hàn Tổng Hợp TOPIK I - II', 'Phát âm chuẩn ngay từ buổi đầu, luyện viết đoạn ngắn và hệ thống từ vựng giao tiếp doanh nghiệp.', 'Sơ - Trung cấp', 10, 30, 4400000, 3520000, 20, 'open', '/images/support-desk.jpg', 1),
  ('IFB-CHN-H4', 'Tiếng Trung', 'Tiếng Trung Thương Mại HSK 3 - 4', 'Tập trung phản xạ nghe nói, nhận diện Hán tự theo bộ thủ và từ vựng giao dịch thương mại thực tế.', 'Trung cấp', 10, 30, 4500000, 3600000, 20, 'open', '/images/exam-center.jpg', 1);
