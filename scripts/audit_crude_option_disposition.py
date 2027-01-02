"""Documentary LC/LO contract distinction and fictional exact settlement examples."""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.crude_option_disposition_review import (  # noqa: E402
    compare_hypothetical_claim,
    disposition,
    option_expiry_from_calendar,
)


def review():
    # Fictional business calendar, not a current exchange calendar.
    start = date(2027, 1, 4)
    cal = tuple((start+timedelta(days=i), (start+timedelta(days=i)).weekday() < 5) for i in range(9))
    future_expiry, option_expiry = date(2027, 1, 12), date(2027, 1, 7)
    assert option_expiry_from_calendar(cal, future_expiry, option_expiry) == option_expiry
    base = dict(announced_expiry=option_expiry, future_last_trade=future_expiry, calendar=cal,
                future_id="GENERATED-CL", position=2, allocated=2, kind="call",
                action="exercise", strike_ticks=-500, event_day=option_expiry)
    cash = disposition(**base, product="LC", settlement_reference_ticks=-200)
    early = disposition(**(base | {"event_day": date(2027, 1, 5)}), product="LO",
                        settlement_reference_ticks=None)
    short_put = disposition(**(base | {"position": -2, "kind": "put", "action": "assignment"}),
                            product="LO", settlement_reference_ticks=None)
    assert cash["expected_option_exercise_cash_minor"] == 600000
    assert early["expected_named_futures_contracts"] == short_put["expected_named_futures_contracts"] == 2
    assert early["expected_option_exercise_cash_minor"] is None
    matches = [
        compare_hypothetical_claim(cash, {"option_exercise_cash_minor": 600000, "named_futures_contracts": 0,
                                          "named_future_id": None, "futures_entry_strike_ticks": None}),
        compare_hypothetical_claim(early, {"option_exercise_cash_minor": None, "named_futures_contracts": 2,
                                           "named_future_id": "GENERATED-CL", "futures_entry_strike_ticks": -500}),
        compare_hypothetical_claim(early, {"option_exercise_cash_minor": 600000, "named_futures_contracts": 0,
                                           "named_future_id": None, "futures_entry_strike_ticks": None}),
    ]
    assert [x["status"] for x in matches] == ["fictional_claim_matches", "fictional_claim_matches",
                                             "fictional_claim_mismatch"]
    # Separate factual CFTC active-month clock, not the first-nearby EIA alias.
    transition = datetime(2020,4,16,18,tzinfo=ZoneInfo("America/New_York")).astimezone(ZoneInfo("UTC"))
    assert transition.isoformat() == "2020-04-16T22:00:00+00:00"
    return {"scope": "official documentary rule types and fictional conditional disposition only",
            "rule_filing_date": "2021-06-18", "rule_filing_effective_trade_date": "2021-07-12",
            "historical_cftc_active_month_transition_utc": transition.isoformat(),
            "historical_transition_trade_date": "2020-04-17",
            "active_contract_after_transition": "NYMEX_CL_2020_06",
            "eia_nearest_contract_same_trade_label": "NYMEX_CL_2020_05",
            "historical_actual_option_expiration": None, "historical_actual_receipt": None,
            "fictional_cash_exercise": cash, "fictional_early_futures_exercise": early,
            "fictional_short_put_futures_assignment": short_put, "fictional_claim_checks": matches}


if __name__ == "__main__":
    print(json.dumps(review(), sort_keys=True, separators=(",", ":"), allow_nan=False))
