"""Generated positive-risk-budget and signed attribution witnesses."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.portfolio.allocation import replay_allocation
from quantai.portfolio.risk_budget import (
    positive_risk_budget_weights,
    risk_budget_diagnostics,
    risk_budget_plan,
    risk_budget_review,
)


def cov(values, assets=("A", "B")):
    return pd.DataFrame(values, index=list(assets), columns=list(assets), dtype=float)


def shares(a=.5, b=.5):
    return pd.Series({"A": a, "B": b})


def test_diagonal_equal_capital_does_not_equal_risk_budget():
    c = cov([[1, 0], [0, 4]])
    r = risk_budget_diagnostics(shares(), c, shares())
    assert r["variance"] == pytest.approx(1.25)
    assert r["volatility"] == pytest.approx(np.sqrt(1.25))
    assert r["assets"]["actual_risk_share"].tolist() == pytest.approx([.2, .8])
    assert r["assets"]["budget_deviation_share"].tolist() == pytest.approx([-.3, .3])
    assert r["max_abs_budget_deviation"] == pytest.approx(.3)
    assert r["l1_budget_deviation"] == pytest.approx(.6)
    assert not r["budget_matched"]


def test_signed_marginal_and_component_volatility_euler_reconciliation():
    c = cov([[1, -.9], [-.9, 1]])
    w = shares(.9, .1)
    r = risk_budget_diagnostics(w, c, shares())
    assert r["negative_risk_share_count"] == 1
    assert r["assets"].loc["B", "actual_risk_share"] < 0
    assert r["assets"]["actual_risk_share"].sum() == pytest.approx(1.)
    assert r["assets"]["component_volatility"].sum() == pytest.approx(r["volatility"])
    assert r["assets"]["component_variance"].sum() == pytest.approx(r["variance"])
    # True coordinate gradients, not budgeted trade effects. Independent
    # symmetric finite differences do not impose a fully-invested constraint.
    delta = 1e-6
    wv = w.to_numpy()
    matrix = c.to_numpy()
    for i, asset in enumerate(c.index):
        step = np.eye(2)[i] * delta
        plus, minus = wv+step, wv-step
        v_plus, v_minus = plus @ matrix @ plus, minus @ matrix @ minus
        assert r["assets"].loc[asset, "marginal_variance"] == pytest.approx((v_plus-v_minus)/(2*delta))
        assert r["assets"].loc[asset, "marginal_volatility"] == pytest.approx(
            (np.sqrt(v_plus)-np.sqrt(v_minus))/(2*delta))


@pytest.mark.parametrize("matrix", [np.zeros((2, 2)), [[1., -1.], [-1., 1.]]])
def test_zero_or_exact_hedge_variance_undefined_risk_budget(matrix):
    r = risk_budget_diagnostics(shares(), cov(matrix), shares())
    assert r["variance"] == pytest.approx(0., abs=1e-15)
    assert r["budget_status"] == "undefined_zero_or_numerically_null_risk"
    assert r["budget_matched"] is None and r["max_abs_budget_deviation"] is None
    assert r["assets"]["actual_risk_share"].isna().all()
    assert r["assets"]["marginal_volatility"].isna().all()


def test_unequal_diagonal_exact_positive_budget_closed_form():
    c = cov([[1, 0], [0, 4]])
    b = shares(.7, .3)
    w, check = positive_risk_budget_weights(c, b)
    analytic = np.sqrt(b.to_numpy() / np.diag(c))
    analytic /= analytic.sum()
    np.testing.assert_allclose(w, analytic, atol=1e-9)
    assert check["status"] == "exact_budget_in_box"
    assert check["budget_matched_within_tolerance"]
    assert check["unbounded_euler_residual"] <= 1e-10
    np.testing.assert_allclose(risk_budget_diagnostics(w, c, b)["assets"]["actual_risk_share"], b, atol=1e-9)


def test_equal_risk_budget_differs_from_inverse_variance():
    w, _ = positive_risk_budget_weights(cov([[1, 0], [0, 4]]), shares())
    assert w.tolist() == pytest.approx([2/3, 1/3])
    assert not np.allclose(w, [.8, .2])


def test_binding_weight_box_is_feasible_but_exact_budget_is_unavailable():
    c = cov([[1, 0], [0, 4]])
    b = shares(.7, .3)
    w, check = positive_risk_budget_weights(c, b, bounds=(.4, .6))
    assert w.tolist() == pytest.approx([.6, .4], abs=1e-7)
    assert check["status"] == "bounded_log_candidate_not_exact_budget"
    assert check["unbounded_box_violation"] > 0
    assert not check["budget_matched_within_tolerance"]
    assert check["box_residual"] <= 1e-8
    assert check["normalized_stationarity_residual"] <= 2e-6
    assert check["complementarity_residual"] <= 2e-6
    r = risk_budget_diagnostics(w, c, b)
    np.testing.assert_allclose(r["assets"]["actual_risk_share"], [.36/(.36+.64), .64/(.36+.64)], atol=1e-7)


def test_unique_equal_weight_box_never_claims_budget_attainment():
    w, check = positive_risk_budget_weights(cov([[1, 0], [0, 4]]), shares(), bounds=(.5, .5))
    np.testing.assert_allclose(w, [.5, .5])
    assert check["status"] == "unique_box_target_budget_not_exact"
    assert not check["budget_matched_within_tolerance"]


def test_bounded_correlated_log_objective_independent_grid():
    c = cov([[.04, .009], [.009, .09]])
    b = shares(.85, .15)
    w, receipt = positive_risk_budget_weights(c, b, bounds=(.35, .65))
    assert receipt["status"] == "bounded_log_candidate_not_exact_budget"
    # When x = t*w, optimizing radial t is analytic: t^2 = 1/(w'Cw).
    # Compare objective over every feasible simplex grid independently.
    q = np.stack([np.linspace(.35, .65, 3001), np.linspace(.65, .35, 3001)], axis=1)
    risk = np.einsum("ij,jk,ik->i", q, c, q)
    value = .5 + .5*np.log(risk) - np.log(q) @ b.to_numpy()
    own = .5 + .5*np.log(w @ c @ w) - b.to_numpy() @ np.log(w)
    assert own == pytest.approx(value.min(), abs=1e-7)


@pytest.mark.parametrize("matrix", [[[1., 1.], [1., 1.]], [[0., 0.], [0., 0.]], [[1., 0.], [0., 1e-12]]])
def test_singular_or_ill_conditioned_exact_solver_fails_closed(matrix):
    with pytest.raises(ValueError, match="positive definite"):
        positive_risk_budget_weights(cov(matrix), shares())


def test_zero_requested_budget_allowed_for_diagnostics_not_positive_solver():
    c = cov([[1, 0], [0, 4]])
    r = risk_budget_diagnostics(shares(), c, shares(1., 0.))
    assert r["assets"]["budget_deviation_share"].tolist() == pytest.approx([-.8, .8])
    with pytest.raises(ValueError, match="strictly positive"):
        positive_risk_budget_weights(c, shares(1., 0.))


@pytest.mark.parametrize("bad", [shares(.5,.4), shares(-.1,1.1), pd.Series({"A":1.}),
                                 pd.Series({"A":True,"B":False})])
def test_invalid_explicit_budget_rejected(bad):
    with pytest.raises(ValueError):
        risk_budget_diagnostics(shares(), cov([[1.,0.],[0.,4.]]), bad)


@pytest.mark.parametrize("bad", [cov([[1,2],[2,1]]), cov([[1,1e-10],[0,4]])*1e-100,
                                 cov([[1,np.inf],[np.inf,4]])])
def test_invalid_covariance_rejected_at_relative_scale(bad):
    with pytest.raises(ValueError):
        risk_budget_diagnostics(shares(), bad, shares())


def test_scale_and_label_permutation_invariance():
    c = cov([[1., .25], [.25, 4.]])
    b = shares(.3, .7)
    w, _ = positive_risk_budget_weights(c, b)
    tiny = c.iloc[::-1, ::-1] * 1e-100
    q, _ = positive_risk_budget_weights(tiny, b)
    np.testing.assert_allclose(q.reindex(w.index), w, atol=1e-9)
    before = risk_budget_diagnostics(w, c, b)
    after = risk_budget_diagnostics(q, tiny, b)
    assert after["variance"] == pytest.approx(before["variance"] * 1e-100, rel=1e-8, abs=0)
    assert after["volatility"] == pytest.approx(before["volatility"] * 1e-50, rel=1e-8, abs=0)


def example(n=16):
    rng = np.random.default_rng(741)
    idx = pd.date_range("2020-01-01", periods=n, tz="UTC")
    x = pd.DataFrame(rng.normal(size=(n, 3)) * [.005, .025, .01],
                     columns=["A", "B", "C"], index=idx)
    o = pd.Series(idx + pd.Timedelta(hours=6), index=idx)
    b = pd.Series([.4,.3,.3], index=x.columns)
    return x, o, b


def review_case(*, alter=None, observed=None, risk_budget=None, reference=None, labels=None):
    x, o, b = example()
    train = x.iloc[:9]
    if alter:
        train = alter(train)
    return risk_budget_review(train, b if risk_budget is None else risk_budget,
                              decision_at=x.index[9], expected_return_labels=x.index[:9] if labels is None else labels,
                              return_observed_at=o.iloc[:9] if observed is None else observed,
                              bounds=(.1,.6), periods_per_year=252, base_currency="USD",
                              reference_weights=reference)


def test_same_covariance_all_feasible_alternatives_and_outside_box_reference():
    result = review_case(reference=pd.Series([.8,.1,.1],index=["A","B","C"]))
    assert result["train_observations"] == 9
    assert result["latest_return_observed_at"] < result["decision_at"]
    c = result["annual_covariance"]
    for name, r in result["alternatives"].items():
        assert r["weights"] is not None
        w = r["weights"]
        assert r["variance"] == pytest.approx(w @ c @ w)
        assert r["assets"]["actual_risk_share"].sum() == pytest.approx(1.)
        if name == "supplied_reference":
            assert not r["feasible_box"] and r["status"] == "reference_only"
        else:
            assert r["feasible_box"] and w.min() >= .1-1e-8 and w.max() <= .6+1e-8
    assert result["alternatives"]["minimum_variance"]["variance"] <= result["alternatives"]["equal_weight"]["variance"] + 1e-10


def test_degenerate_training_explicitly_withholds_optional_solvers_but_keeps_feasible_references():
    r = review_case(alter=lambda x:x*0.)
    assert r["alternatives"]["hrp_box_projection"]["weights"] is None
    assert r["alternatives"]["positive_risk_budget"]["weights"] is None
    assert r["alternatives"]["equal_weight"]["budget_matched"] is None
    assert r["alternatives"]["minimum_variance"]["budget_matched"] is None


def test_incomplete_expected_and_late_training_claims_rejected():
    x, o, _ = example()
    with pytest.raises(ValueError, match="complete observation calendar"):
        review_case(alter=lambda train: train.iloc[:-1])
    with pytest.raises(ValueError, match="strictly before"):
        review_case(observed=o.iloc[:9] + pd.Timedelta(days=3))
    with pytest.raises(ValueError, match="explicit UTC"):
        review_case(observed=o.iloc[:9].dt.tz_localize(None))
    with pytest.raises(ValueError, match="strictly before"):
        review_case(observed=pd.Series(x.index[:9], index=x.index[:9]))


def test_fixed_causal_plan_future_perturbation_and_existing_replay():
    x, o, b = example()
    settings = dict(return_observed_at=o, expected_return_labels=x.index, bounds=(.1,.6),
                    periods_per_year=252, base_currency="USD", lookback=8, rebalance_every=4,
                    evaluation_start=x.index[8], method="positive_risk_budget")
    one = risk_budget_plan(x, b, **settings)
    later = x.copy()
    later.iloc[8:] *= 3
    two = risk_budget_plan(later, b, **settings)
    pd.testing.assert_series_equal(one.targets.iloc[0], two.targets.iloc[0])
    assert not np.allclose(one.targets.iloc[1], two.targets.iloc[1])
    assert (one.audit["latest_return_observed_at"] < one.audit.index).all()
    np.testing.assert_allclose(one.audit["forecast_variance"] * 252, one.audit["forecast_annual_variance"])
    gross = replay_allocation(x, one, cost_bps=0)
    net = replay_allocation(x, one, cost_bps=10)
    assert net["evaluation_complete"] and net["path"]["cost"].sum() > 0
    assert net["path"]["nav"].iloc[-1] < gross["path"]["nav"].iloc[-1]


def test_fixed_unavailable_policy_must_not_select_another_method():
    x, o, b = example()
    with pytest.raises(ValueError, match="no fallback"):
        risk_budget_plan(x*0., b, return_observed_at=o, expected_return_labels=x.index,
                         bounds=(.1,.6), periods_per_year=252, base_currency="USD", lookback=8,
                         rebalance_every=4, evaluation_start=x.index[8], method="positive_risk_budget")


def test_seeded_correlated_positive_budgets_and_binding_boxes():
    rng = np.random.default_rng(42)
    assets = tuple("ABCDE")
    for _ in range(12):
        factors = rng.normal(size=(5, 5))
        c = cov(factors @ factors.T + np.eye(5)*.2, assets)
        b = pd.Series(rng.dirichlet([1.5]*5), index=list(assets))
        exact, certificate = positive_risk_budget_weights(c, b)
        assert certificate["budget_matched_within_tolerance"]
        assert np.allclose(risk_budget_diagnostics(exact, c, b)["assets"]["actual_risk_share"], b, atol=1e-7)
        constrained, cert = positive_risk_budget_weights(c, b, bounds=(.1,.3))
        assert constrained.min() >= .1 - 1e-8 and constrained.max() <= .3 + 1e-8
        assert constrained.sum() == pytest.approx(1.)
        if cert["status"] == "bounded_log_candidate_not_exact_budget":
            assert cert["normalized_stationarity_residual"] <= 2e-6
            assert cert["radial_residual"] <= 2e-6
        else:
            assert cert["budget_matched_within_tolerance"]


def test_complex_and_boolean_mixed_inputs_are_rejected():
    c = cov([[1.,0.],[0.,4.]])
    with pytest.raises(ValueError, match="real"):
        risk_budget_diagnostics(shares(), c.astype(complex) + 1j, shares())
    with pytest.raises(ValueError, match="real"):
        positive_risk_budget_weights(c, pd.Series([True, 0.], index=c.index, dtype=object))


def test_generated_cli_report_nulls_and_markdown_are_explicit(tmp_path):
    import json
    import os
    import subprocess
    import sys
    from pathlib import Path

    x, o, b = example()
    labels = [d.isoformat() for d in x.index[:9]]
    data = {
        "schema": "quantai-risk-budget-scenario-v1", "data_scope": "stipulated_model_scenario",
        "assets": list(x.columns), "return_labels": labels, "expected_return_labels": labels,
        "return_observed_at": [d.isoformat() for d in o.iloc[:9]], "returns": (x.iloc[:9]*0).to_dict(orient="list"),
        "decision_at": x.index[9].isoformat(), "budget": b.to_dict(), "reference_weights": None,
        "bounds": [.1,.6], "periods_per_year": 252, "base_currency": "USD",
    }
    path = tmp_path/"synthetic.json"
    path.write_text(json.dumps(data))
    root = Path(__file__).resolve().parents[1]
    env = os.environ | {"PYTHONPATH": str(root/"src")}
    cmd = [sys.executable, str(root/"scripts/audit_risk_budget.py"), "--input", str(path)]
    payload = json.loads(subprocess.check_output(cmd, env=env))
    assert payload["review"]["alternatives"]["equal_weight"]["assets"]["A"]["actual_risk_share"] is None
    assert payload["review"]["alternatives"]["positive_risk_budget"]["weights"] is None
    md = subprocess.check_output(cmd + ["--format", "markdown"], text=True, env=env)
    assert "undefined" in md and "withheld" in md and "Local input SHA-256:" in md
    data["expected_return_labels"] = labels[:-1]
    path.write_text(json.dumps(data))
    failure = subprocess.run(cmd, env=env, capture_output=True, text=True)
    assert failure.returncode != 0 and "complete observation calendar" in failure.stderr


def test_all_pinned_synthetic_prior_windows_are_verified_and_no_oos_claim():
    from pathlib import Path

    from scripts.audit_risk_budget import synthetic_demo

    root = Path(__file__).resolve().parents[1] / "apps/web/public/data/returns"
    report = synthetic_demo(root)
    assert len(report["cases"]) == 3
    assert "no portfolio performance" in report["scope"]
    for case in report["cases"]:
        assert len(case["source"]["sha256"]) == 64
        r = case["report"]["review"]
        assert r["train_observations"] == 120
        assert pd.Timestamp(r["latest_return_observed_at"]) < pd.Timestamp(r["decision_at"])
        assert r["alternatives"]["positive_risk_budget"]["budget_matched"]
        assert r["alternatives"]["equal_weight"]["max_abs_budget_deviation"] > .001
        assert all(a["feasible_box"] for a in r["alternatives"].values())
