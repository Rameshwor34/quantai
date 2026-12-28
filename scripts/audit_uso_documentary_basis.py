"""Isolated sponsor displayed values and dated public CFTC order; no market feed or trades."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research.commodity_pool_documentary_review import (  # noqa: E402
    PoolDisplay,
    display_review,
    documented_2020_state,
    futures_notional_check,
)

PRIVATE_DISPLAY_SHA="9d5492b35145c6c09f65e6ac96fcca0e0765926c95e20326927f737ae7f648d8"
PRIVATE_DISPLAY_BYTES=354


def read_private_display(path:Path):
    with path.open("rb") as f:
        raw=f.read(PRIVATE_DISPLAY_BYTES+1)
    if len(raw)!=PRIVATE_DISPLAY_BYTES or hashlib.sha256(raw).hexdigest()!=PRIVATE_DISPLAY_SHA:
        raise ValueError("exact private sponsor snapshot required; no public raw display or replacement")
    x=json.loads(raw)
    keys={"label_day","shares","net_assets_usd","nav_usd","quoted_midpoint_usd","last_trade_usd",
          "disclosed_premium_percent","midpoint_label_minute","scheduled_core_close_minute",
          "contracts","multiplier","displayed_price","reported_row_amount"}
    if set(x)!=keys:
        raise ValueError("unexpected private snapshot schema")
    return x


def audit(private_display:Path):
    x=read_private_display(private_display)
    s=PoolDisplay(date.fromisoformat(x["label_day"]),*(x[k] for k in (
        "shares","net_assets_usd","nav_usd","quoted_midpoint_usd","last_trade_usd",
        "disclosed_premium_percent","midpoint_label_minute","scheduled_core_close_minute")))
    basis=display_review(s)
    exposure=futures_notional_check(contracts=x["contracts"],multiplier=x["multiplier"],
                                    displayed_price=x["displayed_price"],
                                    reported_row_amount=x["reported_row_amount"],net_assets_usd=s.net_assets_usd)
    assert (Decimal(s.net_assets_usd)/s.shares).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)==Decimal(s.nav_usd)
    assert ((Decimal(s.quoted_midpoint_usd)/Decimal(s.nav_usd)-1)*100).quantize(
        Decimal(".01"),rounding=ROUND_HALF_UP)==Decimal(s.disclosed_premium_percent)
    assert Fraction(exposure["derived_exposure_notional_usd"])==Fraction(Decimal(x["contracts"])*x["multiplier"]*Decimal(x["displayed_price"]))
    states=[documented_2020_state(date.fromisoformat(d),date(2021,11,9)) for d in (
        "2020-04-01","2020-04-20","2020-04-21","2020-04-22","2020-04-23","2020-04-24",
        "2020-04-27","2020-05-21","2020-05-28","2020-06-09","2020-06-12","2020-06-20")]
    assert all(x["actual_historical_receipt"] is None for x in states)
    return {"scope":"isolated_sponsor_display_arithmetic_and_retrospective_CFTC_order",
            "basis":basis,"exposure":exposure,"documentary_states":states,
            "same_day_historical_view":documented_2020_state(date(2020,4,22),date(2020,4,22)),
            "actual_holdings_full_tape":None,"actual_market_return":None}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description="Private sponsor display audit")
    parser.add_argument("private_display",type=Path)
    args=parser.parse_args()
    print(json.dumps(audit(args.private_display),sort_keys=True,indent=2))
