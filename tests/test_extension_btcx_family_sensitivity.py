import copy
import json

import numpy as np
import pytest
from test_extension_btcx_registered_resume import tiny

from quantai.btcx import family_sensitivity as audit
from quantai.btcx.calibration_receipt import GRID, MODELS, SEEDS, support_from_arrays
from quantai.btcx.protocol import PROTOCOL, consolidate_btcx_benchmark, evaluate_test_predictions


def complete_fixture():
    g=tiny()
    idx=np.flatnonzero(g.step>=35)
    records={}
    for i,m in enumerate(MODELS):
        for s in SEEDS:
            p=np.where(g.labels[idx]==1,.8,.2)
            # Controlled aggregate variation across families and seeds, no model training.
            p=p.copy()
            p[(i+s)%len(p)]=1-p[(i+s)%len(p)]
            if i in (1,2) and s%2:
                p[0]=1-p[0]
            records[f"{m}:{s}"]=evaluate_test_predictions(g,idx,p)
    support=support_from_arrays(g.labels,g.step)
    return g,records,support


def test_complete_aggregation_parity(tmp_path):
    g,r,s=complete_fixture()
    expected=audit.reconstruct_aggregates(r,s,eligible=True)
    by={m:{seed:r[f"{m}:{seed}"] for seed in SEEDS} for m in MODELS}
    baseline=consolidate_btcx_benchmark(g,models=list(MODELS),seeds=list(SEEDS),threshold=.5,per_model_seed=by)
    p=tmp_path/"final.json"
    p.write_text(json.dumps(baseline))
    assert audit.compare_final_consolidation(p,expected,{"graph_summary":g.summary(),"protocol":PROTOCOL})["verified"]
    baseline["leaderboard"][0]["f1_illicit"]+=.1
    p.write_text(json.dumps(baseline))
    with pytest.raises(ValueError,match="numeric mismatch"):
        audit.compare_final_consolidation(p,expected,{"graph_summary":g.summary(),"protocol":PROTOCOL})


def test_family_influence_all_prespecified_variants():
    _,r,_=complete_fixture()
    x=audit.family_influence(r)
    for w in ("pooled","post_drift"):
        a=x["windows"][w]
        assert set(a["leave_one_gnn"])==set(audit.GNNS)
        assert set(a["leave_one_tree"])==set(audit.TREES)
        assert len(a["leave_one_seed"])==5
        assert a["leave_one_seed"]["0"]["n_seeds"]==4
        assert 0<=a["all_families"]["descriptive_two_sided_sign_flip_fraction"]<=1
    with pytest.raises(ValueError,match="complete"):
        audit.family_influence({k:v for k,v in r.items() if k!=GRID[0]})


def test_temporal_support_excludes_missing_and_does_not_pool():
    _,r,s=complete_fixture()
    x=audit.temporal_support_sensitivity(r,s)
    assert x["regimes"]["pre"]["full"]["supported_steps"]==1
    assert x["regimes"]["post"]["full"]["supported_steps"]==1
    assert x["rows"][1]["macro_seed_family_f1_gap"] is None
    assert x["regimes"]["post"]["leave_contiguous_two_steps_out"][0]["supported_steps"]==0


def test_historical_support_gate(tmp_path):
    g,r,s=complete_fixture()
    old=audit.reconstruct_aggregates(r,s,eligible=True)
    old.update(graph=g.summary(),seeds=list(SEEDS),threshold=.5)
    p=tmp_path/"historical.json"
    p.write_text(json.dumps(old))
    x=audit.historical_comparison(p,r,s,g.summary())
    assert x["comparable"] and all(v["current_minus_historical"]==0 for v in x["rows"])
    old["per_model_seed"]["logistic"]["0"]["n"]+=1
    p.write_text(json.dumps(old))
    z=audit.historical_comparison(p,r,s,g.summary())
    assert not z["comparable"] and "rows" not in z


def test_partial_refusal_and_complete_ineligible(monkeypatch,tmp_path):
    p=tmp_path/"partial.json"
    p.write_text(json.dumps({"payload":{},"sha256":"x"}))
    monkeypatch.setattr(audit,"audit_registered_checkpoint",lambda *a,**kw:{"completed_pairs":27,"complete":False})
    r=audit.audit_complete_family(p,frozen_repo=tmp_path,data_dir=tmp_path)
    assert not r["comparisons_released"] and "registered_aggregation" not in r
    monkeypatch.setattr(audit,"audit_registered_checkpoint",lambda *a,**kw:{
        "completed_pairs":30,"complete":True,"decision_valid":False,"source_match":True,"input_bytes_match":True})
    with pytest.raises(ValueError,match="not independently eligible"):
        audit.audit_complete_family(p,frozen_repo=tmp_path,data_dir=tmp_path)


def test_complete_grid_tamper_refused():
    _,r,s=complete_fixture()
    original=copy.deepcopy(r)
    del r[GRID[-1]]
    with pytest.raises(ValueError,match="complete"):
        audit.reconstruct_aggregates(r,s,eligible=False)
    assert len(original)==30
