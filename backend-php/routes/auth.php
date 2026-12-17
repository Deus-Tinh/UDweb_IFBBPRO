<?php
declare(strict_types=1);

function handle_auth_routes(PDO $pdo, string $method, string $path): bool
{
    if ($method === 'POST' && $path === '/auth/login') {
        $body = read_json_body();
        $email = strtolower(trim((string) ($body['email'] ?? '')));
        $password = (string) ($body['password'] ?? '');

        if ($email === '' || $password === '') {
            send_error('VALIDATION_ERROR', 'Vui lòng nhập đầy đủ email và mật khẩu.', 400);
        }

        $stmt = $pdo->prepare(
            'SELECT id, email, password_hash, full_name, role, is_active FROM users WHERE LOWER(email) = ? LIMIT 1'
        );
        $stmt->execute([$email]);
        $row = $stmt->fetch();

        if (!$row || !password_verify($password, (string) $row['password_hash'])) {
            send_error('INVALID_CREDENTIALS', 'Email hoặc mật khẩu không đúng.', 401);
        }

        if (!(bool) $row['is_active']) {
            send_error('ACCOUNT_DISABLED', 'Tài khoản này đang bị tạm khóa.', 403);
        }

        $user = hydrate_user_context($pdo, $row);
        $token = issue_access_token($row);

        send_success([
            'token' => $token,
            'user' => $user,
        ], 'Đăng nhập thành công.');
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
