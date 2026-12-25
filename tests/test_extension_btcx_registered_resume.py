import hashlib
import json

import numpy as np
import pandas as pd
import pytest

from quantai.btcx import registered_resume as resume
from quantai.btcx.data import load_btcx_from_frames
from quantai.btcx.exploratory import _json
from quantai.btcx.protocol import run_btcx_benchmark


def tiny():
    tx=np.arange(16)
    steps=np.repeat([1,34,35,43],4)
    labels=tx%2
    nodes=pd.DataFrame({"tx_id":tx,"step":steps,"label":labels,
                        "f0":labels+.1*(tx%3),"f1":steps*.01})
    edges=pd.DataFrame({"src":tx[:-1],"dst":tx[1:]})
    return load_btcx_from_frames(nodes,edges,name="tiny_fixture")


def fake_score(model,graph,seed=0):
    idx=np.flatnonzero(graph.step>=35)
    p=np.where(graph.labels[idx]==1,.8,.2)
    return idx,p


def test_partial_resume_exact_grid_and_no_verdict(monkeypatch,tmp_path):
    monkeypatch.setattr(resume,"train_and_score",fake_score)
    p=tmp_path/"resume.json"
    g=tiny()
    a=resume.run_registered_resume(g,checkpoint=p,max_pairs=2)
    assert a["completed_pairs"]==2 and not a["complete"]
    assert not a["decision_valid"] and a["consolidated"] is None
    assert not a["h3"]["rejected"]
    b=resume.run_registered_resume(g,checkpoint=p,max_pairs=3)
    assert b["completed_pairs"]==5 and b["new_pairs"]==3
    c=resume.run_registered_resume(g,checkpoint=p)
    assert c["complete"] and c["completed_pairs"]==30
    assert not c["decision_valid"] and not c["h3"]["rejected"]
    d=resume.run_registered_resume(g,checkpoint=p)
    assert d["new_pairs"]==0 and d["consolidated"]==c["consolidated"]
    text=p.read_text()
    assert '"tx_id"' not in text and '"predictions"' not in text


def test_crash_retains_completed_pair_and_releases_lock(monkeypatch,tmp_path):
    g=tiny()
    p=tmp_path/"resume.json"
    calls=[]
    def interrupted(model,graph,seed=0):
        calls.append((model,seed))
        if len(calls)==2:
            raise RuntimeError("intentional interruption")
        return fake_score(model,graph,seed)
    monkeypatch.setattr(resume,"train_and_score",interrupted)
    with pytest.raises(RuntimeError,match="interruption"):
        resume.run_registered_resume(g,checkpoint=p)
    assert len(json.loads(p.read_text())["payload"]["records"])==1
    monkeypatch.setattr(resume,"train_and_score",fake_score)
    result=resume.run_registered_resume(g,checkpoint=p,max_pairs=1)
    assert result["completed_pairs"]==2 and result["new_pairs"]==1


def test_graph_manifest_and_corruption_rejected(monkeypatch,tmp_path):
    monkeypatch.setattr(resume,"train_and_score",fake_score)
    p=tmp_path/"resume.json"
    g=tiny()
    resume.run_registered_resume(g,checkpoint=p,max_pairs=1)
    g.features=g.features.copy()
    g.features[0,0]+=1
    with pytest.raises(ValueError,match="manifest"):
        resume.run_registered_resume(g,checkpoint=p)
    g=tiny()
    obj=json.loads(p.read_text())
    obj["payload"]["records"]["logistic:0"]["pooled"]["n"]=999
    p.write_text(json.dumps(obj))
    with pytest.raises(ValueError,match="integrity"):
        resume.run_registered_resume(g,checkpoint=p)
    # A recomputed checksum cannot bypass schema/support checks.
    obj["sha256"]=hashlib.sha256(_json(obj["payload"])).hexdigest()
    p.write_text(json.dumps(obj))
    with pytest.raises(ValueError,match="support"):
        resume.run_registered_resume(g,checkpoint=p)


def test_one_writer_lock(tmp_path):
    p=tmp_path/"resume.json"
    with resume.writer_lock(p):
        with pytest.raises(RuntimeError,match="active writer"):
            with resume.writer_lock(p):
                pass
    with resume.writer_lock(p):
        pass


def test_input_identity_and_protected_output(tmp_path):
    p=tmp_path/"sample"
    p.write_bytes(b"a")
    a=resume.file_identity(p)
    p.write_bytes(b"b")
    assert a["sha256"]!=resume.file_identity(p)["sha256"]
    with pytest.raises(ValueError):
        resume.run_registered_resume(tiny(),checkpoint=tmp_path/"btcx_metrics.json")
    with pytest.raises(ValueError):
        resume.run_registered_resume(tiny(),checkpoint=tmp_path/"x",max_pairs=0)


def test_actual_interrupted_resume_matches_uninterrupted_default(tmp_path):
    g=tiny()
    p=tmp_path/"real-fixture.json"
    a=resume.run_registered_resume(g,checkpoint=p,max_pairs=2)
    assert a["completed_pairs"]==2
    b=resume.run_registered_resume(g,checkpoint=p)
    assert b["completed_pairs"]==30 and b["new_pairs"]==28
    regular=run_btcx_benchmark(g)
    recovered=b["consolidated"]
    # Fixture never eligible for official verdict, but all aggregate statistics match.
    assert recovered["leaderboard"]==regular["leaderboard"]
    assert recovered["per_step"]==regular["per_step"]
    assert recovered["per_model_seed"]==regular["per_model_seed"]
    assert recovered["per_model_seed_post_drift"]==regular["per_model_seed_post_drift"]
    assert recovered["probability_diagnostics_by_model_seed"]==regular["probability_diagnostics_by_model_seed"]
    for window in ("pooled","post_drift"):
        for key in ("gap_mean","ci_low","ci_high","n_seeds","per_seed"):
            assert recovered["h3"][window][key]==regular["h3"][window][key]
    assert not b["h3"]["decision_valid"]
