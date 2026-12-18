<?php
declare(strict_types=1);

function utf8_char_length(string $value): int
{
    return function_exists('mb_strlen') ? mb_strlen($value, 'UTF-8') : strlen($value);
}

/**
 * @return array{
 *   valid: bool,
 *   fullName: string,
 *   email: string,
 *   phone: string,
 *   password: string,
 *   errors: array<string, list<string>>
 * }
 */
function validate_register_payload(array $body): array
{
    $fullName = preg_replace('/\s+/u', ' ', trim((string) ($body['fullName'] ?? ''))) ?? '';
    $email = strtolower(trim((string) ($body['email'] ?? '')));
    $rawPhone = (string) ($body['phone'] ?? '');
    $normalizedPhone = normalize_vn_phone($rawPhone);
    $password = (string) ($body['password'] ?? '');
    $passwordConfirm = (string) ($body['passwordConfirm'] ?? '');

    $errors = [];

    $nameLen = utf8_char_length($fullName);
    if ($fullName === '' || $nameLen < 2 || $nameLen > 120 || preg_match('/[\x00-\x1F\x7F]/u', $fullName) === 1) {
        $errors['fullName'] = ['Vui lòng nhập họ và tên hợp lệ (từ 2 đến 120 ký tự).'];
    }

    if ($email === '' || strlen($email) > 160 || filter_var($email, FILTER_VALIDATE_EMAIL) === false) {
        $errors['email'] = ['Vui lòng nhập địa chỉ email hợp lệ.'];
    }

    if ($normalizedPhone === null) {
        $errors['phone'] = ['Số điện thoại phải là số Việt Nam hợp lệ bắt đầu bằng 0 hoặc +84 (10–11 chữ số).'];
    }

    $passLen = utf8_char_length($password);
    $hasUppercase = preg_match('/\p{Lu}/u', $password) === 1;
    $hasSpecial = preg_match('/[^\p{L}\p{N}\s]/u', $password) === 1;
    if ($password === '' || trim($password) === '' || $passLen < 8 || $passLen > 128 || !$hasUppercase || !$hasSpecial) {
        $errors['password'] = ['Mật khẩu phải có từ 8 đến 128 ký tự, gồm ít nhất 1 chữ cái in hoa và 1 ký tự đặc biệt.'];
    }

    if ($passwordConfirm === '' || !hash_equals($password, $passwordConfirm)) {
        $errors['passwordConfirm'] = ['Mật khẩu xác nhận không khớp với mật khẩu đã nhập.'];
    }

    return [
        'valid' => count($errors) === 0,
        'fullName' => $fullName,
        'email' => $email,
        'phone' => $normalizedPhone ?? '',
        'password' => $password,
        'errors' => $errors,
    ];
}

function insert_new_student_with_unique_code(
    PDO $pdo,
    int $userId,
    string $fullName,
    string $phone,
    string $email
): array {
    $maxRetries = 5;
    for ($attempt = 1; $attempt <= $maxRetries; $attempt++) {
        $code = 'HV-' . strtoupper(bin2hex(random_bytes(3)));
        try {
            $stmt = $pdo->prepare(
                "INSERT INTO students (user_id, student_code, full_name, phone, email, status)
                 VALUES (?, ?, ?, ?, ?, 'active')"
            );
            $stmt->execute([$userId, $code, $fullName, $phone, $email]);
            return [
                'id' => (int) $pdo->lastInsertId(),
                'studentCode' => $code,
            ];
        } catch (PDOException $e) {
            $driverCode = (int) ($e->errorInfo[1] ?? 0);
            $msg = (string) $e->getMessage();
            if ($driverCode === 1062 && str_contains($msg, 'uq_students_code') && $attempt < $maxRetries) {
                continue;
            }
            throw $e;
        }
    }

    throw new RuntimeException('Unable to allocate unique student_code after maximum retries.');
}

function handle_auth_routes(PDO $pdo, string $method, string $path): bool
{
    if ($method === 'POST' && $path === '/auth/login') {
        $body = read_json_body();
        $email = strtolower(trim((string) ($body['email'] ?? '')));
        $password = (string) ($body['password'] ?? '');
        $clientIp = get_client_ip_for_rate_limit();

        assert_not_rate_limited($pdo, 'login_ip', $clientIp);
        if ($email !== '') {
            assert_not_rate_limited($pdo, 'login_ip_email', $clientIp . '|' . $email);
        }

        $fieldErrors = [];
        if ($email === '' || filter_var($email, FILTER_VALIDATE_EMAIL) === false) {
            $fieldErrors['email'] = ['Vui lòng nhập địa chỉ email hợp lệ.'];
        }
        if ($password === '' || utf8_char_length($password) > 128) {
            $fieldErrors['password'] = ['Vui lòng nhập mật khẩu hợp lệ.'];
        }
        if (count($fieldErrors) > 0) {
            send_error('VALIDATION_ERROR', 'Vui lòng kiểm tra lại thông tin đăng nhập.', 400, $fieldErrors);
        }

        cleanup_inactive_pending_registrations($pdo, $email);

        $stmt = $pdo->prepare(
            'SELECT id, email, password_hash, full_name, role, is_active, account_status, session_version FROM users WHERE email = ? LIMIT 1'
        );
        $stmt->execute([$email]);
        $row = $stmt->fetch();

        if ($row && ($row['account_status'] ?? 'active') === 'pending_verification') {
            record_rate_limit_attempt($pdo, 'login_ip', $clientIp, 12, 600, 600);
            record_rate_limit_attempt($pdo, 'login_ip_email', $clientIp . '|' . $email, 5, 600, 600);
            send_error(
                'ACCOUNT_PENDING_VERIFICATION',
                'Tài khoản đang chờ Giáo vụ xác minh liên kết hồ sơ học viên và chưa được kích hoạt.',
                403
            );
        }

        if (!$row || !password_verify($password, (string) $row['password_hash'])) {
            record_rate_limit_attempt($pdo, 'login_ip', $clientIp, 12, 600, 600);
            record_rate_limit_attempt($pdo, 'login_ip_email', $clientIp . '|' . $email, 5, 600, 600);
            send_error('INVALID_CREDENTIALS', 'Email hoặc mật khẩu không đúng.', 401);
        }

        if (!(bool) $row['is_active'] || ($row['account_status'] ?? 'active') !== 'active') {
            send_error('ACCOUNT_DISABLED', 'Tài khoản này đang bị Quản trị viên tạm khóa.', 403);
        }

        clear_rate_limit_bucket($pdo, 'login_ip_email', $clientIp . '|' . $email);

        $user = hydrate_user_context($pdo, $row);
        $token = issue_access_token($row);

        send_success([
            'token' => $token,
            'user' => $user,
        ], 'Đăng nhập thành công.');
    }

    if ($method === 'POST' && $path === '/auth/register') {
        $clientIp = get_client_ip_for_rate_limit();
        assert_not_rate_limited($pdo, 'register_ip', $clientIp);

        $body = read_json_body();
        $validated = validate_register_payload($body);

        if (!$validated['valid']) {
            record_rate_limit_attempt($pdo, 'register_ip', $clientIp, 10, 900, 900);
            send_error(
                'VALIDATION_ERROR',
                'Dữ liệu đăng ký chưa hợp lệ. Vui lòng kiểm tra các trường được đánh dấu.',
                400,
                $validated['errors']
            );
        }

        $fullName = $validated['fullName'];
        $email = $validated['email'];
        $phone = $validated['phone'];
        $password = $validated['password'];

        consume_rate_limit_or_fail($pdo, 'register_ip', $clientIp, 10, 900, 900);
        consume_rate_limit_or_fail($pdo, 'register_email', $email, 5, 900, 900);

        $authConfig = load_app_config()['auth'] ?? [];
        $emailVerificationEnabled = (bool) ($authConfig['email_verification_enabled'] ?? false);
        $allowLocalhostAutoActivate = (bool) ($authConfig['allow_unverified_localhost_signup'] ?? true);

        if ((!is_local_dev_host() || !$allowLocalhostAutoActivate) && !$emailVerificationEnabled) {
            send_error(
                'EMAIL_VERIFICATION_REQUIRED',
                'Hệ thống yêu cầu kích hoạt dịch vụ xác minh quyền sở hữu email trước khi mở đăng ký trực tuyến trên môi trường này.',
                503
            );
        }

        // Giai phong email cua cac yeu cau cho xac minh da qua han hoac bi tu choi truoc do
        cleanup_inactive_pending_registrations($pdo, $email);

        // Hash mat khau va khoa tam 256-bit truoc khi mo Transaction de khong giu row locks trong luc tinh Argon2id
        $activePasswordHash = hash_user_password($password);
        $lockedPlaceholderHash = hash_user_password(bin2hex(random_bytes(32)));

        $pdo->beginTransaction();
        try {
            // Kiem tra nhanh truoc khi INSERT
            $existingStmt = $pdo->prepare(
                'SELECT id, account_status FROM users WHERE email = ? LIMIT 1'
            );
            $existingStmt->execute([$email]);
            $existingUser = $existingStmt->fetch();

            if ($existingUser) {
                $pdo->rollBack();
                if (($existingUser['account_status'] ?? '') === 'pending_verification') {
                    send_error(
                        'EMAIL_PENDING_VERIFICATION',
                        'Email này đang có yêu cầu đăng ký chờ Giáo vụ xác minh hồ sơ học viên.',
                        409,
                        ['email' => ['Email này đang chờ Giáo vụ xác minh hồ sơ học viên.']]
                    );
                }
                send_error(
                    'EMAIL_ALREADY_EXISTS',
                    'Email này đã được đăng ký tài khoản trong hệ thống.',
                    409,
                    ['email' => ['Email này đã được đăng ký tài khoản.']]
                );
            }

            // Buoc 1: Giac khoa doc quyen tren uq_users_email TRUOC KHI khoa students (thu tu khoa don dieu users -> students, triet tieu 100% deadlock)
            $insInitialUser = $pdo->prepare(
                "INSERT INTO users (email, password_hash, full_name, role, is_active, account_status, verification_expires_at)
                 VALUES (?, ?, ?, 'student', 0, 'pending_verification', NULL)"
            );
            $insInitialUser->execute([$email, $lockedPlaceholderHash, $fullName]);
            $newUserId = (int) $pdo->lastInsertId();

            // Buoc 2: Kiem tra ho so hoc vien trung email (su dung index idx_students_email, utf8mb4_unicode_ci khong phan biet hoa thuong)
            $stuStmt = $pdo->prepare(
                'SELECT id, user_id, student_code FROM students WHERE email = ? OR LOWER(TRIM(email)) = ? ORDER BY id ASC FOR UPDATE'
            );
            $stuStmt->execute([$email, $email]);
            $matchingStudents = $stuStmt->fetchAll();

            // Truong hop A: Chua co bat ky ho so hoc vien nao trung email -> Kich hoat user student + tao ho so students moi
            if (count($matchingStudents) === 0) {
                $activateUser = $pdo->prepare(
                    "UPDATE users SET password_hash = ?, is_active = 1, account_status = 'active', verification_expires_at = NULL WHERE id = ?"
                );
                $activateUser->execute([$activePasswordHash, $newUserId]);

                $createdStudent = insert_new_student_with_unique_code(
                    $pdo,
                    $newUserId,
                    $fullName,
                    $phone,
                    $email
                );

                record_audit_log_strict(
                    $pdo,
                    ['id' => $newUserId, 'fullName' => $fullName, 'role' => 'student'],
                    'REGISTER_STUDENT_ACTIVE',
                    'students',
                    $createdStudent['id'],
                    sprintf(
                        'Đăng ký tài khoản học viên mới %s (%s - %s)',
                        $fullName,
                        $createdStudent['studentCode'],
                        $email
                    )
                );

                $userRow = [
                    'id' => $newUserId,
                    'email' => $email,
                    'full_name' => $fullName,
                    'role' => 'student',
                    'is_active' => 1,
                    'session_version' => 1,
                ];
                $hydratedUser = hydrate_user_context($pdo, $userRow);

                $pdo->commit();

                // Chi cap JWT sau khi transaction commit thanh cong va tai khoan da active
                $token = issue_access_token($userRow);
                send_success(
                    [
                        'status' => 'ACTIVE',
                        'token' => $token,
                        'user' => $hydratedUser,
                    ],
                    'Đăng ký tài khoản học viên thành công.',
                    201
                );
            }

            // Truong hop B (1 ho so students co user_id IS NULL) hoac Truong hop C (nhieu ho so hoac da lien ket):
            // Tuyet doi KHONG tu dong lien ket, KHONG tao ho so trung, KHONG luu mat khau cua nguoi chua xac minh, KHONG cap JWT!
            $isUnlinkedSingle = count($matchingStudents) === 1 && $matchingStudents[0]['user_id'] === null;
            $matchCase = $isUnlinkedSingle ? 'unlinked_single' : 'multiple_or_linked';
            $candidateStudentId = $isUnlinkedSingle ? (int) $matchingStudents[0]['id'] : null;

            $ttlHours = max(1, (int) ($authConfig['pending_verification_ttl_hours'] ?? 72));
            $expStmt = $pdo->prepare('SELECT DATE_ADD(NOW(), INTERVAL ? HOUR) AS expires_at');
            $expStmt->execute([$ttlHours]);
            $expiresAt = (string) $expStmt->fetchColumn();

            $updPendingExpiry = $pdo->prepare(
                'UPDATE users SET verification_expires_at = ? WHERE id = ?'
            );
            $updPendingExpiry->execute([$expiresAt, $newUserId]);

            $insLinkReq = $pdo->prepare(
                "INSERT INTO student_link_requests
                 (user_id, requested_email, requested_full_name, requested_phone, candidate_student_id, match_case, status, password_discarded, expires_at)
                 VALUES (?, ?, ?, ?, ?, ?, 'pending', 1, ?)"
            );
            $insLinkReq->execute([
                $newUserId,
                $email,
                $fullName,
                $phone,
                $candidateStudentId,
                $matchCase,
                $expiresAt,
            ]);
            $requestId = (int) $pdo->lastInsertId();

            record_audit_log_strict(
                $pdo,
                ['id' => $newUserId, 'fullName' => $fullName, 'role' => 'student'],
                'REGISTER_PENDING_VERIFICATION',
                'student_link_requests',
                $requestId,
                sprintf(
                    'Yêu cầu đăng ký %s trùng hồ sơ học viên (%s), chuyển chờ Giáo vụ xác minh #%d',
                    $email,
                    $matchCase,
                    $requestId
                )
            );

            $pdo->commit();

            send_success(
                [
                    'status' => 'PENDING_VERIFICATION',
                    'expiresAt' => $expiresAt,
                    'token' => null,
                    'user' => null,
                ],
                'Email này trùng với hồ sơ học viên tại trung tâm. Yêu cầu của bạn đã được chuyển tới Giáo vụ để xác minh danh tính trước khi kích hoạt tài khoản.',
                202
            );
        } catch (PDOException $e) {
            if ($pdo->inTransaction()) {
                $pdo->rollBack();
            }
            $driverCode = (int) ($e->errorInfo[1] ?? 0);
            if ($driverCode === 1062 || $driverCode === 1213) {
                $recheck = $pdo->prepare('SELECT account_status FROM users WHERE email = ? LIMIT 1');
                $recheck->execute([$email]);
                $recheckRow = $recheck->fetch();
                if ($driverCode === 1062 || $recheckRow) {
                    if (is_array($recheckRow) && ($recheckRow['account_status'] ?? '') === 'pending_verification') {
                        send_error(
                            'EMAIL_PENDING_VERIFICATION',
                            'Email này đang có yêu cầu đăng ký chờ Giáo vụ xác minh hồ sơ học viên.',
                            409,
                            ['email' => ['Email này đang chờ Giáo vụ xác minh hồ sơ học viên.']]
                        );
                    }
                    send_error(
                        'EMAIL_ALREADY_EXISTS',
                        'Email này đã được đăng ký tài khoản trong hệ thống.',
                        409,
                        ['email' => ['Email này đã được đăng ký tài khoản.']]
                    );
                }
            }
            error_log('[IFBBPRO register_pdo] ' . $e->getMessage());
            send_error('DATABASE_ERROR', 'Không thể hoàn tất đăng ký tài khoản lúc này. Vui lòng thử lại sau.', 500);
        } catch (Throwable $e) {
            if ($pdo->inTransaction()) {
                $pdo->rollBack();
            }
            error_log('[IFBBPRO register_err] ' . $e->getMessage());
            send_error('INTERNAL_ERROR', 'Lỗi nội bộ máy chủ khi xử lý đăng ký.', 500);
        }
    }

    if ($method === 'GET' && $path === '/auth/me') {
        $user = require_auth($pdo);
        send_success(['user' => $user]);
    }

    if ($method === 'POST' && $path === '/auth/logout') {
        require_auth($pdo);
        send_success(['loggedOut' => true], 'Đã đăng xuất.');
    }

    return false;
}
