from __future__ import annotations

import os
from typing import Any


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
    config: dict[str, Any] = {
        "db": {
            "host": os.getenv("IFBBPRO_DB_HOST") or "127.0.0.1",
            "port": _parse_int_env("IFBBPRO_DB_PORT", 3306),
            "name": os.getenv("IFBBPRO_DB_NAME") or "ifbbpro_center",
            "user": os.getenv("IFBBPRO_DB_USER") or "root",
            "pass": db_pass if db_pass is not None else "",
            "charset": "utf8mb4",
        },
        "auth": {
            "jwt_secret": os.getenv("IFBBPRO_JWT_SECRET")
            or "ifbbpro_local_dev_secret_change_in_production",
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
    }

    try:
        from app import local_config  # type: ignore[attr-defined]

        override = getattr(local_config, "LOCAL_CONFIG", None)
        if isinstance(override, dict):
            for section, values in override.items():
                if isinstance(values, dict) and isinstance(config.get(section), dict):
                    config[section].update(values)
    except ImportError:
        pass

    return config
