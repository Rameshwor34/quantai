"""Recompute manually checked public issuer disclosure facts, not a price feed.

Source URLs, document dates, line/page locators, rights boundaries and all
factual inputs are documented in reports/financial_paramount_election_review.md.
No source documents, CUSIP dataset, exchange or OCC feeds are downloaded.
"""
from __future__ import annotations

import json
import sys
from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.election_merger_review import (  # noqa: E402
    aggregate_cash_election,
    approximate_consideration,
    conditional_excluded_weight,
)


def review():
    # Individual public factual numbers from the issuer's August 7 8-K12B
    # Item 2.01, also POS AM; not a vendor price history or account ledger.
    b = aggregate_cash_election(requested_approx=469241289, accepted=285889212,
        cash_per_share=F(15), reported_approx_fraction=F("0.60925910"), aggregate_payable=F(4288338180))
    # The earlier closing disclosure uses approximate election counts. Do
    # not force the quoted factor to equal the ratio of rounded reported counts.
    a_requested_approx = 7188075
    a_payable = F("165325716.33")
    a_cash_delta = a_payable - a_requested_approx * 23
    # Separate later company financial-report disclosures (October 23
    # 8-K12B/A and November 10 10-Q). Same historical date, not independent
    # market ticks and not information certified available on Aug 6/7.
    price = F("11.04")
    a_cash_later_millions = F("7.2")
    b_cash_later_millions = F("285.9")
    def round_million_units(n):
        return F(Decimal(n).quantize(Decimal("1E5"))) / 10**6
    if round_million_units(a_requested_approx) != a_cash_later_millions:
        raise ValueError("A rounded count disagrees")
    if round_million_units(b["accepted_cash_count"]) != b_cash_later_millions:
        raise ValueError("B rounded count disagrees")
    if abs(a_cash_delta) >= 23:
        raise ValueError("A approx count and payable differ by at least one share")
    # Independent decimal arithmetic for exact B cash total, approximate
    # count and ratio residual. No rounding into theoretical holder units.
    if Decimal(285889212) * 15 != Decimal(4288338180):
        raise ArithmeticError("aggregate B cash independently disagrees")
    rem = Decimal("0.60925910") * 469241289 - 285889212
    if F(rem) != b["published_fraction_times_approx_count_less_accepted"]:
        raise ArithmeticError("rounded source discrepancy changed")
    scenarios = []
    for mark in (F(8), price, F(15), F(20)):
        for election, fraction in (("cash", b["published_approx_fraction"]), ("stock", None),
                                   ("no_election", None)):
            leg = approximate_consideration(cash_per_old_share=F(15), successor_share_ratio=F(1),
                election=election, cash_fraction=fraction, successor_mark=mark)
            value = leg["conditional_value_per_old_share"]
            decimal_value = Decimal(15) * (Decimal("0.60925910") if election == "cash" else Decimal(0))
            decimal_value += (1 - (Decimal("0.60925910") if election == "cash" else Decimal(0))) * (
                Decimal(mark.numerator) / Decimal(mark.denominator))
            if F(decimal_value) != value:
                raise ArithmeticError("conditional value independently disagrees")
            cases = {}
            for w in (F("0.005"), F("0.01"), F("0.02")):
                c = conditional_excluded_weight(old_reference_price=price,
                                               conditional_entitlement_value=value, opening_weight=w)
                cases[str(w)] = float(c["conditional_opening_nav_contribution"] * 100)
            scenarios.append({"stipulated_successor_mark": float(mark), "election": election,
                              "conditional_per_old_share": float(value),
                              "opening_nav_contribution_percentage_points": cases})
    a_stock = approximate_consideration(cash_per_old_share=F(23), successor_share_ratio=F("1.5333"),
                                       election="no_election", cash_fraction=None, successor_mark=None)
    unknown = approximate_consideration(cash_per_old_share=F(15), successor_share_ratio=F(1),
                                        election="unknown", cash_fraction=None, successor_mark=None)
    return {"scope": "historical issuer disclosure arithmetic; conditional only",
            "predecessor_class_b": "PARA", "predecessor_class_a": "PARAA", "successor_at_2025_event": "PSKY",
            "issuer_reported_last_close_class_b_usd": str(price), "issuer_last_close_label": "2025-08-06",
            "price_disclosure_dates": ["2025-10-23", "2025-11-10"],
            "actual_historical_price_feed_receipt": None, "actual_individual_election": None,
            "actual_successor_mark": None, "actual_opening_weight": None, "actual_return": None,
            "class_b": {k: str(v) if type(v) is F else v for k, v in b.items()},
            "class_a_approx_count_cash_residual": str(a_cash_delta),
            "class_a_default_successor_per_old_share": str(a_stock["successor_entitlement_per_old_share"]),
            "class_a_default_unpriced": a_stock["conditional_value_per_old_share"] is None,
            "unknown_election_unpriced": unknown["conditional_value_per_old_share"] is None,
            "conditional_only": scenarios}


if __name__ == "__main__":
    print(json.dumps(review(), sort_keys=True, separators=(",", ":"), allow_nan=False))
