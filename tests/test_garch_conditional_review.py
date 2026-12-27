"""Independent causal and financial arithmetic witnesses for Q205."""

import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd
import pytest

from quantai.portfolio.garch_conditional_review import (
    ALPHA,
    DECAY,
    FIT_END,
    GRID,
    WARMUP,
    WINDOW,
    _fit,
    _garch_path,
    _paired,
    _qlike,
    _step,
    evaluate,
    review_series,
)
from quantai.research.cross_market_transfer import PINS, _admit_panel

ROOT = Path(__file__).parents[1]
PANELS = ROOT / "apps/web/public/data/returns"


@pytest.fixture(scope="module")
def raw():
    return [(PANELS / (x + ".json")).read_bytes() for x in ("equity_sectors", "crypto_majors")]


@pytest.fixture(scope="module")
def result(raw):
    return evaluate(*raw)


@pytest.fixture(scope="module")
def series(raw):
    panel = _admit_panel(raw[0], "equity_sectors")
    return pd.Series(
        [math.fsum(map(float, x)) / len(panel.columns) for x in panel.to_numpy()], index=panel.index
    )


def test_fixed_grid_stationarity_and_fit_objective_independent(series):
    y = series.to_numpy()
    trials, selected = _fit(y[:FIT_END])
    target = sum(float(r) ** 2 for r in y[:WARMUP]) / WARMUP
    expected = [(0, 0)] + [
        (a, b) for a in (200, 500, 1000, 2000) for b in (6000, 7500, 8500, 9000, 9500) if a + b < 10000
    ]
    assert list(GRID) == expected
    assert len(trials) == len(expected) == 15
    objective = []
    for t, (a, b) in zip(trials, expected, strict=True):
        assert (t["alpha_bp"], t["beta_bp"]) == (a, b)
        assert a >= 0 and b >= 0 and a + b < 10000
        omega = (1 - a / 10000 - b / 10000) * target
        assert t["omega"] == pytest.approx(omega)
        h = target
        loss = 0.0
        for r in y[WARMUP:FIT_END]:
            loss += math.log(h) + float(r) ** 2 / h
            h = omega + (a / 10000) * float(r) ** 2 + (b / 10000) * h
        score = loss / (FIT_END - WARMUP)
        assert t["mean_fit_qlike"] == pytest.approx(score, abs=1e-12)
        assert t["first_later_variance_after_last_fit_observation"] == pytest.approx(h)
        objective.append(score)
    assert selected == int(np.argmin(objective))


def test_hand_path_current_return_only_changes_next_variance():
    fit = {
        "first_later_variance_after_last_fit_observation": 0.04,
        "alpha_bp": 1000,
        "beta_bp": 8000,
        "omega": 0.002,
    }
    y = [0.2, -0.3, 0.4]
    h = _garch_path(y, fit)
    assert h == pytest.approx([0.04, 0.038, 0.0414])
    changed = _garch_path([0.2, -0.9, 0.4], fit)
    assert changed[:2] == h[:2]
    assert changed[2] != h[2]


def test_no_refit_and_no_future_forecast_influence(series):
    source = series.iloc[: FIT_END + 8].copy()
    a = review_series(source)
    changed = source.copy()
    changed.iloc[FIT_END + 3] = 0.5
    b = review_series(changed)
    assert a["grid_candidates"] == b["grid_candidates"]
    assert a["selected_fit"] == b["selected_fit"]
    for model in a["metrics"]:
        aa, bb = a["metrics"][model]["rows"], b["metrics"][model]["rows"]
        for i in range(4):
            assert aa[i]["conditional_second_moment"] == bb[i]["conditional_second_moment"]
            assert aa[i]["var"] == bb[i]["var"]
            assert aa[i]["es"] == bb[i]["es"]
        assert aa[3]["loss"] != bb[3]["loss"]
    assert (
        a["metrics"]["garch_normal"]["rows"][4]["conditional_second_moment"]
        != b["metrics"]["garch_normal"]["rows"][4]["conditional_second_moment"]
    )
    assert (
        a["metrics"]["historical"]["rows"][4]["conditional_second_moment"]
        != b["metrics"]["historical"]["rows"][4]["conditional_second_moment"]
    )


def test_prefix_invariance(series):
    a = review_series(series.iloc[: FIT_END + 6])
    b = review_series(series.iloc[: FIT_END + 12])
    assert a["grid_candidates"] == b["grid_candidates"]
    for model in a["metrics"]:
        assert a["metrics"][model]["rows"] == b["metrics"][model]["rows"][:6]


def test_baseline_and_gaussian_tail_independent(series, result):
    r = result["panels"]["equity_sectors"]
    prior = series.iloc[FIT_END - WINDOW : FIT_END].to_numpy()
    target = series.iloc[FIT_END]
    hist = -np.sort(prior)[::-1]  # ascending losses
    # Independent worst 5% integral; .95*120 = 114 exactly apart from binary.
    var = hist[113]
    es = sum(hist[-6:]) / 6
    h = r["metrics"]["historical"]["rows"][0]
    assert h["var"] == pytest.approx(var)
    assert h["es"] == pytest.approx(es)
    assert h["conditional_second_moment"] == pytest.approx(sum(x * x for x in prior) / WINDOW)
    z = NormalDist().inv_cdf(ALPHA)
    w = [DECAY**i for i in range(WINDOW - 1, -1, -1)]
    ew = sum(v * x * x for v, x in zip(w, prior, strict=True)) / sum(w)
    for model, variance in (
        ("ewma_normal", ew),
        ("garch_normal", r["selected_fit"]["first_later_variance_after_last_fit_observation"]),
    ):
        row = r["metrics"][model]["rows"][0]
        assert row["conditional_second_moment"] == pytest.approx(variance)
        assert row["var"] == pytest.approx(z * math.sqrt(variance))
        assert row["es"] == pytest.approx(NormalDist().pdf(z) * math.sqrt(variance) / (1 - ALPHA))
        assert row["loss"] == pytest.approx(-target)
        assert row["qlike"] == pytest.approx(math.log(variance) + target**2 / variance)
        fz = (
            max(-target - row["var"], 0) / ((1 - ALPHA) * row["es"])
            + row["var"] / row["es"]
            + math.log(row["es"])
            - 1
        )
        assert row["joint_fz0"] == pytest.approx(fz)


def test_full_derived_support_and_native_clocks(result):
    for name, r in result["panels"].items():
        assert r["source_sha256"] == PINS[name]
        assert r["native_observation_count"] == 1008
        assert r["evaluation_count"] == 708
        assert r["fit_count"] == 240
        assert r["warmup_count"] == 60
        assert r["fit_last"] < r["first_later_target"]
        support = None
        for v in r["metrics"].values():
            rows = v["rows"]
            keys = [(q["target_end"], q["prior_observation_end"], q["loss"]) for q in rows]
            assert all(q[1] < q[0] for q in keys)
            assert len(keys) == 708
            if support is not None:
                assert support == keys
            support = keys
            assert sum(v["coverage"]["transitions"].values()) == 707
            assert v["coverage"]["strict_hits"] == sum(x["loss"] > x["var"] for x in rows)
            assert v["coverage"]["ties"] == sum(x["loss"] == x["var"] for x in rows)
            assert v["tail_diagnostics"]["mean_pinball"] == pytest.approx(
                sum(x["pinball"] for x in rows) / 708
            )
            assert v["tail_diagnostics"]["mean_es_residual"] == pytest.approx(
                sum(x["es_identification_residual"] for x in rows) / 708
            )
            assert v["mean_qlike"] == pytest.approx(sum(x["qlike"] for x in rows) / 708)
        for v in r["paired_garch_minus_each_baseline"].values():
            for s in v.values():
                assert s["first_lower"] + s["ties"] + s["first_higher"] == s["count"] == 708


@pytest.mark.parametrize(
    "mutation",
    [
        "nan",
        "infinity",
        "total_loss",
        "duplicate",
        "unordered",
        "naive",
        "short",
        "zero_warmup",
        "boolean",
        "text",
    ],
)
def test_invalid_support(series, mutation):
    s = series.iloc[: FIT_END + 3].copy()
    if mutation == "nan":
        s.iloc[10] = np.nan
    elif mutation == "infinity":
        s.iloc[10] = np.inf
    elif mutation == "total_loss":
        s.iloc[10] = -1
    elif mutation == "duplicate":
        s.index = pd.DatetimeIndex([s.index[0], s.index[0], *s.index[2:]])
    elif mutation == "unordered":
        s = s.iloc[::-1]
    elif mutation == "naive":
        s.index = s.index.tz_localize(None)
    elif mutation == "short":
        s = s.iloc[:FIT_END]
    elif mutation == "boolean":
        s = s > 0
    elif mutation == "text":
        s = s.astype(str)
    else:
        s.iloc[:WARMUP] = 0
    with pytest.raises(ValueError):
        review_series(s)


def test_nonpositive_historical_es_withholds_joint_not_rows():
    # Pure fictional positive returns imply historical signed ES < 0.
    x = pd.Series(
        np.linspace(0.005, 0.03, FIT_END + 4),
        index=pd.date_range("2024-01-01", periods=FIT_END + 4, tz="UTC"),
    )
    r = review_series(x)
    hist = r["metrics"]["historical"]
    assert hist["mean_joint_fz0"] is None
    assert len(hist["rows"]) == 4
    assert r["paired_garch_minus_each_baseline"]["historical"]["joint_fz0"] is None
    assert r["paired_garch_minus_each_baseline"]["historical"]["qlike"]["count"] == 4


def test_pins_and_raw_receipt_self_verifies(raw, result):
    with pytest.raises(ValueError, match="byte pin"):
        evaluate(raw[0] + b" ", raw[1])
    content = dict(result)
    digest = content.pop("receipt_sha256")
    assert (
        digest
        == hashlib.sha256(
            json.dumps(content, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        ).hexdigest()
    )


def test_paired_mismatch_and_nonfinite_variance():
    a = {"rows": [{"target_end": "A", "loss": 1.0, "qlike": 2.0, "pinball": 1.0, "joint_fz0": None}]}
    b = {"rows": [{"target_end": "B", "loss": 1.0, "qlike": 2.0, "pinball": 1.0, "joint_fz0": None}]}
    with pytest.raises(ValueError):
        _paired(a, b)
    with pytest.raises(ValueError):
        _qlike(0.0, 0.1)
    with pytest.raises(ValueError):
        _step(0.0, 0.0, 0.0, 0.0, 0.0)


def test_cli_exact_repeat_runtime_not_floating_pin(result):
    cmd = [sys.executable, "-I", "-B", str(ROOT / "scripts/audit_garch_conditional_review.py")]
    a = subprocess.check_output(cmd)
    b = subprocess.check_output(cmd)
    assert a == b
    assert json.loads(a) == result
