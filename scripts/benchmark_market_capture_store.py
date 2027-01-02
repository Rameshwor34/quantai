"""Measure bounded generated capture-store cost; not live-feed throughput."""
from __future__ import annotations

import argparse
import json
import sqlite3
import statistics
import sys
import tempfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data import market_capture_store as store  # noqa: E402


def iso(t):
    return t.isoformat(timespec="seconds").replace("+00:00", "Z")


def scenario(count: int, batches: int) -> dict:
    """Same generated events in each run; only batch partition changes."""
    start = datetime(2026, 1, 2, 12, tzinfo=UTC)
    tape = {"schema": store.SCHEMA, "session": "generated-bounded-benchmark", "declaredMaxAgeSeconds": 25,
            "instruments": [{"id": "DEMO", "market": "us_equity", "display": "Fictional benchmark",
                             "venue": "FICTIONAL", "source": "GENERATED", "kind": "trade",
                             "unit": "USD", "decimals": 2, "firstSequence": 1}],
            "events": [{"instrument": "DEMO", "sequence": i + 1,
                        "eventUtc": iso(start + timedelta(seconds=i)),
                        "receivedUtc": iso(start + timedelta(seconds=i + 1)),
                        "priceTicks": str(10000 + i % 31)} for i in range(count)]}
    cutoff = iso(start + timedelta(seconds=count + 2))
    with tempfile.TemporaryDirectory(prefix="quantai-capture-bench-") as directory:
        db = Path(directory) / "capture.sqlite"
        previous = store.initialize(db)["head_sha256"]
        elapsed = []
        started = time.perf_counter()
        for j in range(batches):
            rows = tape["events"][j * count // batches:(j + 1) * count // batches]
            raw = store.canonical({**tape, "events": rows})
            t0 = time.perf_counter()
            result = store.append(db, raw, expected_raw_sha256=store.digest(raw), expected_head=previous,
                                  rights_scope=store.RIGHTS[0], captured_at_utc=rows[-1]["receivedUtc"])
            elapsed.append(time.perf_counter() - t0)
            previous = result["head_sha256"]
        ingest = time.perf_counter() - started
        replay_elapsed = []
        for _ in range(5):
            t0 = time.perf_counter()
            receipt, out = store.replay(db, expected_head=previous, cutoff_utc=cutoff)
            replay_elapsed.append(time.perf_counter() - t0)
            if out != store.canonical(tape) or receipt["events"] != count or receipt["state_counts"] != {"within_declared_age": 1}:
                raise ValueError("generated replay failed exact semantic/byte equality")
        return {"events": count, "batches": batches, "append_wall_seconds": ingest,
                "median_batch_seconds": statistics.median(elapsed), "max_batch_seconds": max(elapsed),
                "median_full_replay_seconds": statistics.median(replay_elapsed),
                "database_bytes": db.stat().st_size, "canonical_tape_bytes": len(out),
                "canonical_tape_sha256": store.digest(out), "replay_repeats": len(replay_elapsed),
                "exact_replays": len(replay_elapsed)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = {"schema": "quantai-bounded-market-capture-benchmark-v1",
              "scope": "generated 1,600-event local SQLite append/replay; single environment; no live or competitor claims",
              "python": sys.version.split()[0], "sqlite": sqlite3.sqlite_version,
              "scenarios": [scenario(1600, count) for count in (1, 8, 32, 128)]}
    if len({row["canonical_tape_sha256"] for row in result["scenarios"]}) != 1:
        raise ValueError("partition changed canonical result")
    with args.out.open("x", encoding="utf-8") as file:
        json.dump(result, file, indent=2)
        file.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
