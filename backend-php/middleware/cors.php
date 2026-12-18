<?php
declare(strict_types=1);

function send_json(array $payload, int $status = 200): never
{
    http_response_code($status);
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

function send_success(mixed $data, ?string $message = null, int $status = 200): never
{
    $body = [
        'success' => true,
        'data' => $data,
    ];
    if ($message !== null) {
        $body['message'] = $message;
    }
    send_json($body, $status);
}

function send_error(string $code, string $message, int $status, ?array $details = null): never
{
    $body = [
        'code' => $code,
        'message' => $message,
    ];
    if ($details !== null) {
        $body['details'] = $details;
    }
    send_json($body, $status);
}

function read_json_body(): array
{
    $raw = file_get_contents('php://input');
    if ($raw === false || trim($raw) === '') {
        return [];
    }
    $decoded = json_decode($raw, true);
    if (!is_array($decoded)) {
        send_error('INVALID_JSON', 'Dữ liệu JSON gửi lên không hợp lệ.', 400);
    }
    return $decoded;
}

function apply_cors(): void
{
    $config = load_app_config();
    $origin = $_SERVER['HTTP_ORIGIN'] ?? '';
    $allowed = $config['cors']['allowed_origins'] ?? [];

    if ($origin !== '' && in_array($origin, $allowed, true)) {
        header('Access-Control-Allow-Origin: ' . $origin);
        header('Vary: Origin');
    } else {
        header('Access-Control-Allow-Origin: http://localhost:5173');
    }

    header('Access-Control-Allow-Methods: GET, POST, PUT, PATCH, DELETE, OPTIONS');
    header('Access-Control-Allow-Headers: Content-Type, Authorization');
    header('Access-Control-Max-Age: 86400');

    if (($_SERVER['REQUEST_METHOD'] ?? 'GET') === 'OPTIONS') {
        http_response_code(204);
        exit;
    }
}
