<?php
declare(strict_types=1);

function record_audit_log(
    PDO $pdo,
    array $actor,
    string $action,
    string $targetTable,
    ?int $targetId,
    string $detail
): void {
    try {
        $safeDetail = function_exists('mb_substr') ? mb_substr($detail, 0, 250) : substr($detail, 0, 250);
        $stmt = $pdo->prepare(
            'INSERT INTO audit_logs (actor_user_id, actor_name, actor_role, action, target_table, target_id, detail)
             VALUES (?, ?, ?, ?, ?, ?, ?)'
        );
        $stmt->execute([
            (int) $actor['id'],
            (string) $actor['fullName'],
            (string) $actor['role'],
            $action,
            $targetTable,
            $targetId,
            $safeDetail,
        ]);
    } catch (Throwable $e) {
        error_log('[IFBBPRO audit_logs] ' . $e->getMessage());
    }
}
