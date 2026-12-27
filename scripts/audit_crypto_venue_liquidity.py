"""Pinned fictional venue custody/transfer review; no exchange or wallet actions."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.paper.journal import _checked_local_path, read_bounded  # noqa: E402
from quantai.quote_stream.model import strict_json  # noqa: E402
from quantai.research.crypto_venue_liquidity import review_venue_liquidity  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--expected-input-sha256", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    try:
        maximum = 512 * 1024
        raw = read_bounded(args.input, maximum)
        actual = hashlib.sha256(raw).hexdigest()
        if actual != args.expected_input_sha256:
            raise ValueError("input pin mismatch")
        report = review_venue_liquidity(strict_json(raw, maximum=maximum))
        data = json.dumps({**report, "input_file_sha256": actual}, sort_keys=True, indent=2,
                          ensure_ascii=True, allow_nan=False).encode("ascii") + b"\n"
        dest = _checked_local_path(args.out, exists=False)
        with dest.open("xb") as stream:
            stream.write(data)
        print(json.dumps({"output_sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                          "review_count": len(report["reviews"]), "mode": report["mode"]}))
    except (TypeError, ValueError, KeyError, ArithmeticError, OSError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
