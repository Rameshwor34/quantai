"""Audit a bounded local ECB reference-rate ZIP and receipt; no network."""
from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path
from zoneinfo import ZoneInfoNotFoundError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data.ecb_reference_fx import audit, canonical, load_archive  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--expected-receipt-sha256", required=True)
    parser.add_argument("--out", type=Path, help="optional new aggregate-only output; never overwrite")
    args = parser.parse_args()
    try:
        report = canonical(audit(load_archive(
            args.archive, args.receipt, args.expected_sha256, args.expected_receipt_sha256
        )))
        if args.out is not None:
            with args.out.open("xb") as f:
                f.write(report)
        else:
            sys.stdout.buffer.write(report)
    except (ValueError, OSError, zipfile.BadZipFile, RuntimeError, ZoneInfoNotFoundError) as exc:
        print(f"blocked: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
