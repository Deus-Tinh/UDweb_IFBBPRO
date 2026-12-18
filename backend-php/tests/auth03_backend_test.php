<?php
declare(strict_types=1);

/**
 * AUTH03-B Automated Backend, Security & MySQL Integrity Test Suite
 * Tests real PHP functions, MySQL transactions/rollbacks, concurrency,
 * rate limiting, pending verification lifecycle, and AUTH01/AUTH02 regressions.
 */

require_once __DIR__ . '/../config/database.php';
require_once __DIR__ . '/../middleware/cors.php';
require_once __DIR__ . '/../middleware/auth.php';
require_once __DIR__ . '/../middleware/audit.php';
if (is_file(__DIR__ . '/../middleware/rate_limit.php')) {
    require_once __DIR__ . '/../middleware/rate_limit.php';
}

$apiBase = getenv('IFBBPRO_TEST_API_BASE') ?: '';
$configuredDbName = (string) (load_app_config()['db']['name'] ?? '');
if (
    $configuredDbName === 'ifbbpro_center' ||
    (!str_ends_with($configuredDbName, '_qa') && !str_ends_with($configuredDbName, '_test'))
) {
    fwrite(
        STDERR,
        "REFUSED: auth03_backend_test.php must ONLY run against an isolated *_qa or *_test database (got '{$configuredDbName}'). Use backend-php\\tests\\run-qa-tests.ps1.\n"
    );
    exit(1);
}
if ($apiBase === '' || str_contains($apiBase, '/ifbbpro-api')) {
    fwrite(
        STDERR,
        "REFUSED: IFBBPRO_TEST_API_BASE must point to an isolated QA PHP server (not Apache /ifbbpro-api). Use backend-php\\tests\\run-qa-tests.ps1.\n"
    );
    exit(1);
}

$passed = 0;
$failed = 0;

function assert_true(bool $condition, string $label): void
{
    global $passed, $failed;
    if ($condition) {
        $passed++;
        echo "[PASS] {$label}\n";
    } else {
        $failed++;
        echo "[FAIL] {$label}\n";
    }
}

/**
 * @return array{status:int, body:array<string,mixed>, raw:string}
 */
function http_json(string $method, string $path, ?array $payload = null, ?string $token = null, array $extraHeaders = []): array
{
    global $apiBase;
    $headers = ['Content-Type: application/json', 'Accept: application/json'];
    if ($token !== null) {
        $headers[] = 'Authorization: Bearer ' . $token;
    }
    foreach ($extraHeaders as $h) {
        $headers[] = $h;
    }

    $opts = [
        'http' => [
            'method' => $method,
            'header' => implode("\r\n", $headers),
            'ignore_errors' => true,
            'timeout' => 10,
        ],
    ];
    if ($payload !== null) {
        $opts['http']['content'] = json_encode($payload, JSON_UNESCAPED_UNICODE);
    }

    $ctx = stream_context_create($opts);
    $raw = (string) @file_get_contents(rtrim($apiBase, '/') . $path, false, $ctx);
    $status = 0;
    if (isset($http_response_header) && is_array($http_response_header)) {
        foreach ($http_response_header as $line) {
            if (preg_match('#^HTTP/\S+\s+(\d{3})#', $line, $m) === 1) {
                $status = (int) $m[1];
            }
        }
    }
    $decoded = json_decode($raw, true);
    return [
        'status' => $status,
        'body' => is_array($decoded) ? $decoded : [],
        'raw' => $raw,
    ];
}

$pdo = get_pdo();
$runTag = 'auth03_' . bin2hex(random_bytes(3));
$createdEmails = [];
$createdStudentIds = [];

$cleanup = static function () use ($pdo, &$createdEmails, &$createdStudentIds): void {
    if (!empty($createdEmails)) {
        $in = implode(',', array_fill(0, count($createdEmails), '?'));
        $stmt = $pdo->prepare("DELETE FROM student_link_requests WHERE requested_email IN ({$in})");
        $stmt->execute($createdEmails);

        $stmtS = $pdo->prepare("DELETE FROM students WHERE email IN ({$in})");
        $stmtS->execute($createdEmails);

        $stmtA = $pdo->prepare("DELETE FROM audit_logs WHERE detail LIKE '%auth03_%'");
        $stmtA->execute();

        $stmtU = $pdo->prepare("DELETE FROM users WHERE email IN ({$in})");
        $stmtU->execute($createdEmails);
    }
    if (!empty($createdStudentIds)) {
        $inIds = implode(',', array_map('intval', $createdStudentIds));
        $pdo->exec("DELETE FROM students WHERE id IN ({$inIds})");
    }
    $pdo->exec("DELETE FROM auth_rate_limits");
};

try {
    $pdo->exec("DELETE FROM auth_rate_limits");

    // 1. Unit checks: helper functions exist (phone normalization, Argon2id hashing, strict audit rollback)
    assert_true(function_exists('normalize_vn_phone'), 'Helper normalize_vn_phone() exists');
    assert_true(function_exists('hash_user_password'), 'Helper hash_user_password() exists');
    assert_true(function_exists('record_audit_log_strict'), 'Helper record_audit_log_strict() exists');
    assert_true(function_exists('cleanup_inactive_pending_registrations'), 'Helper cleanup_inactive_pending_registrations() exists');

    if (function_exists('normalize_vn_phone')) {
        assert_true(normalize_vn_phone('+84 912-345-678') === '0912345678', 'Normalizes +84 with spaces/hyphens to 0912345678');
        assert_true(normalize_vn_phone('0912 345 678') === '0912345678', 'Normalizes 0xxx with spaces to 0912345678');
        assert_true(normalize_vn_phone('12345') === null, 'Rejects invalid short phone');
    }

    if (function_exists('hash_user_password')) {
        $longPass = 'Ifbbpro_Secure_Passphrase_2026_Long_' . str_repeat('X', 60); // > 72 bytes
        $hash = hash_user_password($longPass);
        assert_true(str_starts_with($hash, '$argon2id$'), 'Uses PASSWORD_ARGON2ID when available');
        assert_true(password_verify($longPass, $hash), 'Verifies >72-byte password accurately');
        assert_true(!password_verify($longPass . 'Y', $hash), 'Does NOT truncate password at 72 bytes');
    }

    // 2. Strict audit log transaction rollback test
    if (function_exists('record_audit_log_strict')) {
        $rollbackEmail = "{$runTag}_rollback@ifbbpro.edu.vn";
        $createdEmails[] = $rollbackEmail;
        $rolledBack = false;
        $pdo->beginTransaction();
        try {
            $ins = $pdo->prepare("INSERT INTO users (email, password_hash, full_name, role, is_active, account_status) VALUES (?, 'x', 'Rollback Test', 'student', 1, 'active')");
            $ins->execute([$rollbackEmail]);
            $tmpUid = (int) $pdo->lastInsertId();
            // Force FK violation on actor_user_id (non-existent user id 999999999) to prove record_audit_log_strict throws!
            record_audit_log_strict($pdo, ['id' => 999999999, 'fullName' => 'Ghost', 'role' => 'student'], 'TEST_FAIL', 'users', $tmpUid, 'Should fail FK');
            $pdo->commit();
        } catch (Throwable) {
            if ($pdo->inTransaction()) {
                $pdo->rollBack();
            }
            $rolledBack = true;
        }
        $chk = $pdo->prepare('SELECT COUNT(*) FROM users WHERE email = ?');
        $chk->execute([$rollbackEmail]);
        assert_true($rolledBack && (int) $chk->fetchColumn() === 0, 'Transaction rolls back user creation when record_audit_log_strict fails');
    }

    // 3. Case A: Brand new student registration (valid >=15 char password, attempts privilege escalation role=admin)
    $emailA = "{$runTag}_casea@ifbbpro.edu.vn";
    $createdEmails[] = $emailA;
    $passA = 'HocVienMoi_Ifbbpro_2026!@#';
    $resA = http_json('POST', '/auth/register', [
        'fullName' => 'Học Viên Mới Case A',
        'email' => strtoupper($emailA),
        'phone' => '+84 918-222-333',
        'password' => $passA,
        'passwordConfirm' => $passA,
        'role' => 'admin',
        'isActive' => 1,
    ]);
    assert_true($resA['status'] === 201, 'Case A returns HTTP 201 Created (got ' . $resA['status'] . ')');
    assert_true(($resA['body']['data']['status'] ?? '') === 'ACTIVE', 'Case A status is ACTIVE');
    assert_true(!empty($resA['body']['data']['token']), 'Case A issues JWT after commit');
    assert_true(($resA['body']['data']['user']['role'] ?? '') === 'student', 'Privilege escalation blocked: role forced to student');

    if (!empty($resA['body']['data']['token'])) {
        $meRes = http_json('GET', '/auth/me', null, (string) $resA['body']['data']['token']);
        assert_true($meRes['status'] === 200 && ($meRes['body']['data']['user']['email'] ?? '') === $emailA, 'GET /auth/me succeeds with Case A JWT');
    }

    $stuStmt = $pdo->prepare('SELECT user_id, phone, student_code FROM students WHERE email = ?');
    $stuStmt->execute([$emailA]);
    $stuRow = $stuStmt->fetch();
    assert_true(is_array($stuRow) && $stuRow['phone'] === '0918222333' && $stuRow['user_id'] !== null, 'Case A creates linked student with normalized phone 0918222333');

    // Verify audit_logs contains NO password or JWT
    $audStmt = $pdo->prepare("SELECT detail FROM audit_logs WHERE action = 'REGISTER_STUDENT_ACTIVE' ORDER BY id DESC LIMIT 1");
    $audStmt->execute();
    $audDetail = (string) $audStmt->fetchColumn();
    assert_true($audDetail !== '' && !str_contains($audDetail, $passA), 'Audit log recorded for Case A and contains NO plaintext password');

    // 4. Duplicate email registration -> 409 EMAIL_ALREADY_EXISTS
    $resDup = http_json('POST', '/auth/register', [
        'fullName' => 'Trùng Email',
        'email' => $emailA,
        'phone' => '0918222444',
        'password' => $passA,
        'passwordConfirm' => $passA,
    ]);
    assert_true($resDup['status'] === 409 && ($resDup['body']['code'] ?? '') === 'EMAIL_ALREADY_EXISTS', 'Duplicate email returns 409 EMAIL_ALREADY_EXISTS');

    // 5. Validation errors: short password (<8 chars), missing uppercase, missing special char, mismatched confirm, bad email & phone
    $pdo->exec("DELETE FROM auth_rate_limits");
    $resInvalid = http_json('POST', '/auth/register', [
        'fullName' => 'A',
        'email' => 'not-an-email',
        'phone' => '123',
        'password' => 'Abc!12',
        'passwordConfirm' => 'Different123!',
    ]);
    $errDetails = $resInvalid['body']['details'] ?? [];
    assert_true(
        $resInvalid['status'] === 400 &&
        isset($errDetails['fullName'], $errDetails['email'], $errDetails['phone'], $errDetails['password'], $errDetails['passwordConfirm']),
        'Validation returns 400 with field-level details for fullName, email, phone, password (<8), passwordConfirm'
    );

    $pdo->exec("DELETE FROM auth_rate_limits");
    $resNoUpper = http_json('POST', '/auth/register', [
        'fullName' => 'Học Viên Test',
        'email' => "{$runTag}_noupper@ifbbpro.edu.vn",
        'phone' => '0918222333',
        'password' => 'matkhau!123',
        'passwordConfirm' => 'matkhau!123',
    ]);
    assert_true(
        $resNoUpper['status'] === 400 && isset($resNoUpper['body']['details']['password']),
        'Validation rejects password without uppercase letter (400)'
    );

    $pdo->exec("DELETE FROM auth_rate_limits");
    $resNoSpecial = http_json('POST', '/auth/register', [
        'fullName' => 'Học Viên Test',
        'email' => "{$runTag}_nospecial@ifbbpro.edu.vn",
        'phone' => '0918222333',
        'password' => 'MatKhau1234',
        'passwordConfirm' => 'MatKhau1234',
    ]);
    assert_true(
        $resNoSpecial['status'] === 400 && isset($resNoSpecial['body']['details']['password']),
        'Validation rejects password without special character (400)'
    );

    // 6. Case B: Existing student record with user_id IS NULL -> MUST NOT auto-link, MUST return 202 PENDING_VERIFICATION, MUST discard password, MUST block login & admin normal activation
    $pdo->exec("DELETE FROM auth_rate_limits");
    $emailB = "{$runTag}_caseb@ifbbpro.edu.vn";
    $createdEmails[] = $emailB;
    $insPreStu = $pdo->prepare("INSERT INTO students (user_id, student_code, full_name, phone, email, status) VALUES (NULL, ?, 'Hồ Sơ Cũ Giáo Vụ Tạo', '0909111222', ?, 'active')");
    $insPreStu->execute(['HV-B' . strtoupper(substr(bin2hex(random_bytes(2)), 0, 4)), $emailB]);
    $preStuId = (int) $pdo->lastInsertId();
    $createdStudentIds[] = $preStuId;

    $attackerPass = 'Unverified_Requester_Pass_2026!';
    $resB = http_json('POST', '/auth/register', [
        'fullName' => 'Người Đăng Ký Chưa Xác Minh',
        'email' => $emailB,
        'phone' => '0909111222',
        'password' => $attackerPass,
        'passwordConfirm' => $attackerPass,
    ]);
    assert_true($resB['status'] === 202 && ($resB['body']['data']['status'] ?? '') === 'PENDING_VERIFICATION', 'Case B returns 202 PENDING_VERIFICATION (got ' . $resB['status'] . ' ' . $resB['raw'] . ')');
    assert_true(empty($resB['body']['data']['token']), 'Case B issues NO JWT');

    $chkStuB = $pdo->prepare('SELECT COUNT(*) AS cnt, MAX(user_id) AS uid FROM students WHERE email = ?');
    $chkStuB->execute([$emailB]);
    $rowStuB = $chkStuB->fetch();
    assert_true((int) $rowStuB['cnt'] === 1 && $rowStuB['uid'] === null, 'Case B does NOT auto-link user_id and creates NO duplicate student row');

    $chkUserB = $pdo->prepare('SELECT id, password_hash, is_active, account_status, verification_expires_at FROM users WHERE email = ?');
    $chkUserB->execute([$emailB]);
    $userRowB = $chkUserB->fetch();
    assert_true(
        is_array($userRowB) &&
        (int) $userRowB['is_active'] === 0 &&
        $userRowB['account_status'] === 'pending_verification' &&
        $userRowB['verification_expires_at'] !== null &&
        !password_verify($attackerPass, (string) $userRowB['password_hash']),
        'Case B sets account_status=pending_verification, sets expiry, and NEVER stores unverified requester password'
    );

    // Login attempt on Case B -> 403 ACCOUNT_PENDING_VERIFICATION
    $loginB = http_json('POST', '/auth/login', ['email' => $emailB, 'password' => $attackerPass]);
    assert_true($loginB['status'] === 403 && ($loginB['body']['code'] ?? '') === 'ACCOUNT_PENDING_VERIFICATION', 'Login to pending_verification account is blocked with 403 ACCOUNT_PENDING_VERIFICATION');

    // Admin normal role/activation endpoint MUST NOT allow activating pending_verification account
    $pdo->exec("DELETE FROM auth_rate_limits");
    // Forge valid admin JWT locally via issue_access_token to test admin guard without needing admin plaintext password
    $adminRow = $pdo->query("SELECT id, email, role FROM users WHERE role = 'admin' LIMIT 1")->fetch();
    $adminToken = issue_access_token($adminRow);
    if (is_array($userRowB)) {
        $admActivate = http_json('PATCH', '/admin/users/' . (int) $userRowB['id'] . '/role', [
            'role' => 'student',
            'isActive' => true,
        ], $adminToken);
        assert_true(
            $admActivate['status'] === 403 && ($admActivate['body']['code'] ?? '') === 'PENDING_VERIFICATION_LOCKED',
            'Admin normal user management CANNOT activate pending_verification account (403 PENDING_VERIFICATION_LOCKED)'
        );
    }

    // 7. Pending verification expiration releases email while preserving student_link_requests history!
    if (is_array($userRowB) && function_exists('cleanup_inactive_pending_registrations')) {
        $pdo->prepare("UPDATE users SET verification_expires_at = DATE_SUB(NOW(), INTERVAL 1 HOUR) WHERE id = ?")->execute([(int) $userRowB['id']]);
        $pdo->prepare("UPDATE student_link_requests SET expires_at = DATE_SUB(NOW(), INTERVAL 1 HOUR) WHERE requested_email = ?")->execute([$emailB]);
        cleanup_inactive_pending_registrations($pdo, $emailB);

        $afterExpUser = $pdo->prepare('SELECT COUNT(*) FROM users WHERE email = ?');
        $afterExpUser->execute([$emailB]);
        $afterExpReq = $pdo->prepare("SELECT status, user_id FROM student_link_requests WHERE requested_email = ? ORDER BY id DESC LIMIT 1");
        $afterExpReq->execute([$emailB]);
        $reqHistory = $afterExpReq->fetch();
        assert_true(
            (int) $afterExpUser->fetchColumn() === 0 &&
            is_array($reqHistory) &&
            $reqHistory['status'] === 'expired' &&
            $reqHistory['user_id'] === null,
            'Expired pending verification releases users.email while preserving student_link_requests history (status=expired)'
        );
    }

    // 8. Case C: Multiple student records with same email -> 202 PENDING_VERIFICATION with match_case=multiple_or_linked & candidate_student_id IS NULL
    $pdo->exec("DELETE FROM auth_rate_limits");
    $emailC = "{$runTag}_casec@ifbbpro.edu.vn";
    $createdEmails[] = $emailC;
    for ($i = 1; $i <= 2; $i++) {
        $insC = $pdo->prepare("INSERT INTO students (user_id, student_code, full_name, phone, email, status) VALUES (NULL, ?, ?, '0909333444', ?, 'active')");
        $insC->execute(['HV-C' . $i . strtoupper(substr(bin2hex(random_bytes(2)), 0, 3)), "Học Viên Trùng {$i}", $emailC]);
        $createdStudentIds[] = (int) $pdo->lastInsertId();
    }
    $resC = http_json('POST', '/auth/register', [
        'fullName' => 'Đăng Ký Trùng Nhiều Hồ Sơ',
        'email' => $emailC,
        'phone' => '0909333444',
        'password' => $passA,
        'passwordConfirm' => $passA,
    ]);
    $reqCStmt = $pdo->prepare('SELECT id, match_case, candidate_student_id FROM student_link_requests WHERE requested_email = ? ORDER BY id DESC LIMIT 1');
    $reqCStmt->execute([$emailC]);
    $reqCRow = $reqCStmt->fetch();
    assert_true(
        $resC['status'] === 202 &&
        is_array($reqCRow) &&
        $reqCRow['match_case'] === 'multiple_or_linked' &&
        $reqCRow['candidate_student_id'] === null,
        'Case C (multiple matching students) queues multiple_or_linked with NULL candidate_student_id'
    );

    // 8b. Rejecting a pending verification request releases users.email immediately while preserving request history
    if (is_array($reqCRow) && function_exists('reject_pending_link_request')) {
        reject_pending_link_request($pdo, (int) $reqCRow['id'], (int) $adminRow['id'], 'Không khớp thông tin xác minh');
        $afterRejU = $pdo->prepare('SELECT COUNT(*) FROM users WHERE email = ?');
        $afterRejU->execute([$emailC]);
        $afterRejR = $pdo->prepare('SELECT status, user_id FROM student_link_requests WHERE id = ?');
        $afterRejR->execute([(int) $reqCRow['id']]);
        $rejHistory = $afterRejR->fetch();
        assert_true(
            (int) $afterRejU->fetchColumn() === 0 &&
            is_array($rejHistory) &&
            $rejHistory['status'] === 'rejected' &&
            $rejHistory['user_id'] === null,
            'Rejected pending verification releases users.email while preserving student_link_requests history (status=rejected)'
        );
    }

    // 8c. Distinguish Admin-disabled account (ACCOUNT_DISABLED) from pending_verification (ACCOUNT_PENDING_VERIFICATION)
    $stuARow = $pdo->prepare('SELECT id FROM users WHERE email = ?');
    $stuARow->execute([$emailA]);
    $uidA = (int) $stuARow->fetchColumn();
    if ($uidA > 0) {
        $disableRes = http_json('PATCH', "/admin/users/{$uidA}/role", ['role' => 'student', 'isActive' => false], $adminToken);
        $disabledLogin = http_json('POST', '/auth/login', ['email' => $emailA, 'password' => $passA]);
        assert_true(
            $disableRes['status'] === 200 &&
            $disabledLogin['status'] === 403 &&
            ($disabledLogin['body']['code'] ?? '') === 'ACCOUNT_DISABLED',
            'Admin-disabled account returns 403 ACCOUNT_DISABLED (distinct from ACCOUNT_PENDING_VERIFICATION)'
        );
    }

    // 8d. Production host detection guard
    if (function_exists('is_local_dev_host')) {
        putenv('IFBBPRO_SIMULATE_NON_LOCALHOST=1');
        $nonLocal = is_local_dev_host();
        putenv('IFBBPRO_SIMULATE_NON_LOCALHOST');
        assert_true($nonLocal === false && is_local_dev_host() === true, 'Environment host guard distinguishes non-localhost production vs localhost dev');
    }

    // 9. Concurrent registration test (2 parallel HTTP requests for the same brand-new email)
    $pdo->exec("DELETE FROM auth_rate_limits");
    $emailConc = "{$runTag}_concurrent@ifbbpro.edu.vn";
    $createdEmails[] = $emailConc;
    if (function_exists('curl_multi_init')) {
        $mh = curl_multi_init();
        $handles = [];
        $bodyJson = json_encode([
            'fullName' => 'Học Viên Đồng Thời',
            'email' => $emailConc,
            'phone' => '0915666777',
            'password' => $passA,
            'passwordConfirm' => $passA,
        ], JSON_UNESCAPED_UNICODE);

        for ($k = 0; $k < 2; $k++) {
            $ch = curl_init(rtrim($apiBase, '/') . '/auth/register');
            curl_setopt_array($ch, [
                CURLOPT_POST => true,
                CURLOPT_POSTFIELDS => $bodyJson,
                CURLOPT_HTTPHEADER => ['Content-Type: application/json'],
                CURLOPT_RETURNTRANSFER => true,
                CURLOPT_PROXY => '',
                CURLOPT_TIMEOUT => 10,
            ]);
            curl_multi_add_handle($mh, $ch);
            $handles[] = $ch;
        }
        $running = null;
        do {
            curl_multi_exec($mh, $running);
            curl_multi_select($mh, 0.2);
        } while ($running > 0);

        $codes = [];
        $rawResponses = [];
        foreach ($handles as $ch) {
            $codes[] = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
            $rawResponses[] = curl_multi_getcontent($ch) . ' [err:' . curl_error($ch) . ']';
            curl_multi_remove_handle($mh, $ch);
            curl_close($ch);
        }
        curl_multi_close($mh);
        sort($codes);

        $cntU = $pdo->prepare('SELECT COUNT(*) FROM users WHERE email = ?');
        $cntU->execute([$emailConc]);
        $cntS = $pdo->prepare('SELECT COUNT(*) FROM students WHERE email = ?');
        $cntS->execute([$emailConc]);

        assert_true(
            $codes === [201, 409] && (int) $cntU->fetchColumn() === 1 && (int) $cntS->fetchColumn() === 1,
            'Concurrent registrations: exactly 1 succeeds (201) and 1 fails (409), creating 1 user and 1 student (got codes=' . json_encode($codes) . ' raw=' . json_encode($rawResponses) . ')'
        );
    }

    // 10. Rate limit check on repeated failed logins -> 429 TOO_MANY_ATTEMPTS
    $pdo->exec("DELETE FROM auth_rate_limits");
    $lastLoginCode = 0;
    for ($attempt = 1; $attempt <= 6; $attempt++) {
        $r = http_json('POST', '/auth/login', [
            'email' => 'hv.an@ifbbpro.edu.vn',
            'password' => 'WrongPasswordAttempt_' . $attempt,
        ]);
        $lastLoginCode = $r['status'];
    }
    assert_true($lastLoginCode === 429, 'Repeated failed logins trigger HTTP 429 rate limiting');
    $pdo->exec("DELETE FROM auth_rate_limits");

    // 11. Regression AUTH01: dynamic per-run legacy bcrypt account (<15-char password) STILL logs in cleanly!
    $legacyEmail = "{$runTag}_legacy@ifbbpro.edu.vn";
    $createdEmails[] = $legacyEmail;
    $legacyPass = 'Legacy_' . bin2hex(random_bytes(3));
    $legacyHash = password_hash($legacyPass, PASSWORD_BCRYPT);
    $insLegacy = $pdo->prepare(
        "INSERT INTO users (email, password_hash, full_name, role, is_active, account_status)
         VALUES (?, ?, 'Legacy Bcrypt Student', 'student', 1, 'active')"
    );
    $insLegacy->execute([$legacyEmail, $legacyHash]);
    $legacyLogin = http_json('POST', '/auth/login', [
        'email' => $legacyEmail,
        'password' => $legacyPass,
    ]);
    assert_true($legacyLogin['status'] === 200 && !empty($legacyLogin['body']['data']['token']), 'AUTH01 regression: legacy bcrypt account (<15-char password) logs in cleanly');

    // 12. Regression AUTH02: Admin blocked from creating refund request (maker-checker) & Staff overview accessible
    $admRefund = http_json('POST', '/staff/refunds', ['invoiceId' => 1, 'amount' => 50000, 'reason' => 'Test'], $adminToken);
    assert_true($admRefund['status'] === 403, 'AUTH02 regression: Admin remains blocked from creating refund requests (403 Maker-Checker)');
} finally {
    $cleanup();
}

echo "\nSummary: {$passed} passed, {$failed} failed.\n";
exit($failed > 0 ? 1 : 0);
