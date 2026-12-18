<?php
declare(strict_types=1);

function handle_student_routes(PDO $pdo, string $method, string $path): bool
{
    if (!str_starts_with($path, '/student')) {
        return false;
    }

    $user = require_auth($pdo);
    // Admin toan quyen xem/thao tac thay bat ky hoc vien nao; Student chi xem/check-in cua chinh minh
    require_roles($user, ['admin', 'student']);

    $isAdmin = $user['role'] === 'admin';
    $availableStudents = [];
    $studentId = $user['studentId'];

    if ($isAdmin) {
        $availableStudents = $pdo->query(
            'SELECT id, student_code AS studentCode, full_name AS fullName, phone, email, status FROM students ORDER BY id ASC'
        )->fetchAll();
        $requestedStudentId = isset($_GET['studentId']) ? (int) $_GET['studentId'] : 0;
        if ($requestedStudentId > 0) {
            $studentId = $requestedStudentId;
        } elseif (count($availableStudents) > 0) {
            $studentId = (int) $availableStudents[0]['id'];
        }
    }

    if ($method === 'GET' && $path === '/student/dashboard') {
        if (!$isAdmin && $studentId === null) {
            send_error('PROFILE_NOT_LINKED', 'Tài khoản học viên chưa liên kết hồ sơ học viên hợp lệ.', 403);
        }
        if ($studentId === null) {
            send_success([
                'activeStudentId' => null,
                'availableStudents' => $availableStudents,
                'classes' => [],
                'schedules' => [],
                'attendance' => [],
                'grades' => [],
                'tuitionInvoices' => [],
            ]);
        }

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
            "SELECT s.id, s.schedule_code AS scheduleCode, s.class_id AS classId, c.class_code AS classCode,
                    s.title, s.event_date AS eventDate, s.time_slot AS timeSlot,
                    s.start_at AS startAt, s.end_at AS endAt, s.location,
                    s.session_status AS sessionStatus, s.checkin_open AS checkinOpen, s.is_locked AS isLocked,
                    a.status AS myAttendanceStatus, a.marked_by_role AS myMarkedByRole, a.checked_in_at AS myCheckedInAt
             FROM schedules s
             JOIN classes c ON c.id = s.class_id
             JOIN enrollments e ON e.class_id = c.id AND e.student_id = ? AND e.status IN ('confirmed', 'pending')
             LEFT JOIN attendance a ON a.schedule_id = s.id AND a.student_id = ?
             WHERE s.schedule_type = 'class_session'
             ORDER BY COALESCE(s.start_at, CONCAT(s.event_date, ' 00:00:00')) ASC, s.id ASC"
        );
        $schedulesStmt->execute([$studentId, $studentId]);
        $schedules = array_map(static fn($row) => enrich_schedule_row($row), $schedulesStmt->fetchAll());

        $attendanceStmt = $pdo->prepare(
            'SELECT a.id, a.class_id AS classId, c.class_code AS classCode, a.schedule_id AS scheduleId,
                    s.title AS scheduleTitle, s.time_slot AS timeSlot, a.session_date AS sessionDate,
                    a.status, a.marked_by_role AS markedByRole, a.checked_in_at AS checkedInAt, a.note
             FROM attendance a
             JOIN classes c ON c.id = a.class_id
             LEFT JOIN schedules s ON s.id = a.schedule_id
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
            "SELECT ti.id, ti.invoice_code AS invoiceCode, c.class_code AS classCode, co.title AS courseTitle,
                    ti.amount_due AS amountDue, ti.amount_paid AS amountPaid,
                    GREATEST(
                        ti.amount_refunded,
                        COALESCE((SELECT SUM(r.amount) FROM refund_requests r WHERE r.invoice_id = ti.id AND r.status = 'approved'), 0)
                    ) AS amountRefunded,
                    ti.payment_status AS paymentStatus, ti.due_date AS dueDate, ti.paid_at AS paidAt
             FROM tuition_invoices ti
             JOIN enrollments e ON e.id = ti.enrollment_id
             JOIN classes c ON c.id = e.class_id
             JOIN courses co ON co.id = c.course_id
             WHERE e.student_id = ?
             ORDER BY ti.id DESC"
        );
        $tuitionStmt->execute([$studentId]);
        $tuitionInvoices = array_map(static function (array $inv): array {
            $due = (int) $inv['amountDue'];
            $paid = (int) $inv['amountPaid'];
            $refunded = (int) $inv['amountRefunded'];
            $status = (string) $inv['paymentStatus'];
            $isClosed = in_array($status, ['paid', 'partially_refunded', 'refunded'], true);
            $inv['amountRefunded'] = $refunded;
            $inv['netPaid'] = max(0, $paid - $refunded);
            $inv['remainingBalance'] = $isClosed ? 0 : max(0, $due - $paid);
            return $inv;
        }, $tuitionStmt->fetchAll());

        send_success([
            'activeStudentId' => $studentId,
            'availableStudents' => $availableStudents,
            'classes' => $classesStmt->fetchAll(),
            'schedules' => $schedules,
            'attendance' => $attendanceStmt->fetchAll(),
            'grades' => $gradesStmt->fetchAll(),
            'tuitionInvoices' => $tuitionInvoices,
        ]);
    }

    if ($method === 'POST' && $path === '/student/attendance/check-in') {
        if (!$isAdmin && $studentId === null) {
            send_error('PROFILE_NOT_LINKED', 'Tài khoản học viên chưa liên kết hồ sơ học viên hợp lệ.', 403);
        }

        $body = read_json_body();
        $scheduleId = (int) ($body['scheduleId'] ?? 0);
        $targetStudentId = $isAdmin ? (int) ($body['studentId'] ?? 0) : (int) $studentId;
        $overrideReason = trim((string) ($body['overrideReason'] ?? ''));

        if ($scheduleId <= 0 || $targetStudentId <= 0) {
            send_error('VALIDATION_ERROR', 'Thiếu mã buổi học hoặc mã học viên cần điểm danh.', 400);
        }

        $stmt = $pdo->prepare(
            'SELECT id, class_id, schedule_type, title, event_date, time_slot, start_at, end_at, session_status, is_locked, checkin_open
             FROM schedules WHERE id = ? AND schedule_type = "class_session" LIMIT 1'
        );
        $stmt->execute([$scheduleId]);
        $schedule = $stmt->fetch();

        if (!$schedule || $schedule['class_id'] === null) {
            send_error('NOT_FOUND', 'Không tìm thấy buổi học.', 404);
        }

        $classId = (int) $schedule['class_id'];
        assert_student_enrolled_class($pdo, $targetStudentId, $classId);

        $eval = evaluate_schedule_checkin_state($schedule);
        if (in_array($eval['sessionStatus'], ['cancelled', 'rescheduled'], true)) {
            send_error('SESSION_NOT_ACTIVE', format_checkin_closed_message($eval['checkinClosedReason']), 400);
        }

        $needsOverride = !$eval['effectiveCheckinOpen'];
        if (!$isAdmin) {
            if ($needsOverride) {
                $reasonCode = $eval['checkinClosedReason'] ?? 'CHECKIN_CLOSED';
                send_error($reasonCode, format_checkin_closed_message($reasonCode), 400);
            }

            // Chan hoc vien tu ghi de trang thai diem danh da ton tai (do GV/Admin cham truoc do)
            $existingStmt = $pdo->prepare(
                'SELECT id, status, marked_by_role FROM attendance WHERE schedule_id = ? AND student_id = ? LIMIT 1'
            );
            $existingStmt->execute([$scheduleId, $targetStudentId]);
            $existingAtt = $existingStmt->fetch();
            if ($existingAtt) {
                send_error(
                    'ALREADY_MARKED',
                    'Buổi học này đã có bản ghi điểm danh trước đó, học viên không thể tự ghi đè.',
                    409
                );
            }
        } elseif ($needsOverride && $overrideReason === '') {
            send_error(
                'OVERRIDE_REASON_REQUIRED',
                'Admin check-in hộ ngoài khung giờ mở cổng bắt buộc nhập lý do.',
                400
            );
        }

        $markedByRole = $isAdmin ? 'admin' : 'student';
        $note = $isAdmin
            ? ($needsOverride ? 'Admin check-in ngoại lệ: ' . $overrideReason : 'Admin điểm danh hộ học viên')
            : 'Học viên tự điểm danh trực tuyến';

        $pdo->beginTransaction();
        try {
            $ins = $pdo->prepare(
                'INSERT INTO attendance (class_id, schedule_id, student_id, session_date, status, marked_by_role, checked_in_at, note)
                 VALUES (?, ?, ?, ?, "present", ?, NOW(), ?)
                 ON DUPLICATE KEY UPDATE class_id = VALUES(class_id), session_date = VALUES(session_date), status = "present",
                                         marked_by_role = VALUES(marked_by_role), checked_in_at = NOW(), note = VALUES(note)'
            );
            $ins->execute([$classId, $scheduleId, $targetStudentId, $schedule['event_date'], $markedByRole, $note]);

            record_audit_log_strict(
                $pdo,
                $user,
                $isAdmin && $needsOverride ? 'ADMIN_STUDENT_CHECKIN_OVERRIDE' : ($isAdmin ? 'ADMIN_STUDENT_CHECKIN' : 'STUDENT_SELF_CHECKIN'),
                'attendance',
                $targetStudentId,
                $isAdmin && $needsOverride
                    ? sprintf('Admin check-in hộ ngoại lệ HV #%d buổi "%s" (#%d). Lý do: %s', $targetStudentId, $schedule['title'], $scheduleId, $overrideReason)
                    : sprintf('%s cho HV #%d buổi "%s" (#%d)', $isAdmin ? 'Admin check-in hộ' : 'Tự check-in', $targetStudentId, $schedule['title'], $scheduleId)
            );

            $pdo->commit();
        } catch (Throwable $e) {
            if ($pdo->inTransaction()) {
                $pdo->rollBack();
            }
            error_log('[IFBBPRO student_checkin] ' . $e->getMessage());
            send_error('SERVER_ERROR', 'Không thể ghi nhận check-in điểm danh.', 500);
        }

        send_success([
            'scheduleId' => $scheduleId,
            'classId' => $classId,
            'studentId' => $targetStudentId,
            'sessionDate' => $schedule['event_date'],
            'status' => 'present',
        ], $isAdmin ? 'Admin đã điểm danh hộ học viên thành công.' : 'Điểm danh thành công.');
    }

    return false;
}
