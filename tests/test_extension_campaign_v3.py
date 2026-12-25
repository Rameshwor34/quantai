import json
from itertools import product

import numpy as np
import pandas as pd
import pytest

from quantai.backtest.metrics import cagr, cvar_historical, max_drawdown, sharpe
from quantai.research.campaign_audit import audit_campaign
from quantai.validate.trials import TrialLog


def write_json(folder, name, value):
    (folder / name).write_text(json.dumps(value), encoding="utf-8")


@pytest.fixture
def campaign(tmp_path):
    dates = pd.date_range("2020-01-01", periods=20)
    models, costs, seeds = ["buy_and_hold", "ridge"], [0, 5], [42]
    start, end = str(dates[0].date()), str(dates[-1].date())
    hold_start, hold_end = "2020-02-01", "2020-02-10"
    summary = {"data": "synthetic", "git_commit": "abcdef1", "runs": 8,
               "protocol": {"models": models, "lab_cost_bps": costs, "seeds": seeds,
                            "trials_logged": 12, "campaign_version": "label-safe-development-v2",
                            "label_horizon_days": 5, "development_tail_excluded": 5},
               "markets": {"equities": {"eval_days": 20, "eval_start": start, "eval_end": end,
                                        "holdout_start": hold_start, "holdout_end": hold_end,
                                        "holdout_days": 10, "excluded_boundary_starts": 5,
                                        "periods_per_year": 252}}}
    write_json(tmp_path, "campaign_summary.json", summary)
    write_json(tmp_path, "hypotheses.json", {"trial_count": 12,
               **{k: {"equities": {}} for k in ("H1", "H2", "spa", "verdict_gate")}})
    write_json(tmp_path, "ladder.json", {"markets": {"equities": {}}})
    write_json(tmp_path, "holdout.json", {"markets": {"equities": {"start": hold_start,
               "end": hold_end, "n_days": 10, "opened_once": False, "reopened_reason": "fixture",
               "data_note": "synthetic only"}}})
    log = TrialLog(tmp_path / "trials.jsonl")
    gross, net, turnover = {}, {}, {}
    for m, u, s, c, seed in product(models, ("pit", "surv"), ("pwf", "kfold"), costs, seeds):
        key = f"{m}|{u}|{s}|{c}|{seed}"
        g = np.sin(np.arange(20)) * .01 + .001
        t = np.full(20, .1)
        n = g - t * c / 10000
        gross[key], net[key], turnover[key] = g, n, t
        if m == "buy_and_hold" and s == "kfold":
            continue
        log.append({"market": "equities", "model": m, "universe": u, "splitter": s,
                    "cost_bps": c, "seed": seed, "eval_start": start, "eval_end": end},
                   {"sharpe": sharpe(pd.Series(n), 252), "gross_sharpe": sharpe(pd.Series(g), 252),
                    "cagr": cagr(pd.Series(n), 252), "cvar_95": cvar_historical(pd.Series(n)),
                    "total_cost": float((g-n).sum()), "max_drawdown": max_drawdown(pd.Series(n))})
    for name, values in (("gross", gross), ("net", net), ("turnover", turnover)):
        pd.DataFrame(values, index=dates, dtype="float32").to_parquet(tmp_path / f"trial_{name}_equities.parquet")
    return tmp_path


def test_audit_valid(campaign):
    result = audit_campaign(campaign)
    assert result["trial_count"] == 12
    assert result["checks"]["equities"]["saved_configurations"] == 16
    assert result["warnings"] == []
    assert not result["receipted"]
    assert result["arithmetic"]["equities"]["max_absolute_error"]["sharpe"] < 1e-6


def test_receipt_required(campaign):
    with pytest.raises(ValueError, match="receipt required"):
        audit_campaign(campaign, require_receipt=True)


@pytest.mark.parametrize(("file", "change", "message"), [
    ("trial_net_equities.parquet", "alias", "baseline aliases"),
    ("trial_turnover_equities.parquet", "negative", "negative turnover"),
    ("trial_gross_equities.parquet", "dates", "companion labels"),
    ("trial_net_equities.parquet", "metric", "metric mismatch"),
])
def test_panel_corruption(campaign, file, change, message):
    path = campaign / file
    df = pd.read_parquet(path)
    if change == "alias":
        df.iloc[0, 0] -= .001
    elif change == "negative":
        df.loc[:, :] = -.1
    elif change == "dates":
        df.index += pd.Timedelta(days=1)
    else:
        df.iloc[0, -1] -= .001
    df.to_parquet(path)
    with pytest.raises(ValueError, match=message):
        audit_campaign(campaign)


def test_count_mismatch(campaign):
    path = campaign / "hypotheses.json"
    value = json.loads(path.read_text())
    value["trial_count"] += 1
    write_json(campaign, path.name, value)
    with pytest.raises(ValueError, match="penalization count"):
        audit_campaign(campaign)


def test_duplicate_trial(campaign):
    log = TrialLog(campaign / "trials.jsonl")
    record = log.records()[0]
    log.append(record["config"], record["metrics"])
    for name, key in (("campaign_summary.json", "protocol"), ("hypotheses.json", None)):
        value = json.loads((campaign / name).read_text())
        if key:
            value[key]["trials_logged"] += 1
        else:
            value["trial_count"] += 1
        write_json(campaign, name, value)
    with pytest.raises(ValueError, match="duplicate or unexpected"):
        audit_campaign(campaign)


def test_synthetic_note_flag(campaign):
    value = json.loads((campaign / "holdout.json").read_text())
    value["markets"]["equities"]["data_note"] = "real-data"
    write_json(campaign, "holdout.json", value)
    assert "incorrectly says real-data" in audit_campaign(campaign)["warnings"][0]
