"""Read the installed environment versus a pinned requirements lock; no package changes."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.dependency_audit import audit_lock  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lock", type=Path, default=ROOT / "requirements.lock")
    p.add_argument("--project", type=Path, default=ROOT / "pyproject.toml")
    p.add_argument("--runtime-only", action="store_true", help="exclude direct dev requirement checks (lock remains full)")
    p.add_argument("--summary", action="store_true")
    p.add_argument("--require-exact", action="store_true", help="return failure when pins are not exact or metadata issues exist")
    args = p.parse_args()
    r = audit_lock(args.lock, args.project, include_dev=not args.runtime_only)
    if args.summary:
        output = {k: v for k, v in r.items() if k not in {"components", "active_default_metadata_edges"}}
        output["edge_count"] = len(r["active_default_metadata_edges"])
    else:
        output = r
    print(json.dumps(output, indent=2, sort_keys=True, allow_nan=False))
    return 1 if args.require_exact and (r["issues"] or r["component_counts"].get("compatible_local_or_normalized")) else 0


if __name__ == "__main__":
    raise SystemExit(main())
