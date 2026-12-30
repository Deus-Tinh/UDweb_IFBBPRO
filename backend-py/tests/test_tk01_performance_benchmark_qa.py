"""TK01 · Chạy thử và đo hiệu năng (Performance & Scale Benchmark QA).

Đo lường & kiểm chứng tốc độ phản hồi thực tế của toàn bộ các nhóm chức năng chính:
  1. Core API Latency (N=20 lượt/endpoint sau warm-up): P50, P95, Max (ms) trên
     /health, /admin/overview, /staff/overview, /teacher/classes, /student/dashboard,
     /schedules/timetable, /reports/enrollments, /reports/learning-teaching, /ai-coordinator/proposals.
  2. Concurrent Burst Load (10 luồng song song x 5 yêu cầu = 50 yêu cầu đồng thời):
     đảm bảo tỷ lệ lỗi = 0% (50/50 HTTP 200) và P95 < 1.000 ms.
  3. Report Export Latency (QT05): đo thời gian xuất CSV, XLSX, PDF (< 1.000 ms mỗi định dạng).
  4. Rule 10 Scale Scheduling Benchmark (LH13):
     - Quy mô chuẩn: 50 GV, 1.000 HV, 100 lớp x 36 buổi = 3.600 buổi, 20 phòng (< 5.000 ms, 3.600/3.600 buổi).
     - Kịch bản thiếu phòng: 5 phòng / 100 lớp (< 2.000 ms, báo đủ nguyên nhân từng lớp chưa xếp).

Only runs against isolated *_qa/*_test databases.
"""
from __future__ import annotations

import concurrent.futures
import math
import statistics
import sys
import time
import urllib.request
from pathlib import Path

import httpx

TESTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TESTS_DIR.parent
for path_str in (str(TESTS_DIR), str(BACKEND_DIR)):
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

from qa_helpers import http_json  # noqa: E402
from schedule_qa import ScheduleQA  # noqa: E402

from app.core.term_optimizer import run_scale_benchmark  # noqa: E402


def _percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return ordered[idx]


def _bench_json_endpoint(
    t: ScheduleQA,
    role: str | None,
    path: str,
    *,
    iterations: int = 20,
    p95_budget_ms: float = 500.0,
) -> dict[str, float]:
    token = t.tokens.get(role or "") if role else None
    # Warm-up call
    warm = http_json(t.api, "GET", path, None, token)
    t.assert_true(
        warm["status"] == 200,
        f"Warm-up {role or 'anon'} GET {path} -> 200 (got {warm['status']})",
    )

    samples: list[float] = []
    errors = 0
    headers: dict[str, str] = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    url = f"{t.api.rstrip('/')}{path}"
    with httpx.Client(trust_env=False, timeout=15.0) as client:
        for _ in range(iterations):
            t0 = time.perf_counter()
            resp = client.get(url, headers=headers)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            if resp.status_code != 200:
                errors += 1
            samples.append(elapsed_ms)

    p50 = round(statistics.median(samples), 2)
    p95 = round(_percentile(samples, 95), 2)
    mx = round(max(samples), 2)
    t.assert_true(
        errors == 0 and p95 <= p95_budget_ms,
        f"Latency {path} ({role or 'anon'}, n={iterations}): p50={p50}ms, p95={p95}ms, max={mx}ms (SLO <= {p95_budget_ms:.0f}ms, errors={errors})",
    )
    return {"p50": p50, "p95": p95, "max": mx}


def main() -> int:
    t = ScheduleQA("test_tk01_performance_benchmark_qa.py")
    try:
        # ── 1. Core API Endpoint Latency (P50 / P95 / Max) ────────────────────────
        endpoints: list[tuple[str | None, str, float]] = [
            (None, "/health", 100.0),
            ("admin", "/admin/overview", 500.0),
            ("staff", "/staff/overview", 500.0),
            ("staff", "/students/1/profile-360", 300.0),
            ("teacher", "/teacher/classes", 300.0),
            ("student", "/student/dashboard", 400.0),
            ("staff", "/schedules/timetable", 400.0),
            ("staff", "/reports/enrollments", 500.0),
            ("staff", "/reports/learning-teaching", 500.0),
            ("staff", "/ai-coordinator/proposals", 300.0),
        ]
        for role, path, budget in endpoints:
            _bench_json_endpoint(t, role, path, iterations=20, p95_budget_ms=budget)

        # ── 2. Concurrent Burst Load (10 threads x 5 = 50 concurrent GETs) ────────
        burst_targets = [
            ("admin", "/admin/overview"),
            ("staff", "/staff/overview"),
            ("teacher", "/teacher/classes"),
            ("student", "/student/dashboard"),
            ("staff", "/reports/enrollments"),
        ]

        def _worker(worker_idx: int) -> tuple[int, list[float]]:
            errs = 0
            lats: list[float] = []
            for step in range(5):
                role, path = burst_targets[(worker_idx + step) % len(burst_targets)]
                tok = t.tokens[role]
                t0 = time.perf_counter()
                resp = http_json(t.api, "GET", path, None, tok)
                lats.append((time.perf_counter() - t0) * 1000.0)
                if resp["status"] != 200:
                    errs += 1
            return errs, lats

        t_burst0 = time.perf_counter()
        burst_errors = 0
        burst_latencies: list[float] = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
            futs = [pool.submit(_worker, i) for i in range(10)]
            for fut in concurrent.futures.as_completed(futs):
                e_cnt, l_list = fut.result()
                burst_errors += e_cnt
                burst_latencies.extend(l_list)
        burst_wall_ms = round((time.perf_counter() - t_burst0) * 1000.0, 2)
        burst_p50 = round(statistics.median(burst_latencies), 2)
        burst_p95 = round(_percentile(burst_latencies, 95), 2)
        rps = round(len(burst_latencies) / max(burst_wall_ms / 1000.0, 0.001), 1)
        t.assert_true(
            burst_errors == 0 and len(burst_latencies) == 50 and burst_p95 <= 1000.0,
            f"Concurrent Burst (10 threads x 5 = 50 reqs): errors={burst_errors}, wall={burst_wall_ms}ms, rps={rps} req/s, p50={burst_p50}ms, p95={burst_p95}ms (SLO <= 1000ms)",
        )

        # ── 3. Export Throughput (QT05 CSV, XLSX, PDF) ────────────────────────────
        tok_admin = t.tokens["admin"]
        for rtype, fmt, magic in (
            ("tuition", "csv", None),
            ("enrollments", "xlsx", b"PK"),
            ("teaching_hours", "pdf", b"%PDF-1.4"),
        ):
            url = f"{t.api}/reports/export?reportType={rtype}&format={fmt}"
            t0 = time.perf_counter()
            req = urllib.request.Request(
                url, headers={"Authorization": f"Bearer {tok_admin}"}, method="GET"
            )
            with urllib.request.urlopen(req, timeout=15) as r:
                raw = r.read()
                elapsed = round((time.perf_counter() - t0) * 1000.0, 2)
                sig_ok = (magic is None and len(raw) > 20) or (
                    magic is not None and raw.startswith(magic)
                )
                t.assert_true(
                    r.status == 200 and sig_ok and elapsed <= 1000.0,
                    f"Export {rtype}.{fmt}: {len(raw)} bytes in {elapsed}ms (SLO <= 1000ms)",
                )

        # ── 4. Rule 10 Scale Scheduling Benchmark (LH13) ──────────────────────────
        b_ok = run_scale_benchmark(
            num_teachers=50,
            num_students=1000,
            num_classes=100,
            sessions_per_class=36,
            num_rooms=20,
        )
        t.assert_true(
            b_ok["scheduledClasses"] == 100
            and b_ok["scheduledSessions"] == 3600
            and b_ok["unscheduledClasses"] == 0
            and b_ok["durationMs"] < 5000,
            f"Rule 10 Standard Scale (50 GV, 1000 HV, 100 classes x 36 = 3,600 sessions, 20 rooms): {b_ok['scheduledSessions']}/3600 sessions in {b_ok['durationMs']}ms (SLO < 5000ms)",
        )

        b_short = run_scale_benchmark(
            num_teachers=50,
            num_students=1000,
            num_classes=100,
            sessions_per_class=36,
            num_rooms=5,
        )
        t.assert_true(
            b_short["scheduledClasses"] > 0
            and b_short["unscheduledClasses"] > 0
            and all(len(u["reasons"]) > 0 for u in b_short["unscheduled"])
            and b_short["durationMs"] < 2000,
            f"Rule 10 Room-Shortage Stress (5 rooms / 100 classes): scheduled={b_short['scheduledClasses']}, unscheduled={b_short['unscheduledClasses']} with reasons in {b_short['durationMs']}ms (SLO < 2000ms)",
        )
    finally:
        t.cleanup()

    print(f"Summary: passed={t.passed}, failed={t.failed}")
    return 0 if t.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
