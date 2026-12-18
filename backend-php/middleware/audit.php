<?php
declare(strict_types=1);

function sanitize_audit_detail(string $detail): string
{
    $cleaned = preg_replace('/[\x00-\x1F\x7F]+/u', ' ', trim($detail)) ?? trim($detail);
    return function_exists('mb_substr') ? mb_substr($cleaned, 0, 250, 'UTF-8') : substr($cleaned, 0, 250);
}

/**
 * Ghi audit_logs bat buoc ben trong Transaction:
 * KHONG nuot exception de neu viec ghi audit_logs that bai thi Transaction ben ngoai se rollBack().
 * Tuyet doi khong truyen mat khau, password_hash, JWT hoac OTP vao $detail.
 */
function record_audit_log_strict(
    PDO $pdo,
    array $actor,
    string $action,
    string $targetTable,
    ?int $targetId,
    string $detail
): void {
    $safeDetail = sanitize_audit_detail($detail);
    $actorId = isset($actor['id']) && $actor['id'] !== null ? (int) $actor['id'] : null;

    $stmt = $pdo->prepare(
        'INSERT INTO audit_logs (actor_user_id, actor_name, actor_role, action, target_table, target_id, detail)
         VALUES (?, ?, ?, ?, ?, ?, ?)'
    );
    $stmt->execute([
        $actorId,
        (string) $actor['fullName'],
        (string) $actor['role'],
        $action,
        $targetTable,
        $targetId,
        $safeDetail,
    ]);
}

function record_audit_log(
    PDO $pdo,
    array $actor,
    string $action,
    string $targetTable,
    ?int $targetId,
    string $detail
): void {
    try {
        record_audit_log_strict($pdo, $actor, $action, $targetTable, $targetId, $detail);
    } catch (Throwable $e) {
        error_log('[IFBBPRO audit_logs] ' . $e->getMessage());
    }
}
