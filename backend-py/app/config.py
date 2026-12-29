from __future__ import annotations

import os
from typing import Any

DEFAULT_DEV_JWT_SECRET = "ifbbpro_local_dev_secret_change_in_production"
ALLOWED_APP_ENVS = frozenset({"development", "test", "production"})
# Feature flag reflecting whether real SMTP/OTP/Link email verification is implemented in codebase.
EMAIL_VERIFICATION_IMPLEMENTED = False


def _parse_bool_env(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _parse_int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def resolve_app_env() -> str:
    raw = os.getenv("IFBBPRO_APP_ENV")
    if raw is None or raw.strip() == "":
        if os.getenv("IFBBPRO_SIMULATE_NON_LOCALHOST") == "1":
            return "production"
        return ""
    return raw.strip().lower()


def load_app_config() -> dict[str, Any]:
    """Load runtime application configuration from environment variables (and optional local_config)."""
    default_origins = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ]
    extra_origins_raw = os.getenv("IFBBPRO_CORS_ORIGINS", "").strip()
    allowed_origins = list(default_origins)
    if extra_origins_raw:
        for item in extra_origins_raw.split(","):
            cleaned = item.strip()
            if cleaned and cleaned not in allowed_origins:
                allowed_origins.append(cleaned)

    db_pass = os.getenv("IFBBPRO_DB_PASS")
    raw_jwt_secret = os.getenv("IFBBPRO_JWT_SECRET")
    jwt_secret = (
        raw_jwt_secret if raw_jwt_secret is not None else DEFAULT_DEV_JWT_SECRET
    )

    config: dict[str, Any] = {
        "app_env": resolve_app_env(),
        "db": {
            "host": os.getenv("IFBBPRO_DB_HOST") or "127.0.0.1",
            "port": _parse_int_env("IFBBPRO_DB_PORT", 3306),
            "name": os.getenv("IFBBPRO_DB_NAME") or "ifbbpro_center",
            "user": os.getenv("IFBBPRO_DB_USER") or "root",
            "pass": db_pass if db_pass is not None else "",
            "charset": "utf8mb4",
        },
        "auth": {
            "jwt_secret": jwt_secret,
            "token_ttl_seconds": 60 * 60 * 12,
            "pending_verification_ttl_hours": 72,
            "allow_unverified_localhost_signup": True,
            "email_verification_enabled": _parse_bool_env(
                "IFBBPRO_EMAIL_VERIFICATION_ENABLED", False
            ),
        },
        "attendance": {
            "timezone": "Asia/Ho_Chi_Minh",
            "checkin_early_minutes": _parse_int_env("IFBBPRO_CHECKIN_EARLY_MINUTES", 15),
            "checkin_grace_after_end_minutes": _parse_int_env(
                "IFBBPRO_CHECKIN_GRACE_AFTER_END_MINUTES", 0
            ),
            "teacher_mark_early_minutes": _parse_int_env(
                "IFBBPRO_TEACHER_MARK_EARLY_MINUTES", 30
            ),
            "teacher_toggle_open_early_minutes": _parse_int_env(
                "IFBBPRO_TEACHER_TOGGLE_EARLY_MINUTES", 30
            ),
        },
        "cors": {
            "allowed_origins": allowed_origins,
        },
        "cv_ai": {
            "gemini_api_key": (
                os.getenv("IFBBPRO_GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY") or ""
            ).strip(),
            "gemini_model": (os.getenv("IFBBPRO_GEMINI_MODEL") or "gemini-2.5-flash").strip(),
            "timeout_seconds": _parse_int_env("IFBBPRO_AI_TIMEOUT_SECONDS", 20),
            "tesseract_cmd": (os.getenv("IFBBPRO_TESSERACT_CMD") or "").strip(),
        },
    }

    try:
        from app import local_config  # type: ignore[attr-defined]

        override = getattr(local_config, "LOCAL_CONFIG", None)
        if isinstance(override, dict):
            if "app_env" in override and isinstance(override["app_env"], str):
                config["app_env"] = override["app_env"].strip().lower()
            for section, values in override.items():
                if isinstance(values, dict) and isinstance(config.get(section), dict):
                    config[section].update(values)
    except ImportError:
        pass

    return config


def validate_runtime_config(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Fail-closed validation for server environment and JWT secret."""
    cfg = config if config is not None else load_app_config()
    app_env = str(cfg.get("app_env") or "").strip().lower()
    if app_env == "":
        raise ValueError(
            "Chưa khai báo biến môi trường IFBBPRO_APP_ENV (bắt buộc: development, test hoặc production). Dùng .\\backend-py\\start-dev.ps1 khi chạy dev cục bộ."
        )
    if app_env not in ALLOWED_APP_ENVS:
        raise ValueError(
            f"Giá trị IFBBPRO_APP_ENV='{app_env}' không hợp lệ (chỉ chấp nhận: development, test, production)."
        )

    jwt_secret = str(cfg.get("auth", {}).get("jwt_secret") or "").strip()
    if jwt_secret == "" or len(jwt_secret) < 16:
        raise ValueError(
            "Chưa cấu hình khóa bảo mật phiên đăng nhập (IFBBPRO_JWT_SECRET tối thiểu 16 ký tự)."
        )

    if app_env == "production":
        if jwt_secret == DEFAULT_DEV_JWT_SECRET:
            raise ValueError(
                "Khóa JWT mặc định không được phép sử dụng trên môi trường production."
            )
        if len(jwt_secret.encode("utf-8")) < 32:
            raise ValueError(
                "Môi trường production yêu cầu IFBBPRO_JWT_SECRET tối thiểu 32 bytes."
            )

    return cfg


def can_auto_activate_registration(config: dict[str, Any] | None = None) -> bool:
    """
    Determine whether self-activated public registration is permitted.
    In production, auto-activation stays strictly closed until real email verification
    (OTP/Link + mail provider) is implemented, regardless of single flags or Host header.
    """
    cfg = validate_runtime_config(config)
    app_env = str(cfg["app_env"])
    auth_cfg = cfg["auth"]

    if app_env == "production":
        return bool(
            EMAIL_VERIFICATION_IMPLEMENTED
            and auth_cfg.get("email_verification_enabled", False)
        )

    return bool(auth_cfg.get("allow_unverified_localhost_signup", True))
