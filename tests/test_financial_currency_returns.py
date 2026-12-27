"""Synthetic arithmetic and source binding for the unhedged currency lane."""
from __future__ import annotations

import copy

import numpy as np
import pandas as pd
import pytest

from quantai.backtest.currency_returns import translate_total_returns
from quantai.backtest.source_admission import _row_digest
from scripts.run_financial_audit import audit
from tests.test_financial_audit_source_admission import synthetic_payload


def _payload():
    p = synthetic_payload()
    p["currency_conversion"] = {"asset_currencies": ["EUR"], "quote_direction": "base_per_local",
                                "cost_currency": "USD", "sigma_basis": "base_currency_period_return"}
    p["fx_open"] = [[1.2], [1.2], [1.08]]
    p["fx_close"] = [[1.2], [1.08], [1.2]]
    roles = p["source_contract"]["roles"]
    for role in ("fx_open", "fx_close"):
        roles[role] = copy.deepcopy(roles["returns"])
        target = "role-" + role.replace("_", "-")
        roles[role]["lineage"] = {"nodes": {target: ["synthetic-fixture"], "synthetic-fixture": []},
                                  "target": target}
    for role, desc in roles.items():
        for i, end in enumerate(p["dates"]):
            rec = desc["records"][i]
            if role == "fx_open":
                rec["event_at"] = rec["ingested_at"] = [p["initial_valuation_time"], *p["dates"][:-1]][i]
            rec["row_sha256"] = _row_digest(role, end, p["assets"], p[role][i],
                                             p["currency_conversion"], p["currency"])
    return p


def test_currency_bridge_reconciles_and_changes_replay_outcome():
    p = _payload()
    result = audit(p)
    b = result["currency_bridge"]
    paired = b["paired_asset_performance"][0]
    assert paired["local_total_return"] == pytest.approx(1.02*.99-1)
    assert paired["unhedged_base_total_return"] == pytest.approx(1.02*.99-1)
    assert paired["hedge_adjusted_total_return"] is None
    assert b["max_identity_residual"] < 1e-12 and b["translated_cells"] == 3
    # Positive local second-period return turns negative in dollars.
    period_two = 1.02*.9-1
    period_three = .99/ .9-1
    assert period_two < 0
    assert result["metrics"]["net"]["total_return"] == pytest.approx((1+period_two-.0005)*(1+period_three)-1)
    assert result["source_admission"]["role_support"]["fx_open"]["rows"] == 3


@pytest.mark.parametrize("field", ["fx_open", "fx_close", "currency_conversion"])
def test_currency_fields_and_receipts_cannot_be_removed(field):
    p = _payload()
    del p[field]
    with pytest.raises(ValueError):
        audit(p)


def test_opening_fx_known_at_open_and_currency_map_bound():
    p = _payload()
    p["source_contract"]["roles"]["fx_open"]["records"][1]["ingested_at"] = "2025-01-02T16:01:00Z"
    with pytest.raises(ValueError, match="opening FX"):
        audit(p)
    p = _payload()
    p["currency_conversion"]["asset_currencies"][0] = "GBP"
    with pytest.raises(ValueError, match="row receipt"):
        audit(p)


def test_missing_quotes_propagate_and_adjacent_quotes_must_match():
    dates = pd.date_range("2025-01-02", periods=3)
    local = pd.DataFrame({"a": [.1,.2,.3], "b":[.1,np.nan,.3]}, index=dates)
    opening = pd.DataFrame({"a": [1,1.1,np.nan], "b": [1,1,1]}, index=dates)
    closing = pd.DataFrame({"a": [1.1,np.nan,1.2], "b": [1,1,1]}, index=dates)
    r, b = translate_total_returns(local, opening, closing, asset_currencies=["EUR","USD"], base_currency="USD")
    assert r.iloc[0,0] == pytest.approx(.21)
    assert r.isna().sum().sum() == 3
    assert b["translated_cells"] == 3 and b["missing_fx_only_cells"] == 2 and b["missing_local_only_cells"] == 1
    assert b["paired_asset_performance"][0]["unhedged_base_total_return"] is None
    assert b["paired_asset_performance"][1]["local_total_return"] is None
    bad = opening.copy()
    bad.iloc[1,0] = 1.2
    with pytest.raises(ValueError, match="adjacent"):
        translate_total_returns(local, bad, closing, asset_currencies=["EUR","USD"], base_currency="USD")
    with pytest.raises(ValueError, match="identity"):
        translate_total_returns(local, opening, closing, asset_currencies=["USD","USD"], base_currency="USD")


def test_invalid_fx_and_mixed_unit_mark_rejected():
    d = pd.date_range("2025-01-02", periods=2)
    x = pd.DataFrame([[.01,.02],[.01,.02]], index=d)
    a = pd.DataFrame([[1.,2.],[1.,2.]], index=d)
    with pytest.raises(ValueError, match="same local currency"):
        translate_total_returns(x,a,a,asset_currencies=["EUR","EUR"],base_currency="USD")
    bad = a.copy()
    bad.iloc[0,0] = 0
    with pytest.raises(ValueError, match="strictly positive"):
        translate_total_returns(x,bad,a,asset_currencies=["EUR","GBP"],base_currency="USD")


def test_cash_funded_replay_uses_fx_translated_returns_and_rejects_missing_held_fx():
    from tests.test_financial_execution_audit import execution_input

    p = execution_input()
    p["currency_conversion"] = {"asset_currencies": ["EUR"], "quote_direction": "base_per_local",
                                "cost_currency": "USD", "sigma_basis": "base_currency_period_return"}
    p["fx_open"] = [[1.2], [1.2], [1.08]]
    p["fx_close"] = [[1.2], [1.08], [1.08]]
    out = audit(p)
    # 10% local gain, 10% currency loss -> -1% base gain/loss; no hedging.
    assert out["metrics"]["zero_friction_ledger"]["terminal_nav"] == pytest.approx(99.)
    assert out["metrics"]["funded_ledger"]["terminal_nav"] == pytest.approx((100/1.01)*.99*.99)
    p["fx_close"][1][0] = None
    p["fx_open"][2][0] = None
    with pytest.raises(ValueError, match="missing held return"):
        audit(p)
