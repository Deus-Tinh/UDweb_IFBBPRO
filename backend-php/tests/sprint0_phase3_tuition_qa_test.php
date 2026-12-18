<?php
declare(strict_types=1);

/**
 * Sprint 0 Phien 3 Automated QA Suite (BUG-05: Partial Refunds, tuition_payments Ledger & Payout)
 * Must ONLY run against an isolated *_qa or *_test database via run-qa-tests.ps1.
 */

date_default_timezone_set('Asia/Ho_Chi_Minh');

require_once __DIR__ . '/../config/database.php';
require_once __DIR__ . '/../middleware/cors.php';
require_once __DIR__ . '/../middleware/auth.php';
require_once __DIR__ . '/../middleware/audit.php';

$apiBase = getenv('IFBBPRO_TEST_API_BASE') ?: '';
$configuredDbName = (string) (load_app_config()['db']['name'] ?? '');
if (
    $configuredDbName === 'ifbbpro_center' ||
    (!str_ends_with($configuredDbName, '_qa') && !str_ends_with($configuredDbName, '_test'))
) {
    fwrite(
        STDERR,
        "REFUSED: sprint0_phase3_tuition_qa_test.php must ONLY run against an isolated *_qa or *_test database (got '{$configuredDbName}'). Use backend-php\\tests\\run-qa-tests.ps1.\n"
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

function p3_assert(bool $condition, string $label): void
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
function p3_http_json(string $method, string $path, ?array $payload = null, ?string $token = null): array
{
    global $apiBase;
    $headers = ['Content-Type: application/json', 'Accept: application/json'];
    if ($token !== null) {
        $headers[] = 'Authorization: Bearer ' . $token;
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

/**
 * @return array<int,int>
 */
function p3_parallel_post(string $path, array $payload, string $token): array
{
    global $apiBase;
    $mh = curl_multi_init();
    $handles = [];
    $json = json_encode($payload, JSON_UNESCAPED_UNICODE);

    for ($i = 0; $i < 2; $i++) {
        $ch = curl_init(rtrim($apiBase, '/') . $path);
        curl_setopt_array($ch, [
            CURLOPT_POST => true,
            CURLOPT_POSTFIELDS => $json,
            CURLOPT_HTTPHEADER => [
                'Content-Type: application/json',
                'Accept: application/json',
                'Authorization: Bearer ' . $token,
            ],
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
    foreach ($handles as $ch) {
        $codes[] = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_multi_remove_handle($mh, $ch);
        curl_close($ch);
    }
    curl_multi_close($mh);
    sort($codes);
    return $codes;
}

$pdo = get_pdo();
$runTag = 'p3qa_' . bin2hex(random_bytes(3));
$createdStudentIds = [];
$createdEnrollmentIds = [];
$createdInvoiceIds = [];
$createdRefundIds = [];

$cleanup = static function () use (
    $pdo,
    $runTag,
    &$createdStudentIds,
    &$createdEnrollmentIds,
    &$createdInvoiceIds,
    &$createdRefundIds
): void {
    if (!empty($createdRefundIds)) {
        $inRf = implode(',', array_map('intval', $createdRefundIds));
        $pdo->exec("DELETE FROM tuition_payments WHERE refund_request_id IN ({$inRf})");
        $pdo->exec("DELETE FROM refund_requests WHERE id IN ({$inRf})");
    }
    if (!empty($createdInvoiceIds)) {
        $inInv = implode(',', array_map('intval', $createdInvoiceIds));
        $pdo->exec("DELETE FROM tuition_payments WHERE invoice_id IN ({$inInv})");
        $pdo->exec("DELETE FROM refund_requests WHERE invoice_id IN ({$inInv})");
        $pdo->exec("DELETE FROM tuition_invoices WHERE id IN ({$inInv})");
    }
    if (!empty($createdEnrollmentIds)) {
        $inEnr = implode(',', array_map('intval', $createdEnrollmentIds));
        $pdo->exec("DELETE FROM enrollments WHERE id IN ({$inEnr})");
    }
    if (!empty($createdStudentIds)) {
        $inStu = implode(',', array_map('intval', $createdStudentIds));
        $pdo->exec("DELETE FROM students WHERE id IN ({$inStu})");
    }
    $stmtA = $pdo->prepare('DELETE FROM audit_logs WHERE detail LIKE ?');
    $stmtA->execute(["%{$runTag}%"]);
};

try {
    $adminRow = $pdo->query("SELECT id, email, role, session_version FROM users WHERE role = 'admin' LIMIT 1")->fetch();
    $staffRow = $pdo->query("SELECT id, email, role, session_version FROM users WHERE role = 'staff' LIMIT 1")->fetch();
    p3_assert(is_array($adminRow) && is_array($staffRow), 'QA fixtures for admin and staff exist');

    $adminToken = issue_access_token($adminRow);
    $staffToken = issue_access_token($staffRow);

    // Create synthetic student + enrollment + unpaid invoice (3,000,000 VND)
    $stuCode = 'HV-P3-' . strtoupper(substr($runTag, -4));
    $insStu = $pdo->prepare(
        "INSERT INTO students (user_id, student_code, full_name, phone, email, status)
         VALUES (NULL, ?, ?, '0917777666', ?, 'active')"
    );
    $insStu->execute([$stuCode, "QA P3 Student {$runTag}", "{$runTag}_stu@ifbbpro.edu.vn"]);
    $stuId = (int) $pdo->lastInsertId();
    $createdStudentIds[] = $stuId;

    $insEnr = $pdo->prepare("INSERT INTO enrollments (student_id, class_id, status) VALUES (?, 1, 'confirmed')");
    $insEnr->execute([$stuId]);
    $enrId = (int) $pdo->lastInsertId();
    $createdEnrollmentIds[] = $enrId;

    $invCode = 'PT-P3-' . strtoupper(substr($runTag, -5));
    $insInv = $pdo->prepare(
        "INSERT INTO tuition_invoices (enrollment_id, invoice_code, amount_due, amount_paid, amount_refunded, payment_status, due_date)
         VALUES (?, ?, 3000000, 0, 0, 'unpaid', '2026-12-30')"
    );
    $insInv->execute([$enrId, $invCode]);
    $invId = (int) $pdo->lastInsertId();
    $createdInvoiceIds[] = $invId;

    // 1. Partial collection (1,000,000) -> partial + tuition_payments row
    $col1 = p3_http_json('POST', "/staff/invoices/{$invId}/collect", [
        'amount' => 1000000,
        'paymentMethod' => 'cash',
        'note' => "{$runTag} dot 1",
    ], $staffToken);
    p3_assert(
        $col1['status'] === 200 &&
            ($col1['body']['data']['paymentStatus'] ?? '') === 'partial' &&
            (int) ($col1['body']['data']['remainingBalance'] ?? -1) === 2000000,
        'Collect 1,000,000 on 3,000,000 invoice transitions status to partial with 2,000,000 remaining'
    );

    // 2. Over-collection blocked (2,000,001)
    $colOver = p3_http_json('POST', "/staff/invoices/{$invId}/collect", [
        'amount' => 2000001,
    ], $staffToken);
    p3_assert(
        $colOver['status'] === 400 && ($colOver['body']['code'] ?? '') === 'PAYMENT_EXCEEDS_BALANCE',
        'Over-collection blocked with 400 PAYMENT_EXCEEDS_BALANCE'
    );

    // 3. Concurrent collection on exact remaining balance (2,000,000 twice)
    if (function_exists('curl_multi_init')) {
        $collectCodes = p3_parallel_post("/staff/invoices/{$invId}/collect", [
            'amount' => 2000000,
            'note' => "{$runTag} concurrent dot 2",
        ], $staffToken);
        $paidCheck = (int) $pdo->query("SELECT amount_paid FROM tuition_invoices WHERE id = {$invId}")->fetchColumn();
        $ledgerPayCount = (int) $pdo->query(
            "SELECT COUNT(*) FROM tuition_payments WHERE invoice_id = {$invId} AND entry_type = 'payment'"
        )->fetchColumn();
        p3_assert(
            $collectCodes === [200, 400] && $paidCheck === 3000000 && $ledgerPayCount === 2,
            'Concurrent balance collections: exactly 1 succeeds (200) and 1 fails (400), total amount_paid=3,000,000 and 2 ledger payment rows'
        );
    }

    // 4. Maker-Checker: Admin blocked from POST /staff/refunds
    $admMaker = p3_http_json('POST', '/staff/refunds', [
        'invoiceId' => $invId,
        'amount' => 500000,
        'reason' => "Admin attempt {$runTag}",
    ], $adminToken);
    p3_assert($admMaker['status'] === 403, 'AUTH02/Maker-Checker: Admin blocked from POST /staff/refunds (403)');

    // 5. Partial refund #1: 1,000,000 on 3,000,000 paid -> partially_refunded (NOT refunded!)
    $rf1Req = p3_http_json('POST', '/staff/refunds', [
        'invoiceId' => $invId,
        'amount' => 1000000,
        'reason' => "{$runTag} partial refund 1",
        'refundCategory' => 'reserve',
    ], $staffToken);
    $rf1Id = (int) ($rf1Req['body']['data']['id'] ?? 0);
    if ($rf1Id > 0) {
        $createdRefundIds[] = $rf1Id;
    }
    p3_assert($rf1Req['status'] === 201 && $rf1Id > 0, 'BUG-05: Staff creates partial refund request #1 (201)');

    // Concurrent approval on the same refund request -> [200, 400] and exactly 1 refund ledger row
    if (function_exists('curl_multi_init')) {
        $decCodes = p3_parallel_post("/admin/refunds/{$rf1Id}/decision", ['decision' => 'approved'], $adminToken);
        $rf1LedgerCnt = (int) $pdo->query(
            "SELECT COUNT(*) FROM tuition_payments WHERE refund_request_id = {$rf1Id}"
        )->fetchColumn();
        p3_assert(
            $decCodes === [200, 400] && $rf1LedgerCnt === 1,
            'Concurrent approvals on same refund request: [200, 400] with 1 tuition_payments refund row'
        );
    }

    $invAfterRf1 = $pdo->query(
        "SELECT amount_due, amount_paid, amount_refunded, payment_status FROM tuition_invoices WHERE id = {$invId}"
    )->fetch();
    p3_assert(
        is_array($invAfterRf1) &&
            (int) $invAfterRf1['amount_due'] === 3000000 &&
            (int) $invAfterRf1['amount_paid'] === 3000000 &&
            (int) $invAfterRf1['amount_refunded'] === 1000000 &&
            $invAfterRf1['payment_status'] === 'partially_refunded',
        'BUG-05: Partial refund #1 sets status=partially_refunded, amount_refunded=1,000,000, preserving original amount_due/amount_paid'
    );

    // Ledger row starts in pending_payout; Admin disburses payout -> disbursed, 2nd disburse blocked (409)
    $tpStatusBefore = (string) $pdo->query(
        "SELECT disbursement_status FROM tuition_payments WHERE refund_request_id = {$rf1Id}"
    )->fetchColumn();
    p3_assert($tpStatusBefore === 'pending_payout', 'Approved refund creates ledger row in pending_payout');

    $disb1 = p3_http_json('POST', "/admin/refunds/{$rf1Id}/disburse", [
        'paymentMethod' => 'bank_transfer',
        'referenceCode' => "BNK-{$runTag}",
    ], $adminToken);
    $disbDup = p3_http_json('POST', "/admin/refunds/{$rf1Id}/disburse", [], $adminToken);
    $tpStatusAfter = (string) $pdo->query(
        "SELECT disbursement_status FROM tuition_payments WHERE refund_request_id = {$rf1Id}"
    )->fetchColumn();
    p3_assert(
        $disb1['status'] === 200 &&
            $tpStatusAfter === 'disbursed' &&
            $disbDup['status'] === 409 &&
            ($disbDup['body']['code'] ?? '') === 'ALREADY_DISBURSED',
        'Admin confirms payout -> disbursed and blocks duplicate disburse (409 ALREADY_DISBURSED)'
    );

    // 6. Second refund on same partially_refunded invoice:
    // Over remaining refundable balance (2,000,001 > 2,000,000) -> 400 INVALID_REFUND_AMOUNT
    $rfOver = p3_http_json('POST', '/staff/refunds', [
        'invoiceId' => $invId,
        'amount' => 2000001,
        'reason' => "{$runTag} exceed remaining refundable",
    ], $staffToken);
    p3_assert(
        $rfOver['status'] === 400 && ($rfOver['body']['code'] ?? '') === 'INVALID_REFUND_AMOUNT',
        'BUG-05: Rejects second refund exceeding remaining refundable balance (400 INVALID_REFUND_AMOUNT)'
    );

    // Exact remaining refundable balance (2,000,000) -> approved -> status becomes refunded!
    $rf2Req = p3_http_json('POST', '/staff/refunds', [
        'invoiceId' => $invId,
        'amount' => 2000000,
        'reason' => "{$runTag} remaining full refund",
        'refundCategory' => 'withdrawal',
    ], $staffToken);
    $rf2Id = (int) ($rf2Req['body']['data']['id'] ?? 0);
    if ($rf2Id > 0) {
        $createdRefundIds[] = $rf2Id;
    }
    $rf2Approve = p3_http_json('POST', "/admin/refunds/{$rf2Id}/decision", ['decision' => 'approved'], $adminToken);
    p3_assert(
        $rf2Req['status'] === 201 &&
            $rf2Approve['status'] === 200 &&
            ($rf2Approve['body']['data']['invoiceStatus'] ?? '') === 'refunded' &&
            (int) ($rf2Approve['body']['data']['amountRefunded'] ?? 0) === 3000000 &&
            (int) ($rf2Approve['body']['data']['netPaid'] ?? -1) === 0,
        'BUG-05: Second refund exhausting paid balance transitions invoice from partially_refunded -> refunded cleanly'
    );

    // Further refund on fully refunded invoice -> 400 ALREADY_REFUNDED
    $rf3Blocked = p3_http_json('POST', '/staff/refunds', [
        'invoiceId' => $invId,
        'amount' => 1000,
        'reason' => "{$runTag} after full refund",
    ], $staffToken);
    p3_assert(
        $rf3Blocked['status'] === 400 && ($rf3Blocked['body']['code'] ?? '') === 'ALREADY_REFUNDED',
        'BUG-05: Rejects refund request after invoice is fully refunded (400 ALREADY_REFUNDED)'
    );

    // Legacy Invoice ID 1 still has unmutated status in QA DB (not silently broken)
    $legacyInv1 = $pdo->query('SELECT amount_due, amount_paid, amount_refunded, payment_status FROM tuition_invoices WHERE id = 1')->fetch();
    p3_assert(
        is_array($legacyInv1) && $legacyInv1['payment_status'] === 'refunded' && (int) $legacyInv1['amount_refunded'] === 1000000,
        'Legacy Invoice ID 1 financial history preserved without silent mutation'
    );
} finally {
    $cleanup();
}

echo "\nPhase 3 Tuition QA Summary: {$passed} passed, {$failed} failed.\n";
exit($failed > 0 ? 1 : 0);
