"""Documentary actual WTI quote anchors with hypothetical mark arithmetic only."""
from __future__ import annotations

import json
import sys
from datetime import date
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.signed_crude_quote_review import (  # noqa: E402
    Quote,
    implied_deferred_reference,
    named_contract_mark_change,
    reviewed_april2020_archive_alias,
    same_label_spot_context,
)


def review():
    # Isolated factual observations from the public CFTC reports and EIA spot
    # archive; no source file, market series or order-book data distributed.
    dates = tuple(date(2020, 4, d) for d in (17, 20, 21))
    may_values = ("18.27", "-37.63", "10.01")
    spot_values = ("18.31", "-36.98", "8.91")
    spreads = ("-6.76", "-58.06", "-1.56")
    may = tuple(Quote(d, "NYMEX_CL_2020_05", "futures_settlement_quote", v)
                for d, v in zip(dates, may_values, strict=True))
    spot = tuple(Quote(d, "EIA_WTI_CUSHING_SPOT", "commodity_spot_quote", v)
                 for d, v in zip(dates, spot_values, strict=True))
    marks = []
    for q in (-1, 1):
        periods = []
        for i in (1, 2):
            result = named_contract_mark_change(may[i - 1], may[i], q, 1000, dates[-1])
            # Independent direct USD decimal calculation, then cents.
            expected = (Decimal(may_values[i]) - Decimal(may_values[i - 1])) * q * 1000 * 100
            assert result["hypothetical_mark_cash_pnl_minor"] == expected
            assert result["positive_quote_relative_not_return"] is None
            periods.append(result)
        chain_cash = sum(p["hypothetical_mark_cash_pnl_minor"] for p in periods)
        assert chain_cash == (Decimal(may_values[-1]) - Decimal(may_values[0])) * q * 1000 * 100
        marks.append({"signed_contracts": q, "periods": periods,
                      "hypothetical_chain_mark_cash_pnl_minor": chain_cash, "actual_account_cash": None})
    same_label = []
    implied = []
    for i, a in enumerate(may):
        same_label.append(same_label_spot_context(a, spot[i]))
        implied.append(implied_deferred_reference(a, spreads[i], "NYMEX_CL_2020_06"))
        assert Fraction(same_label[-1]["future_minus_spot_quote_usd_per_barrel"]) == Fraction(
            Decimal(may_values[i]) - Decimal(spot_values[i]))
        assert Fraction(implied[-1]["implied_deferred_usd_per_barrel"]) == Fraction(
            Decimal(may_values[i]) - Decimal(spreads[i]))
    # EIA front/next published aliases corroborate the CFTC named-contract
    # facts during this bounded window. Not independent exchange market feeds.
    eia_front = ("18.27", "-37.63", "10.01")
    eia_next = ("25.03", "20.43", "11.57")
    for i, label in enumerate(dates):
        assert reviewed_april2020_archive_alias(label, 1) == may[i].reference_id
        assert reviewed_april2020_archive_alias(label, 2) == implied[i]["deferred"]
        assert Fraction(eia_front[i]) == Fraction(may_values[i])
        assert Fraction(eia_next[i]) == Fraction(implied[i]["implied_deferred_usd_per_barrel"])
    after = date(2020, 4, 22)
    june_end = Quote(dates[-1], reviewed_april2020_archive_alias(dates[-1], 2),
                     "futures_settlement_quote", eia_next[-1])
    june_next = Quote(after, reviewed_april2020_archive_alias(after, 1),
                      "futures_settlement_quote", "13.78")
    actual_same_contract = Decimal(june_next.usd_per_barrel) - Decimal(june_end.usd_per_barrel)
    naive_alias = Decimal(june_next.usd_per_barrel) - Decimal(eia_front[-1])
    return {"scope": "historically documented reference quote anchors; fictional fixed exposure arithmetic",
            "named_may_settlement_labels": [a.label.isoformat() for a in may],
            "hypothetical_marks": marks, "same_label_spot_context": same_label,
            "implied_june_not_observed": implied, "independent_decimal_checks": 12,
            "published_archive_alias_checks": 6, "archive_identity_checks": 6,
            "roll_boundary": {"previous_front_id": may[-1].reference_id,
                              "next_front_id": june_next.reference_id,
                              "same_june_reference_change_usd_per_barrel": str(actual_same_contract),
                              "incorrect_front_alias_change_usd_per_barrel": str(naive_alias),
                              "alias_contamination_usd_per_barrel": str(naive_alias - actual_same_contract),
                              "realized_roll_pnl": None},
            "archive_futures_last_available_day_documented": "2024-04-05",
            "actual_returns": None, "actual_margin_schedule": None, "actual_delivery": None,
            "commercial_data_rights_verified": False}


if __name__ == "__main__":
    print(json.dumps(review(), sort_keys=True, separators=(",", ":"), allow_nan=False))
