"""Run a pinned offline displayed-depth cost audit, with no market or account access."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.backtest.depth_cost_audit import audit_displayed_depth  # noqa: E402
from quantai.multicurrency.model import MAX_INPUT_BYTES, strict_json  # noqa: E402
from quantai.paper.journal import _checked_local_path, read_bounded  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--expected-input-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        raw = read_bounded(args.input, MAX_INPUT_BYTES)
        actual = hashlib.sha256(raw).hexdigest()
        if actual != args.expected_input_sha256:
            raise ValueError("input pin mismatch")
        result = audit_displayed_depth(strict_json(raw))
        report = json.dumps({**result, "input_file_sha256": actual}, ensure_ascii=True,
                            allow_nan=False, sort_keys=True, indent=2).encode("ascii") + b"\n"
        dest = _checked_local_path(args.out, exists=False)
        with dest.open("xb") as stream:
            stream.write(report)
        print(json.dumps({"output_sha256": hashlib.sha256(report).hexdigest(), "bytes": len(report),
                          "source_scope": result["source_scope"], "fixed_intents": result["fixed_intent_count"]}))
    except (ArithmeticError, KeyError, OSError, TypeError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
