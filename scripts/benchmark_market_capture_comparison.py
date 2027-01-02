"""Reproduce four serial alternating pairs against the pinned local pre-optimization code.

Prepare the baseline source using reports/market_capture_preoptimization.patch on a
temporary copy of market_capture_store.py. Only that exact pinned source is accepted.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import types
from pathlib import Path

import benchmark_market_capture_store as bench

from quantai.data import market_capture_store as optimized

BASELINE_SHA256 = "7e0ded9a315768b58309fdf3200086d61837dac0bec16b399ee83169c972db75"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.baseline_source.stat().st_size > 128 * 1024:
        raise ValueError("baseline source outside bound")
    raw = args.baseline_source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != BASELINE_SHA256:
        raise ValueError("only the exact reviewed preoptimization source is accepted")
    # This executes only the pinned source published alongside the benchmark patch.
    baseline = types.ModuleType("capture_before")
    exec(compile(raw, str(args.baseline_source), "exec"), baseline.__dict__)
    results = []
    for i in range(4):
        pair = {}
        for label, implementation in ([("before", baseline), ("after", optimized)] if i % 2 == 0
                                      else [("after", optimized), ("before", baseline)]):
            bench.store = implementation
            pair[label] = bench.scenario(1600, 128)
        if pair["before"]["canonical_tape_sha256"] != pair["after"]["canonical_tape_sha256"]:
            raise ValueError("paired canonical output differs")
        results.append(pair)
    output = {
        "schema": "quantai-capture-paired-performance-v1",
        "scope": "isolated serial local generated 1600 events /128 batches, four alternated order pairs; not a competitor or live throughput test",
        "before_sha256": BASELINE_SHA256,
        "after_sha256": hashlib.sha256(Path(optimized.__file__).read_bytes()).hexdigest(),
        "pairs": results,
        "median_append_speed_ratio": statistics.median(x["before"]["append_wall_seconds"] /
                                                         x["after"]["append_wall_seconds"] for x in results),
        "median_replay_speed_ratio": statistics.median(x["before"]["median_full_replay_seconds"] /
                                                         x["after"]["median_full_replay_seconds"] for x in results),
    }
    with args.out.open("x", encoding="utf-8") as file:
        json.dump(output, file, indent=2)
        file.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
