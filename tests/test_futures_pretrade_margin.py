"""Regress pre-posted margin rather than favorable execution-to-mark gains."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.research.futures_economics import futures_report
from scripts.audit_futures_margin_incident import (
    HOUSE_INITIAL_MINOR,
    cap_comparison,
    review,
    scenario,
)

K = "GENERATED-WTI"


@pytest.mark.parametrize(("mark", "execution", "q"), [(500, 100, 1), (100, 500, -1),
                                                    (-100, -500, 1), (-500, -100, -1)])
def test_favorable_trade_gain_cannot_fund_initial_margin(mark, execution, q):
    result = futures_report(scenario(collateral=500000, mark_ticks=mark, executable_ticks=execution,
                                     signed_contracts=q))
    first = result["session_records"][0]
    assert first["trade_status"] == "withheld_batch"
    assert first["positions"][K] == 0
    assert first["trade_to_settlement_pnl_minor"] == first["fee_minor"] == 0
    assert first["ending_collateral_minor"] == 500000
    assert any("pre-trade" in r for r in first["withholding_reasons"])


@pytest.mark.parametrize("mark", [1827, 1000, 846, 250, 1, 0, -3763])
def test_positive_zero_and_negative_quote_never_cap_declared_margin(mark):
    exact = futures_report(scenario(collateral=HOUSE_INITIAL_MINOR, mark_ticks=mark, executable_ticks=mark))
    under = futures_report(scenario(collateral=HOUSE_INITIAL_MINOR - 1, mark_ticks=mark, executable_ticks=mark))
    assert exact["session_records"][0]["trade_status"] == "stipulated_batch_accounted"
    assert exact["session_records"][0]["ending_initial_margin_minor"] == HOUSE_INITIAL_MINOR
    assert under["session_records"][0]["trade_status"] == "withheld_batch"


@pytest.mark.parametrize("market", ["unknown", "halted", "locked"])
def test_signed_mark_not_permission_to_add_exposure(market):
    r = futures_report(scenario(collateral=10 * HOUSE_INITIAL_MINOR, mark_ticks=-3763,
                                executable_ticks=-3763, market=market))
    assert r["session_records"][0]["trade_status"] == "withheld_batch"
    assert r["session_records"][0]["positions"][K] == 0


def test_post_settlement_margin_still_required():
    # Already funded before the hypothetical execution; adverse mark makes
    # the batch unfunded after settlement, so it must also be withheld.
    r = futures_report(scenario(collateral=HOUSE_INITIAL_MINOR, mark_ticks=250, executable_ticks=251))
    first = r["session_records"][0]
    assert first["trade_status"] == "withheld_batch"
    assert first["ending_collateral_minor"] == HOUSE_INITIAL_MINOR
    assert first["trade_to_settlement_pnl_minor"] == 0
    assert first["withholding_reasons"] == ["insufficient modeled initial margin for adding exposure"]


def test_fee_requires_preposted_one_cent_even_with_favorable_gain():
    blocked = futures_report(scenario(collateral=HOUSE_INITIAL_MINOR, mark_ticks=100,
                                      executable_ticks=99, fee=1))
    allowed = futures_report(scenario(collateral=HOUSE_INITIAL_MINOR + 1, mark_ticks=100,
                                      executable_ticks=99, fee=1))
    assert blocked["session_records"][0]["trade_status"] == "withheld_batch"
    assert blocked["session_records"][0]["fee_minor"] == 0
    assert allowed["session_records"][0]["fee_minor"] == 1
    assert allowed["session_records"][0]["trade_status"] == "stipulated_batch_accounted"


def test_closing_only_reduction_with_known_positive_remaining_equity_still_allowed():
    s = scenario(collateral=900000, mark_ticks=1000, executable_ticks=1000)
    s["sessions"][1]["marks"][K] = 300
    s["sessions"][1]["trades"] = [{"contract": K, "delta_contracts": -1,
                                   "execution_ticks": 300, "fee_minor": 10}]
    r = futures_report(s)
    last = r["session_records"][1]
    assert last["maintenance_shortfall_before_trades_minor"] == 500000
    assert last["trade_status"] == "stipulated_batch_accounted"
    assert last["positions"][K] == 0
    assert last["ending_collateral_minor"] == 199990


def test_atomic_roll_proceeds_not_preposted_funding():
    s = scenario(collateral=900000, mark_ticks=250, executable_ticks=250)
    far = "GENERATED-FAR"
    terms = copy.deepcopy(s["contracts"][0])
    terms.update(id=far, last_trade="2027-03-01", expiry="2027-03-01")
    s["contracts"].append(terms)
    last = s["sessions"][1]
    last["marks"][far] = 250
    last["margin"] = copy.deepcopy(last["margin"])
    last["margin"][far] = {"initial_minor_per_contract": 1000000,
                           "maintenance_minor_per_contract": 900000}
    last["market_state"][far] = "open"
    last["trades"] = [{"contract": K, "delta_contracts": -1, "execution_ticks": 450, "fee_minor": 0},
                      {"contract": far, "delta_contracts": 1, "execution_ticks": 250, "fee_minor": 0}]
    r = futures_report(s)
    second = r["session_records"][1]
    assert second["trade_status"] == "withheld_batch"
    assert second["positions"] == {K: 1, far: 0}
    assert second["trade_to_settlement_pnl_minor"] == 0


@pytest.mark.parametrize(("price", "count"), [(1827, 2), (1000, 2), (846, 2), (250, 10),
                                              (1, 2500), (0, None), (-3763, None)])
def test_reported_positive_cap_counterfactual_only(price, count):
    row = cap_comparison(price, 2500000)
    assert row["fictional_correct_full_margin_count"] == 2
    assert row["counterfactual_capped_count"] == count
    assert row["actual_order_status"] is row["actual_contract_count"] is None


def test_public_documentary_rate_not_actual_account_or_maintenance():
    x = review()
    assert x["historical_long_house_margin_minor"] == 846250
    assert x["historical_instrument"].startswith("ICE Europe")
    for field in ("actual_maintenance_margin", "actual_broker_collateral",
                  "actual_customer_cap_counts", "actual_order_or_liquidation"):
        assert x[field] is None


def test_previous_generated_futures_integer_ledger_preserved():
    root = Path(__file__).resolve().parents[1]
    cmd = [sys.executable, "scripts/audit_derivative_economics.py",
           "--input", "scripts/fixtures/derivative_economics_scenario.json"]
    # This CLI imports the package via PYTHONPATH, as did its original audit.
    raw = subprocess.check_output(cmd, cwd=root, env=os.environ | {"PYTHONPATH": str(root / "src")})
    futures = json.loads(raw)["futures"]
    # The combined report also includes floating option, FX, credit and
    # swap values. A whole-report stdout hash was only a same-runtime
    # witness and caused a hosted CI false failure. Preserve the *entire*
    # futures ledger exactly, separating its one derived float only.
    modeled_return = futures.pop("return_on_model_collateral")
    opening, ending = futures["opening_collateral_minor"], futures["ending_collateral_minor"]
    assert Fraction(ending-opening, opening) == Fraction(-1, 250)
    assert modeled_return == pytest.approx(float(Fraction(ending-opening, opening)), abs=1e-15, rel=0)
    canonical = json.dumps(futures, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    assert hashlib.sha256(canonical).hexdigest() == "45549bca23a10962274399c9654ed1ae56790b96dbe22171c71538c298bfdfc3"
