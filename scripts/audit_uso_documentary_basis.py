"""Isolated sponsor displayed values and dated public CFTC order; no market feed or trades."""
from __future__ import annotations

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


def audit():
    s=PoolDisplay(date(2026,12,24),12323603,"1684478807.80","136.69","136.04","136.02","-0.48",960,780)
    basis=display_review(s)
    exposure=futures_notional_check(contracts=18919,multiplier=1000,displayed_price="80.9300",
                                    reported_row_amount="1531114670.00",net_assets_usd=s.net_assets_usd)
    assert (Decimal(s.net_assets_usd)/s.shares).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)==Decimal(s.nav_usd)
    assert ((Decimal(s.quoted_midpoint_usd)/Decimal(s.nav_usd)-1)*100).quantize(
        Decimal(".01"),rounding=ROUND_HALF_UP)==Decimal(s.disclosed_premium_percent)
    assert Fraction(exposure["derived_exposure_notional_usd"])==Fraction(Decimal(18919)*1000*Decimal("80.9300"))
    states=[documented_2020_state(date.fromisoformat(d),date(2021,11,9)) for d in (
        "2020-04-01","2020-04-20","2020-04-21","2020-04-22","2020-04-23","2020-04-24",
        "2020-04-27","2020-05-21","2020-05-28","2020-06-09","2020-06-12","2020-06-20")]
    assert all(x["actual_historical_receipt"] is None for x in states)
    return {"scope":"isolated_sponsor_display_arithmetic_and_retrospective_CFTC_order",
            "basis":basis,"exposure":exposure,"documentary_states":states,
            "same_day_historical_view":documented_2020_state(date(2020,4,22),date(2020,4,22)),
            "actual_holdings_full_tape":None,"actual_market_return":None}


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,indent=2))
