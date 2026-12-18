<?php
declare(strict_types=1);

function handle_teacher_routes(PDO $pdo, string $method, string $path): bool
{
    if (!str_starts_with($path, '/teacher')) {
        return false;
    }

    $user = require_auth($pdo);
    // Admin: toan quyen moi lop | Staff (Giao vu): chi xem moi lop | Teacher: chi lop minh day | Student: 403
    require_roles($user, ['admin', 'staff', 'teacher']);

    if ($method === 'GET' && $path === '/teacher/classes') {
        if ($user['role'] === 'admin' || $user['role'] === 'staff') {
            $classes = $pdo->query(
                'SELECT c.id, c.class_code AS classCode, co.title AS courseTitle, t.full_name AS teacherName,
                        c.campus, c.room, c.start_date AS startDate, c.end_date AS endDate, c.status,
                        (SELECT COUNT(*) FROM enrollments e WHERE e.class_id = c.id AND e.status IN ("confirmed","pending")) AS studentCount
                 FROM classes c
                 JOIN courses co ON co.id = c.course_id
                 LEFT JOIN teachers t ON t.id = c.teacher_id
                 ORDER BY c.id ASC'
            )->fetchAll();
            send_success([
                'classes' => $classes,
                'canWrite' => $user['role'] === 'admin',
            ]);
        }

        if ($user['teacherId'] === null) {
            send_error('FORBIDDEN', 'Tài khoản chưa liên kết hồ sơ giảng viên.', 403);
        }

        $stmt = $pdo->prepare(
            'SELECT c.id, c.class_code AS classCode, co.title AS courseTitle, t.full_name AS teacherName,
                    c.campus, c.room, c.start_date AS startDate, c.end_date AS endDate, c.status,
                    (SELECT COUNT(*) FROM enrollments e WHERE e.class_id = c.id AND e.status IN ("confirmed","pending")) AS studentCount
             FROM classes c
             JOIN courses co ON co.id = c.course_id
             LEFT JOIN teachers t ON t.id = c.teacher_id
             WHERE c.teacher_id = ?
             ORDER BY c.id ASC'
        );
        $stmt->execute([$user['teacherId']]);
        send_success([
            'classes' => $stmt->fetchAll(),
            'canWrite' => true,
        ]);
    }

    if ($method === 'GET' && preg_match('#^/teacher/classes/(\d+)$#', $path, $m) === 1) {
        $classId = (int) $m[1];
        assert_can_view_teacher_class($pdo, $user, $classId);

        $clsStmt = $pdo->prepare(
            'SELECT c.id, c.class_code AS classCode, co.title AS courseTitle, t.full_name AS teacherName,
                    c.campus, c.room, c.start_date AS startDate, c.status
             FROM classes c
             JOIN courses co ON co.id = c.course_id
             LEFT JOIN teachers t ON t.id = c.teacher_id
             WHERE c.id = ? LIMIT 1'
        );
        $clsStmt->execute([$classId]);
        $classInfo = $clsStmt->fetch();

        $schStmt = $pdo->prepare(
            'SELECT id, schedule_code AS scheduleCode, title, event_date AS eventDate, time_slot AS timeSlot,
                    location, checkin_open AS checkinOpen, summary
             FROM schedules
             WHERE class_id = ? AND schedule_type = "class_session"
             ORDER BY event_date ASC, id ASC'
        );
        $schStmt->execute([$classId]);
        $schedules = $schStmt->fetchAll();

        $stuStmt = $pdo->prepare(
            'SELECT e.id AS enrollmentId, s.id AS studentId, s.student_code AS studentCode,
                    s.full_name AS fullName, s.phone, s.email,
                    g.midterm_score AS midtermScore, g.final_score AS finalScore,
                    g.overall_score AS overallScore, g.result_label AS resultLabel
             FROM enrollments e
             JOIN students s ON s.id = e.student_id
             LEFT JOIN grades g ON g.enrollment_id = e.id
             WHERE e.class_id = ? AND e.status IN ("confirmed","pending")
             ORDER BY s.student_code ASC'
        );
        $stuStmt->execute([$classId]);
        $students = $stuStmt->fetchAll();

        $attStmt = $pdo->prepare(
            'SELECT a.id, a.schedule_id AS scheduleId, a.student_id AS studentId, s.student_code AS studentCode,
                    s.full_name AS fullName, a.session_date AS sessionDate, a.status,
                    a.marked_by_role AS markedByRole, a.checked_in_at AS checkedInAt, a.note
             FROM attendance a
             JOIN students s ON s.id = a.student_id
             WHERE a.class_id = ?
             ORDER BY a.session_date DESC, a.id DESC'
        );
        $attStmt->execute([$classId]);
        $attendance = $attStmt->fetchAll();

        send_success([
            'classInfo' => $classInfo,
            'schedules' => $schedules,
            'students' => $students,
            'attendance' => $attendance,
            'canWrite' => $user['role'] !== 'staff',
        ]);
    }

    // ---- Cac endpoint GHI: chi admin (moi lop) va teacher (lop minh); staff -> 403 ----
    if ($method !== 'GET') {
        require_roles($user, ['admin', 'teacher']);
    }

    if ($method === 'POST' && preg_match('#^/teacher/classes/(\d+)/schedules$#', $path, $m) === 1) {
        $classId = (int) $m[1];
        assert_can_write_teacher_class($pdo, $user, $classId);

        $body = read_json_body();
        $title = trim((string) ($body['title'] ?? ''));
        $eventDate = trim((string) ($body['eventDate'] ?? date('Y-m-d')));
        $timeSlot = trim((string) ($body['timeSlot'] ?? '18:30 - 20:30'));
        $location = trim((string) ($body['location'] ?? 'Phòng học lớp'));
        $checkinOpen = (int) (bool) ($body['checkinOpen'] ?? false);

        if ($title === '') {
            send_error('VALIDATION_ERROR', 'Vui lòng nhập nội dung buổi học.', 400);
        }
        if (!is_valid_ymd_date($eventDate)) {
            send_error('VALIDATION_ERROR', 'Ngày học phải theo định dạng YYYY-MM-DD.', 400);
        }

        $code = 'SCH-' . strtoupper(substr(bin2hex(random_bytes(3)), 0, 5));
        $stmt = $pdo->prepare(
            'INSERT INTO schedules (class_id, schedule_type, schedule_code, title, event_date, time_slot, location, registration_status, checkin_open, summary)
             VALUES (?, "class_session", ?, ?, ?, ?, ?, "open", ?, "Buổi học được cập nhật từ khu vực giảng dạy.")'
        );
        $stmt->execute([$classId, $code, $title, $eventDate, $timeSlot, $location, $checkinOpen]);
        $newId = (int) $pdo->lastInsertId();

        record_audit_log($pdo, $user, 'ADD_CLASS_SCHEDULE', 'schedules', $newId, sprintf('Thêm lịch lớp #%d: %s (%s)', $classId, $title, $eventDate));

        send_success(['id' => $newId, 'scheduleCode' => $code], 'Đã thêm lịch học cho lớp.', 201);
    }

    if ($method === 'PATCH' && preg_match('#^/teacher/schedules/(\d+)/checkin-toggle$#', $path, $m) === 1) {
        $scheduleId = (int) $m[1];
        $stmt = $pdo->prepare('SELECT id, class_id, title, checkin_open FROM schedules WHERE id = ? LIMIT 1');
        $stmt->execute([$scheduleId]);
        $sch = $stmt->fetch();

        if (!$sch || $sch['class_id'] === null) {
            send_error('NOT_FOUND', 'Không tìm thấy buổi học.', 404);
        }

        assert_can_write_teacher_class($pdo, $user, (int) $sch['class_id']);

        $nextOpen = (int) !(bool) $sch['checkin_open'];
        $upd = $pdo->prepare('UPDATE schedules SET checkin_open = ? WHERE id = ?');
        $upd->execute([$nextOpen, $scheduleId]);

        record_audit_log(
            $pdo,
            $user,
            'TOGGLE_CHECKIN',
            'schedules',
            $scheduleId,
            sprintf('%s cổng điểm danh buổi "%s"', $nextOpen === 1 ? 'Mở' : 'Đóng', $sch['title'])
        );

        send_success(
            ['scheduleId' => $scheduleId, 'checkinOpen' => (bool) $nextOpen],
            $nextOpen === 1 ? 'Đã mở cổng tự điểm danh cho học viên.' : 'Đã đóng cổng tự điểm danh.'
        );
    }

    if ($method === 'POST' && preg_match('#^/teacher/classes/(\d+)/attendance$#', $path, $m) === 1) {
        $classId = (int) $m[1];
        assert_can_write_teacher_class($pdo, $user, $classId);

        $body = read_json_body();
        $studentId = (int) ($body['studentId'] ?? 0);
        $scheduleId = isset($body['scheduleId']) ? (int) $body['scheduleId'] : null;
        $sessionDate = trim((string) ($body['sessionDate'] ?? date('Y-m-d')));
        $status = (string) ($body['status'] ?? 'present');
        $note = trim((string) ($body['note'] ?? ''));

        if ($studentId <= 0 || !in_array($status, ['present', 'late', 'absent_excused', 'absent_unexcused'], true)) {
            send_error('VALIDATION_ERROR', 'Thông tin điểm danh không hợp lệ.', 400);
        }
        if (!is_valid_ymd_date($sessionDate)) {
            send_error('VALIDATION_ERROR', 'Ngày điểm danh phải theo định dạng YYYY-MM-DD.', 400);
        }

        if ($scheduleId !== null && $scheduleId > 0) {
            $schCheck = $pdo->prepare('SELECT id FROM schedules WHERE id = ? AND class_id = ? LIMIT 1');
            $schCheck->execute([$scheduleId, $classId]);
            if (!$schCheck->fetch()) {
                send_error('FORBIDDEN', 'Buổi học không thuộc lớp đang thao tác.', 403);
            }
        } else {
            $scheduleId = null;
        }

        $checkEnr = $pdo->prepare(
            "SELECT id FROM enrollments WHERE class_id = ? AND student_id = ? AND status IN ('confirmed', 'pending') LIMIT 1"
        );
        $checkEnr->execute([$classId, $studentId]);
        if (!$checkEnr->fetch()) {
            send_error('FORBIDDEN', 'Học viên này không thuộc lớp đang thao tác.', 403);
        }

        $actorRole = $user['role'] === 'admin' ? 'admin' : 'teacher';
        $stmt = $pdo->prepare(
            'INSERT INTO attendance (class_id, schedule_id, student_id, session_date, status, marked_by_role, checked_in_at, note)
             VALUES (?, ?, ?, ?, ?, ?, NOW(), ?)
             ON DUPLICATE KEY UPDATE status = VALUES(status), schedule_id = VALUES(schedule_id),
                                     marked_by_role = VALUES(marked_by_role), checked_in_at = NOW(), note = VALUES(note)'
        );
        $stmt->execute([$classId, $scheduleId ?: null, $studentId, $sessionDate, $status, $actorRole, $note !== '' ? $note : null]);

        record_audit_log(
            $pdo,
            $user,
            'MARK_ATTENDANCE',
            'attendance',
            $studentId,
            sprintf('Chấm điểm danh HV #%d lớp #%d ngày %s -> %s', $studentId, $classId, $sessionDate, $status)
        );

        send_success(['classId' => $classId, 'studentId' => $studentId, 'status' => $status], 'Đã cập nhật điểm danh.');
    }

    if ($method === 'POST' && preg_match('#^/teacher/classes/(\d+)/grades$#', $path, $m) === 1) {
        $classId = (int) $m[1];
        assert_can_write_teacher_class($pdo, $user, $classId);

        $body = read_json_body();
        $enrollmentId = (int) ($body['enrollmentId'] ?? 0);
        $rawMidterm = $body['midtermScore'] ?? '';
        $rawFinal = $body['finalScore'] ?? '';
        $midterm = null;
        $final = null;

        if ($rawMidterm !== '' && $rawMidterm !== null) {
            if (!is_numeric($rawMidterm) || (float) $rawMidterm < 0 || (float) $rawMidterm > 10) {
                send_error('VALIDATION_ERROR', 'Điểm giữa kỳ phải là số trong khoảng từ 0 đến 10.', 400);
            }
            $midterm = round((float) $rawMidterm, 2);
        }
        if ($rawFinal !== '' && $rawFinal !== null) {
            if (!is_numeric($rawFinal) || (float) $rawFinal < 0 || (float) $rawFinal > 10) {
                send_error('VALIDATION_ERROR', 'Điểm cuối kỳ phải là số trong khoảng từ 0 đến 10.', 400);
            }
            $final = round((float) $rawFinal, 2);
        }
        $resultLabel = trim((string) ($body['resultLabel'] ?? 'Đang học'));

        $checkEnr = $pdo->prepare(
            "SELECT id FROM enrollments WHERE id = ? AND class_id = ? AND status IN ('confirmed', 'pending') LIMIT 1"
        );
        $checkEnr->execute([$enrollmentId, $classId]);
        if (!$checkEnr->fetch()) {
            send_error('FORBIDDEN', 'Bản ghi ghi danh không thuộc lớp đang thao tác.', 403);
        }

        $overall = null;
        if ($midterm !== null && $final !== null) {
            $overall = round($midterm * 0.4 + $final * 0.6, 2);
        } elseif ($midterm !== null) {
            $overall = $midterm;
        } elseif ($final !== null) {
            $overall = $final;
        }

        $stmt = $pdo->prepare(
            'INSERT INTO grades (enrollment_id, midterm_score, final_score, overall_score, result_label)
             VALUES (?, ?, ?, ?, ?)
             ON DUPLICATE KEY UPDATE midterm_score = VALUES(midterm_score), final_score = VALUES(final_score),
                                     overall_score = VALUES(overall_score), result_label = VALUES(result_label)'
        );
        $stmt->execute([$enrollmentId, $midterm, $final, $overall, $resultLabel]);

        record_audit_log(
            $pdo,
            $user,
            'SAVE_GRADE',
            'grades',
            $enrollmentId,
            sprintf('Cập nhật điểm ghi danh #%d lớp #%d (tổng kết: %s)', $enrollmentId, $classId, $overall !== null ? (string) $overall : 'chưa có')
        );

        send_success(['enrollmentId' => $enrollmentId, 'overallScore' => $overall], 'Đã lưu điểm số học viên.');
    }

    return false;
}
