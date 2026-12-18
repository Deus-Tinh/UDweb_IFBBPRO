<?php
declare(strict_types=1);

function get_client_ip_for_rate_limit(): string
{
    $remoteAddr = trim((string) ($_SERVER['REMOTE_ADDR'] ?? '127.0.0.1'));
    return $remoteAddr !== '' ? $remoteAddr : '127.0.0.1';
}

function make_rate_limit_bucket_key(string $action, string $subject): string
{
    return hash('sha256', strtolower($action) . ':' . strtolower(trim($subject)));
}

function assert_not_rate_limited(PDO $pdo, string $action, string $subject): void
{
    $bucketKey = make_rate_limit_bucket_key($action, $subject);
    $stmt = $pdo->prepare(
        'SELECT blocked_until FROM auth_rate_limits WHERE bucket_key = ? AND blocked_until IS NOT NULL AND blocked_until > NOW() LIMIT 1'
    );
    $stmt->execute([$bucketKey]);
    $row = $stmt->fetch();

    if ($row) {
        send_error(
            'TOO_MANY_ATTEMPTS',
            'Bạn đã thực hiện quá nhiều lần trong thời gian ngắn. Vui lòng thử lại sau ít phút.',
            429
        );
    }
}

function record_rate_limit_attempt(
    PDO $pdo,
    string $action,
    string $subject,
    int $maxAttempts,
    int $windowSeconds,
    int $blockSeconds
): void {
    $bucketKey = make_rate_limit_bucket_key($action, $subject);
    $ownTx = !$pdo->inTransaction();
    if ($ownTx) {
        $pdo->beginTransaction();
    }

    try {
        $stmt = $pdo->prepare(
            'SELECT attempts, TIMESTAMPDIFF(SECOND, window_started_at, NOW()) AS elapsed_seconds
             FROM auth_rate_limits
             WHERE bucket_key = ?
             FOR UPDATE'
        );
        $stmt->execute([$bucketKey]);
        $row = $stmt->fetch();

        if (!$row) {
            if ($maxAttempts <= 1) {
                $ins = $pdo->prepare(
                    'INSERT INTO auth_rate_limits (bucket_key, action, attempts, window_started_at, blocked_until)
                     VALUES (?, ?, 1, NOW(), DATE_ADD(NOW(), INTERVAL ? SECOND))'
                );
                $ins->execute([$bucketKey, $action, $blockSeconds]);
            } else {
                $ins = $pdo->prepare(
                    'INSERT INTO auth_rate_limits (bucket_key, action, attempts, window_started_at, blocked_until)
                     VALUES (?, ?, 1, NOW(), NULL)'
                );
                $ins->execute([$bucketKey, $action]);
            }
        } else {
            $elapsed = (int) ($row['elapsed_seconds'] ?? 0);
            $resetWindow = $elapsed > $windowSeconds || $elapsed < 0;
            $attempts = $resetWindow ? 1 : ((int) $row['attempts'] + 1);
            $shouldBlock = $attempts >= $maxAttempts;

            if ($resetWindow) {
                if ($shouldBlock) {
                    $upd = $pdo->prepare(
                        'UPDATE auth_rate_limits
                         SET attempts = 1, window_started_at = NOW(), blocked_until = DATE_ADD(NOW(), INTERVAL ? SECOND)
                         WHERE bucket_key = ?'
                    );
                    $upd->execute([$blockSeconds, $bucketKey]);
                } else {
                    $upd = $pdo->prepare(
                        'UPDATE auth_rate_limits
                         SET attempts = 1, window_started_at = NOW(), blocked_until = NULL
                         WHERE bucket_key = ?'
                    );
                    $upd->execute([$bucketKey]);
                }
            } elseif ($shouldBlock) {
                $upd = $pdo->prepare(
                    'UPDATE auth_rate_limits
                     SET attempts = ?, blocked_until = DATE_ADD(NOW(), INTERVAL ? SECOND)
                     WHERE bucket_key = ?'
                );
                $upd->execute([$attempts, $blockSeconds, $bucketKey]);
            } else {
                $upd = $pdo->prepare(
                    'UPDATE auth_rate_limits SET attempts = ?, blocked_until = NULL WHERE bucket_key = ?'
                );
                $upd->execute([$attempts, $bucketKey]);
            }
        }

        if ($ownTx) {
            $pdo->commit();
        }
    } catch (Throwable $e) {
        if ($ownTx && $pdo->inTransaction()) {
            $pdo->rollBack();
        }
        error_log('[IFBBPRO rate_limit] ' . $e->getMessage());
    }
}

function consume_rate_limit_or_fail(
    PDO $pdo,
    string $action,
    string $subject,
    int $maxAttempts,
    int $windowSeconds,
    int $blockSeconds
): void {
    assert_not_rate_limited($pdo, $action, $subject);
    record_rate_limit_attempt($pdo, $action, $subject, $maxAttempts, $windowSeconds, $blockSeconds);
}

function clear_rate_limit_bucket(PDO $pdo, string $action, string $subject): void
{
    try {
        $bucketKey = make_rate_limit_bucket_key($action, $subject);
        $stmt = $pdo->prepare('DELETE FROM auth_rate_limits WHERE bucket_key = ?');
        $stmt->execute([$bucketKey]);
    } catch (Throwable $e) {
        error_log('[IFBBPRO rate_limit_clear] ' . $e->getMessage());
    }
}
