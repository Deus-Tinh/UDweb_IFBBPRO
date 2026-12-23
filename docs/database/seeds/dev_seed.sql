-- ============================================================================
-- DEVELOPMENT ONLY — DO NOT RUN IN PRODUCTION
-- File: docs/database/seeds/dev_seed.sql
-- Du lieu mau phat trien cuc bo (XAMPP). Tuyet doi KHONG tao/ghi de tai khoan Admin.
-- Admin duy nhat duoc khoi tao an toan qua CLI:
--   backend-py\.venv\Scripts\python.exe backend-py\scripts\bootstrap_admin.py
-- Note: Khong chua `USE` cung — nguoi chay chon DB muc tieu qua CLI (-D <db_name>).
-- ============================================================================

SET NAMES utf8mb4;

-- Tai khoan mau cho Giao vu, Giao vien va Hoc vien (chi dung moi truong dev)
INSERT IGNORE INTO `users` (`id`, `email`, `password_hash`, `full_name`, `role`, `is_active`, `account_status`) VALUES
  (2, 'giaovu@ifbbpro.edu.vn', '$2y$10$eTzK47AxMtLjijPTAGoP/.fojyoOPBx.UYfxw89rANO8LhRH2ir56', 'Trần Thị Minh Thư (Giáo vụ)', 'staff', 1, 'active'),
  (3, 'gv.anh@ifbbpro.edu.vn', '$2y$10$eTzK47AxMtLjijPTAGoP/.fojyoOPBx.UYfxw89rANO8LhRH2ir56', 'ThS. Trần Lan Anh', 'teacher', 1, 'active'),
  (4, 'gv.minh@ifbbpro.edu.vn', '$2y$10$eTzK47AxMtLjijPTAGoP/.fojyoOPBx.UYfxw89rANO8LhRH2ir56', 'ThS. Phạm Đức Minh', 'teacher', 1, 'active'),
  (5, 'hv.an@ifbbpro.edu.vn', '$2y$10$eTzK47AxMtLjijPTAGoP/.fojyoOPBx.UYfxw89rANO8LhRH2ir56', 'Nguyễn Gia An', 'student', 1, 'active'),
  (6, 'hv.binh@ifbbpro.edu.vn', '$2y$10$eTzK47AxMtLjijPTAGoP/.fojyoOPBx.UYfxw89rANO8LhRH2ir56', 'Lê Thanh Bình', 'student', 1, 'active');

INSERT IGNORE INTO `teachers` (`id`, `user_id`, `teacher_code`, `full_name`, `phone`, `email`, `specialization`, `is_active`) VALUES
  (1, 3, 'GV-001', 'ThS. Trần Lan Anh', '0908111222', 'gv.anh@ifbbpro.edu.vn', 'IELTS Academic 7.5+', 1),
  (2, 4, 'GV-002', 'ThS. Phạm Đức Minh', '0908333444', 'gv.minh@ifbbpro.edu.vn', 'TOEIC 4 Kỹ Năng', 1);

INSERT IGNORE INTO `students` (`id`, `user_id`, `student_code`, `full_name`, `phone`, `email`, `date_of_birth`, `status`) VALUES
  (1, 5, 'HV-001', 'Nguyễn Gia An', '0912000111', 'hv.an@ifbbpro.edu.vn', '2005-04-12', 'active'),
  (2, 6, 'HV-002', 'Lê Thanh Bình', '0912000222', 'hv.binh@ifbbpro.edu.vn', '2004-09-25', 'active');

INSERT IGNORE INTO `courses`
  (`id`, `course_code`, `language_group`, `title`, `summary`, `level_label`, `duration_weeks`, `sessions_count`, `original_fee`, `promo_fee`, `discount_percent`, `enrollment_status`, `thumbnail_url`, `is_featured`)
VALUES
  (1, 'IFB-IEL-65', 'IELTS', 'IELTS Academic 5.5 -> 6.5+', 'Luyện chuyên sâu 4 kỹ năng với bộ đề cập nhật, chấm chữa Writing 1-1 và thi thử phòng máy hằng tuần.', 'Trung cấp', 10, 30, 5800000, 4060000, 30, 'open', '/images/course-academic.jpg', 1),
  (2, 'IFB-TOE-70', 'TOEIC', 'TOEIC 4 Kỹ Năng Mục Tiêu 700+', 'Củng cố ngữ pháp trọng tâm, phản xạ nghe hiểu Part 1-4 và luyện Speaking/Writing chuẩn công sở.', 'Cơ bản -> Khá', 8, 24, 3900000, 2925000, 25, 'open', '/images/hero-campus.jpg', 1),
  (3, 'IFB-COM-01', 'Giao tiếp', 'Tiếng Anh Giao Tiếp Ứng Dụng', 'Thực hành tình huống phỏng vấn, thuyết trình và hội thoại nhóm nhỏ tối đa 14 học viên/lớp.', 'Mọi trình độ', 8, 24, 3400000, 2720000, 20, 'open', '/images/about-students.jpg', 1),
  (4, 'IFB-JPN-N4', 'Tiếng Nhật', 'Tiếng Nhật Sơ Cấp JLPT N5 - N4', 'Xây dựng nền tảng bảng chữ cái, mẫu câu giao tiếp thực tế và giải đề đọc hiểu JLPT theo lộ trình.', 'Sơ cấp', 12, 36, 4600000, 3680000, 20, 'open', '/images/gallery-workshop.jpg', 1),
  (5, 'IFB-KOR-T2', 'Tiếng Hàn', 'Tiếng Hàn Tổng Hợp TOPIK I - II', 'Phát âm chuẩn ngay từ buổi đầu, luyện viết đoạn ngắn và hệ thống từ vựng giao tiếp doanh nghiệp.', 'Sơ - Trung cấp', 10, 30, 4400000, 3520000, 20, 'open', '/images/support-desk.jpg', 1),
  (6, 'IFB-CHN-H4', 'Tiếng Trung', 'Tiếng Trung Thương Mại HSK 3 - 4', 'Tập trung phản xạ nghe nói, nhận diện Hán tự theo bộ thủ và từ vựng giao dịch thương mại thực tế.', 'Trung cấp', 10, 30, 4500000, 3600000, 20, 'open', '/images/exam-center.jpg', 1);

INSERT IGNORE INTO `classes` (`id`, `course_id`, `teacher_id`, `class_code`, `campus`, `room`, `start_date`, `end_date`, `max_students`, `status`) VALUES
  (1, 1, 1, 'IEL65-26A', 'Cơ sở 1 - 128 Nguyễn Văn Cừ', 'P.204', '2026-12-01', '2027-02-15', 16, 'ongoing'),
  (2, 2, 2, 'TOE70-26B', 'Cơ sở 1 - 128 Nguyễn Văn Cừ', 'P.302', '2026-12-05', '2027-01-30', 18, 'ongoing');

INSERT IGNORE INTO `enrollments` (`id`, `student_id`, `class_id`, `status`) VALUES
  (1, 1, 1, 'confirmed'),
  (2, 2, 2, 'confirmed');

INSERT IGNORE INTO `schedules`
  (`id`, `class_id`, `schedule_type`, `schedule_code`, `title`, `event_date`, `time_slot`, `start_at`, `end_at`, `location`, `registration_status`, `session_status`, `checkin_open`, `summary`, `thumbnail_url`)
VALUES
  (1, 1, 'class_session', 'SCH-IEL-01', 'Buổi 05: Writing Task 2 — Cấu trúc lập luận', '2026-12-17', '18:30 - 20:30', '2026-12-17 18:30:00', '2026-12-17 20:30:00', 'P.204 - Cơ sở 1', 'open', 'scheduled', 1, 'Buổi học đang mở điểm danh trực tuyến cho học viên lớp IEL65-26A.', '/images/course-academic.jpg'),
  (2, 1, 'class_session', 'SCH-IEL-02', 'Buổi 06: Speaking Part 2 & Sửa phát âm 1-1', '2026-12-19', '18:30 - 20:30', '2026-12-19 18:30:00', '2026-12-19 20:30:00', 'P.204 - Cơ sở 1', 'open', 'scheduled', 0, 'Luyện phản xạ Speaking theo bộ chủ đề quý 4.', '/images/hero-campus.jpg'),
  (3, 2, 'class_session', 'SCH-TOE-01', 'Buổi 04: Listening Part 3 - 4 chiến thuật bắt từ khóa', '2026-12-17', '19:00 - 21:00', '2026-12-17 19:00:00', '2026-12-17 21:00:00', 'P.302 - Cơ sở 1', 'open', 'scheduled', 1, 'Buổi học đang mở điểm danh trực tuyến cho học viên lớp TOE70-26B.', '/images/about-students.jpg'),
  (4, 2, 'class_session', 'SCH-TOE-02', 'Buổi 05: Reading Part 5 - 6 ngữ pháp tốc độ', '2026-12-20', '19:00 - 21:00', '2026-12-20 19:00:00', '2026-12-20 21:00:00', 'P.302 - Cơ sở 1', 'open', 'scheduled', 0, 'Tổng hợp bẫy ngữ pháp thường gặp trong đề TOEIC.', '/images/exam-center.jpg');

-- Ky thi danh gia nang luc mau voi ma co dinh va ngay tuong doi de DB dev moi luon co ky thi sap toi
INSERT IGNORE INTO `schedules`
  (`class_id`, `schedule_type`, `schedule_code`, `title`, `event_date`, `time_slot`, `start_at`, `end_at`, `location`, `registration_status`, `session_status`, `checkin_open`, `summary`, `thumbnail_url`)
VALUES
  (
    NULL,
    'exam',
    'EX-IEL-MOCK1',
    'Thi thử IELTS Academic 4 kỹ năng chuẩn phòng máy',
    DATE_ADD(CURDATE(), INTERVAL 10 DAY),
    '08:30 - 11:30',
    TIMESTAMP(DATE_ADD(CURDATE(), INTERVAL 10 DAY), '08:30:00'),
    TIMESTAMP(DATE_ADD(CURDATE(), INTERVAL 10 DAY), '11:30:00'),
    'Phòng Lab 01 - Cơ sở 1',
    'open',
    'scheduled',
    0,
    'Đánh giá trình độ 4 kỹ năng Nghe - Nói - Đọc - Viết theo chuẩn bài thi IELTS phòng máy.',
    '/images/exam-center.jpg'
  ),
  (
    NULL,
    'exam',
    'EX-TOE-MOCK2',
    'Thi thử TOEIC Listening & Reading đợt sắp đóng',
    DATE_ADD(CURDATE(), INTERVAL 14 DAY),
    '14:00 - 16:30',
    TIMESTAMP(DATE_ADD(CURDATE(), INTERVAL 14 DAY), '14:00:00'),
    TIMESTAMP(DATE_ADD(CURDATE(), INTERVAL 14 DAY), '16:30:00'),
    'Phòng Lab 02 - Cơ sở 1',
    'closing_soon',
    'scheduled',
    0,
    'Đề thi thử TOEIC cập nhật sát cấu trúc thực tế, trả bảng điểm phân tích từng Part.',
    '/images/hero-campus.jpg'
  );

INSERT IGNORE INTO `tuition_invoices` (`id`, `enrollment_id`, `invoice_code`, `amount_due`, `amount_paid`, `amount_refunded`, `payment_status`, `due_date`, `paid_at`) VALUES
  (1, 1, 'PT-2026-001', 4060000, 4060000, 0, 'paid', '2026-12-05', '2026-12-01 09:30:00'),
  (2, 2, 'PT-2026-002', 2925000, 1500000, 0, 'partial', '2026-12-25', '2026-12-05 14:15:00');

INSERT IGNORE INTO `tuition_payments`
  (`id`, `invoice_id`, `refund_request_id`, `entry_type`, `amount`, `payment_method`, `disbursement_status`, `actor_user_id`, `reference_code`, `note`, `transacted_at`)
VALUES
  (1, 1, NULL, 'payment', 4060000, 'bank_transfer', 'recorded', 2, 'PAY-SEED-001', 'Thu đủ học phí lớp IEL65-26A (seed)', '2026-12-01 09:30:00'),
  (2, 2, NULL, 'payment', 1500000, 'bank_transfer', 'recorded', 2, 'PAY-SEED-002', 'Thu đợt 1 lớp TOE70-26B (seed)', '2026-12-05 14:15:00');

INSERT IGNORE INTO `refund_requests` (`id`, `invoice_id`, `requested_by_user_id`, `approved_by_user_id`, `amount`, `reason`, `refund_category`, `status`) VALUES
  (1, 1, 2, NULL, 1000000, 'Học viên bảo lưu học phần do trùng lịch thi học kỳ, đề nghị hoàn phần dư.', 'reserve', 'pending');

-- Seed diem danh khop dung event_date cua schedule_id tuong ung (BUG-01 fresh seed fix)
INSERT IGNORE INTO `attendance` (`id`, `class_id`, `schedule_id`, `student_id`, `session_date`, `status`, `marked_by_role`, `note`) VALUES
  (1, 1, 1, 1, '2026-12-17', 'present', 'teacher', 'Có mặt đúng giờ'),
  (2, 2, 3, 2, '2026-12-17', 'late', 'teacher', 'Đi trễ 10 phút');

INSERT IGNORE INTO `grades` (`id`, `enrollment_id`, `midterm_score`, `final_score`, `overall_score`, `result_label`) VALUES
  (1, 1, 6.50, NULL, 6.50, 'Đang học'),
  (2, 2, 7.20, NULL, 7.20, 'Đang học');
