"""Prepare or verify a new local SDK job from separate exact dated return exports."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.research import separate_return_onboarding as onboarding  # noqa: E402
from quantai.research.external_strategy_validation import MAX_BYTES  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("strategy", "benchmark", "calendar", "config"):
        p.add_argument("--"+name, required=True, type=Path)
        p.add_argument("--"+name+"-sha256", required=True)
    p.add_argument("--output-dir", required=True, type=Path)
    p.add_argument("--verify-onboarding-sha256")
    a = p.parse_args()
    try:
        values = [
            onboarding.read_input(getattr(a, name), getattr(a, name+"_sha256"), limit)
            for name, limit in (("strategy", MAX_BYTES), ("benchmark", MAX_BYTES),
                                ("calendar", onboarding.MAX_CALENDAR), ("config", onboarding.MAX_CONFIG))
        ]
        if a.verify_onboarding_sha256 is None:
            result = onboarding.prepare(*values, a.output_dir)
        else:
            result = onboarding.verify(*values, a.output_dir, a.verify_onboarding_sha256)
    except (ValueError, OSError, TypeError, KeyError, ArithmeticError):
        print("Onboarding refused: check independent pins, exact dates, declared units/basis and local inventory.",
              file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
