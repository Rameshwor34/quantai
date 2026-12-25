"""Independently reconcile a saved full registered BTC-X aggregate report."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.graph_aggregate_audit import audit_graph_aggregate  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--require-receipt", action="store_true")
    args = p.parse_args()
    print(json.dumps(audit_graph_aggregate(args.folder, require_receipt=args.require_receipt), indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
