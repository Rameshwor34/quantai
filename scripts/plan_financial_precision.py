"""Prospective design-only equivalence precision grid in net bp per session."""
from __future__ import annotations

import argparse
import json

from quantai.validate.financial_precision import paired_precision_plan


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--margin-bp", type=float, required=True)
    p.add_argument("--sd-bp", type=float, nargs="+", required=True)
    p.add_argument("--ar1", type=float, nargs="+", required=True)
    p.add_argument("--true-gap-bp", type=float, nargs="+", required=True)
    p.add_argument("--alpha", type=float, required=True)
    p.add_argument("--power", type=float, required=True)
    p.add_argument("--max-sessions", type=int, required=True)
    p.add_argument("--sessions-per-year", type=int, required=True)
    a = p.parse_args(argv)
    try:
        result=paired_precision_plan(margin_bp=a.margin_bp,assumed_daily_difference_sd_bp=a.sd_bp,
                                     assumed_ar1=a.ar1,assumed_true_gap_bp=a.true_gap_bp,alpha=a.alpha,
                                     target_equivalence_power=a.power,max_sessions=a.max_sessions,
                                     sessions_per_year=a.sessions_per_year)
        print(json.dumps(result, indent=2, allow_nan=False))
    except ValueError as exc:
        p.error(str(exc))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
