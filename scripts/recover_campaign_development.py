"""Optional development-only local unit checkpoint runner; no holdout or publishing."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.campaign_recovery import run_recovery  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw",type=Path,required=True)
    p.add_argument("--checkpoint-directory",type=Path,required=True)
    p.add_argument("--markets",nargs="+",choices=["equities","crypto"],required=True)
    p.add_argument("--models",nargs="+",choices=["buy_and_hold","one_over_n","momentum","ridge","lightgbm","lstm"],required=True)
    p.add_argument("--seeds",nargs="+",type=int,required=True)
    p.add_argument("--costs",nargs="+",type=int,required=True)
    p.add_argument("--prior-trials",type=int,required=True)
    p.add_argument("--holdout-reopen-note",required=True)
    p.add_argument("--max-new-units",type=int,required=True)
    a = p.parse_args()
    result = run_recovery(a.raw,a.checkpoint_directory,markets=tuple(a.markets),models=tuple(a.models),
                          seeds=tuple(a.seeds),costs=tuple(a.costs),prior_trials=a.prior_trials,
                          holdout_reopen_note=a.holdout_reopen_note,max_new_units=a.max_new_units)
    print(json.dumps(result,sort_keys=True,allow_nan=False))


if __name__ == "__main__":
    main()
