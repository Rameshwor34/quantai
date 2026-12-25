"""Reconcile a saved campaign's grid, log, returns, summaries and provenance."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.campaign_audit import audit_campaign  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--require-receipt", action="store_true")
    args = ap.parse_args()
    print(json.dumps(audit_campaign(args.folder, require_receipt=args.require_receipt), indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
