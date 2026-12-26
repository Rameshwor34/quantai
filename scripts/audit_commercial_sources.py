"""Read-only commercial source routing for a declared local lineage graph."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.commercial_sources import _unique, assess_lineage, load_policy  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lineage", type=Path, required=True, help="local JSON map of nodes to parent arrays")
    parser.add_argument("--target", required=True)
    args = parser.parse_args()
    if args.lineage.is_symlink() or not args.lineage.is_file() or args.lineage.stat().st_size > 65536:
        raise ValueError("bounded regular lineage file required")
    obj = json.loads(args.lineage.read_bytes(), object_pairs_hook=_unique)
    if type(obj) is not dict or any(type(v) is not list for v in obj.values()):
        raise ValueError("expected map of nodes to parent arrays")
    policy = load_policy(ROOT / "reports/commercial_source_policy.json")
    result = assess_lineage(policy, {k: tuple(v) for k, v in obj.items()}, args.target)
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
