import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantai.portfolio.es_attribution import (
    active_tail_face,
    directional_es_sensitivity,
    empirical_es_attribution,
    run_es_attribution_study,
)


def test_integer_tied_tail_face_individually_sharp_components():
    x=pd.DataFrame({"a":[-.4,0.,0.],"b":[0.,-.4,0.]})
    w=pd.Series({"a":.5,"b":.5})
    d=empirical_es_attribution(x,w,alpha=2/3,groups={"all":["a","b"]})
    assert d["signed_portfolio_es"]==pytest.approx(.2)
    assert d["boundary_tie_rows"]==2 and d["tail_face_nonunique"]
    assert d["strict_rows"]==0 and d["remaining_boundary_mass"]==pytest.approx(1.)
    for asset in ("a","b"):
        r=d["asset_contributions"][asset]
        assert r["symmetric_contribution"]==pytest.approx(.1)
        assert r["sharp_range"]==pytest.approx([0.,.2])
    assert d["group_contributions"]["all"]["sharp_range"]==pytest.approx([.2,.2])
    # Both individual upper bounds cannot be attained simultaneously.
    assert sum(r["sharp_range"][1] for r in d["asset_contributions"].values())>d["signed_portfolio_es"]


def test_fractional_mass_and_boundary_oracle():
    face=active_tail_face(np.array([.5,.2,.2,0.]),alpha=.625)
    assert face["mass"]==pytest.approx(1.5)
    assert face["strict"].sum()==1 and face["tied"].sum()==2
    assert face["remaining"]==pytest.approx(.5)
    assert face["weights"].tolist()==pytest.approx([2/3,1/6,1/6,0.])
    assert face["signed_es"]==pytest.approx((.5+.5*.2)/1.5)


def test_directional_derivative_tie_and_convex_finite_step():
    x=pd.DataFrame({"a":[-.4,0.,0.],"b":[0.,-.4,0.]})
    w=pd.Series({"a":.5,"b":.5})
    d=pd.Series({"a":-1.,"b":1.})
    r=directional_es_sensitivity(x,w,d,alpha=2/3,step=.05)
    assert r["right_derivative"]==pytest.approx(.4)
    assert r["left_derivative"]==pytest.approx(-.4)
    assert r["finite_step_change"]==pytest.approx(.02)
    assert r["supporting_line_slack"]==pytest.approx(0.,abs=1e-12)
    with pytest.raises(ValueError,match="violates"):
        directional_es_sensitivity(x,w,d,alpha=2/3,step=.6)


def test_negative_hedging_contribution_and_nonpositive_share():
    x=pd.DataFrame({"a":[-.2]*4,"b":[.1]*4})
    w=pd.Series({"a":.5,"b":.5})
    d=empirical_es_attribution(x,w,alpha=.95)
    assert d["asset_contributions"]["b"]["symmetric_contribution"]==pytest.approx(-.05)
    assert d["negative_symmetric_asset_contributions"]==1
    assert d["asset_contributions"]["a"]["share_of_positive_es"]==pytest.approx(2.)
    gain=empirical_es_attribution(x.abs(),w,alpha=.95)
    assert gain["signed_portfolio_es"]<0
    assert gain["asset_contributions"]["a"]["share_of_positive_es"] is None
    zero=empirical_es_attribution(x*0,w,alpha=.95)
    assert zero["signed_portfolio_es"]==0.
    assert zero["asset_contributions"]["a"]["sharp_range"]==[0.,0.]


def test_actual_pinned_attribution_grid_and_receipt():
    root=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns"
    d=run_es_attribution_study(root)
    assert len(d["panels"])==3
    n=0
    for p in d["panels"]:
        assert len(p["records"])==16
        n+=len(p["records"])
        for r in p["records"]:
            assert r["train_end"]<r["heldout_start"]
            assert r["training"]["n"]==120 and r["heldout_hindsight"]["n"]==30
            assert r["training"]["additivity_error"]<1e-10
            assert r["heldout_hindsight"]["additivity_error"]<1e-10
            assert r["training_transfer_diagnostic"]["supporting_line_slack"]>=-1e-10
            for key,a in r["training"]["asset_contributions"].items():
                assert a["sharp_range"][0]-1e-10<=a["symmetric_contribution"]<=a["sharp_range"][1]+1e-10,key
    assert n==48
    wire=json.dumps({k:v for k,v in d.items() if k!="receipt_sha256"},
                    sort_keys=True,separators=(",",":"),allow_nan=False)
    assert hashlib.sha256(wire.encode()).hexdigest()==d["receipt_sha256"]
