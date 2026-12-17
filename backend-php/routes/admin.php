<?php
declare(strict_types=1);

function handle_admin_routes(PDO $pdo, string $method, string $path): bool
{
    if (!str_starts_with($path, '/admin')) {
        return false;
    }

    $user = require_auth($pdo);
    require_roles($user, ['admin']);

    if ($method === 'GET' && $path === '/admin/overview') {
        $users = $pdo->query(
            'SELECT id, email, full_name AS fullName, role, is_active AS isActive, created_at AS createdAt FROM users ORDER BY id ASC'
        )->fetchAll();

        $classes = $pdo->query(
            'SELECT c.id, c.class_code AS classCode, c.room, c.campus, c.start_date AS startDate, c.status, c.max_students AS maxStudents,
                    co.title AS courseTitle, t.full_name AS teacherName,
                    (SELECT COUNT(*) FROM enrollments e WHERE e.class_id = c.id AND e.status IN ("confirmed","pending")) AS studentCount
             FROM classes c
             JOIN courses co ON co.id = c.course_id
             LEFT JOIN teachers t ON t.id = c.teacher_id
             ORDER BY c.id ASC'
        )->fetchAll();

        $teachers = $pdo->query(
            'SELECT id, teacher_code AS teacherCode, full_name AS fullName, email, phone, specialization, is_active AS isActive
             FROM teachers ORDER BY id ASC'
        )->fetchAll();

        $students = $pdo->query(
            'SELECT id, student_code AS studentCode, full_name AS fullName, email, phone, status
             FROM students ORDER BY id ASC'
        )->fetchAll();

        $schedules = $pdo->query(
            'SELECT s.id, s.schedule_code AS scheduleCode, s.class_id AS classId, c.class_code AS classCode,
                    s.title, s.event_date AS eventDate, s.time_slot AS timeSlot, s.location, s.checkin_open AS checkinOpen
             FROM schedules s
             LEFT JOIN classes c ON c.id = s.class_id
             WHERE s.schedule_type = "class_session"
             ORDER BY s.event_date ASC, s.id ASC'
        )->fetchAll();

        $refunds = $pdo->query(
            'SELECT r.id, r.invoice_id AS invoiceId, ti.invoice_code AS invoiceCode,
                    st.full_name AS studentName, c.class_code AS classCode,
                    r.amount, r.reason, r.status, r.created_at AS createdAt, r.decided_at AS decidedAt,
                    req.full_name AS requestedByName, app.full_name AS approvedByName
             FROM refund_requests r
             JOIN tuition_invoices ti ON ti.id = r.invoice_id
             JOIN enrollments e ON e.id = ti.enrollment_id
             JOIN students st ON st.id = e.student_id
             JOIN classes c ON c.id = e.class_id
             JOIN users req ON req.id = r.requested_by_user_id
             LEFT JOIN users app ON app.id = r.approved_by_user_id
             ORDER BY r.id DESC'
        )->fetchAll();

        send_success([
            'summary' => [
                'usersCount' => count($users),
                'classesCount' => count($classes),
                'teachersCount' => count($teachers),
                'studentsCount' => count($students),
                'schedulesCount' => count($schedules),
                'pendingRefundsCount' => count(array_filter($refunds, static fn($r) => $r['status'] === 'pending')),
            ],
            'users' => $users,
            'classes' => $classes,
            'teachers' => $teachers,
            'students' => $students,
            'schedules' => $schedules,
            'refundRequests' => $refunds,
        ]);
    }

    if ($method === 'PATCH' && preg_match('#^/admin/users/(\d+)/role$#', $path, $m) === 1) {
        $targetId = (int) $m[1];
        $body = read_json_body();
        $newRole = (string) ($body['role'] ?? '');
        $isActive = isset($body['isActive']) ? (int) (bool) $body['isActive'] : null;

        if (!in_array($newRole, ['admin', 'staff', 'teacher', 'student'], true)) {
            send_error('VALIDATION_ERROR', 'Vai trò không hợp lệ (chỉ chấp nhận admin, staff, teacher, student).', 400);
        }

        if ($targetId === $user['id'] && ($newRole !== 'admin' || $isActive === 0)) {
            send_error('SELF_LOCKOUT', 'Admin không thể tự hạ quyền hoặc tự khóa tài khoản đang đăng nhập.', 400);
        }

        if ($isActive !== null) {
            $stmt = $pdo->prepare('UPDATE users SET role = ?, is_active = ? WHERE id = ?');
            $stmt->execute([$newRole, $isActive, $targetId]);
        } else {
            $stmt = $pdo->prepare('UPDATE users SET role = ? WHERE id = ?');
            $stmt->execute([$newRole, $targetId]);
        }

        if ($stmt->rowCount() === 0) {
            $exists = $pdo->prepare('SELECT id FROM users WHERE id = ?');
            $exists->execute([$targetId]);
            if (!$exists->fetch()) {
                send_error('NOT_FOUND', 'Không tìm thấy tài khoản cần phân quyền.', 404);
            }
        }

        send_success(['id' => $targetId, 'role' => $newRole], 'Đã cập nhật phân quyền tài khoản.');
    }

    if ($method === 'POST' && preg_match('#^/admin/refunds/(\d+)/decision$#', $path, $m) === 1) {
        $refundId = (int) $m[1];
        $body = read_json_body();
        $decision = (string) ($body['decision'] ?? '');

        if (!in_array($decision, ['approved', 'rejected'], true)) {
            send_error('VALIDATION_ERROR', 'Quyết định chỉ chấp nhận approved hoặc rejected.', 400);
        }

        $pdo->beginTransaction();
        try {
            $stmt = $pdo->prepare('SELECT id, invoice_id, status FROM refund_requests WHERE id = ? FOR UPDATE');
            $stmt->execute([$refundId]);
            $refund = $stmt->fetch();

            if (!$refund) {
                $pdo->rollBack();
                send_error('NOT_FOUND', 'Không tìm thấy yêu cầu hoàn tiền.', 404);
            }

            if ($refund['status'] !== 'pending') {
                $pdo->rollBack();
                send_error('ALREADY_DECIDED', 'Yêu cầu hoàn tiền này đã được xử lý trước đó.', 400);
            }

            $upd = $pdo->prepare(
                'UPDATE refund_requests SET status = ?, approved_by_user_id = ?, decided_at = NOW() WHERE id = ?'
            );
            $upd->execute([$decision, $user['id'], $refundId]);

            if ($decision === 'approved') {
                $invUpd = $pdo->prepare("UPDATE tuition_invoices SET payment_status = 'refunded' WHERE id = ?");
                $invUpd->execute([(int) $refund['invoice_id']]);
            }

            $pdo->commit();
            send_success(
                ['id' => $refundId, 'status' => $decision],
                $decision === 'approved' ? 'Admin đã phê duyệt hoàn tiền.' : 'Admin đã từ chối yêu cầu hoàn tiền.'
            );
        } catch (Throwable $e) {
            if ($pdo->inTransaction()) {
                $pdo->rollBack();
            }
            send_error('SERVER_ERROR', 'Không thể xử lý phê duyệt hoàn tiền: ' . $e->getMessage(), 500);
        }
    }

    return false;
}
