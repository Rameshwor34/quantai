"""Exact offline fictional linear-perpetual economics; no market connection."""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.paper.journal import read_bounded  # noqa: E402
from quantai.quote_stream.model import canonical, strict_json  # noqa: E402
from quantai.research.crypto_perpetual_economics import review_economics  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    args = parser.parse_args()
    try:
        raw = read_bounded(args.input, 128 * 1024)
        result = review_economics(strict_json(raw, maximum=128 * 1024))
        result["input_sha256"] = hashlib.sha256(raw).hexdigest()
        sys.stdout.buffer.write(canonical(result) + b"\n")
        return 0
    except (TypeError, ValueError, ArithmeticError, OSError) as exc:
        print(f"fictional perpetual review rejected: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
