<?php
declare(strict_types=1);

function base64url_encode(string $data): string
{
    return rtrim(strtr(base64_encode($data), '+/', '-_'), '=');
}

function base64url_decode(string $data): string|false
{
    $remainder = strlen($data) % 4;
    if ($remainder > 0) {
        $data .= str_repeat('=', 4 - $remainder);
    }
    return base64_decode(strtr($data, '-_', '+/'), true);
}

function is_local_dev_host(): bool
{
    if (getenv('IFBBPRO_SIMULATE_NON_LOCALHOST') === '1') {
        return false;
    }
    $rawHost = strtolower((string) ($_SERVER['HTTP_HOST'] ?? 'localhost'));
    $host = preg_replace('/:\d+$/', '', $rawHost) ?? $rawHost;
    return in_array($host, ['localhost', '127.0.0.1', '[::1]', '::1'], true) || PHP_SAPI === 'cli';
}

function normalize_vn_phone(string $raw): ?string
{
    $trimmed = trim($raw);
    if ($trimmed === '') {
        return null;
    }
    $compact = preg_replace('/[\s\-]+/', '', $trimmed);
    if ($compact === null || $compact === '') {
        return null;
    }
    if (str_starts_with($compact, '+84')) {
        $compact = '0' . substr($compact, 3);
    }
    if (preg_match('/^0\d{9,10}$/', $compact) !== 1) {
        return null;
    }
    return $compact;
}

function hash_user_password(string $password): string
{
    if (defined('PASSWORD_ARGON2ID')) {
        return password_hash($password, PASSWORD_ARGON2ID);
    }
    // Chan cat ngam 72 byte neu moi truong PHP khong ho tro Argon2id va roi ve bcrypt
    if (strlen($password) > 72) {
        send_error(
            'VALIDATION_ERROR',
            'Mật khẩu vượt quá giới hạn 72 byte của thuật toán mã hóa hiện tại.',
            400,
            ['password' => ['Mật khẩu vượt quá giới hạn 72 byte của thuật toán mã hóa hiện tại.']]
        );
    }
    return password_hash($password, PASSWORD_BCRYPT);
}

/**
 * Don dep cac yeu cau dang ky cho xac minh da het han hoac da bi tu choi,
 * giai phong users.email de email khong bao gio bi giu vinh vien boi tai khoan chua xac minh,
 * dong thoi van bao toan 100% lich su trong student_link_requests va audit_logs (ON DELETE SET NULL).
 */
function cleanup_inactive_pending_registrations(PDO $pdo, ?string $email = null): void
{
    $ownTx = !$pdo->inTransaction();
    if ($ownTx) {
        $pdo->beginTransaction();
    }

    try {
        if ($email !== null && $email !== '') {
            $expReq = $pdo->prepare(
                "UPDATE student_link_requests
                 SET status = 'expired', note = COALESCE(note, 'Yêu cầu xác minh đã hết hạn.')
                 WHERE status = 'pending' AND expires_at <= NOW() AND requested_email = ?"
            );
            $expReq->execute([$email]);

            $delUsers = $pdo->prepare(
                "DELETE u FROM users u
                 WHERE u.account_status = 'pending_verification'
                   AND u.email = ?
                   AND (
                     (u.verification_expires_at IS NOT NULL AND u.verification_expires_at <= NOW())
                     OR NOT EXISTS (
                       SELECT 1 FROM student_link_requests slr
                       WHERE slr.user_id = u.id AND slr.status = 'pending' AND slr.expires_at > NOW()
                     )
                   )"
            );
            $delUsers->execute([$email]);
        } else {
            $pdo->exec(
                "UPDATE student_link_requests
                 SET status = 'expired', note = COALESCE(note, 'Yêu cầu xác minh đã hết hạn.')
                 WHERE status = 'pending' AND expires_at <= NOW()"
            );

            $pdo->exec(
                "DELETE u FROM users u
                 WHERE u.account_status = 'pending_verification'
                   AND (
                     (u.verification_expires_at IS NOT NULL AND u.verification_expires_at <= NOW())
                     OR NOT EXISTS (
                       SELECT 1 FROM student_link_requests slr
                       WHERE slr.user_id = u.id AND slr.status = 'pending' AND slr.expires_at > NOW()
                     )
                   )"
            );
        }

        if ($ownTx) {
            $pdo->commit();
        }
    } catch (Throwable $e) {
        if ($ownTx && $pdo->inTransaction()) {
            $pdo->rollBack();
        }
        error_log('[IFBBPRO cleanup_pending] ' . $e->getMessage());
    }
}

function reject_pending_link_request(PDO $pdo, int $requestId, ?int $reviewerUserId, string $note): void
{
    $ownTx = !$pdo->inTransaction();
    if ($ownTx) {
        $pdo->beginTransaction();
    }

    try {
        $stmt = $pdo->prepare(
            'SELECT id, user_id, requested_email, status FROM student_link_requests WHERE id = ? FOR UPDATE'
        );
        $stmt->execute([$requestId]);
        $req = $stmt->fetch();
        if (!$req || $req['status'] !== 'pending') {
            if ($ownTx && $pdo->inTransaction()) {
                $pdo->rollBack();
            }
            return;
        }

        $upd = $pdo->prepare(
            "UPDATE student_link_requests
             SET status = 'rejected', reviewed_by_user_id = ?, reviewed_at = NOW(), note = ?
             WHERE id = ?"
        );
        $upd->execute([$reviewerUserId, $note, $requestId]);

        if ($req['user_id'] !== null) {
            $delUser = $pdo->prepare(
                "DELETE FROM users WHERE id = ? AND account_status = 'pending_verification'"
            );
            $delUser->execute([(int) $req['user_id']]);
        }

        if ($ownTx) {
            $pdo->commit();
        }
    } catch (Throwable $e) {
        if ($ownTx && $pdo->inTransaction()) {
            $pdo->rollBack();
        }
        throw $e;
    }
}

function get_jwt_secret(): string
{
    $secret = trim((string) (load_app_config()['auth']['jwt_secret'] ?? ''));
    if ($secret === '') {
        send_error('SERVER_MISCONFIGURED', 'Chưa cấu hình khóa bảo mật phiên đăng nhập.', 500);
    }

    $defaultPlaceholder = 'ifbbpro_local_dev_secret_change_in_production';
    $isLocalHost = is_local_dev_host();

    if (!$isLocalHost && $secret === $defaultPlaceholder) {
        send_error('SERVER_MISCONFIGURED', 'Khóa JWT mặc định không được phép sử dụng trên môi trường không phải localhost.', 500);
    }

    return $secret;
}

function is_valid_ymd_date(string $value): bool
{
    if (preg_match('/^\d{4}-\d{2}-\d{2}$/', $value) !== 1) {
        return false;
    }
    $dt = DateTimeImmutable::createFromFormat('!Y-m-d', $value);
    return $dt !== false && $dt->format('Y-m-d') === $value;
}

function issue_access_token(array $user): string
{
    $auth = load_app_config()['auth'];
    $secret = get_jwt_secret();
    $now = time();

    $header = base64url_encode(json_encode(['alg' => 'HS256', 'typ' => 'JWT']));
    $payload = base64url_encode(json_encode([
        'sub' => (int) $user['id'],
        'email' => (string) $user['email'],
        'role' => (string) $user['role'],
        'ver' => (int) ($user['session_version'] ?? 1),
        'iat' => $now,
        'exp' => $now + (int) $auth['token_ttl_seconds'],
    ]));

    $signature = base64url_encode(
        hash_hmac('sha256', "{$header}.{$payload}", $secret, true)
    );

    return "{$header}.{$payload}.{$signature}";
}

function verify_access_token(string $token): ?array
{
    $parts = explode('.', $token);
    if (count($parts) !== 3) {
        return null;
    }

    [$headerB64, $payloadB64, $sigB64] = $parts;
    $headerRaw = base64url_decode($headerB64);
    if ($headerRaw === false) {
        return null;
    }
    $header = json_decode($headerRaw, true);
    if (!is_array($header) || ($header['alg'] ?? null) !== 'HS256') {
        return null;
    }

    $secret = get_jwt_secret();
    $expectedSig = base64url_encode(hash_hmac('sha256', "{$headerB64}.{$payloadB64}", $secret, true));

    if (!hash_equals($expectedSig, $sigB64)) {
        return null;
    }

    $payloadRaw = base64url_decode($payloadB64);
    if ($payloadRaw === false) {
        return null;
    }

    $payload = json_decode($payloadRaw, true);
    if (!is_array($payload) || !isset($payload['sub'], $payload['exp'])) {
        return null;
    }

    if ((int) $payload['exp'] < time()) {
        return null;
    }

    return $payload;
}

function extract_bearer_token(): ?string
{
    $header = $_SERVER['HTTP_AUTHORIZATION'] ?? $_SERVER['REDIRECT_HTTP_AUTHORIZATION'] ?? '';
    if ($header === '' && function_exists('apache_request_headers')) {
        $headers = apache_request_headers();
        foreach ($headers as $key => $val) {
            if (strtolower((string) $key) === 'authorization') {
                $header = (string) $val;
                break;
            }
        }
    }

    if (preg_match('/^Bearer\s+(.+)$/i', trim($header), $matches) === 1) {
        return trim($matches[1]);
    }
    return null;
}

function hydrate_user_context(PDO $pdo, array $userRow): array
{
    $userId = (int) $userRow['id'];
    $role = (string) $userRow['role'];
    $teacherId = null;
    $studentId = null;
    $assignedClassIds = [];

    if ($role === 'teacher') {
        $stmt = $pdo->prepare('SELECT id FROM teachers WHERE user_id = ? LIMIT 1');
        $stmt->execute([$userId]);
        $row = $stmt->fetch();
        if ($row) {
            $teacherId = (int) $row['id'];
            $clsStmt = $pdo->prepare('SELECT id FROM classes WHERE teacher_id = ? ORDER BY id ASC');
            $clsStmt->execute([$teacherId]);
            $assignedClassIds = array_map(static fn($r) => (int) $r['id'], $clsStmt->fetchAll());
        }
    } elseif ($role === 'student') {
        $stmt = $pdo->prepare('SELECT id FROM students WHERE user_id = ? LIMIT 1');
        $stmt->execute([$userId]);
        $row = $stmt->fetch();
        if ($row) {
            $studentId = (int) $row['id'];
            $clsStmt = $pdo->prepare(
                "SELECT class_id FROM enrollments WHERE student_id = ? AND status IN ('confirmed', 'pending') ORDER BY class_id ASC"
            );
            $clsStmt->execute([$studentId]);
            $assignedClassIds = array_map(static fn($r) => (int) $r['class_id'], $clsStmt->fetchAll());
        }
    }

    return [
        'id' => $userId,
        'email' => (string) $userRow['email'],
        'fullName' => (string) $userRow['full_name'],
        'role' => $role,
        'isActive' => (bool) $userRow['is_active'],
        'teacherId' => $teacherId,
        'studentId' => $studentId,
        'assignedClassIds' => $assignedClassIds,
    ];
}

function require_auth(PDO $pdo): array
{
    $token = extract_bearer_token();
    if ($token === null) {
        send_error('UNAUTHORIZED', 'Bạn cần đăng nhập để truy cập tài nguyên này.', 401);
    }

    $payload = verify_access_token($token);
    if ($payload === null) {
        send_error('INVALID_TOKEN', 'Phiên đăng nhập không hợp lệ hoặc đã hết hạn.', 401);
    }

    $stmt = $pdo->prepare(
        'SELECT id, email, full_name, role, is_active, account_status, session_version FROM users WHERE id = ? LIMIT 1'
    );
    $stmt->execute([(int) $payload['sub']]);
    $userRow = $stmt->fetch();

    if (!$userRow || !(bool) $userRow['is_active'] || ($userRow['account_status'] ?? 'active') !== 'active') {
        send_error('ACCOUNT_DISABLED', 'Tài khoản không tồn tại, chưa xác minh hoặc đã bị khóa.', 401);
    }

    $tokenRole = (string) ($payload['role'] ?? '');
    $tokenVer = isset($payload['ver']) ? (int) $payload['ver'] : null;
    $dbVer = (int) ($userRow['session_version'] ?? 1);
    if ($tokenRole !== (string) $userRow['role'] || ($tokenVer !== null && $tokenVer !== $dbVer)) {
        send_error(
            'SESSION_INVALIDATED',
            'Quyền hoặc trạng thái phiên đăng nhập đã thay đổi. Vui lòng đăng nhập lại.',
            401
        );
    }

    return hydrate_user_context($pdo, $userRow);
}

function require_roles(array $user, array $allowedRoles): void
{
    if (!in_array($user['role'], $allowedRoles, true)) {
        send_error(
            'FORBIDDEN',
            sprintf('Vai trò "%s" không có quyền thực hiện thao tác này.', $user['role']),
            403
        );
    }
}

function assert_can_write_teacher_class(PDO $pdo, array $user, int $classId): void
{
    require_roles($user, ['admin', 'teacher']);
    if ($user['role'] === 'admin') {
        $exists = $pdo->prepare('SELECT id FROM classes WHERE id = ? LIMIT 1');
        $exists->execute([$classId]);
        if (!$exists->fetch()) {
            send_error('NOT_FOUND', 'Không tìm thấy lớp học.', 404);
        }
        return;
    }

    if ($user['teacherId'] === null) {
        send_error('FORBIDDEN', 'Tài khoản chưa liên kết hồ sơ giảng viên.', 403);
    }

    $stmt = $pdo->prepare('SELECT id FROM classes WHERE id = ? AND teacher_id = ? LIMIT 1');
    $stmt->execute([$classId, $user['teacherId']]);
    if (!$stmt->fetch()) {
        send_error(
            'CLASS_ACCESS_DENIED',
            'Giáo viên chỉ được phép truy cập và thao tác trên lớp mình phụ trách.',
            403
        );
    }
}

function assert_can_view_teacher_class(PDO $pdo, array $user, int $classId): void
{
    require_roles($user, ['admin', 'staff', 'teacher']);
    if ($user['role'] === 'admin' || $user['role'] === 'staff') {
        $exists = $pdo->prepare('SELECT id FROM classes WHERE id = ? LIMIT 1');
        $exists->execute([$classId]);
        if (!$exists->fetch()) {
            send_error('NOT_FOUND', 'Không tìm thấy lớp học.', 404);
        }
        return;
    }

    assert_can_write_teacher_class($pdo, $user, $classId);
}

function assert_student_enrolled_class(PDO $pdo, int $studentId, int $classId): int
{
    $stmt = $pdo->prepare(
        "SELECT id FROM enrollments WHERE student_id = ? AND class_id = ? AND status IN ('confirmed', 'pending') LIMIT 1"
    );
    $stmt->execute([$studentId, $classId]);
    $row = $stmt->fetch();

    if (!$row) {
        send_error(
            'CLASS_ACCESS_DENIED',
            'Học viên chỉ được xem và điểm danh trên lớp đã ghi danh.',
            403
        );
    }

    return (int) $row['id'];
}
