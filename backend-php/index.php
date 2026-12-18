<?php
declare(strict_types=1);

date_default_timezone_set('Asia/Ho_Chi_Minh');

require_once __DIR__ . '/config/database.php';
require_once __DIR__ . '/middleware/cors.php';
require_once __DIR__ . '/middleware/auth.php';
require_once __DIR__ . '/middleware/schedule_helpers.php';
require_once __DIR__ . '/middleware/audit.php';
require_once __DIR__ . '/middleware/rate_limit.php';
require_once __DIR__ . '/routes/auth.php';
require_once __DIR__ . '/routes/admin.php';
require_once __DIR__ . '/routes/staff.php';
require_once __DIR__ . '/routes/teacher.php';
require_once __DIR__ . '/routes/student.php';

apply_cors();

$method = strtoupper($_SERVER['REQUEST_METHOD'] ?? 'GET');
$requestUri = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/';
$scriptDir = PHP_SAPI === 'cli-server' ? '' : rtrim(str_replace('\\', '/', dirname($_SERVER['SCRIPT_NAME'] ?? '')), '/');

$path = $requestUri;
if ($scriptDir !== '' && $scriptDir !== '/' && str_starts_with($path, $scriptDir)) {
    $path = substr($path, strlen($scriptDir));
}
if (str_starts_with($path, '/index.php')) {
    $path = substr($path, strlen('/index.php'));
}
$path = '/' . trim($path, '/');

if ($method === 'GET' && ($path === '/' || $path === '/health')) {
    try {
        $pdo = get_pdo();
        $pdo->query('SELECT 1');
        send_success(['status' => 'ok', 'database' => 'connected'], 'IFBBPRO PHP API đang hoạt động.');
    } catch (Throwable $e) {
        error_log('[IFBBPRO health] ' . $e->getMessage());
        send_error('DB_UNAVAILABLE', 'Không kết nối được MySQL XAMPP. Vui lòng kiểm tra dịch vụ MySQL.', 503);
    }
}

try {
    $pdo = get_pdo();

    if (handle_auth_routes($pdo, $method, $path)) {
        exit;
    }
    if (handle_admin_routes($pdo, $method, $path)) {
        exit;
    }
    if (handle_staff_routes($pdo, $method, $path)) {
        exit;
    }
    if (handle_teacher_routes($pdo, $method, $path)) {
        exit;
    }
    if (handle_student_routes($pdo, $method, $path)) {
        exit;
    }

    send_error('ROUTE_NOT_FOUND', sprintf('Endpoint %s %s không tồn tại.', $method, $path), 404);
} catch (PDOException $e) {
    if ((int) $e->getCode() === 23000) {
        send_error('DUPLICATE_OR_CONSTRAINT', 'Dữ liệu bị trùng mã hoặc vi phạm ràng buộc khóa ngoại.', 409);
    }
    error_log('[IFBBPRO pdo] ' . $e->getMessage());
    send_error('DATABASE_ERROR', 'Lỗi xử lý cơ sở dữ liệu MySQL.', 500);
} catch (Throwable $e) {
    error_log('[IFBBPRO error] ' . $e->getMessage());
    send_error('INTERNAL_ERROR', 'Lỗi nội bộ máy chủ PHP.', 500);
}
