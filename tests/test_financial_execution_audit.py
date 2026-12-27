"""Cash-funded audit tests with synthetic returns and hypothetical capacity."""
from __future__ import annotations

import copy
import json

import pytest

from quantai.backtest.source_admission import _row_digest
from scripts.run_financial_audit import audit
from tests.test_financial_audit_source_admission import synthetic_payload


def execution_input():
    dates = ["2025-01-02", "2025-01-03", "2025-01-06"]
    return {"schema": "financial-audit-input-v1", "data_scope": "synthetic", "dates": dates, "assets": ["A"],
            "weights": [[1.], [0.], [None]], "returns": [[0.], [.10], [0.]], "returns_basis": "total_return",
            "benchmark_basis": "total_return", "benchmark_returns": [0., .10, 0.], "benchmark_coverage": [1., 1., 1.],
            "benchmark_source": "synthetic comparator", "benchmark_currency": "USD", "risk_free_returns": [0., 0., 0.],
            "risk_free_source": "synthetic cash rate", "risk_free_currency": "USD", "currency": "USD", "sampling": "daily declared sessions",
            "periods_per_year": 252., "initial_valuation_time": "2025-01-01", "cost_model": {"fee_bps": 100., "half_spread_bps": 0., "impact_kappa": 0., "capital": 100.},
            "sigma": [[.02], [.02], [.02]], "adv": [[1e6], [1e6], [1e6]], "eligible": [[True], [True], [True]],
            "execution_policy": {"participation_limit": 1., "turnover_limit": 2.}}


def test_cash_funded_cost_reconciliation_uses_dynamic_nav():
    out = audit(execution_input())["metrics"]
    quantity = 100/1.01  # Initial 1% fee must be paid from the same cash budget.
    salgross = quantity*1.1
    end = salgross*.99
    a, b = out["funded_ledger"], out["zero_friction_ledger"]
    assert a["terminal_nav"] == pytest.approx(end)
    assert a["fees"] == pytest.approx((quantity+salgross)*.01)
    assert a["spread"] == a["impact"] == 0.
    assert a["filled_notional"] == pytest.approx(quantity+salgross)
    assert b["terminal_nav"] == pytest.approx(110.) and b["total_cost"] == 0.
    bridge = out["funded_minus_zero_friction"]
    assert bridge["nav_delta"] == pytest.approx(end-110.)
    assert bridge["market_pnl_delta"] == pytest.approx(quantity*.1-10.)
    assert bridge["bridge_error"] == pytest.approx(0., abs=1e-7)
    assert a["reconciliation"]["passes"] and b["reconciliation"]["passes"]
    assert out["net"]["total_return"] == pytest.approx(end/100-1)
    json.dumps(out, allow_nan=False)


def test_eligible_missing_input_does_not_silently_become_zero_fill():
    p = execution_input()
    p["adv"][0][0] = None
    with pytest.raises(ValueError, match="eligible decision requires"):
        audit(p)
    p["eligible"][0][0] = False
    out = audit(p)["metrics"]
    assert out["funded_ledger"]["filled_notional"] == 0.
    assert out["funded_ledger"]["unfilled_notional"] == 100.
    p = execution_input()
    p["eligible"][0][0] = 1
    with pytest.raises(ValueError, match="complete boolean matrix"):
        audit(p)


def test_missing_held_return_and_incomplete_benchmark_rejected():
    p = execution_input()
    p["returns"][1][0] = None
    with pytest.raises(ValueError, match="missing held return"):
        audit(p)
    p = execution_input()
    p["benchmark_coverage"][0] = .9
    with pytest.raises(ValueError, match="coverage is incomplete"):
        audit(p)


def test_source_contract_cost_clock_uses_decision_row_not_execution_row():
    p = synthetic_payload()
    p["execution_policy"] = {"participation_limit": .25, "turnover_limit": 1.}
    p["eligible"] = [[True], [True], [True]]
    times = p["dates"]
    contract = p["source_contract"]
    # Cash-funded mode consumes the preceding decision row; each liquidity
    # input may become available at its own row's decision end, not afterward.
    for role in ("sigma", "adv"):
        for i, r in enumerate(contract["roles"][role]["records"]):
            r["event_at"] = r["ingested_at"] = times[i]
    elig = copy.deepcopy(contract["roles"]["sigma"])
    elig["lineage"] = {"target": "role-eligible", "nodes": {"role-eligible": ["synthetic-fixture"], "synthetic-fixture": []}}
    for i, r in enumerate(elig["records"]):
        r["row_sha256"] = _row_digest("eligible", times[i], p["assets"], p["eligible"][i])
    contract["roles"]["eligible"] = elig
    assert audit(p)["source_admission"]["role_support"]["eligible"]["rows"] == 3
    contract["roles"]["adv"]["records"][0]["ingested_at"] = "2025-01-02T16:01:00Z"
    with pytest.raises(ValueError, match="declared decision cutoff"):
        audit(p)
