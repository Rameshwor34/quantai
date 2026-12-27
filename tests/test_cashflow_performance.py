"""Hand-reconciled dated synthetic account flows, never live financial data."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from quantai.backtest.cashflow_performance import (
    YEAR_SECONDS,
    money_weighted_rate,
    reconcile_cashflow_performance,
)


def example():
    return {"schema": "quantai-dated-nav-v1", "data_scope": "synthetic", "currency": "USD", "decimal_places": 2,
            "fee_basis": "net_of_trading_costs", "fee_basis_note": "Synthetic NAV includes modeled trading fees only",
            "initial_time": "2024-01-01T00:00:00Z", "initial_nav": "100.00", "opening_receipt_sha256": None,
            "rights_receipt_sha256": None,
            "periods": [
                {"at": "2024-07-01T00:00:00Z", "pre_flow_nav": "110.00", "external_flow": "100.00", "post_flow_nav": "210.00", "valuation_receipt_sha256": None},
                {"at": "2025-01-01T00:00:00Z", "pre_flow_nav": "210.00", "external_flow": "0.00", "post_flow_nav": "210.00", "valuation_receipt_sha256": None},
            ]}


def test_investor_contribution_not_account_return():
    result = reconcile_cashflow_performance(example())
    assert result["gain_after_external_flows"] == "10.00"
    assert result["contributions"] == "100.00" and result["withdrawals"] == "0.00"
    assert result["time_weighted_total_return"] == pytest.approx(.10)
    assert result["time_weighted_annualized_return"] == pytest.approx(1.1**(365.2425/366)-1)
    # Independent NPV substitution; the 100 contribution affects investor IRR
    # but not the linked first-period 10% and second-period 0% manager returns.
    rate = result["money_weighted"]["annualized_rate"]
    npv = -100 -100/(1+rate)**(182*86400/YEAR_SECONDS) +210/(1+rate)**(366*86400/YEAR_SECONDS)
    assert npv == pytest.approx(0, abs=1e-9)
    assert 0 < rate < .10
    assert result["independent_statement_reconciled"] is False and result["actual_account_verified"] is False
    json.dumps(result, allow_nan=False)


def test_terminal_contribution_nets_out_of_money_weighted_return():
    p = example()
    p["periods"] = [{"at": "2025-01-01T00:00:00Z", "pre_flow_nav": "110.00", "external_flow": "100.00", "post_flow_nav": "210.00", "valuation_receipt_sha256": None}]
    out = reconcile_cashflow_performance(p)
    assert out["money_weighted"]["annualized_rate"] == pytest.approx(1.1**(365.2425/366)-1)
    assert out["money_weighted"]["annualized_rate"] == pytest.approx(out["time_weighted_annualized_return"])


def test_multiple_sign_changes_not_reduced_to_arbitrary_irr():
    x = money_weighted_rate(np.array([0., 1., 2., 3.]), np.array([-100., 80., -60., 140.]))
    assert x["sign_changes"] == 3 and x["annualized_rate"] is None
    assert x["status"] == "withheld_possible_multiple_or_no_roots"
    x = money_weighted_rate([0., 1., 2.], [-100., 0., 121.])
    assert x["annualized_rate"] == pytest.approx(.10)


@pytest.mark.parametrize("field,value,match", [("post_flow_nav", "209.99", "reconcile exactly"), ("external_flow", 100., "decimal string"), ("external_flow", "100.001", "smaller than"), ("at", "2024-07-01", "UTC timestamps")])
def test_identity_precision_and_time_fail_closed(field,value,match):
    p = example()
    p["periods"][0][field] = value
    with pytest.raises(ValueError, match=match):
        reconcile_cashflow_performance(p)


def test_full_loss_cannot_be_silently_recapitalized():
    p = example()
    p["periods"][0].update(pre_flow_nav="0.00", external_flow="100.00", post_flow_nav="100.00")
    with pytest.raises(ValueError, match="extinguished"):
        reconcile_cashflow_performance(p)
    p["periods"] = [{"at": "2025-01-01T00:00:00Z", "pre_flow_nav": "0.00", "external_flow": "0.00", "post_flow_nav": "0.00", "valuation_receipt_sha256": None}]
    out = reconcile_cashflow_performance(p)
    assert out["time_weighted_total_return"] == -1. and out["money_weighted"]["annualized_rate"] is None


def test_real_declaration_requires_separate_opening_receipt_but_never_verifies_rights():
    p = example()
    p["data_scope"] = "locally_authorized_research"
    with pytest.raises(ValueError, match="SHA-256"):
        reconcile_cashflow_performance(p)
    p["opening_receipt_sha256"] = "a"*64
    p["rights_receipt_sha256"] = "b"*64
    for row in p["periods"]:
        row["valuation_receipt_sha256"] = "a"*64
    with pytest.raises(ValueError, match="separate evidence commitment"):
        reconcile_cashflow_performance(p)
    for row in p["periods"]:
        row["valuation_receipt_sha256"] = "c"*64
    assert reconcile_cashflow_performance(p)["source_rights_verified"] is False


def test_cli_reports_same_reconciled_aggregate(tmp_path):
    p = tmp_path / "input.json"
    p.write_text(json.dumps(example()))
    root = Path(__file__).resolve().parents[1]
    report = json.loads(subprocess.check_output([sys.executable, str(root/"scripts/reconcile_nav_returns.py"), "--input", str(p)],
                                                text=True, env=dict(os.environ, PYTHONPATH=str(root/"src"))))
    assert report == reconcile_cashflow_performance(example())
