"""Offline actual North American context coverage and failed Canada source admission."""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from quantai.paper.journal import read_bounded  # noqa: E402
from quantai.research.canada_reference_coverage import receipt_bytes  # noqa: E402
from quantai.research.external_strategy_validation import write_receipt  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("failed", "bis", "ecb", "archival", "current"):
        p.add_argument(f"--{key}-source-dir", required=True, type=Path)
    p.add_argument("--receipt", required=True, type=Path)
    p.add_argument("--verify-sha256")
    a = p.parse_args()
    try:
        raw = receipt_bytes(a.failed_source_dir, a.bis_source_dir, a.ecb_source_dir,
                            a.archival_source_dir, a.current_source_dir)
        digest = hashlib.sha256(raw).hexdigest()
        if a.verify_sha256 is None:
            write_receipt(a.receipt, raw)
        elif a.verify_sha256 != digest or read_bounded(a.receipt, 2_000_000) != raw:
            raise ValueError("receipt mismatch")
        print(digest)
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f"blocked: {type(exc).__name__}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
