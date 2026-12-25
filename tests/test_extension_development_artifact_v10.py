"""Fresh artifact recovery/materialization witnesses; generated synthetic inputs."""
import shutil

import numpy as np
import pandas as pd
import pytest

from quantai.research import campaign_recovery as cr
from quantai.research import development_artifact as da


@pytest.fixture(scope="module")
def artifacts(tmp_path_factory):
    root=tmp_path_factory.mktemp("dev-artifact")
    raw=root/"raw"
    raw.mkdir()
    dates=pd.bdate_range("2019-01-01",periods=840)
    tickers=[f"T{i}" for i in range(8)]
    rng=np.random.default_rng(12)
    price=100*np.exp(np.cumsum(rng.normal(0,.01,(len(dates),len(tickers))),axis=0))
    volume=rng.uniform(1e6,5e6,price.shape)
    pd.DataFrame({"date":np.repeat(dates,len(tickers)),"ticker":np.tile(tickers,len(dates)),
                  "close":price.ravel(),"volume":volume.ravel()}).to_parquet(raw/"equities_panel.parquet")
    pd.DataFrame({"ticker":tickers,"start":dates[0],"end":pd.NaT}).to_parquet(raw/"equities_membership.parquet")
    args={"markets":("equities",),"models":("buy_and_hold","ridge"),"seeds":(42,),"costs":(0,5),
          "prior_trials":12,"holdout_reopen_note":"fixture; never opened"}
    resumed,full=root/"resumed",root/"full"
    first=cr.run_recovery(raw,resumed,**args,max_new_units=2)
    assert not first["complete"]
    a=cr.run_recovery(raw,resumed,**args,max_new_units=12)
    b=cr.run_recovery(raw,full,**args,max_new_units=12)
    assert a==b
    before={p.name:cr._sha(p) for p in resumed.glob("*.json")}
    dest1,dest2=root/"development-only-resumed",root/"development-only-full"
    one=da.build_development_artifact(raw,resumed,dest1)
    two=da.build_development_artifact(raw,full,dest2)
    assert one==two
    assert before=={p.name:cr._sha(p) for p in resumed.glob("*.json")}
    return raw,resumed,dest1,dest2,one,args


def test_m367_complete_grid_and_input_identity(artifacts,tmp_path):
    raw,checkpoint,_,_,_,args=artifacts
    partial=tmp_path/"partial"
    cr.run_recovery(raw,partial,**args,max_new_units=1)
    with pytest.raises(ValueError,match="incomplete"):
        da.build_development_artifact(raw,partial,tmp_path/"development-only-partial")
    assert not (tmp_path/"development-only-partial").exists()
    altered=tmp_path/"altered"
    shutil.copytree(raw,altered)
    with (altered/"equities_panel.parquet").open("ab") as f:
        f.write(b"x")
    with pytest.raises(ValueError,match="identity mismatch"):
        da.build_development_artifact(altered,checkpoint,tmp_path/"development-only-altered")


def test_m368_atomic_fresh_no_overwrite(artifacts,tmp_path,monkeypatch):
    raw,checkpoint,dest,_,_,_=artifacts
    before={p.name:cr._sha(p) for p in dest.iterdir()}
    with pytest.raises(FileExistsError):
        da.build_development_artifact(raw,checkpoint,dest)
    assert before=={p.name:cr._sha(p) for p in dest.iterdir()}
    new=tmp_path/"development-only-atomic"
    def fail(*args):
        raise OSError("simulated atomic install failure")
    monkeypatch.setattr(da.os,"rename",fail)
    with pytest.raises(OSError,match="simulated"):
        da.build_development_artifact(raw,checkpoint,new)
    assert not new.exists()
    assert not list(tmp_path.glob(".development-stage-*"))


def test_m369_canonical_log_and_baseline_aliases(artifacts):
    _,_,dest,_,proof,_=artifacts
    assert proof["actual_trial_count"]==12 and proof["baseline_alias_count"]==4
    rows=da.TrialLog(dest/"development_trials.jsonl").records()
    assert len({r["run_id"] for r in rows})==12
    assert all(r["ts"] is None for r in rows)
    assert not any(r["config"]["model"]=="buy_and_hold" and r["config"]["splitter"]=="kfold" for r in rows)
    panel=pd.read_parquet(dest/"development_net_equities.parquet")
    assert len(panel.columns)==16


def test_m370_independent_verifier_tamper_and_arithmetic(artifacts,tmp_path):
    _,_,dest,_,proof,_=artifacts
    assert da.verify_development_artifact(dest,expected_receipt_sha256=proof["receipt_sha256"])==proof
    assert proof["arithmetic"]["equities"]["max_metric_error"]<1e-10
    copy=tmp_path/"copy"
    shutil.copytree(dest,copy)
    with (copy/"development_trials.jsonl").open("ab") as f:
        f.write(b" ")
    with pytest.raises(ValueError,match="inventory"):
        da.verify_development_artifact(copy)


def test_m371_deterministic_resume_and_fresh_byte_parity(artifacts):
    _,_,a,b,proof,_=artifacts
    assert {p.name:cr._sha(p) for p in a.iterdir()}=={p.name:cr._sha(p) for p in b.iterdir()}
    assert da.verify_development_artifact(a)==da.verify_development_artifact(b)==proof


def test_m372_explicit_holdout_disallowed_and_aggregate_only(artifacts,tmp_path):
    raw,checkpoint,dest,_,proof,_=artifacts
    assert proof["holdout_opened"] is False
    assert all("holdout" not in p.name and "campaign_summary" not in p.name for p in dest.iterdir())
    with pytest.raises(ValueError,match="explicitly named"):
        da.build_development_artifact(raw,checkpoint,tmp_path/"registered-campaign")
    with pytest.raises(ValueError,match="inside raw"):
        da.build_development_artifact(raw,checkpoint,raw/"development-only-invalid")
    summary=da._read(dest/"development_summary.json")
    assert summary["trial_count_including_prior"]==24 and summary["holdout_opened"] is False
