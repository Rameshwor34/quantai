"""Profile a pinned client-owned local historical index symbol archive; aggregate only."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from quantai.data.security_master_archive_profile import MAX_BYTES, profile  # noqa: E402
from quantai.paper.journal import read_bounded  # noqa: E402
from quantai.research.external_strategy_validation import write_receipt  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--expected-input-sha256", required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    try:
        raw = read_bounded(a.input, MAX_BYTES)
        if hashlib.sha256(raw).hexdigest() != a.expected_input_sha256:
            raise ValueError("input SHA-256 mismatch")
        content = json.dumps(profile(raw), sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"
        write_receipt(a.out, content)
        print(hashlib.sha256(content).hexdigest())
        return 0
    except (ValueError, OSError, UnicodeError, TypeError, KeyError) as exc:
        print(f"withheld: {type(exc).__name__}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
