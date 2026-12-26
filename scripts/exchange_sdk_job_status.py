"""Export/import/verify the local declared SDK job status exchange."""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.sdk_status_exchange import export, inspect, verify  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest="operation", required=True)
    e = commands.add_parser("export")
    e.add_argument("--index", required=True, type=Path)
    e.add_argument("--index-sha256", required=True)
    e.add_argument("--output-dir", required=True, type=Path)
    i = commands.add_parser("import")
    i.add_argument("--include-rows", action="store_true")
    v = commands.add_parser("verify")
    v.add_argument("--index", required=True, type=Path)
    v.add_argument("--index-sha256", required=True)
    for mode in (i, v):
        mode.add_argument("--csv", required=True, type=Path)
        mode.add_argument("--csv-sha256", required=True)
        mode.add_argument("--contract", required=True, type=Path)
        mode.add_argument("--contract-sha256", required=True)
    a = p.parse_args()
    try:
        if a.operation == "export":
            result = export(a.index, a.index_sha256, a.output_dir)
        elif a.operation == "verify":
            result = verify(a.index, a.index_sha256, a.csv, a.csv_sha256, a.contract, a.contract_sha256)
        else:
            rows = inspect(a.csv, a.csv_sha256, a.contract, a.contract_sha256)
            result = {"validated_exchange": True, "run_count": len({r.run_ref for r in rows}),
                      "job_count": len(rows), "artifact_bytes_verified": False, "source_replayed": False,
                      "public_sharing_cleared": False}
            if a.include_rows:
                result["rows"] = [asdict(r) for r in rows]
    except (ValueError, TypeError, OSError, KeyError, ArithmeticError):
        print("Status exchange refused: check local pins, exact version, job identities and declared statuses.",
              file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
