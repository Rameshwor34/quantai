"""Retrospective public CFTC findings and strictly fictional regression witnesses."""
from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.futures_economics import futures_report  # noqa: E402

# Actual historical dollar amount documented in the CFTC order for long ICE WTI
# on 2020-04-20. Not a clearinghouse rate, short-side rate, or current margin.
HOUSE_INITIAL_MINOR = 846250
MODEL_BARRELS = 1000
MODEL_EXCESS_MINOR = 2500000


def cap_comparison(price_ticks: int, liquidity_minor: int) -> dict:
    """Illustrate the reported positive-notional cap, not historical account logic."""
    if type(price_ticks) is not int or type(liquidity_minor) is not int or liquidity_minor < 0:
        raise ValueError("explicit signed cent quote and nonnegative fictional liquidity")
    positive_notional = price_ticks * MODEL_BARRELS if price_ticks > 0 else None
    flawed = min(positive_notional, HOUSE_INITIAL_MINOR) if positive_notional is not None else None
    return {
        "fictional_price_ticks": price_ticks, "fictional_excess_liquidity_minor": liquidity_minor,
        "documented_long_house_margin_minor": HOUSE_INITIAL_MINOR,
        "fictional_correct_full_margin_count": liquidity_minor // HOUSE_INITIAL_MINOR,
        "counterfactual_positive_notional_capped_minor": flawed,
        "counterfactual_capped_count": liquidity_minor // flawed if flawed is not None else None,
        "actual_contract_count": None, "actual_order_status": None,
    }


def scenario(*, collateral: int, mark_ticks: int, executable_ticks: int,
             signed_contracts: int = 1, fee: int = 0, market: str = "open") -> dict:
    """Generated unrelated calendar/contract/account; isolated opening gate."""
    k = "GENERATED-WTI"
    terms = {k: {"initial_minor_per_contract": HOUSE_INITIAL_MINOR,
                 "maintenance_minor_per_contract": 700000}}
    return {
        "currency": "USD", "opening_collateral_minor": collateral,
        "contracts": [{"id": k, "underlying": "GENERATED-OIL", "minor_per_tick_per_contract": MODEL_BARRELS,
                       "first_notice": None, "last_trade": "2027-02-01", "expiry": "2027-02-01",
                       "settlement": "cash"}],
        "calendar_spreads": [],
        "sessions": [
            {"date": "2027-01-01", "marks": {k: mark_ticks}, "margin": terms,
             "market_state": {k: market}, "trades": [{"contract": k, "delta_contracts": signed_contracts,
                                                     "execution_ticks": executable_ticks, "fee_minor": fee}]},
            {"date": "2027-01-02", "marks": {k: mark_ticks}, "margin": terms,
             "market_state": {k: "open"}, "trades": []},
        ],
    }


def review() -> dict:
    caps = [cap_comparison(p, MODEL_EXCESS_MINOR) for p in (1827, 1000, 846, 250, 1, 0, -3763)]
    for row in caps:
        # Independent Decimal USD oracle, integer cents without rounding.
        p = Decimal(row["fictional_price_ticks"]) / 100
        correct = int(Decimal(MODEL_EXCESS_MINOR) / 100 // Decimal("8462.50"))
        assert row["fictional_correct_full_margin_count"] == correct
        if p > 0:
            wrong = min(p * 1000, Decimal("8462.50"))
            assert row["counterfactual_positive_notional_capped_minor"] == wrong * 100
            assert row["counterfactual_capped_count"] == int(Decimal(MODEL_EXCESS_MINOR) / 100 // wrong)
        else:
            assert row["counterfactual_capped_count"] is None
    cases = [
        ("positive_price_cap_trap", dict(collateral=2500000, mark_ticks=250, executable_ticks=250,
                                         signed_contracts=10), "withheld_batch"),
        ("properly_funded_low_price", dict(collateral=2500000, mark_ticks=250, executable_ticks=250,
                                           signed_contracts=2), "stipulated_batch_accounted"),
        ("favorable_post_trade_gain_not_initial_funding", dict(collateral=500000, mark_ticks=500,
                                                               executable_ticks=100), "withheld_batch"),
        ("signed_mark_at_zero_funded", dict(collateral=HOUSE_INITIAL_MINOR, mark_ticks=0,
                                            executable_ticks=0), "stipulated_batch_accounted"),
        ("signed_negative_mark_unknown_market", dict(collateral=HOUSE_INITIAL_MINOR, mark_ticks=-3763,
                                                      executable_ticks=-3763, market="unknown"), "withheld_batch"),
        ("one_cent_fee_below_required", dict(collateral=HOUSE_INITIAL_MINOR, mark_ticks=100,
                                             executable_ticks=99, fee=1), "withheld_batch"),
    ]
    results = []
    for label, args, expected in cases:
        outcome = futures_report(scenario(**args))
        first = outcome["session_records"][0]
        assert first["trade_status"] == expected
        results.append({"case": label, "stipulated_status": first["trade_status"],
                        "reason": first["withholding_reasons"], "model_positions": first["positions"],
                        "model_trade_to_settlement_minor": first["trade_to_settlement_pnl_minor"]})
    return {
        "scope": "public retrospective regulatory finding plus fictional offline gate checks",
        "historical_long_house_margin_minor": HOUSE_INITIAL_MINOR,
        "historical_instrument": "ICE Europe WTI cash-settled, not NYMEX CL or QM",
        "historical_document_date": "2021-09-28", "historical_incident_date": "2020-04-20",
        "historical_remediation_trade_date_reported": "2020-04-22",
        "actual_customer_cap_counts": None, "actual_maintenance_margin": None,
        "actual_broker_collateral": None, "actual_order_or_liquidation": None,
        "positive_price_cap_witnesses": caps, "core_gate_generated_witnesses": results,
    }


if __name__ == "__main__":
    print(json.dumps(review(), sort_keys=True, separators=(",", ":"), allow_nan=False))
