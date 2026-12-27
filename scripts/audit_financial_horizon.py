"""Read a private complete net-return JSON stream; write local horizon risk summary."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from quantai.portfolio.horizon_audit import audit_horizon_risk


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    args = parser.parse_args(argv)
    if not args.input.is_file() or args.input.stat().st_size > 5 * 1024**2:
        parser.error("local file of at most 5 MiB required")

    def duplicates(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON field {key}")
            result[key] = value
        return result

    def reject_constant(value):
        raise ValueError(f"non-JSON numeric constant {value}")

    try:
        payload = json.loads(
            args.input.read_text(encoding="utf-8"),
            object_pairs_hook=duplicates,
            parse_constant=reject_constant,
        )
        report = audit_horizon_risk(payload)
        encoded = json.dumps(report, indent=2, allow_nan=False)
    except (ValueError, KeyError, TypeError, OverflowError, OSError) as exc:
        parser.error(str(exc))
    print(encoded)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
