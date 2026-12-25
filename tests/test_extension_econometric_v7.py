"""Ground-truth econometric witnesses: no actual market or trading evidence."""
import numpy as np
import pytest

from quantai.validate import econometric_control as ec


@pytest.fixture(scope="module")
def receipt():
    return ec.run_econometric_control()


def test_m247_null_and_planted_known_dgp():
    null = ec.generate_control(ec.SEEDS[0], "null")
    signal = ec.generate_control(ec.SEEDS[0], "planted")
    np.testing.assert_array_equal(null.feature, signal.feature)
    np.testing.assert_allclose(null.label.iloc[:-1], null.innovation.iloc[:-1])
    np.testing.assert_allclose(signal.label.iloc[:-1]-signal.innovation.iloc[:-1],
                               ec.SCENARIOS["planted"]*signal.feature.iloc[:-1])
    np.testing.assert_array_equal(signal.label.iloc[:-1], signal["return"].iloc[1:])
    with pytest.raises(ValueError):
        ec.generate_control(9999, "planted")


def test_m248_cutoff_and_causal_train_fit():
    dev, tr, te = ec.control_folds()
    for f in dev:
        assert f.train.max()+ec.HORIZON < f.test.min()
        assert f.test.max()+ec.HORIZON < ec.HOLDOUT_START
    assert tr.max()+ec.HORIZON < te.min()
    frame = ec.generate_control(ec.SEEDS[0], "planted")
    honest = ec.fit_control(frame, tr, te)
    frame.loc[frame.index[te], "label"] += 0.5
    altered = ec.fit_control(frame, tr, te)
    np.testing.assert_array_equal(honest["prediction"], altered["prediction"])
    assert honest["coefficient"] == altered["coefficient"]


def test_m249_deliberately_noncausal_canary(receipt):
    for run in receipt["runs"]:
        if run["arm"] == "noncausal_canary":
            assert run["heldout"]["canary_label_coefficient"] == pytest.approx(1)
            assert run["heldout"]["mse"] < 1e-20
            assert run["heldout"]["direction_accuracy"] == 1
            assert not run["tradable_claim"]


def test_m250_predeclared_repeated_signal_and_null(receipt):
    agg = {(r["scenario"],r["arm"]):r for r in receipt["aggregate"]}
    assert len(receipt["runs"]) == 2*2*len(ec.SEEDS)
    assert agg["null","honest"]["descriptive_false_skill_fraction"] < 0.5
    assert agg["null","noncausal_canary"]["descriptive_false_skill_fraction"] == 1
    assert agg["planted","honest"]["mean_estimated_coefficient"] == pytest.approx(ec.SCENARIOS["planted"], abs=.006)
    assert agg["planted","honest"]["mean_heldout_relative_mse_skill"] > 0


def test_m251_cost_monotonicity_and_identity(receipt):
    for run in receipt["runs"]:
        rows = run["cost_grid"]
        assert [row["linear_cost_bps"] for row in rows] == list(ec.LINEAR_COST_BPS)
        assert rows[0]["net_compounded"] >= rows[1]["net_compounded"] >= rows[2]["net_compounded"]
        assert all(row["linear_cost_identity_error"] < 1e-12 for row in rows)
        assert all(row["bars"] == ec.N_BARS-ec.HOLDOUT_START-1 for row in rows)
        assert rows[0]["gross_compounded"] == pytest.approx(rows[-1]["gross_compounded"])


def test_m252_deterministic_aggregate_receipt(receipt):
    assert receipt == ec.run_econometric_control()
    assert receipt["receipt_sha256"] == ec._digest({k:v for k,v in receipt.items() if k != "receipt_sha256"})
    assert "not_registered_or_market_evidence" in receipt["evidence"]
    assert len({r["panel_sha256"] for r in receipt["runs"]}) == 2*len(ec.SEEDS)
