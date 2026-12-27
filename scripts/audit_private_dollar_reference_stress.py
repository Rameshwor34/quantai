"""Private noncommercial dollar-reference stress; never publishes source data."""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.paper.journal import _checked_local_path, read_bounded  # noqa: E402
from quantai.quote_stream.model import canonical, strict_json  # noqa: E402
from quantai.research.private_dollar_reference_stress import audit_reference_stress  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--expected-manifest-sha256", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    try:
        raw = read_bounded(args.manifest, 64 * 1024)
        pin = hashlib.sha256(raw).hexdigest()
        if pin != args.expected_manifest_sha256:
            raise ValueError("private manifest pin mismatch")
        result = audit_reference_stress(args.source_dir, strict_json(raw, maximum=64 * 1024))
        result["manifest_sha256"] = pin
        result_bytes = canonical(result) + b"\n"
        target = _checked_local_path(args.out, exists=False)
        with target.open("xb") as stream:
            stream.write(result_bytes)
        print(f"private noncommercial report bytes={len(result_bytes)} sha256={hashlib.sha256(result_bytes).hexdigest()}")
        return 0
    except (ValueError, TypeError, ArithmeticError, OSError, UnicodeError) as exc:
        print(f"private reference audit rejected: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
