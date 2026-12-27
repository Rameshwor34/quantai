"""Synthetic stipulated free cash accrual; no actual deposit or funding claim."""
from __future__ import annotations

import copy
import json

import numpy as np
import pandas as pd
import pytest

from quantai.backtest.financial_execution import cash_accrual_returns
from quantai.backtest.source_admission import _row_digest
from scripts.run_financial_audit import audit
from tests.test_financial_audit_source_admission import synthetic_payload
from tests.test_financial_execution_audit import execution_input


def cash_policy(day_count="ACT/360"):
    return {"currency": "USD", "day_count": day_count,
            "quote_basis": "stipulated_free_cash_simple_annual_bp", "source": "synthetic deposit assumptions"}


def test_whole_day_quote_conversion_leap_weekend_and_negative():
    dates = pd.DatetimeIndex(["2024-02-29T16:00:00Z", "2024-03-01T16:00:00Z", "2024-03-04T16:00:00Z"])
    annual = pd.Series([360., -360., 720.], index=dates)
    for divisor, convention in [(360, "ACT/360"), (365, "ACT/365F")]:
        rates = cash_accrual_returns(annual, pd.Timestamp("2024-02-28T16:00:00Z"),
                                     day_count=convention, currency="USD")
        np.testing.assert_allclose(rates, np.array([360., -360., 2160.])/(10000*divisor))
    with pytest.raises(ValueError, match="whole-day"):
        cash_accrual_returns(annual, pd.Timestamp("2024-02-28T17:00:00Z"), day_count="ACT/360", currency="USD")
    with pytest.raises(ValueError, match="finite annual"):
        cash_accrual_returns(annual.mask(annual < 0), pd.Timestamp("2024-02-28T16:00:00Z"),
                             day_count="ACT/360", currency="USD")


def test_idle_cash_only_compounds_each_period_but_risk_free_remains_distinct():
    p = execution_input()
    p["weights"] = [[0.], [0.], [None]]
    p["cash_accrual_policy"] = cash_policy()
    p["cash_annual_bps"] = [360., -360., 720.]
    report = audit(p)
    expected = 100*1.0001*.9999*1.0006
    metrics = report["metrics"]
    assert metrics["funded_ledger"]["terminal_nav"] == pytest.approx(expected)
    assert metrics["funded_ledger"]["cash_interest"] == pytest.approx(expected-100)
    assert metrics["funded_ledger"]["market_pnl"] == 0
    assert metrics["funded_ledger"]["net_pnl_identity_error"] == pytest.approx(0, abs=1e-10)
    assert metrics["funded_minus_zero_friction"]["cash_interest_delta"] == 0.
    assert metrics["cash_interest_included"]
    assert report["cash_accrual"]["benchmark_risk_free_is_separate"]
    json.dumps(report, allow_nan=False)


def test_post_fill_cash_interest_reconciles_with_deployed_capital_and_costs():
    p = execution_input()
    p["cash_accrual_policy"] = cash_policy()
    p["cash_annual_bps"] = [360., 360., 360.]
    report = audit(p)["metrics"]
    # Initial cash earns one day; then all buying cash is deployed minus
    # fees, and the final sale proceeds earn exactly three days of interest.
    cash1 = 100*1.0001
    proceeds = cash1/1.01*1.1*.99
    actual = proceeds*1.0003
    assert report["funded_ledger"]["terminal_nav"] == pytest.approx(actual)
    assert report["funded_ledger"]["cash_interest"] == pytest.approx(.01 + proceeds*.0003)
    assert report["zero_friction_ledger"]["terminal_nav"] == pytest.approx(cash1*1.1*1.0003)
    assert report["funded_minus_zero_friction"]["bridge_error"] == pytest.approx(0, abs=1e-7)


def test_invalid_policy_and_missing_quote_withhold():
    p = execution_input()
    p["cash_accrual_policy"] = cash_policy()
    p["cash_annual_bps"] = [360., None, 360.]
    with pytest.raises(ValueError, match="finite annual"):
        audit(p)
    p["cash_annual_bps"][1] = 360.
    p["cash_accrual_policy"]["currency"] = "EUR"
    with pytest.raises(ValueError, match="matching currency"):
        audit(p)
    p["cash_accrual_policy"] = cash_policy()
    del p["execution_policy"]
    with pytest.raises(ValueError, match="cash-funded"):
        audit(p)


def source_payload():
    p = synthetic_payload()
    p["execution_policy"] = {"participation_limit": .25, "turnover_limit": 1.}
    p["eligible"] = [[True], [True], [True]]
    p["cash_accrual_policy"] = cash_policy("ACT/365F")
    p["cash_annual_bps"] = [360., 360., 360.]
    roles = p["source_contract"]["roles"]
    for role in ("sigma","adv"):
        for i, record in enumerate(roles[role]["records"]):
            record["event_at"] = record["ingested_at"] = p["dates"][i]
    roles["eligible"] = copy.deepcopy(roles["sigma"])
    roles["cash_annual_bps"] = copy.deepcopy(roles["risk_free_returns"])
    for role in ("eligible","cash_annual_bps"):
        target = "role-" + role.replace("_","-")
        roles[role]["lineage"] = {"nodes": {target: ["synthetic-fixture"], "synthetic-fixture": []}, "target": target}
        for i, rec in enumerate(roles[role]["records"]):
            if role == "cash_annual_bps":
                rec["event_at"] = rec["ingested_at"] = [p["initial_valuation_time"], *p["dates"][:-1]][i]
            rec["row_sha256"] = _row_digest(role, p["dates"][i], p["assets"], p[role][i],
                                             cash_accrual_policy=p["cash_accrual_policy"])
    return p


def test_cash_quote_clock_and_convention_committed():
    p = source_payload()
    assert audit(p)["source_admission"]["role_support"]["cash_annual_bps"]["rows"] == 3
    p["source_contract"]["roles"]["cash_annual_bps"]["records"][1]["ingested_at"] = "2025-01-02T16:01:00Z"
    with pytest.raises(ValueError, match="cash annual quote"):
        audit(p)
    p = source_payload()
    p["cash_accrual_policy"]["day_count"] = "ACT/360"
    with pytest.raises(ValueError, match="row receipt"):
        audit(p)
