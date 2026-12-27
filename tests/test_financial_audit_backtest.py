"""Financial audit P0: numerical conventions, admission and historical compatibility."""

import json

import numpy as np
import pandas as pd
import pytest

from quantai.backtest import CostModel, reconciled_summary, run_backtest, run_financial_backtest


@pytest.fixture
def inputs():
    dates = pd.DatetimeIndex(["2025-01-02", "2025-01-03", "2025-01-07", "2025-01-10"])
    r = pd.DataFrame({"A": [0.0, .02, -.01, .03], "B": [np.nan, .01, np.nan, .00]}, index=dates)
    w = pd.DataFrame({"A": [1.0, np.nan, np.nan, np.nan], "B": [0.0, np.nan, np.nan, np.nan]}, index=dates)
    rf = pd.Series([.001, .001, .003, .002], index=dates)
    benchmark = pd.Series([0.0, .01, -.02, .015], index=dates)
    return w, r, dict(benchmark_returns=benchmark, benchmark_coverage=pd.Series(1., index=dates),
                      risk_free_returns=rf, returns_basis="total_return", benchmark_basis="total_return", benchmark_source="synthetic independent reference fixture",
                      benchmark_currency="USD", risk_free_source="synthetic period cash reference fixture",
                      risk_free_currency="USD", currency="USD", sampling="irregular endpoints; 252 scaling illustrative",
                      periods_per_year=252., initial_valuation_time=pd.Timestamp("2025-01-01"),
                      cost_model=CostModel(fee_bps=1., half_spread_bps=2., impact_kappa=0.0, capital=10000.))


def summary(r, rf, dates):
    return reconciled_summary(r, expected_dates=dates, risk_free_returns=rf, currency="USD",
                              sampling="daily", risk_free_source="synthetic nominal reference",
                              risk_free_currency="USD", periods_per_year=252,
                              initial_valuation_time=pd.Timestamp("2025-01-01"))


def test_raw_and_excess_sharpe_and_elapsed_growth_are_distinct(inputs):
    w, r, kw = inputs
    out = run_financial_backtest(w, r, **kw)
    actual = np.array([0., .02, -.01, .03])
    expected_net = actual - np.array([0., .0003, 0., 0.])
    np.testing.assert_allclose(out.gross_returns, actual, atol=1e-14)
    np.testing.assert_allclose(out.net_returns, expected_net, atol=1e-14)
    np.testing.assert_allclose(out.benchmark_returns, kw["benchmark_returns"])
    cash_ref = kw["risk_free_returns"].to_numpy()
    excess = expected_net - cash_ref
    net = out.metrics["net"]
    assert net["raw_sharpe"] == pytest.approx(expected_net.mean() / expected_net.std(ddof=1) * np.sqrt(252))
    assert net["excess_sharpe"] == pytest.approx(excess.mean() / excess.std(ddof=1) * np.sqrt(252))
    wealth = np.prod(1 + expected_net)
    assert net["total_return"] == pytest.approx(wealth - 1)
    assert net["cagr_elapsed"] == pytest.approx(wealth ** (365.2425 / 9) - 1)
    assert net["returns_support"] == dict(expected=4, admitted=4, missing=0, rejected=0)
    assert out.metrics["missing_unheld_asset_cells"] == 2
    assert out.metrics["cost_model"]["require_impact_inputs"] is True
    assert out.metrics["cost_fraction_sum"] == pytest.approx(.0003)
    json.dumps(out.metrics, allow_nan=False)


def test_incomplete_samples_are_withheld_and_support_counts_do_not_overlap(inputs):
    w, _, kw = inputs
    dates = w.index
    r = pd.Series([.01, np.inf, -1.1], index=dates[:3])
    out = summary(r, kw["risk_free_returns"], dates)
    assert out["returns_support"] == dict(expected=4, admitted=1, missing=1, rejected=2)
    assert out["total_return"] is None and out["raw_sharpe"] is None and out["excess_sharpe"] is None
    out = summary(pd.Series([.01, -.02, .03, .00], index=dates), kw["risk_free_returns"].iloc[:-1], dates)
    assert out["raw_sharpe"] is not None and out["excess_sharpe"] is None
    assert out["risk_free_support"]["missing"] == 1
    out = summary(pd.Series(.01, index=dates), pd.Series(.001, index=dates), dates)
    assert out["raw_sharpe"] is None and out["excess_sharpe"] is None
    assert out["total_return"] == pytest.approx(1.01**4 - 1)
    json.dumps(out, allow_nan=False)


def test_strict_backtest_rejects_missing_held_benchmark_or_funding(inputs):
    w, r, kw = inputs
    missing = r.copy()
    missing.iloc[2, 0] = np.nan
    assert run_backtest(w, missing).metrics["missing_held_asset_observations"] == 1
    with pytest.raises(ValueError, match="missing return for held asset"):
        run_financial_backtest(w, missing, **kw)
    for key in ("benchmark_returns", "risk_free_returns"):
        incomplete = dict(kw, **{key: kw[key].iloc[:-1]})
        with pytest.raises(ValueError, match="cover every evaluation date"):
            run_financial_backtest(w, r, **incomplete)
    coverage = kw["benchmark_coverage"].copy()
    coverage.iloc[2] = .95
    with pytest.raises(ValueError, match="coverage is incomplete"):
        run_financial_backtest(w, r, **dict(kw, benchmark_coverage=coverage))
    with pytest.raises(ValueError, match="currency must match"):
        run_financial_backtest(w, r, **dict(kw, risk_free_currency="EUR"))


def test_positive_impact_never_silently_falls_back_to_linear(inputs):
    w, r, kw = inputs
    cost = CostModel(impact_kappa=.1, capital=10000.)
    with pytest.raises(ValueError, match="impact inputs required"):
        run_financial_backtest(w, r, **dict(kw, cost_model=cost))
    sigma = pd.DataFrame(.02, index=w.index, columns=w.columns)
    adv = pd.DataFrame(1e6, index=w.index, columns=w.columns)
    bad = adv.copy()
    bad.iloc[1, 0] = np.nan
    with pytest.raises(ValueError, match="invalid impact inputs"):
        run_financial_backtest(w, r, **dict(kw, cost_model=cost), sigma=sigma, adv=bad)
    out = run_financial_backtest(w, r, **dict(kw, cost_model=cost), sigma=sigma, adv=adv)
    assert out.costs.iloc[1] == pytest.approx(.0003 + .1*.02*np.sqrt(10000/1e6))


def test_return_dates_outside_declared_calendar_are_rejected(inputs):
    w, r, kw = inputs
    extra = pd.concat([kw["risk_free_returns"], pd.Series([.001], index=pd.DatetimeIndex(["2025-01-12"]))])
    with pytest.raises(ValueError, match="outside the declared evaluation calendar"):
        run_financial_backtest(w, r, **dict(kw, risk_free_returns=extra))


def test_local_entry_point_emits_no_raw_series(inputs, tmp_path):
    import os
    import subprocess
    import sys
    from pathlib import Path

    w, r, kw = inputs
    payload = {k: v for k, v in kw.items() if k not in {"benchmark_returns", "benchmark_coverage", "risk_free_returns", "cost_model", "initial_valuation_time"}}
    payload.update(schema="financial-audit-input-v1", data_scope="synthetic", dates=[d.isoformat() for d in w.index],
                   assets=list(w.columns), weights=w.astype(object).where(w.notna(), None).values.tolist(),
                   returns=r.astype(object).where(r.notna(), None).values.tolist(),
                   benchmark_returns=kw["benchmark_returns"].tolist(), benchmark_coverage=kw["benchmark_coverage"].tolist(),
                   risk_free_returns=kw["risk_free_returns"].tolist(), initial_valuation_time=kw["initial_valuation_time"].isoformat(),
                   cost_model={k: v for k, v in kw["cost_model"].to_dict().items() if k != "require_impact_inputs"})
    path = tmp_path / "input.json"
    path.write_text(json.dumps(payload, allow_nan=False))
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ, PYTHONPATH=str(root / "src"))
    cmd = [sys.executable, str(root / "scripts/run_financial_audit.py"), "--input", str(path)]
    report = json.loads(subprocess.check_output(cmd, env=env, text=True))
    assert report["rights_verified"] is False and report["data_lineage_verified"] is False
    assert report["metrics"]["net"]["total_return"] == pytest.approx(np.prod([1, 1.0197, .99, 1.03]) - 1)
    assert not {"returns", "weights", "assets", "risk_free_returns"} & report.keys()
    payload["benchmark_basis"] = "price_only"
    path.write_text(json.dumps(payload, allow_nan=False))
    invalid = subprocess.run(cmd, env=env, capture_output=True, text=True)
    assert invalid.returncode != 0 and "declared total-return" in invalid.stderr
