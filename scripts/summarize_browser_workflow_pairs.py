"""Summarize matched browser workflow receipts without hiding failures.

This consumes already recorded synthetic QA receipts, not market evidence.
Timing is descriptive; it cannot establish competitor or production performance.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
from pathlib import Path
from typing import Any

STEPS = (
    "guided-rehearsal-offline-and-reset",
    "project-generated-handoff-files",
    "project-to-desk-offline-handoff",
    "manual-generated-file-admission",
    "preflight-pin-progress-and-review",
)
EXPECTED = {(width, step) for width in (390, 1440) for step in STEPS}


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def describe(values: list[float | int]) -> dict:
    return {"median": statistics.median(values), "min": min(values), "max": max(values)}


def non_timing(check: dict) -> dict:
    return {key: value for key, value in check.items() if key != "elapsed_ms"}


def summarize(pairs: int, labels: tuple[str, str], directory: Path, protocol: dict) -> dict:
    if type(pairs) is not int or not 1 <= pairs <= 100:
        raise ValueError("pair count must be between 1 and 100")
    if len(set(labels)) != 2 or any(not re.fullmatch(r"[A-Za-z0-9_-]+", label) for label in labels):
        raise ValueError("two different safe revision labels required")
    before, after = labels
    expected_browser = protocol["execution"]["browser"].removeprefix("Chromium ")
    failures: list[dict] = []
    records: list[dict] = []
    runs: dict[tuple[int, str], dict] = {}
    semantics: dict[tuple[int, str], dict] = {}
    for pair in range(1, pairs + 1):
        for label in labels:
            path = directory / f"{pair}-{label}.json"
            try:
                raw = path.read_bytes()
                receipt = json.loads(raw)
            except (OSError, ValueError) as exc:
                failures.append({"pair": pair, "revision": label, "issue": type(exc).__name__})
                continue
            records.append({"pair": pair, "revision": label, "receipt_sha256": sha256(raw), "receipt": receipt})
            checks = receipt.get("checks") if isinstance(receipt, dict) else None
            if not isinstance(checks, list) or receipt.get("schema") != 1 or receipt.get("base") != "/" or not isinstance(receipt.get("chromium"), str) or receipt["chromium"].removeprefix("Chromium ") != expected_browser:
                failures.append({"pair": pair, "revision": label, "issue": "unexpected receipt identity"})
                continue
            try:
                keys = [(check["width"], check["step"]) for check in checks]
                valid = len(keys) == len(EXPECTED) and set(keys) == EXPECTED and all(
                    type(check["passed"]) is bool and type(check["elapsed_ms"]) is int and check["elapsed_ms"] > 0
                    for check in checks
                )
            except (KeyError, TypeError):
                valid = False
            if not valid:
                failures.append({"pair": pair, "revision": label, "issue": "invalid or duplicate workflow coverage"})
                continue
            runs[pair, label] = dict(zip(keys, checks, strict=True))
            for key, check in runs[pair, label].items():
                if not check["passed"]:
                    failures.append({"pair": pair, "revision": label, "width": key[0], "step": key[1],
                                     "issue": str(check.get("error", "workflow failed"))})
                    continue
                semantic = non_timing(check)
                if key not in semantics:
                    semantics[key] = semantic
                elif semantic != semantics[key]:
                    failures.append({"pair": pair, "revision": label, "width": key[0], "step": key[1],
                                     "issue": "non-timing result fields changed"})
    matched: dict[tuple[int, str], list[tuple[int, int]]] = {key: [] for key in EXPECTED}
    totals: list[dict] = []
    for pair in range(1, pairs + 1):
        a, b = runs.get((pair, before)), runs.get((pair, after))
        if a is None or b is None:
            continue
        eligible = []
        for key in sorted(EXPECTED):
            x, y = a[key], b[key]
            if x["passed"] and y["passed"] and non_timing(x) == non_timing(y) == semantics[key]:
                matched[key].append((x["elapsed_ms"], y["elapsed_ms"]))
                eligible.append(key)
        if len(eligible) == len(EXPECTED):
            xsum = sum(a[key]["elapsed_ms"] for key in eligible)
            ysum = sum(b[key]["elapsed_ms"] for key in eligible)
            totals.append({"pair": pair, "before_sum_ms": xsum, "after_sum_ms": ysum,
                           "after_over_before_ratio": round(ysum / xsum, 6)})
    task_rows = []
    for (width, step), values in sorted(matched.items()):
        if not values:
            continue
        a_times, b_times = zip(*values, strict=True)
        task_rows.append({"width": width, "step": step, "matched_pairs": len(values),
                          "before_ms": describe(list(a_times)), "after_ms": describe(list(b_times)),
                          "after_over_before_paired_ratio": describe([round(y / x, 6) for x, y in values])})
    valid_checks = [check for run in runs.values() for check in run.values()]
    result: dict[str, Any] = {
        "schema": "quantai-local-workflow-matched-timing-v2",
        "protocol": protocol,
        "before_label": before, "after_label": after,
        "planned_pairs": pairs, "receipts": records,
        "failures_and_mismatches": failures,
        "complete_pairs": len(totals),
        "workflow_checks_executed": len(valid_checks),
        "workflow_checks_passed": sum(check["passed"] for check in valid_checks),
        "matched_successful_task_pairs": sum(len(values) for values in matched.values()),
        "successful_non_timing_semantic_mismatches": sum(x["issue"] == "non-timing result fields changed" for x in failures),
        "pair_totals": totals, "per_task_descriptive": task_rows,
        "claim_boundaries": "Descriptive local timings only. No production or competitor-speedup claim; failed pairs remain explicit.",
    }
    if totals:
        result["sum_duration_descriptive"] = {
            "before_ms": describe([row["before_sum_ms"] for row in totals]),
            "after_ms": describe([row["after_sum_ms"] for row in totals]),
            "after_over_before_paired_ratio": describe([row["after_over_before_ratio"] for row in totals]),
        }
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--before", required=True)
    parser.add_argument("--after", required=True)
    parser.add_argument("--pairs", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    protocol = json.loads(args.protocol.read_text(encoding="utf-8"))
    if protocol["execution"]["planned_pairs"] != args.pairs:
        raise ValueError("pair count must match the recorded protocol")
    result = summarize(args.pairs, (args.before, args.after), args.directory, protocol)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"{result['workflow_checks_passed']}/{result['workflow_checks_executed']} workflow checks passed; "
          f"{result['complete_pairs']}/{args.pairs} complete semantic timing pairs; "
          f"{len(result['failures_and_mismatches'])} failures or mismatches preserved.")
    return int(bool(result["failures_and_mismatches"]))


if __name__ == "__main__":
    raise SystemExit(main())
