"""Run a generated same-mark credit eligibility transition and cost review."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from quantai.data.credit_migration_transition import credit_migration_transition  # noqa: E402
from quantai.multicurrency.model import MAX_INPUT_BYTES, strict_json  # noqa: E402


def _read(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_INPUT_BYTES:
        raise ValueError("bounded local nonsymlink input required")
    with path.open("rb") as stream:
        return strict_json(stream.read(MAX_INPUT_BYTES + 1))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--classification", type=Path, required=True)
    p.add_argument("--before", type=int, required=True)
    p.add_argument("--after", type=int, required=True)
    p.add_argument("--sale-inputs", type=Path, required=True)
    a = p.parse_args()
    try:
        result = credit_migration_transition(
            {
                "scope": "fictional_credit_migration_transition",
                "classification": _read(a.classification),
                "before_issue": a.before,
                "after_issue": a.after,
                "sale_inputs": _read(a.sale_inputs),
            }
        )
    except (ValueError, TypeError, OSError) as exc:
        p.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
