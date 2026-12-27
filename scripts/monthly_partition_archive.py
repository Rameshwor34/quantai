"""Create, inspect, scan or restore a local bounded monthly partition history."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data import monthly_partition_archive as archive  # noqa: E402
from quantai.research import external_strategy_validation as native  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive-dir", type=Path, required=True)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--generated-test-only", action="store_true")
    group.add_argument("--local-client-owned-rights-declared", action="store_true")
    sub = p.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create")
    create.add_argument("--plan", type=Path, required=True)
    create.add_argument("--plan-sha256", required=True)
    create.add_argument("--input-dir", type=Path, required=True)
    inspect = sub.add_parser("inspect")
    inspect.add_argument("--snapshot-sha256", required=True)
    scan = sub.add_parser("scan")
    scan.add_argument("--snapshot-sha256", required=True)
    scan.add_argument("--start", required=True)
    scan.add_argument("--end", required=True)
    scan.add_argument("--columns", nargs="+", required=True, choices=archive.FIELDS)
    scan.add_argument("--instrument", action="append")
    scan.add_argument("--batch-size", type=int, default=archive.MAX_BATCH)
    restore = sub.add_parser("export-history")
    restore.add_argument("--snapshot-sha256", required=True)
    restore.add_argument("--new-local-directory", required=True, type=Path)
    a = p.parse_args()
    try:
        if a.command == "create":
            raw = native.read_local(a.plan, limit=archive.MAX_MANIFEST)
            plan = archive.load_plan(raw, a.plan_sha256, a.input_dir, generated=a.generated_test_only)
            result = archive.create_snapshot(a.archive_dir, **plan)
        elif a.command == "inspect":
            result = archive.inspect(a.archive_dir, a.snapshot_sha256, generated=a.generated_test_only)
        elif a.command == "scan":
            result = archive.scan(a.archive_dir, a.snapshot_sha256, start=a.start, end=a.end,
                                  columns=a.columns, instrument_ids=a.instrument, batch_size=a.batch_size,
                                  generated=a.generated_test_only)
        else:
            result = archive.export_history(a.archive_dir, a.snapshot_sha256, a.new_local_directory,
                                            generated=a.generated_test_only)
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
        return 0
    except (ValueError, OSError, TypeError, KeyError, ArithmeticError, archive.pa.ArrowException):
        print(json.dumps({"status": "blocked", "reason": "invalid local source contract, pin, partition or archive"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
