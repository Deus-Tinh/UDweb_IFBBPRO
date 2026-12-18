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
            "SELECT id, schedule_code AS scheduleCode, title, event_date AS eventDate, time_slot AS timeSlot,
                    start_at AS startAt, end_at AS endAt, location, session_status AS sessionStatus,
                    checkin_open AS checkinOpen, is_locked AS isLocked, summary
             FROM schedules
             WHERE class_id = ? AND schedule_type = 'class_session'
             ORDER BY COALESCE(start_at, CONCAT(event_date, ' 00:00:00')) ASC, id ASC"
        );
        $schStmt->execute([$classId]);
        $schedules = array_map(static fn($row) => enrich_schedule_row($row), $schStmt->fetchAll());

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
            'SELECT a.id, a.schedule_id AS scheduleId, sch.title AS scheduleTitle, sch.time_slot AS timeSlot,
                    a.student_id AS studentId, s.student_code AS studentCode,
                    s.full_name AS fullName, a.session_date AS sessionDate, a.status,
                    a.marked_by_role AS markedByRole, a.checked_in_at AS checkedInAt, a.note
             FROM attendance a
             JOIN students s ON s.id = a.student_id
             LEFT JOIN schedules sch ON sch.id = a.schedule_id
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

        $bounds = parse_time_slot_bounds($eventDate, $timeSlot);
        if ($bounds === null) {
            send_error(
                'VALIDATION_ERROR',
                'Ca học phải đúng định dạng HH:MM - HH:MM (giờ kết thúc sau giờ bắt đầu).',
                400
            );
        }

        if ($checkinOpen === 1) {
            $eval = evaluate_schedule_checkin_state([
                'start_at' => $bounds['startAt'],
                'end_at' => $bounds['endAt'],
                'session_status' => 'scheduled',
                'is_locked' => 0,
                'checkin_open' => 1,
            ]);
            if (!$eval['canTeacherOpenCheckin']) {
                send_error(
                    'CHECKIN_OUTSIDE_WINDOW',
                    'Không thể mở cổng tự điểm danh ngay cho buổi học chưa tới giờ hoặc đã kết thúc.',
                    400
                );
            }
        }

        $code = 'SCH-' . strtoupper(substr(bin2hex(random_bytes(3)), 0, 5));
        $stmt = $pdo->prepare(
            'INSERT INTO schedules (class_id, schedule_type, schedule_code, title, event_date, time_slot, start_at, end_at, location, registration_status, session_status, checkin_open, is_locked, summary)
             VALUES (?, "class_session", ?, ?, ?, ?, ?, ?, ?, "open", "scheduled", ?, 0, "Buổi học được cập nhật từ khu vực giảng dạy.")'
        );
        $stmt->execute([$classId, $code, $title, $eventDate, $bounds['normalizedSlot'], $bounds['startAt'], $bounds['endAt'], $location, $checkinOpen]);
        $newId = (int) $pdo->lastInsertId();

        record_audit_log($pdo, $user, 'ADD_CLASS_SCHEDULE', 'schedules', $newId, sprintf('Thêm lịch lớp #%d: %s (%s)', $classId, $title, $eventDate));

        send_success(['id' => $newId, 'scheduleCode' => $code], 'Đã thêm lịch học cho lớp.', 201);
    }

    if ($method === 'PATCH' && preg_match('#^/teacher/schedules/(\d+)/checkin-toggle$#', $path, $m) === 1) {
        $scheduleId = (int) $m[1];
        $stmt = $pdo->prepare(
            'SELECT id, class_id, schedule_type, title, event_date, time_slot, start_at, end_at, session_status, is_locked, checkin_open
             FROM schedules WHERE id = ? LIMIT 1'
        );
        $stmt->execute([$scheduleId]);
        $sch = $stmt->fetch();

        if (!$sch || $sch['class_id'] === null || $sch['schedule_type'] !== 'class_session') {
            send_error('NOT_FOUND', 'Không tìm thấy buổi học.', 404);
        }

        assert_can_write_teacher_class($pdo, $user, (int) $sch['class_id']);

        $nextOpen = (int) !(bool) $sch['checkin_open'];
        if ($nextOpen === 1) {
            $eval = evaluate_schedule_checkin_state($sch);
            if (in_array($eval['sessionStatus'], ['cancelled', 'rescheduled', 'completed'], true)) {
                send_error('SESSION_NOT_ACTIVE', format_checkin_closed_message($eval['checkinClosedReason']), 400);
            }
            if ($eval['isLocked']) {
                send_error('SESSION_LOCKED', 'Buổi học đã bị khóa, không thể mở cổng tự điểm danh.', 403);
            }
            if (!$eval['canTeacherOpenCheckin']) {
                send_error(
                    'CHECKIN_OUTSIDE_WINDOW',
                    'Chỉ được mở cổng tự điểm danh trong khung giờ diễn ra buổi học (không mở cho buổi quá hạn hoặc quá xa trong tương lai).',
                    400
                );
            }
        }

        $upd = $pdo->prepare('UPDATE schedules SET checkin_open = ? WHERE id = ?');
        $upd->execute([$nextOpen, $scheduleId]);

        $sch['checkin_open'] = $nextOpen;
        $updatedEval = evaluate_schedule_checkin_state($sch);

        record_audit_log(
            $pdo,
            $user,
            'TOGGLE_CHECKIN',
            'schedules',
            $scheduleId,
            sprintf('%s cổng điểm danh buổi "%s"', $nextOpen === 1 ? 'Mở' : 'Đóng', $sch['title'])
        );

        send_success(
            [
                'scheduleId' => $scheduleId,
                'checkinOpen' => (bool) $nextOpen,
                'effectiveCheckinOpen' => $updatedEval['effectiveCheckinOpen'],
                'checkinClosedReason' => $updatedEval['checkinClosedReason'],
            ],
            $nextOpen === 1 ? 'Đã mở cổng tự điểm danh cho học viên.' : 'Đã đóng cổng tự điểm danh.'
        );
    }

    if ($method === 'POST' && preg_match('#^/teacher/classes/(\d+)/attendance$#', $path, $m) === 1) {
        $classId = (int) $m[1];
        assert_can_write_teacher_class($pdo, $user, $classId);

        $body = read_json_body();
        $studentId = (int) ($body['studentId'] ?? 0);
        $scheduleId = isset($body['scheduleId']) ? (int) $body['scheduleId'] : 0;
        $requestedDate = trim((string) ($body['sessionDate'] ?? ''));
        $status = (string) ($body['status'] ?? 'present');
        $note = trim((string) ($body['note'] ?? ''));
        $overrideReason = trim((string) ($body['overrideReason'] ?? ''));

        if ($scheduleId <= 0 || $studentId <= 0 || !in_array($status, ['present', 'late', 'absent_excused', 'absent_unexcused'], true)) {
            send_error('VALIDATION_ERROR', 'Vui lòng chọn buổi học, học viên và trạng thái điểm danh hợp lệ.', 400);
        }
        if ($requestedDate !== '' && !is_valid_ymd_date($requestedDate)) {
            send_error('VALIDATION_ERROR', 'Ngày điểm danh phải theo định dạng YYYY-MM-DD.', 400);
        }

        $schCheck = $pdo->prepare(
            "SELECT id, class_id, title, event_date, time_slot, start_at, end_at, session_status, is_locked, checkin_open
             FROM schedules
             WHERE id = ? AND class_id = ? AND schedule_type = 'class_session'
             LIMIT 1"
        );
        $schCheck->execute([$scheduleId, $classId]);
        $sch = $schCheck->fetch();
        if (!$sch) {
            send_error('SESSION_NOT_IN_CLASS', 'Buổi học không thuộc lớp đang thao tác.', 403);
        }

        $actualDate = (string) $sch['event_date'];
        if ($requestedDate !== '' && $requestedDate !== $actualDate) {
            send_error(
                'SESSION_DATE_MISMATCH',
                sprintf('Ngày điểm danh (%s) không khớp với ngày thực tế của buổi học (%s).', $requestedDate, $actualDate),
                400
            );
        }

        $eval = evaluate_schedule_checkin_state($sch);
        if (in_array($eval['sessionStatus'], ['cancelled', 'rescheduled'], true)) {
            send_error('SESSION_NOT_ACTIVE', format_checkin_closed_message($eval['checkinClosedReason']), 400);
        }

        $needsOverride = $eval['isLocked'] || !$eval['canTeacherMarkAttendance'];
        if ($needsOverride) {
            if ($user['role'] !== 'admin') {
                if ($eval['isLocked']) {
                    send_error('SESSION_LOCKED', 'Buổi học đã bị khóa, giáo viên không thể chỉnh sửa điểm danh.', 403);
                }
                send_error('ATTENDANCE_TOO_EARLY', 'Chưa đến thời gian cho phép điểm danh cho buổi học này.', 400);
            }
            if ($overrideReason === '') {
                send_error(
                    'OVERRIDE_REASON_REQUIRED',
                    'Admin thao tác điểm danh ngoại lệ (buổi đã khóa hoặc chưa tới giờ) bắt buộc nhập lý do.',
                    400
                );
            }
        }

        $checkEnr = $pdo->prepare(
            "SELECT id FROM enrollments WHERE class_id = ? AND student_id = ? AND status IN ('confirmed', 'pending') LIMIT 1"
        );
        $checkEnr->execute([$classId, $studentId]);
        if (!$checkEnr->fetch()) {
            send_error('FORBIDDEN', 'Học viên này không thuộc lớp đang thao tác.', 403);
        }

        $actorRole = $user['role'] === 'admin' ? 'admin' : 'teacher';
        $finalNote = $note !== '' ? $note : ($needsOverride ? 'Ngoại lệ Admin: ' . $overrideReason : null);

        $pdo->beginTransaction();
        try {
            $stmt = $pdo->prepare(
                'INSERT INTO attendance (class_id, schedule_id, student_id, session_date, status, marked_by_role, checked_in_at, note)
                 VALUES (?, ?, ?, ?, ?, ?, NOW(), ?)
                 ON DUPLICATE KEY UPDATE class_id = VALUES(class_id), session_date = VALUES(session_date), status = VALUES(status),
                                         marked_by_role = VALUES(marked_by_role), checked_in_at = NOW(), note = VALUES(note)'
            );
            $stmt->execute([$classId, $scheduleId, $studentId, $actualDate, $status, $actorRole, $finalNote]);

            record_audit_log_strict(
                $pdo,
                $user,
                $needsOverride ? 'ADMIN_ATTENDANCE_OVERRIDE' : 'MARK_ATTENDANCE',
                'attendance',
                $studentId,
                $needsOverride
                    ? sprintf('Ngoại lệ Admin điểm danh HV #%d buổi #%d (%s) -> %s. Lý do: %s', $studentId, $scheduleId, $actualDate, $status, $overrideReason)
                    : sprintf('Chấm điểm danh HV #%d lớp #%d buổi #%d (%s) -> %s', $studentId, $classId, $scheduleId, $actualDate, $status)
            );

            $pdo->commit();
        } catch (Throwable $e) {
            if ($pdo->inTransaction()) {
                $pdo->rollBack();
            }
            error_log('[IFBBPRO teacher_attendance] ' . $e->getMessage());
            send_error('SERVER_ERROR', 'Không thể lưu điểm danh.', 500);
        }

        send_success(
            [
                'classId' => $classId,
                'scheduleId' => $scheduleId,
                'studentId' => $studentId,
                'sessionDate' => $actualDate,
                'status' => $status,
            ],
            'Đã cập nhật điểm danh.'
        );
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
