<?php
declare(strict_types=1);

function handle_student_routes(PDO $pdo, string $method, string $path): bool
{
    if (!str_starts_with($path, '/student')) {
        return false;
    }

    $user = require_auth($pdo);
    require_roles($user, ['student']);

    if ($user['studentId'] === null) {
        send_error('FORBIDDEN', 'Tài khoản chưa liên kết hồ sơ học viên.', 403);
    }

    $studentId = $user['studentId'];

    if ($method === 'GET' && $path === '/student/dashboard') {
        $classesStmt = $pdo->prepare(
            'SELECT c.id, c.class_code AS classCode, co.title AS courseTitle, c.room, c.campus,
                    t.full_name AS teacherName, e.status AS enrollmentStatus
             FROM enrollments e
             JOIN classes c ON c.id = e.class_id
             JOIN courses co ON co.id = c.course_id
             LEFT JOIN teachers t ON t.id = c.teacher_id
             WHERE e.student_id = ? AND e.status IN ("confirmed","pending")
             ORDER BY c.id ASC'
        );
        $classesStmt->execute([$studentId]);

        $schedulesStmt = $pdo->prepare(
            'SELECT s.id, s.schedule_code AS scheduleCode, s.class_id AS classId, c.class_code AS classCode,
                    s.title, s.event_date AS eventDate, s.time_slot AS timeSlot, s.location,
                    s.checkin_open AS checkinOpen,
                    a.status AS myAttendanceStatus, a.marked_by_role AS myMarkedByRole, a.checked_in_at AS myCheckedInAt
             FROM schedules s
             JOIN classes c ON c.id = s.class_id
             JOIN enrollments e ON e.class_id = c.id AND e.student_id = ? AND e.status IN ("confirmed","pending")
             LEFT JOIN attendance a ON a.class_id = c.id AND a.student_id = ? AND a.session_date = s.event_date
             WHERE s.schedule_type = "class_session"
             ORDER BY s.event_date ASC, s.id ASC'
        );
        $schedulesStmt->execute([$studentId, $studentId]);

        $attendanceStmt = $pdo->prepare(
            'SELECT a.id, a.class_id AS classId, c.class_code AS classCode, a.session_date AS sessionDate,
                    a.status, a.marked_by_role AS markedByRole, a.checked_in_at AS checkedInAt, a.note
             FROM attendance a
             JOIN classes c ON c.id = a.class_id
             WHERE a.student_id = ?
             ORDER BY a.session_date DESC, a.id DESC'
        );
        $attendanceStmt->execute([$studentId]);

        $gradesStmt = $pdo->prepare(
            'SELECT c.class_code AS classCode, co.title AS courseTitle,
                    g.midterm_score AS midtermScore, g.final_score AS finalScore,
                    g.overall_score AS overallScore, g.result_label AS resultLabel
             FROM enrollments e
             JOIN classes c ON c.id = e.class_id
             JOIN courses co ON co.id = c.course_id
             LEFT JOIN grades g ON g.enrollment_id = e.id
             WHERE e.student_id = ?
             ORDER BY c.id ASC'
        );
        $gradesStmt->execute([$studentId]);

        $tuitionStmt = $pdo->prepare(
            'SELECT ti.id, ti.invoice_code AS invoiceCode, c.class_code AS classCode, co.title AS courseTitle,
                    ti.amount_due AS amountDue, ti.amount_paid AS amountPaid, ti.payment_status AS paymentStatus,
                    ti.due_date AS dueDate, ti.paid_at AS paidAt
             FROM tuition_invoices ti
             JOIN enrollments e ON e.id = ti.enrollment_id
             JOIN classes c ON c.id = e.class_id
             JOIN courses co ON co.id = c.course_id
             WHERE e.student_id = ?
             ORDER BY ti.id DESC'
        );
        $tuitionStmt->execute([$studentId]);

        send_success([
            'classes' => $classesStmt->fetchAll(),
            'schedules' => $schedulesStmt->fetchAll(),
            'attendance' => $attendanceStmt->fetchAll(),
            'grades' => $gradesStmt->fetchAll(),
            'tuitionInvoices' => $tuitionStmt->fetchAll(),
        ]);
    }

    if ($method === 'POST' && $path === '/student/attendance/check-in') {
        $body = read_json_body();
        $scheduleId = (int) ($body['scheduleId'] ?? 0);

        if ($scheduleId <= 0) {
            send_error('VALIDATION_ERROR', 'Thiếu mã buổi học cần điểm danh.', 400);
        }

        $stmt = $pdo->prepare(
            'SELECT id, class_id, event_date, checkin_open FROM schedules WHERE id = ? AND schedule_type = "class_session" LIMIT 1'
        );
        $stmt->execute([$scheduleId]);
        $schedule = $stmt->fetch();

        if (!$schedule || $schedule['class_id'] === null) {
            send_error('NOT_FOUND', 'Không tìm thấy buổi học.', 404);
        }

        $classId = (int) $schedule['class_id'];
        // Bat buoc kiem tra hoc vien da ghi danh dung lop nay -> 403 neu co tinh check-in lop khac
        assert_student_enrolled_class($pdo, $user, $classId);

        if (!(bool) $schedule['checkin_open']) {
            send_error('CHECKIN_CLOSED', 'Buổi học này hiện chưa mở hoặc đã đóng cổng tự điểm danh.', 400);
        }

        $ins = $pdo->prepare(
            'INSERT INTO attendance (class_id, schedule_id, student_id, session_date, status, marked_by_role, checked_in_at, note)
             VALUES (?, ?, ?, ?, "present", "student", NOW(), "Học viên tự điểm danh trực tuyến")
             ON DUPLICATE KEY UPDATE schedule_id = VALUES(schedule_id), status = "present",
                                     marked_by_role = "student", checked_in_at = NOW(), note = VALUES(note)'
        );
        $ins->execute([$classId, $scheduleId, $studentId, $schedule['event_date']]);

        send_success([
            'scheduleId' => $scheduleId,
            'classId' => $classId,
            'sessionDate' => $schedule['event_date'],
            'status' => 'present',
        ], 'Điểm danh thành công.');
    }

    return false;
}
