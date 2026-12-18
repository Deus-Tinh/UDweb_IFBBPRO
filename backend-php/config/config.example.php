<?php
declare(strict_types=1);

/**
 * Mau cau hinh ket noi MySQL XAMPP & khoa ky token cuc bo.
 * Khi deploy moi truong that, tao file config.php (duoc gitignore) hoac dung bien moi truong.
 */
return [
    'db' => [
        'host' => getenv('IFBBPRO_DB_HOST') ?: '127.0.0.1',
        'port' => (int) (getenv('IFBBPRO_DB_PORT') ?: 3306),
        'name' => getenv('IFBBPRO_DB_NAME') ?: 'ifbbpro_center',
        'user' => getenv('IFBBPRO_DB_USER') ?: 'root',
        'pass' => getenv('IFBBPRO_DB_PASS') !== false ? (string) getenv('IFBBPRO_DB_PASS') : '',
        'charset' => 'utf8mb4',
    ],
    'auth' => [
        'jwt_secret' => getenv('IFBBPRO_JWT_SECRET') ?: 'ifbbpro_local_dev_secret_change_in_production',
        'token_ttl_seconds' => 60 * 60 * 12,
        'pending_verification_ttl_hours' => 72,
        'allow_unverified_localhost_signup' => true,
        'email_verification_enabled' => filter_var(getenv('IFBBPRO_EMAIL_VERIFICATION_ENABLED') ?: 'false', FILTER_VALIDATE_BOOLEAN),
    ],
    'attendance' => [
        'timezone' => 'Asia/Ho_Chi_Minh',
        'checkin_early_minutes' => (int) (getenv('IFBBPRO_CHECKIN_EARLY_MINUTES') !== false ? getenv('IFBBPRO_CHECKIN_EARLY_MINUTES') : 15),
        'checkin_grace_after_end_minutes' => (int) (getenv('IFBBPRO_CHECKIN_GRACE_AFTER_END_MINUTES') !== false ? getenv('IFBBPRO_CHECKIN_GRACE_AFTER_END_MINUTES') : 0),
        'teacher_mark_early_minutes' => (int) (getenv('IFBBPRO_TEACHER_MARK_EARLY_MINUTES') !== false ? getenv('IFBBPRO_TEACHER_MARK_EARLY_MINUTES') : 30),
        'teacher_toggle_open_early_minutes' => (int) (getenv('IFBBPRO_TEACHER_TOGGLE_EARLY_MINUTES') !== false ? getenv('IFBBPRO_TEACHER_TOGGLE_EARLY_MINUTES') : 30),
    ],
    'cors' => [
        'allowed_origins' => [
            'http://localhost:5173',
            'http://127.0.0.1:5173',
            'http://localhost:4173',
            'http://127.0.0.1:4173',
        ],
    ],
];
