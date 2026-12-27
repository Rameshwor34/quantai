"""Read four independently pinned private normalized statement exports; no account connection."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.paper.journal import _checked_local_path, read_bounded  # noqa: E402
from quantai.research.account_statement_bridge import MAX_BYTES, ROLES, reconcile_statement_exports  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--expected-manifest-sha256", required=True)
    for role in sorted(ROLES):
        parser.add_argument("--" + role, required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    try:
        paths = [args.manifest] + [getattr(args, role) for role in sorted(ROLES)]
        resolved = [_checked_local_path(path, exists=True) for path in paths]
        if len(set(resolved)) != len(paths):
            raise ValueError("separate manifest and four source files required")
        result = reconcile_statement_exports(read_bounded(resolved[0], MAX_BYTES),
                                             {role: read_bounded(getattr(args, role), MAX_BYTES) for role in ROLES},
                                             expected_manifest_sha256=args.expected_manifest_sha256)
        raw = json.dumps(result, ensure_ascii=True, sort_keys=True, allow_nan=False, indent=2).encode("ascii") + b"\n"
        dest = _checked_local_path(args.out, exists=False)
        with dest.open("xb") as stream:
            stream.write(raw)
        print(json.dumps({"status": result["status"], "output_sha256": hashlib.sha256(raw).hexdigest(),
                          "bytes": len(raw), "exception_count": len(result["exceptions"])}))
        return 0 if result["status"] == "matched_declared_complete_sources" else 3
    except (ValueError, TypeError, KeyError, ArithmeticError, OSError) as exc:
        # Don't print raw records, source paths, or account IDs on invalid private input.
        print(json.dumps({"status": "invalid_or_unavailable_input", "error_type": type(exc).__name__}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
