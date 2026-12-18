from __future__ import annotations

import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx

_BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from app.config import load_app_config


def enforce_isolated_qa_env(script_name: str) -> str:
    api_base = os.getenv("IFBBPRO_TEST_API_BASE") or ""
    configured_db = str(load_app_config()["db"]["name"] or "")
    if configured_db == "ifbbpro_center" or (
        not configured_db.endswith("_qa") and not configured_db.endswith("_test")
    ):
        print(
            f"REFUSED: {script_name} must ONLY run against an isolated *_qa or *_test database (got '{configured_db}'). Use backend-py\\tests\\run-qa-tests.ps1.",
            file=sys.stderr,
        )
        raise SystemExit(1)

    if api_base == "" or "/ifbbpro-api" in api_base:
        print(
            f"REFUSED: IFBBPRO_TEST_API_BASE must point to an isolated QA Python server (not Apache /ifbbpro-api). Use backend-py\\tests\\run-qa-tests.ps1.",
            file=sys.stderr,
        )
        raise SystemExit(1)

    return api_base.rstrip("/")


class TestTracker:
    def __init__(self) -> None:
        self.passed = 0
        self.failed = 0

    def assert_true(self, condition: bool, label: str) -> None:
        if condition:
            self.passed += 1
            print(f"[PASS] {label}")
        else:
            self.failed += 1
            print(f"[FAIL] {label}")


def http_json(
    api_base: str,
    method: str,
    path: str,
    payload: Any = None,
    token: str | None = None,
    extra_headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    headers: dict[str, str] = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    if extra_headers:
        headers.update(extra_headers)

    url = f"{api_base.rstrip('/')}{path}"
    with httpx.Client(trust_env=False, timeout=15.0) as client:
        resp = client.request(method, url, json=payload, headers=headers)

    try:
        decoded = resp.json()
    except Exception:
        decoded = {}

    return {
        "status": resp.status_code,
        "body": decoded if isinstance(decoded, dict) else {},
        "raw": resp.text,
        "headers": dict(resp.headers),
    }


def parallel_post(
    api_base: str,
    path: str,
    payload: dict[str, Any],
    token: str | None = None,
    workers: int = 2,
) -> list[dict[str, Any]]:
    url = f"{api_base.rstrip('/')}{path}"
    headers: dict[str, str] = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"

    barrier = threading.Barrier(workers)

    def _send() -> dict[str, Any]:
        with httpx.Client(trust_env=False, timeout=15.0) as client:
            barrier.wait()
            resp = client.post(url, json=payload, headers=headers)
        try:
            decoded = resp.json()
        except Exception:
            decoded = {}
        return {
            "status": resp.status_code,
            "body": decoded if isinstance(decoded, dict) else {},
            "raw": resp.text,
        }

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_send) for _ in range(workers)]
        return [f.result() for f in futures]
