<?php
declare(strict_types=1);

/**
 * CLI-only Admin Bootstrapper (BUG-06 fix).
 * Chi tao tai khoan Admin duy nhat khi he thong CHUA co Admin; tuyet doi khong ghi de hay reset mat khau.
 *
 * Usage:
 *   $env:IFBBPRO_ADMIN_EMAIL = "admin@example.com"
 *   $env:IFBBPRO_ADMIN_PASSWORD = "<StrongPassword!>"
 *   php backend-php/scripts/bootstrap-admin.php
 */

if (PHP_SAPI !== 'cli') {
    http_response_code(403);
    exit("Forbidden: CLI only.\n");
}

require_once __DIR__ . '/../config/database.php';
require_once __DIR__ . '/../middleware/cors.php';
require_once __DIR__ . '/../middleware/auth.php';
require_once __DIR__ . '/../middleware/audit.php';

$cliArgs = [];
foreach (array_slice($argv, 1) as $arg) {
    if (str_starts_with($arg, '--') && str_contains($arg, '=')) {
        [$k, $v] = explode('=', substr($arg, 2), 2);
        $cliArgs[$k] = $v;
    }
}

$email = strtolower(trim((string) ($cliArgs['email'] ?? getenv('IFBBPRO_ADMIN_EMAIL') ?: '')));
$password = (string) ($cliArgs['password'] ?? getenv('IFBBPRO_ADMIN_PASSWORD') ?: '');
$fullName = trim((string) ($cliArgs['name'] ?? getenv('IFBBPRO_ADMIN_FULLNAME') ?: 'Quản trị viên IFBBPRO (Admin)'));

try {
    $pdo = get_pdo();
    $existing = $pdo->query("SELECT id, email FROM users WHERE role = 'admin' LIMIT 1")->fetch();
    if ($existing) {
        fwrite(
            STDOUT,
            sprintf(
                "Admin account already exists (id=%d, email=%s); refusing to overwrite or reset password.\n",
                (int) $existing['id'],
                (string) $existing['email']
            )
        );
        exit(0);
    }

    if ($email === '' || strlen($email) > 160 || filter_var($email, FILTER_VALIDATE_EMAIL) === false) {
        fwrite(STDERR, "ERROR: Invalid or missing Admin email. Set IFBBPRO_ADMIN_EMAIL or --email=...\n");
        exit(1);
    }

    $passLen = function_exists('mb_strlen') ? mb_strlen($password, 'UTF-8') : strlen($password);
    $hasUpper = preg_match('/\p{Lu}/u', $password) === 1;
    $hasSpecial = preg_match('/[^\p{L}\p{N}\s]/u', $password) === 1;
    if ($password === '' || trim($password) === '' || $passLen < 8 || $passLen > 128 || !$hasUpper || !$hasSpecial) {
        fwrite(
            STDERR,
            "ERROR: Admin password must be 8..128 chars with at least 1 uppercase letter and 1 special char. Set IFBBPRO_ADMIN_PASSWORD.\n"
        );
        exit(1);
    }

    if ($fullName === '') {
        $fullName = 'Quản trị viên IFBBPRO (Admin)';
    }

    $hash = hash_user_password($password);

    $pdo->beginTransaction();
    $dupEmail = $pdo->prepare('SELECT id FROM users WHERE email = ? LIMIT 1 FOR UPDATE');
    $dupEmail->execute([$email]);
    if ($dupEmail->fetch()) {
        $pdo->rollBack();
        fwrite(STDERR, "ERROR: Email '{$email}' is already used by another account.\n");
        exit(1);
    }

    $ins = $pdo->prepare(
        "INSERT INTO users (email, password_hash, full_name, role, is_active, account_status, verification_expires_at)
         VALUES (?, ?, ?, 'admin', 1, 'active', NULL)"
    );
    $ins->execute([$email, $hash, $fullName]);
    $adminId = (int) $pdo->lastInsertId();

    record_audit_log_strict(
        $pdo,
        ['id' => $adminId, 'fullName' => $fullName, 'role' => 'admin'],
        'BOOTSTRAP_ADMIN',
        'users',
        $adminId,
        sprintf('Khởi tạo tài khoản Admin duy nhất qua CLI (%s)', $email)
    );

    $pdo->commit();
    fwrite(STDOUT, sprintf("Bootstrapped single Admin account successfully (id=%d, email=%s).\n", $adminId, $email));
    exit(0);
} catch (Throwable $e) {
    if (isset($pdo) && $pdo instanceof PDO && $pdo->inTransaction()) {
        $pdo->rollBack();
    }
    fwrite(STDERR, 'Bootstrap failed: ' . $e->getMessage() . "\n");
    exit(1);
}
