"""Capture free public OSV query results or replay a source-pinned offline advisory review."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from quantai.research import dependency_advisory_review as review  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("plan", "capture-public-osv", "capture-public-details", "review", "verify"):
        p = sub.add_parser(name)
        for field in ("repo", "inventory"):
            p.add_argument("--"+field, type=Path, required=True)
        p.add_argument("--revision", required=True)
        p.add_argument("--inventory-sha256", required=True)
        if name in ("plan", "capture-public-osv", "capture-public-details"):
            p.add_argument("--output", type=Path, required=True)
            if name == "capture-public-details":
                p.add_argument("--capture", type=Path, required=True)
                p.add_argument("--capture-sha256", required=True)
        else:
            p.add_argument("--capture", type=Path, required=True)
            p.add_argument("--capture-sha256", required=True)
            p.add_argument("--as-of-utc", required=True)
            p.add_argument("--detail-capture", type=Path)
            p.add_argument("--detail-capture-sha256")
            p.add_argument("--directory", type=Path, required=True)
            if name == "verify":
                p.add_argument("--expected-report-sha256", required=True)
    a = parser.parse_args()
    try:
        plan = review.source_plan(a.repo, a.revision, a.inventory, a.inventory_sha256)
        if a.command == "plan":
            out = review.paths._checked_local_path(a.output, exists=False)
            review.paths._filename(out.name, {"json"})
            raw = review.canonical(plan)+b"\n"
            review.write_receipt(out, raw)
            result = {"plan_sha256": review.paths._sha(raw), "queries": len(plan["queries"])}
        elif a.command == "capture-public-osv":
            result = review.capture_file(a.output, plan)
        elif a.command == "capture-public-details":
            raw = review.paths._read_pin(a.capture, a.capture_sha256, review.MAX_BYTES)
            cap = review.strict_json(raw)
            if raw != review.canonical(cap)+b"\n":
                raise ValueError("canonical capture required")
            out = review.paths._checked_local_path(a.output, exists=False)
            review.paths._filename(out.name, {"json"})
            if out.exists():
                raise ValueError("fresh output required")
            details = review.canonical(review.detail_capture(plan, cap))+b"\n"
            if len(details) > review.MAX_BYTES:
                raise ValueError("detail capture too large")
            review.write_receipt(out, details)
            result = {"detail_capture_sha256": review.paths._sha(details)}
        else:
            args = (plan, a.capture, a.capture_sha256, a.as_of_utc, a.detail_capture, a.detail_capture_sha256,
                    review.source_roles(a.repo, a.revision))
            result = (review.create(a.directory, *args) if a.command == "review" else
                      review.verify(a.directory, a.expected_report_sha256, *args))
    except (ValueError, OSError, ArithmeticError, TypeError, KeyError, RecursionError, subprocess.SubprocessError):
        print('{"error":"dependency_advisory_review_rejected"}', file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
