"""Plan, run, verify or compare isolated local QuantAI research replays."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.research.replay import ReplaySpec, compare_results, execute_job, make_plan, verify_replay  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    for action in ("plan", "run"):
        p = subs.add_parser(action)
        p.add_argument("--repo", type=Path, default=ROOT)
        p.add_argument("--data-dir", type=Path, required=True)
        p.add_argument("--kind", choices=("campaign", "mine", "btcx"), required=True)
        p.add_argument("--data", required=True)
        p.add_argument("--markets", default="")
        p.add_argument("--prior-trials", type=int, default=0)
        p.add_argument("--holdout-reason", default="")
        if action == "run":
            p.add_argument("--job-id", required=True)
            p.add_argument("--timeout-seconds", type=int, default=3600)
    verify = subs.add_parser("verify")
    verify.add_argument("folder", type=Path)
    verify.add_argument("--expected-sha256")
    verify.add_argument("--data-dir", type=Path)
    diff = subs.add_parser("compare")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    args = parser.parse_args()
    if args.action == "verify":
        print(json.dumps(verify_replay(args.folder, expected_sha256=args.expected_sha256, data_dir=args.data_dir), indent=2))
        return 0
    if args.action == "compare":
        print(json.dumps(compare_results(args.before, args.after), indent=2, allow_nan=False))
        return 0
    spec = ReplaySpec(args.kind, args.data, tuple(x for x in args.markets.split(",") if x),
                      args.prior_trials, args.holdout_reason)
    if args.action == "plan":
        print(json.dumps(make_plan(args.repo, args.data_dir, spec), indent=2))
        return 0
    folder, result = execute_job(args.repo, args.data_dir, spec, args.job_id, timeout_seconds=args.timeout_seconds)
    print(json.dumps({"folder": str(folder), "status": result["status"], "returncode": result["returncode"],
                      "elapsed_seconds": result["elapsed_seconds"], "outputs": len(result["outputs"])}, indent=2))
    return 0 if result["status"] == "complete" else 1


if __name__ == "__main__":
    raise SystemExit(main())
