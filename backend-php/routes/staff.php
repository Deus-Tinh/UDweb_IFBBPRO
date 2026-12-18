<?php
declare(strict_types=1);

function handle_staff_routes(PDO $pdo, string $method, string $path): bool
{
    if (!str_starts_with($path, '/staff')) {
        return false;
    }

    $user = require_auth($pdo);
    require_roles($user, ['staff', 'admin']);

    if ($method === 'GET' && $path === '/staff/overview') {
        $courses = $pdo->query(
            'SELECT id, course_code AS courseCode, title, promo_fee AS promoFee FROM courses ORDER BY id ASC'
        )->fetchAll();

        $teachers = $pdo->query(
            'SELECT id, teacher_code AS teacherCode, full_name AS fullName, specialization FROM teachers WHERE is_active = 1 ORDER BY id ASC'
        )->fetchAll();

        $students = $pdo->query(
            'SELECT id, student_code AS studentCode, full_name AS fullName, phone, email, status FROM students ORDER BY id DESC'
        )->fetchAll();

        $classes = $pdo->query(
            'SELECT c.id, c.class_code AS classCode, c.course_id AS courseId, co.title AS courseTitle,
                    c.teacher_id AS teacherId, t.full_name AS teacherName,
                    c.campus, c.room, c.start_date AS startDate, c.max_students AS maxStudents, c.status,
                    (SELECT COUNT(*) FROM enrollments e WHERE e.class_id = c.id AND e.status IN ("confirmed","pending")) AS studentCount
             FROM classes c
             JOIN courses co ON co.id = c.course_id
             LEFT JOIN teachers t ON t.id = c.teacher_id
             ORDER BY c.id DESC'
        )->fetchAll();

        $schStmt = $pdo->query(
            "SELECT s.id, s.schedule_code AS scheduleCode, s.class_id AS classId, c.class_code AS classCode,
                    s.title, s.event_date AS eventDate, s.time_slot AS timeSlot,
                    s.start_at AS startAt, s.end_at AS endAt, s.location,
                    s.session_status AS sessionStatus, s.checkin_open AS checkinOpen, s.is_locked AS isLocked
             FROM schedules s
             JOIN classes c ON c.id = s.class_id
             WHERE s.schedule_type = 'class_session'
             ORDER BY COALESCE(s.start_at, CONCAT(s.event_date, ' 00:00:00')) ASC, s.id ASC"
        );
        $schedules = array_map(static fn($row) => enrich_schedule_row($row), $schStmt->fetchAll());

        $invoices = $pdo->query(
            'SELECT ti.id, ti.invoice_code AS invoiceCode, ti.enrollment_id AS enrollmentId,
                    st.student_code AS studentCode, st.full_name AS studentName, c.class_code AS classCode,
                    ti.amount_due AS amountDue, ti.amount_paid AS amountPaid, ti.payment_status AS paymentStatus,
                    ti.due_date AS dueDate, ti.paid_at AS paidAt
             FROM tuition_invoices ti
             JOIN enrollments e ON e.id = ti.enrollment_id
             JOIN students st ON st.id = e.student_id
             JOIN classes c ON c.id = e.class_id
             ORDER BY ti.id DESC'
        )->fetchAll();

        $refunds = $pdo->query(
            'SELECT r.id, r.invoice_id AS invoiceId, ti.invoice_code AS invoiceCode,
                    r.amount, r.reason, r.status, r.created_at AS createdAt
             FROM refund_requests r
             JOIN tuition_invoices ti ON ti.id = r.invoice_id
             ORDER BY r.id DESC'
        )->fetchAll();

        send_success([
            'courses' => $courses,
            'teachers' => $teachers,
            'students' => $students,
            'classes' => $classes,
            'schedules' => $schedules,
            'invoices' => $invoices,
            'refundRequests' => $refunds,
        ]);
    }

    if ($method === 'POST' && $path === '/staff/students') {
        $body = read_json_body();
        $fullName = trim((string) ($body['fullName'] ?? ''));
        $phone = trim((string) ($body['phone'] ?? ''));
        $email = trim((string) ($body['email'] ?? ''));

        if ($fullName === '' || $phone === '') {
            send_error('VALIDATION_ERROR', 'Vui lòng nhập họ tên và số điện thoại học viên.', 400);
        }

        $code = 'HV-' . strtoupper(substr(bin2hex(random_bytes(3)), 0, 5));
        $stmt = $pdo->prepare(
            'INSERT INTO students (student_code, full_name, phone, email, status) VALUES (?, ?, ?, ?, "active")'
        );
        $stmt->execute([$code, $fullName, $phone, $email !== '' ? $email : null]);
        $newId = (int) $pdo->lastInsertId();

        record_audit_log($pdo, $user, 'CREATE_STUDENT', 'students', $newId, sprintf('Tạo hồ sơ học viên %s (%s)', $fullName, $code));

        send_success(
            ['id' => $newId, 'studentCode' => $code, 'fullName' => $fullName],
            'Đã tạo hồ sơ học viên mới.',
            201
        );
    }

    if ($method === 'POST' && $path === '/staff/classes') {
        $body = read_json_body();
        $courseId = (int) ($body['courseId'] ?? 0);
        $teacherId = (int) ($body['teacherId'] ?? 0);
        $classCode = strtoupper(trim((string) ($body['classCode'] ?? '')));
        $room = trim((string) ($body['room'] ?? 'P.101'));
        $startDate = trim((string) ($body['startDate'] ?? date('Y-m-d')));

        if ($courseId <= 0 || $classCode === '') {
            send_error('VALIDATION_ERROR', 'Vui lòng chọn khóa học và nhập mã lớp.', 400);
        }
        if (!is_valid_ymd_date($startDate)) {
            send_error('VALIDATION_ERROR', 'Ngày khai giảng phải theo định dạng YYYY-MM-DD.', 400);
        }

        $stmt = $pdo->prepare(
            'INSERT INTO classes (course_id, teacher_id, class_code, campus, room, start_date, max_students, status)
             VALUES (?, ?, ?, "Cơ sở 1 - 128 Nguyễn Văn Cừ", ?, ?, 18, "open")'
        );
        $stmt->execute([$courseId, $teacherId > 0 ? $teacherId : null, $classCode, $room, $startDate]);
        $newId = (int) $pdo->lastInsertId();

        record_audit_log($pdo, $user, 'CREATE_CLASS', 'classes', $newId, sprintf('Mở lớp %s (phòng %s)', $classCode, $room));

        send_success(
            ['id' => $newId, 'classCode' => $classCode],
            'Đã mở lớp mới và phân công giảng viên.',
            201
        );
    }

    if ($method === 'POST' && $path === '/staff/schedules') {
        $body = read_json_body();
        $classId = (int) ($body['classId'] ?? 0);
        $title = trim((string) ($body['title'] ?? ''));
        $eventDate = trim((string) ($body['eventDate'] ?? date('Y-m-d')));
        $timeSlot = trim((string) ($body['timeSlot'] ?? '18:30 - 20:30'));
        $location = trim((string) ($body['location'] ?? 'P.204 - Cơ sở 1'));

        if ($classId <= 0 || $title === '') {
            send_error('VALIDATION_ERROR', 'Vui lòng chọn lớp và nhập tiêu đề buổi học.', 400);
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

        $code = 'SCH-' . strtoupper(substr(bin2hex(random_bytes(3)), 0, 5));
        $stmt = $pdo->prepare(
            'INSERT INTO schedules (class_id, schedule_type, schedule_code, title, event_date, time_slot, start_at, end_at, location, registration_status, session_status, checkin_open, is_locked, summary)
             VALUES (?, "class_session", ?, ?, ?, ?, ?, ?, ?, "open", "scheduled", 0, 0, "Buổi học do phòng Giáo vụ xếp lịch.")'
        );
        $stmt->execute([$classId, $code, $title, $eventDate, $bounds['normalizedSlot'], $bounds['startAt'], $bounds['endAt'], $location]);
        $newId = (int) $pdo->lastInsertId();

        record_audit_log($pdo, $user, 'CREATE_SCHEDULE', 'schedules', $newId, sprintf('Xếp lịch lớp #%d: %s (%s)', $classId, $title, $eventDate));

        send_success(['id' => $newId, 'scheduleCode' => $code], 'Đã xếp lịch học mới.', 201);
    }

    if ($method === 'POST' && preg_match('#^/staff/invoices/(\d+)/collect$#', $path, $m) === 1) {
        $invoiceId = (int) $m[1];
        $body = read_json_body();
        $rawAmount = $body['amount'] ?? null;
        $parsedAmount = is_int($rawAmount)
            ? $rawAmount
            : ((is_string($rawAmount) || is_float($rawAmount)) ? filter_var($rawAmount, FILTER_VALIDATE_INT) : false);

        if ($parsedAmount === false || $parsedAmount <= 0) {
            send_error('VALIDATION_ERROR', 'Số tiền thu phải là số nguyên dương lớn hơn 0.', 400);
        }
        $addAmount = (int) $parsedAmount;

        $pdo->beginTransaction();
        try {
            $stmt = $pdo->prepare(
                'SELECT id, invoice_code, amount_due, amount_paid, payment_status FROM tuition_invoices WHERE id = ? FOR UPDATE'
            );
            $stmt->execute([$invoiceId]);
            $inv = $stmt->fetch();

            if (!$inv) {
                $pdo->rollBack();
                send_error('NOT_FOUND', 'Không tìm thấy phiếu thu học phí.', 404);
            }

            if (in_array($inv['payment_status'], ['paid', 'refunded'], true)) {
                $pdo->rollBack();
                send_error('INVOICE_CLOSED', 'Phiếu thu này đã hoàn tất hoặc đã hoàn tiền, không thể thu thêm.', 400);
            }

            $remaining = (int) $inv['amount_due'] - (int) $inv['amount_paid'];
            if ($remaining <= 0) {
                $pdo->rollBack();
                send_error('INVOICE_CLOSED', 'Phiếu thu này không còn công nợ cần thu.', 400);
            }

            if ($addAmount > $remaining) {
                $pdo->rollBack();
                send_error(
                    'PAYMENT_EXCEEDS_BALANCE',
                    'Số tiền thu vượt quá công nợ còn lại.',
                    400
                );
            }

            $newPaid = (int) $inv['amount_paid'] + $addAmount;
            $newRemaining = (int) $inv['amount_due'] - $newPaid;
            $newStatus = $newPaid >= (int) $inv['amount_due'] ? 'paid' : 'partial';

            $upd = $pdo->prepare(
                'UPDATE tuition_invoices SET amount_paid = ?, payment_status = ?, paid_at = NOW() WHERE id = ?'
            );
            $upd->execute([$newPaid, $newStatus, $invoiceId]);
            $pdo->commit();
        } catch (Throwable $e) {
            if ($pdo->inTransaction()) {
                $pdo->rollBack();
            }
            error_log('[IFBBPRO collect_tuition] ' . $e->getMessage());
            send_error('SERVER_ERROR', 'Không thể ghi nhận thu học phí.', 500);
        }

        record_audit_log(
            $pdo,
            $user,
            'COLLECT_TUITION',
            'tuition_invoices',
            $invoiceId,
            sprintf(
                'Thu +%s đ cho phiếu %s (còn nợ: %s đ, trạng thái: %s)',
                number_format($addAmount, 0, ',', '.'),
                $inv['invoice_code'],
                number_format($newRemaining, 0, ',', '.'),
                $newStatus
            )
        );

        send_success(
            [
                'id' => $invoiceId,
                'collectedAmount' => $addAmount,
                'amountPaid' => $newPaid,
                'remainingBalance' => $newRemaining,
                'paymentStatus' => $newStatus,
            ],
            'Đã ghi nhận thu học phí.'
        );
    }

    if ($method === 'POST' && $path === '/staff/refunds') {
        // Tach biet nguoi lap va nguoi duyet (Maker-Checker): chi Giao vu duoc lap yeu cau hoan tien
        require_roles($user, ['staff']);

        $body = read_json_body();
        $invoiceId = (int) ($body['invoiceId'] ?? 0);
        $amount = (int) ($body['amount'] ?? 0);
        $reason = trim((string) ($body['reason'] ?? ''));

        if ($invoiceId <= 0 || $amount <= 0 || $reason === '') {
            send_error('VALIDATION_ERROR', 'Vui lòng chọn phiếu thu, số tiền và lý do đề nghị hoàn tiền.', 400);
        }

        $pdo->beginTransaction();
        try {
            $invStmt = $pdo->prepare(
                'SELECT id, invoice_code, amount_paid, payment_status FROM tuition_invoices WHERE id = ? FOR UPDATE'
            );
            $invStmt->execute([$invoiceId]);
            $inv = $invStmt->fetch();

            if (!$inv) {
                $pdo->rollBack();
                send_error('NOT_FOUND', 'Không tìm thấy phiếu thu học phí.', 404);
            }

            if ($inv['payment_status'] === 'refunded') {
                $pdo->rollBack();
                send_error('ALREADY_REFUNDED', 'Phiếu thu này đã được hoàn tiền trước đó.', 400);
            }

            if ((int) $inv['amount_paid'] <= 0 || $amount > (int) $inv['amount_paid']) {
                $pdo->rollBack();
                send_error(
                    'INVALID_REFUND_AMOUNT',
                    'Số tiền đề nghị hoàn không được vượt quá số tiền học viên đã đóng.',
                    400
                );
            }

            $dupStmt = $pdo->prepare(
                'SELECT id FROM refund_requests WHERE invoice_id = ? AND status = "pending" LIMIT 1 FOR UPDATE'
            );
            $dupStmt->execute([$invoiceId]);
            if ($dupStmt->fetch()) {
                $pdo->rollBack();
                send_error(
                    'REFUND_ALREADY_PENDING',
                    'Phiếu thu này đang có đề nghị hoàn tiền chờ Admin duyệt.',
                    409
                );
            }

            $stmt = $pdo->prepare(
                'INSERT INTO refund_requests (invoice_id, requested_by_user_id, amount, reason, status)
                 VALUES (?, ?, ?, ?, "pending")'
            );
            $stmt->execute([$invoiceId, $user['id'], $amount, $reason]);
            $newId = (int) $pdo->lastInsertId();
            $pdo->commit();
        } catch (Throwable $e) {
            if ($pdo->inTransaction()) {
                $pdo->rollBack();
            }
            error_log('[IFBBPRO create_refund] ' . $e->getMessage());
            send_error('SERVER_ERROR', 'Không thể lập đề nghị hoàn tiền.', 500);
        }

        record_audit_log(
            $pdo,
            $user,
            'CREATE_REFUND_REQUEST',
            'refund_requests',
            $newId,
            sprintf('Lập đề nghị hoàn %s đ cho phiếu %s', number_format($amount, 0, ',', '.'), $inv['invoice_code'])
        );

        send_success(
            ['id' => $newId, 'status' => 'pending'],
            'Đã lập đề nghị hoàn tiền và gửi Admin phê duyệt.',
            201
        );
    }

    return false;
}
