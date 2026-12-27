"""Installed-package CLI for read-only research inspection and offline planning."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import platform
import sys
from pathlib import Path

from quantai import __version__


def doctor() -> dict:
    packages = {}
    for name in ("numpy", "pandas", "scipy", "scikit-learn", "torch", "lightgbm", "packaging"):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    return {"schema": "quantai-doctor-v1", "quantai_version": __version__, "python": platform.python_version(),
            "platform": sys.platform, "dependency_versions": packages,
            "scope": "local package and dependency metadata only; no network, training or deployment"}


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="quantai", description=__doc__)
    root.add_argument("--version", action="version", version=f"quantai {__version__}")
    sub = root.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="local version and dependency summary without executing models")
    deps = sub.add_parser("audit-deps", help="compare installed metadata with an explicit local lock")
    deps.add_argument("--lock", required=True, type=Path)
    deps.add_argument("--project", required=True, type=Path)
    deps.add_argument("--require-exact", action="store_true")
    bundle = sub.add_parser("verify-bundle", help="verify an existing documentation-only bundle")
    bundle.add_argument("file", type=Path)
    bundle.add_argument("--expected-sha256")
    wheel = sub.add_parser("verify-wheel", help="verify exact local Python wheel RECORD")
    wheel.add_argument("file", type=Path)
    replay = sub.add_parser("verify-replay", help="verify a previously executed local research receipt")
    replay.add_argument("folder", type=Path)
    replay.add_argument("--expected-sha256")
    replay.add_argument("--data-dir", type=Path)
    plan = sub.add_parser("plan-replay", help="plan only; no training, downloads or holdout access")
    plan.add_argument("--repo", type=Path, required=True)
    plan.add_argument("--data-dir", type=Path, required=True)
    plan.add_argument("--kind", choices=["campaign", "mine", "btcx"], required=True)
    plan.add_argument("--data", required=True)
    plan.add_argument("--markets", default="")
    plan.add_argument("--prior-trials", type=int, default=0)
    plan.add_argument("--holdout-reason", default="")
    campaign = sub.add_parser("audit-campaign", help="reconcile saved campaign summary and trial accounting")
    campaign.add_argument("folder", type=Path)
    campaign.add_argument("--require-receipt", action="store_true")
    graph = sub.add_parser("audit-graph", help="reconcile saved registered BTC-X aggregate arithmetic")
    graph.add_argument("folder", type=Path)
    graph.add_argument("--require-receipt", action="store_true")
    match = sub.add_parser("compare-campaign", help="compare matched date and configuration aggregate metrics")
    match.add_argument("before", type=Path)
    match.add_argument("after", type=Path)
    match.add_argument("--market", choices=["equities", "crypto"], required=True)
    graph_summary = sub.add_parser("verify-graph-summary", help="verify corrected aggregate graph arithmetic without raw records")
    graph_summary.add_argument("file", type=Path)
    graph_summary.add_argument("--expected-sha256", required=True)
    inventory = sub.add_parser("verify-dependency-inventory", help="reproduce a local declared-lock dependency inventory from exact Git source")
    inventory.add_argument("file", type=Path)
    inventory.add_argument("--repo", type=Path, required=True)
    inventory.add_argument("--expected-sha256", required=True)
    npm = sub.add_parser("audit-npm-lock", help="audit declared npm lock metadata offline, not installed package authenticity")
    npm.add_argument("--repo", type=Path, required=True)
    npm.add_argument("--revision", required=True)
    tests = sub.add_parser("verify-test-receipt", help="verify an aggregate test receipt without claiming test execution")
    tests.add_argument("file", type=Path)
    tests.add_argument("--expected-sha256", required=True)
    from quantai.research.finance_workbench import KINDS

    finance = sub.add_parser("finance-review", help="run one private offline finance model on independently pinned input")
    finance.add_argument("--kind", choices=sorted(KINDS), required=True)
    finance.add_argument("--input", type=Path, required=True)
    finance.add_argument("--expected-input-sha256", required=True)
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    command = args.command
    status = 0
    if command == "doctor":
        result = doctor()
    elif command == "audit-deps":
        from quantai.research.dependency_audit import audit_lock

        result = audit_lock(args.lock, args.project)
        if args.require_exact and (result["issues"] or result["component_counts"].get("compatible_local_or_normalized")):
            status = 1
    elif command == "verify-bundle":
        from quantai.research.evidence_bundle import MAX_ENTRY, MAX_TOTAL, verify_bundle

        if not args.file.is_file() or args.file.is_symlink() or args.file.stat().st_size > MAX_TOTAL+MAX_ENTRY:
            raise ValueError("invalid or oversized local evidence bundle")
        result = verify_bundle(args.file.read_bytes(), expected_sha256=args.expected_sha256)
    elif command == "verify-wheel":
        from quantai.research.package_witness import verify_wheel

        result = verify_wheel(args.file)
    elif command == "verify-replay":
        from quantai.research.replay import verify_replay

        result = verify_replay(args.folder, expected_sha256=args.expected_sha256, data_dir=args.data_dir)
    elif command == "plan-replay":
        from quantai.research.replay import ReplaySpec, make_plan

        spec = ReplaySpec(args.kind, args.data, tuple(s for s in args.markets.split(",") if s),
                          args.prior_trials, args.holdout_reason)
        result = make_plan(args.repo, args.data_dir, spec)
    elif command == "audit-campaign":
        from quantai.research.campaign_audit import audit_campaign

        result = audit_campaign(args.folder, require_receipt=args.require_receipt)
    elif command == "audit-graph":
        from quantai.research.graph_aggregate_audit import audit_graph_aggregate

        result = audit_graph_aggregate(args.folder, require_receipt=args.require_receipt)
    elif command == "compare-campaign":
        from quantai.research.campaign_compare import compare_campaign_market

        result = compare_campaign_market(args.before, args.after, args.market)
    elif command == "verify-graph-summary":
        from quantai.research.registered_graph_summary import read_pinned, validate_summary

        result = validate_summary(read_pinned(args.file, args.expected_sha256))
    elif command == "verify-dependency-inventory":
        from quantai.research.dependency_inventory import verify_inventory

        result = verify_inventory(args.repo, args.file, args.expected_sha256)
    elif command == "audit-npm-lock":
        from quantai.research.npm_lock_audit import audit_repo

        result = audit_repo(args.repo, args.revision)
    elif command == "verify-test-receipt":
        from quantai.research.test_validation_receipt import verify_receipt

        result = verify_receipt(args.file, expected_sha256=args.expected_sha256)
    elif command == "finance-review":
        from quantai.research.finance_workbench import run_finance_review

        result = run_finance_review(args.kind, args.input, args.expected_input_sha256)
    else:
        raise ValueError("unknown read-only command")
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
