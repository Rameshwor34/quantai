"""Fixed-cardinality process-local counters; no payloads, paths or request IDs retained."""
from __future__ import annotations

import threading
import time

BUCKETS_MS = (1, 5, 10, 25, 50, 100, 250, 1000, 5000)
COUNTER_MAX = 2**63 - 1


class ProcessMetrics:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._inflight = 0
        self._counts = {k: 0 for k in ("completed", "incomplete", "get", "post", "other", "2xx", "3xx", "4xx", "5xx",
                                            "other_status", "admission_busy", "response_bytes", "request_bytes", "duration_ms")}
        self._hist = [0] * (len(BUCKETS_MS) + 1)

    def begin(self) -> int:
        with self._lock:
            self._inflight += 1
        return time.perf_counter_ns()

    def finish(self, *, start_ns: int, method: str, status: int | None, request_bytes: int, response_bytes: int) -> None:
        elapsed = max(0, (time.perf_counter_ns() - start_ns) // 1_000_000)
        with self._lock:
            self._inflight -= 1

            def add(key: str, count: int = 1) -> None:
                self._counts[key] = min(COUNTER_MAX, self._counts[key] + count)

            add(method.lower() if method in ("GET", "POST") else "other")
            add("request_bytes", request_bytes)
            add("response_bytes", response_bytes)
            add("duration_ms", elapsed)
            if status is None:
                add("incomplete")
            else:
                add("completed")
                add(f"{status // 100}xx" if 200 <= status <= 599 else "other_status")
                if status == 429:
                    add("admission_busy")
            i = next((i for i, limit in enumerate(BUCKETS_MS) if elapsed <= limit), len(BUCKETS_MS))
            self._hist[i] = min(COUNTER_MAX, self._hist[i] + 1)

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "version": "process-metrics-v1", "inflight": self._inflight, "counters": dict(self._counts),
                "latency_histogram_ms": {
                    "upper_bounds_inclusive": list(BUCKETS_MS), "counts": list(self._hist),
                    "overflow_bucket": True, "cumulative": False,
                },
                "scope": "Process-local since initialization; metrics endpoint not observed. "
                         "Request bytes count consumed POST chunks; elapsed covers local ASGI handling. "
                         "No identity, payload, path, query or distributed telemetry.",
            }


METRICS = ProcessMetrics()
