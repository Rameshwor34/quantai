"""Synthetic prospective-style contract witnesses."""
from copy import deepcopy

import pandas as pd
import pytest

from quantai.validate import prospective_contract as pc


def test_m407_frozen_schedule_horizon_and_embargo():
    plan=pc.freeze_plan(11,"planted")
    assert plan["holdout_policy"]=="never_open"
    for row in plan["schedule"]:
        assert pd.Timestamp(row["target"])-pd.Timestamp(row["issue"])==pd.Timedelta(days=2)
    phases=list(pc.PHASES)
    for a,b in zip(phases,phases[1:],strict=False):
        last=pc.phase_rows(plan,a)[-1]
        first=pc.phase_rows(plan,b)[0]
        assert pd.Timestamp(last["target"])+pd.Timedelta(days=pc.EMBARGO)<pd.Timestamp(first["issue"])


def test_m408_label_open_guard_and_fixed_family():
    plan=pc.freeze_plan(11,"null")
    chain=pc.PhaseLedger.start(plan)
    vault=pc.SyntheticLabelVault(plan,chain)
    with pytest.raises(ValueError,match="before forecast lock"):
        vault.open_test([],"invalid")
    with pytest.raises(ValueError,match="not authorized"):
        vault.open_development("holdout")
    with pytest.raises(ValueError,match="not authorized"):
        vault.open_development("tune")
    assert vault.opens==[]
    vault.open_development("train")
    vault.open_development("tune")
    vault.open_development("calibrate")
    assert vault.opens==["train","tune","calibrate"]
    assert plan["model_family"]["ridge_alpha_grid"]==list(pc.ALPHAS)


def test_m409_forecast_alignment_missing_and_expired_issue():
    receipt=pc.run_fixture(11,"null")
    plan=receipt["plan"]
    rows=receipt["locked_predictions"]
    with pytest.raises(ValueError,match="missing or extra"):
        pc.validate_forecasts(plan,rows[:-1])
    bad=deepcopy(rows)
    bad[0]["target"]=bad[1]["target"]
    with pytest.raises(ValueError,match="schedule mismatch"):
        pc.validate_forecasts(plan,bad)
    bad=deepcopy(rows)
    bad[0]["model"]=float("nan")
    with pytest.raises(ValueError,match="nonfinite"):
        pc.validate_forecasts(plan,bad)


def test_m410_locked_digest_before_test_label_generation(monkeypatch):
    receipt=pc.run_fixture(11,"planted")
    plan=receipt["plan"]
    vault=pc.SyntheticLabelVault(plan,pc.PhaseLedger.start(plan))
    generated=[]
    original=vault._generate
    def witness(phase):
        generated.append(phase)
        return original(phase)
    monkeypatch.setattr(vault,"_generate",witness)
    for phase in ("train","tune","calibrate"):
        vault.open_development(phase)
    rows=receipt["locked_predictions"]
    pin=vault.lock_forecasts(rows)
    changed=deepcopy(rows)
    changed[0]["model"]+=1e-6
    with pytest.raises(ValueError,match="digest mismatch"):
        vault.open_test(changed,pin)
    assert generated==["train","tune","calibrate"]
    assert digest_equal(vault.open_test(rows,pin),receipt["test_labels"])
    assert generated[-1]=="test"
    with pytest.raises(ValueError,match="before forecast lock"):
        vault.open_test(rows,pin)


def digest_equal(a,b):
    return pc.digest(a)==pc.digest(b)


def test_m411_null_planted_matched_audit():
    family=pc.run_family()
    assert len(family["fixtures"])==8
    null,planted=family["summary"]
    assert null["scenario"]=="null" and planted["scenario"]=="planted"
    assert planted["mean_paired_mse_gain"]>0.2
    assert planted["mean_paired_mse_gain"]>null["mean_paired_mse_gain"]
    for fixture in family["fixtures"]:
        assert fixture["metrics"]["test_observations"]==52
        assert 0<=fixture["metrics"]["model"]["coverage"]<=1


def test_m412_receipt_chain_and_exact_replay():
    r=pc.run_fixture(43,"planted")
    assert pc.verify_fixture(r,expected_forecast_sha256=r["forecast_sha256"])["valid"]
    altered=deepcopy(r)
    altered["metrics"]["model"]["mse"]+=.1
    altered["receipt_sha256"]=pc.digest({k:v for k,v in altered.items() if k!="receipt_sha256"})
    with pytest.raises(ValueError,match="metric mismatch"):
        pc.verify_fixture(altered)
    with pytest.raises(ValueError,match="forecast pin"):
        pc.verify_fixture(r,expected_forecast_sha256="0"*64)
    assert r==pc.run_fixture(43,"planted")
    assert r["phase_chain"][-1]["phase"]=="evaluation_complete"
    assert r["holdout_opened"] is False
