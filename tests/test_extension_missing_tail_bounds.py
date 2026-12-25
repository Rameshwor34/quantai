import hashlib
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantai.portfolio.forecast import historical_loss_tail
from quantai.portfolio.missing_tail_bounds import (
    empirical_tail_identification,
    forecast_score_identification,
    mask_protocol,
    portfolio_loss_bounds,
    run_missing_tail_study,
    verify_withheld_truth,
)


def _fixture():
    x=pd.DataFrame({"a":[-.1,np.nan,0.],"b":[np.nan,.2,0.]})
    w=pd.Series({"a":.75,"b":.25})
    bounds=pd.DataFrame({"lower":[-.4,-.2],"upper":[.6,.4]},index=x.columns)
    return x,w,bounds


def test_sharp_rectangular_loss_and_tail_extrema_exhaustive():
    x,w,s=_fixture()
    b=portfolio_loss_bounds(x,w,s)
    assert b.loss_lower.tolist()==pytest.approx([-.025,-.5,0.])
    assert b.loss_upper.tolist()==pytest.approx([.125,.25,0.])
    t=empirical_tail_identification(b,alpha=.6)
    scalar=[]
    for a,c in itertools.product([-.4,.6],[-.2,.4]):
        z=x.fillna({"a":a,"b":c})
        scalar.append(historical_loss_tail(z.to_numpy()@w.to_numpy(),.6))
    assert t["signed_var_bounds"]==pytest.approx([min(v[0] for v in scalar),max(v[0] for v in scalar)])
    assert t["signed_es_bounds"]==pytest.approx([min(v[1] for v in scalar),max(v[1] for v in scalar)])


def test_pinball_tie_and_moment_bounds_sign_oracle():
    b=pd.DataFrame({"loss_lower":[-.2,.1,.1],"loss_upper":[.3,.1,.5]})
    r=forecast_score_identification(b,var=.1,es=.2,alpha=.8)
    assert r["strict_exceedance_count_bounds"]==[0,2]
    assert r["weak_exceedance_count_bounds"]==[2,3]
    assert r["tie_count_bounds"]==[1,3]
    assert r["mean_pinball_bounds"][0]==0.
    assert r["mean_pinball_bounds"][1]==pytest.approx((.8*.2+.8*.4)/3)
    assert r["mean_es_identification_moment_bounds"]==pytest.approx([(.1-1+.1+.1-2)/3,.1])
    assert r["fz0"]["mean_bounds"][0]<=r["fz0"]["mean_bounds"][1]
    assert forecast_score_identification(b,var=-.2,es=-.1,alpha=.8)["fz0"]["status"]=="unsupported_nonpositive_es"


def test_zero_weight_and_all_missing_no_silent_imputation():
    x=pd.DataFrame({"a":[np.nan,np.nan],"b":[-.1,np.nan]})
    s=pd.DataFrame({"lower":[-.5,-.2],"upper":[.5,.4]},index=x.columns)
    w=pd.Series({"a":0.,"b":1.})
    b=portfolio_loss_bounds(x,w,s)
    assert b.loss_lower.tolist()==pytest.approx([.1,-.4])
    assert b.loss_upper.tolist()==pytest.approx([.1,.2])
    with pytest.raises(ValueError):
        portfolio_loss_bounds(x.fillna(np.inf),w,s)


def test_mask_invariant_and_truth_outside_explicit():
    idx=pd.RangeIndex(120)
    assets=pd.Index(["a","b"])
    for name in ("intermittent_first_asset","all_asset_block","seeded_scattered"):
        a=mask_protocol(idx,assets,name=name)
        pd.testing.assert_frame_equal(a,mask_protocol(idx,assets,name=name))
    x,w,s=_fixture()
    b=portfolio_loss_bounds(x,w,s)
    tail=empirical_tail_identification(b,alpha=.6)
    score=forecast_score_identification(b,var=.1,es=.2,alpha=.6)
    good=x.fillna({"a":.2,"b":.1})
    d=verify_withheld_truth(x,good,w,s,b,alpha=.6,var=.1,es=.2,tail=tail,score=score)
    assert d["support_valid_for_all_withheld_cells"] and d["all_reported_scalar_truth_metrics_contained"]
    bad=x.fillna({"a":-.8,"b":.9})
    e=verify_withheld_truth(x,bad,w,s,b,alpha=.6,var=.1,es=.2,tail=tail,score=score)
    assert e["missing_truth_outside_support_cells"]==2
    assert not e["containment_claim_applicable"]


def test_actual_pinned_grid_and_receipt():
    root=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns"
    report=run_missing_tail_study(root)
    assert len(report["panels"])==3
    for p in report["panels"]:
        assert p["train_end"]<p["heldout_start"]
        assert len(p["cases"])==6
        for c in p["cases"]:
            assert c["heldout_dates"]==120
            assert c["tail_identification"]["n"]==120
            assert c["forecast_score_identification"]["n"]==120
            assert c["complete_case_contrast"]["n"]<120
            v=c["synthetic_truth_witness"]
            if v["support_valid_for_all_withheld_cells"]:
                assert v["all_reported_scalar_truth_metrics_contained"]
                assert v["portfolio_loss_rows_outside_bounds"]==0
            else:
                assert not v["containment_claim_applicable"]
    wire=json.dumps({k:v for k,v in report.items() if k!="receipt_sha256"},
                    sort_keys=True,separators=(",",":"),allow_nan=False)
    assert hashlib.sha256(wire.encode()).hexdigest()==report["receipt_sha256"]
