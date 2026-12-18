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
        cleanup_inactive_pending_registrations($pdo);

        $users = $pdo->query(
            'SELECT u.id, u.email, u.full_name AS fullName, u.role, u.is_active AS isActive,
                    u.account_status AS accountStatus, u.verification_expires_at AS verificationExpiresAt,
                    u.session_version AS sessionVersion, u.created_at AS createdAt,
                    t.id AS teacherId, t.teacher_code AS teacherCode,
                    s.id AS studentId, s.student_code AS studentCode
             FROM users u
             LEFT JOIN teachers t ON t.user_id = u.id
             LEFT JOIN students s ON s.user_id = u.id
             ORDER BY u.id ASC'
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
            'SELECT id, user_id AS userId, teacher_code AS teacherCode, full_name AS fullName, email, phone, specialization, is_active AS isActive
             FROM teachers ORDER BY id ASC'
        )->fetchAll();

        $students = $pdo->query(
            'SELECT id, user_id AS userId, student_code AS studentCode, full_name AS fullName, email, phone, status
             FROM students ORDER BY id ASC'
        )->fetchAll();

        $schStmt = $pdo->query(
            "SELECT s.id, s.schedule_code AS scheduleCode, s.class_id AS classId, c.class_code AS classCode,
                    s.title, s.event_date AS eventDate, s.time_slot AS timeSlot,
                    s.start_at AS startAt, s.end_at AS endAt, s.location,
                    s.session_status AS sessionStatus, s.checkin_open AS checkinOpen, s.is_locked AS isLocked
             FROM schedules s
             LEFT JOIN classes c ON c.id = s.class_id
             WHERE s.schedule_type = 'class_session'
             ORDER BY COALESCE(s.start_at, CONCAT(s.event_date, ' 00:00:00')) ASC, s.id ASC"
        );
        $schedules = array_map(static fn($row) => enrich_schedule_row($row), $schStmt->fetchAll());

        $refunds = $pdo->query(
            'SELECT r.id, r.invoice_id AS invoiceId, ti.invoice_code AS invoiceCode,
                    st.full_name AS studentName, c.class_code AS classCode,
                    r.amount, r.reason, r.status, r.created_at AS createdAt, r.decided_at AS decidedAt,
                    r.requested_by_user_id AS requestedByUserId,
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

        $auditLogs = $pdo->query(
            'SELECT id, actor_user_id AS actorUserId, actor_name AS actorName, actor_role AS actorRole,
                    action, target_table AS targetTable, target_id AS targetId, detail, created_at AS createdAt
             FROM audit_logs
             ORDER BY id DESC
             LIMIT 100'
        )->fetchAll();

        send_success([
            'summary' => [
                'usersCount' => count($users),
                'classesCount' => count($classes),
                'teachersCount' => count($teachers),
                'studentsCount' => count($students),
                'schedulesCount' => count($schedules),
                'pendingRefundsCount' => count(array_filter($refunds, static fn($r) => $r['status'] === 'pending')),
                'auditLogsCount' => count($auditLogs),
            ],
            'users' => $users,
            'classes' => $classes,
            'teachers' => $teachers,
            'students' => $students,
            'schedules' => $schedules,
            'refundRequests' => $refunds,
            'auditLogs' => $auditLogs,
        ]);
    }

    if ($method === 'PATCH' && preg_match('#^/admin/users/(\d+)/role$#', $path, $m) === 1) {
        $targetId = (int) $m[1];
        $body = read_json_body();
        $newRole = (string) ($body['role'] ?? '');
        $teacherProfileId = isset($body['teacherProfileId']) && $body['teacherProfileId'] !== null
            ? (int) $body['teacherProfileId']
            : null;
        $studentProfileId = isset($body['studentProfileId']) && $body['studentProfileId'] !== null
            ? (int) $body['studentProfileId']
            : null;
        $isActive = null;
        if (array_key_exists('isActive', $body) && $body['isActive'] !== null) {
            $parsedActive = filter_var($body['isActive'], FILTER_VALIDATE_BOOLEAN, FILTER_NULL_ON_FAILURE);
            if ($parsedActive === null) {
                send_error('VALIDATION_ERROR', 'Trạng thái kích hoạt isActive không hợp lệ.', 400);
            }
            $isActive = $parsedActive ? 1 : 0;
        }

        // Chi ton tai 1 Admin duy nhat: cam phong them Admin qua API
        if ($newRole === 'admin') {
            send_error(
                'ADMIN_ROLE_LOCKED',
                'Hệ thống chỉ có 1 tài khoản Admin duy nhất. Chỉ được phân quyền Giáo vụ, Giáo viên hoặc Học viên.',
                403
            );
        }

        if (!in_array($newRole, ['staff', 'teacher', 'student'], true)) {
            send_error('VALIDATION_ERROR', 'Vai trò không hợp lệ (chỉ chấp nhận staff, teacher, student).', 400);
        }

        if ($targetId === (int) $user['id']) {
            send_error(
                'SELF_ROLE_CHANGE_FORBIDDEN',
                'Không thể tự thay đổi phân quyền hoặc trạng thái tài khoản đang đăng nhập.',
                403
            );
        }

        $pdo->beginTransaction();
        try {
            $targetStmt = $pdo->prepare(
                'SELECT id, email, full_name, role, is_active, account_status, session_version
                 FROM users WHERE id = ? LIMIT 1 FOR UPDATE'
            );
            $targetStmt->execute([$targetId]);
            $targetRow = $targetStmt->fetch();

            if (!$targetRow) {
                $pdo->rollBack();
                send_error('NOT_FOUND', 'Không tìm thấy tài khoản cần phân quyền.', 404);
            }

            // Khoa cung tai khoan Admin duy nhat
            if ($targetRow['role'] === 'admin') {
                $pdo->rollBack();
                send_error(
                    'ADMIN_ACCOUNT_LOCKED',
                    'Không thể thay đổi vai trò hoặc khóa tài khoản Admin duy nhất của hệ thống.',
                    403
                );
            }

            // Khong cho phep kich hoat hoac doi quyen tai khoan dang cho Giao vu xac minh lien ket ho so
            if (($targetRow['account_status'] ?? 'active') === 'pending_verification') {
                $pdo->rollBack();
                send_error(
                    'PENDING_VERIFICATION_LOCKED',
                    'Tài khoản đang chờ xác minh liên kết hồ sơ học viên. Không thể kích hoạt hoặc phân quyền qua chức năng quản lý tài khoản thông thường.',
                    403
                );
            }

            $nextIsActive = $isActive !== null ? $isActive : (int) $targetRow['is_active'];
            $nextAccountStatus = $nextIsActive === 1 ? 'active' : 'disabled';

            $linkedTeacherId = null;
            $linkedStudentId = null;
            $newlyLinkedNote = '';

            // Xac minh ho so hien co (khong xoa ho so cu de bao toan lich su hoc tap / giang day)
            $curTeacherStmt = $pdo->prepare('SELECT id, teacher_code FROM teachers WHERE user_id = ? LIMIT 1 FOR UPDATE');
            $curTeacherStmt->execute([$targetId]);
            $curTeacher = $curTeacherStmt->fetch();
            if ($curTeacher) {
                $linkedTeacherId = (int) $curTeacher['id'];
            }

            $curStudentStmt = $pdo->prepare('SELECT id, student_code FROM students WHERE user_id = ? LIMIT 1 FOR UPDATE');
            $curStudentStmt->execute([$targetId]);
            $curStudent = $curStudentStmt->fetch();
            if ($curStudent) {
                $linkedStudentId = (int) $curStudent['id'];
            }

            if ($newRole === 'teacher' && $linkedTeacherId === null) {
                if ($teacherProfileId === null || $teacherProfileId <= 0) {
                    $pdo->rollBack();
                    send_error(
                        'TEACHER_PROFILE_REQUIRED',
                        'Tài khoản chưa liên kết hồ sơ giảng viên. Vui lòng chọn một hồ sơ giảng viên chưa gắn tài khoản trước khi chuyển sang vai trò Giáo viên.',
                        409
                    );
                }

                $candStmt = $pdo->prepare(
                    'SELECT id, user_id, teacher_code FROM teachers WHERE id = ? LIMIT 1 FOR UPDATE'
                );
                $candStmt->execute([$teacherProfileId]);
                $cand = $candStmt->fetch();
                if (!$cand) {
                    $pdo->rollBack();
                    send_error('PROFILE_NOT_FOUND', 'Không tìm thấy hồ sơ giảng viên được chọn.', 404);
                }
                if ($cand['user_id'] !== null && (int) $cand['user_id'] !== $targetId) {
                    $pdo->rollBack();
                    send_error('PROFILE_ALREADY_LINKED', 'Hồ sơ giảng viên này đã được liên kết với tài khoản khác.', 409);
                }

                $linkUpd = $pdo->prepare('UPDATE teachers SET user_id = ? WHERE id = ?');
                $linkUpd->execute([$targetId, $teacherProfileId]);
                $linkedTeacherId = (int) $cand['id'];
                $newlyLinkedNote = sprintf(' (liên kết hồ sơ GV %s)', $cand['teacher_code']);
            }

            if ($newRole === 'student' && $linkedStudentId === null) {
                if ($studentProfileId === null || $studentProfileId <= 0) {
                    $pdo->rollBack();
                    send_error(
                        'STUDENT_PROFILE_REQUIRED',
                        'Tài khoản chưa liên kết hồ sơ học viên. Vui lòng chọn một hồ sơ học viên chưa gắn tài khoản trước khi chuyển sang vai trò Học viên.',
                        409
                    );
                }

                $candStmt = $pdo->prepare(
                    'SELECT id, user_id, student_code FROM students WHERE id = ? LIMIT 1 FOR UPDATE'
                );
                $candStmt->execute([$studentProfileId]);
                $cand = $candStmt->fetch();
                if (!$cand) {
                    $pdo->rollBack();
                    send_error('PROFILE_NOT_FOUND', 'Không tìm thấy hồ sơ học viên được chọn.', 404);
                }
                if ($cand['user_id'] !== null && (int) $cand['user_id'] !== $targetId) {
                    $pdo->rollBack();
                    send_error('PROFILE_ALREADY_LINKED', 'Hồ sơ học viên này đã được liên kết với tài khoản khác.', 409);
                }

                $linkUpd = $pdo->prepare('UPDATE students SET user_id = ? WHERE id = ?');
                $linkUpd->execute([$targetId, $studentProfileId]);
                $linkedStudentId = (int) $cand['id'];
                $newlyLinkedNote = sprintf(' (liên kết hồ sơ HV %s)', $cand['student_code']);
            }

            $changed = ($newRole !== $targetRow['role']) || ($nextIsActive !== (int) $targetRow['is_active']);
            $versionBump = $changed ? 1 : 0;

            $stmt = $pdo->prepare(
                'UPDATE users
                 SET role = ?, is_active = ?, account_status = ?, session_version = session_version + ?
                 WHERE id = ?'
            );
            $stmt->execute([$newRole, $nextIsActive, $nextAccountStatus, $versionBump, $targetId]);
            $nextSessionVersion = (int) ($targetRow['session_version'] ?? 1) + $versionBump;

            $auditDetail = sprintf(
                'Đổi vai trò %s từ %s sang %s%s',
                $targetRow['email'],
                $targetRow['role'],
                $newRole,
                $newlyLinkedNote
            );
            if ($isActive !== null) {
                $auditDetail .= $isActive === 1 ? ' (kích hoạt)' : ' (tạm khóa)';
            }

            record_audit_log_strict(
                $pdo,
                $user,
                'UPDATE_USER_ROLE',
                'users',
                $targetId,
                $auditDetail
            );

            $pdo->commit();

            send_success([
                'id' => $targetId,
                'role' => $newRole,
                'isActive' => (bool) $nextIsActive,
                'accountStatus' => $nextAccountStatus,
                'sessionVersion' => $nextSessionVersion,
                'linkedTeacherId' => $linkedTeacherId,
                'linkedStudentId' => $linkedStudentId,
            ], 'Đã cập nhật phân quyền và đồng bộ hồ sơ tài khoản.');
        } catch (PDOException $e) {
            if ($pdo->inTransaction()) {
                $pdo->rollBack();
            }
            if ((int) ($e->errorInfo[1] ?? 0) === 1062) {
                send_error('PROFILE_ALREADY_LINKED', 'Hồ sơ nghiệp vụ đã được liên kết cho tài khoản khác.', 409);
            }
            error_log('[IFBBPRO update_user_role_pdo] ' . $e->getMessage());
            send_error('SERVER_ERROR', 'Không thể cập nhật phân quyền tài khoản.', 500);
        } catch (Throwable $e) {
            if ($pdo->inTransaction()) {
                $pdo->rollBack();
            }
            error_log('[IFBBPRO update_user_role] ' . $e->getMessage());
            send_error('SERVER_ERROR', 'Không thể cập nhật phân quyền tài khoản.', 500);
        }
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
            $stmt = $pdo->prepare(
                'SELECT id, invoice_id, amount, status, requested_by_user_id FROM refund_requests WHERE id = ? FOR UPDATE'
            );
            $stmt->execute([$refundId]);
            $refund = $stmt->fetch();

            if (!$refund) {
                $pdo->rollBack();
                send_error('NOT_FOUND', 'Không tìm thấy yêu cầu hoàn tiền.', 404);
            }

            if ((int) $refund['requested_by_user_id'] === (int) $user['id']) {
                $pdo->rollBack();
                send_error(
                    'SELF_APPROVAL_FORBIDDEN',
                    'Không được tự phê duyệt yêu cầu do mình tạo.',
                    403
                );
            }

            if ($refund['status'] !== 'pending') {
                $pdo->rollBack();
                send_error('ALREADY_DECIDED', 'Yêu cầu hoàn tiền này đã được xử lý trước đó.', 400);
            }

            if ($decision === 'approved') {
                $invStmt = $pdo->prepare('SELECT id, payment_status FROM tuition_invoices WHERE id = ? FOR UPDATE');
                $invStmt->execute([(int) $refund['invoice_id']]);
                $invRow = $invStmt->fetch();

                if (!$invRow) {
                    $pdo->rollBack();
                    send_error('NOT_FOUND', 'Không tìm thấy phiếu thu liên kết với yêu cầu hoàn tiền.', 404);
                }

                if ($invRow['payment_status'] === 'refunded') {
                    $pdo->rollBack();
                    send_error('ALREADY_REFUNDED', 'Phiếu thu này đã được hoàn tiền trước đó.', 409);
                }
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

            record_audit_log(
                $pdo,
                $user,
                $decision === 'approved' ? 'APPROVE_REFUND' : 'REJECT_REFUND',
                'refund_requests',
                $refundId,
                sprintf(
                    '%s yêu cầu hoàn tiền #%d (số tiền %s đ)',
                    $decision === 'approved' ? 'Phê duyệt' : 'Từ chối',
                    $refundId,
                    number_format((int) $refund['amount'], 0, ',', '.')
                )
            );

            send_success(
                ['id' => $refundId, 'status' => $decision],
                $decision === 'approved' ? 'Admin đã phê duyệt hoàn tiền.' : 'Admin đã từ chối yêu cầu hoàn tiền.'
            );
        } catch (Throwable $e) {
            if ($pdo->inTransaction()) {
                $pdo->rollBack();
            }
            error_log('[IFBBPRO refund_decision] ' . $e->getMessage());
            send_error('SERVER_ERROR', 'Không thể xử lý phê duyệt hoàn tiền.', 500);
        }
    }

    return false;
}
