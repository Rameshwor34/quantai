import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantai.portfolio.covariance_stability import (
    certified_minimum_variance,
    covariance_diagnostics,
    covariance_estimates,
    heldout_covariance_diagnostic,
    run_covariance_study,
    variance_decomposition,
)


def test_analytic_diagonal_inverse_variance_and_global_bound():
    c=pd.DataFrame(np.diag([1.,4.]),index=["a","b"],columns=["a","b"])
    w,d=certified_minimum_variance(c)
    assert w.tolist()==pytest.approx([.8,.2])
    assert d["variance"]==pytest.approx(.8)
    assert d["supporting_plane_lower_bound"]==pytest.approx(.8)
    assert d["scaled_gap"]<1e-8
    bounded,b=certified_minimum_variance(c,bounds=(.3,.7))
    assert bounded.tolist()==pytest.approx([.7,.3])
    assert b["variance"]==pytest.approx(.85)


def test_singular_zero_and_non_psd_cases():
    c=pd.DataFrame([[1.,1.],[1.,1.]])
    d=covariance_diagnostics(c)
    assert d["condition_number"] is None and d["numerical_rank"]==1
    assert d["effective_rank_entropy"]==pytest.approx(1.)
    w,r=certified_minimum_variance(c)
    assert r["variance"]==pytest.approx(1.)
    zero=c*0.
    d=covariance_diagnostics(zero)
    assert d["effective_rank_entropy"] is None
    assert certified_minimum_variance(zero)[1]["solver_status"]=="zero_covariance_any_feasible_weight_optimal"
    with pytest.raises(ValueError,match="non-PSD"):
        certified_minimum_variance(pd.DataFrame([[1.,2.],[2.,1.]]))


def test_eigenfloor_and_estimation_no_future_values():
    x=pd.DataFrame({"a":[1.,2.,3.,4.],"b":[2.,4.,6.,8.]})
    a=covariance_estimates(x,floor_fraction=.01)
    assert covariance_diagnostics(a["sample_ddof1"])["numerical_rank"]==1
    e=covariance_diagnostics(a["eigenfloor"])
    assert e["numerical_rank"]==2
    assert e["min_eigenvalue"]==pytest.approx(.01*np.trace(a["sample_ddof1"])/2)
    y=pd.concat([x,pd.DataFrame({"a":[1000.],"b":[-1000.]})],ignore_index=True)
    for key,c in a.items():
        pd.testing.assert_frame_equal(c,covariance_estimates(y.iloc[:4],floor_fraction=.01)[key])


def test_euler_negative_contribution_and_repeated_spectrum():
    c=pd.DataFrame([[1.,-.9],[-.9,1.]],index=["a","b"],columns=["a","b"])
    r=variance_decomposition(pd.Series({"a":.9,"b":.1}),c)
    assert r["negative_asset_contribution_count"]==1
    assert sum(r["asset_variance_contributions"].values())==pytest.approx(r["variance"])
    assert sum(s["variance_contribution"] for s in r["spectral_groups"])==pytest.approx(r["variance"])
    ident=pd.DataFrame(np.eye(2),index=["a","b"],columns=["a","b"])
    d=variance_decomposition(pd.Series({"a":.5,"b":.5}),ident)
    assert len(d["spectral_groups"])==1
    assert d["spectral_groups"][0]["multiplicity"]==2
    assert d["spectral_groups"][0]["variance_share"]==pytest.approx(1.)


def test_known_covariance_shift_hindsight_not_forecast():
    train=pd.DataFrame({"a":[-1.,1.],"b":[-1.,1.]})
    c=covariance_estimates(train)["sample_ddof1"]
    w=pd.Series({"a":.5,"b":.5})
    r=heldout_covariance_diagnostic(w,c,train*2)
    assert r["forecast_variance"]==pytest.approx(2.)
    assert r["heldout_sample_variance"]==pytest.approx(8.)
    assert r["relative_covariance_shift"]==pytest.approx(3.)
    assert r["hindsight_only"]


def test_actual_fixed_panel_grid_and_receipt():
    root=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns"
    d=run_covariance_study(root)
    assert len(d["panels"])==3
    count=0
    for p in d["panels"]:
        assert len(p["rebalances"])==4
        for row in p["rebalances"]:
            assert row["train_end"]<row["heldout_start"]
            assert len(row["estimators"])==4
            count+=len(row["estimators"])
            for e in row["estimators"].values():
                assert e["certificate"]["scaled_gap"]<=1e-7
                assert e["heldout"]["n"]==30 and e["heldout"]["hindsight_only"]
                assert e["attribution"]["asset_reconciliation_error"]<1e-10
                assert e["attribution"]["spectral_reconciliation_error"]<1e-10
    assert count==48
    wire=json.dumps({k:v for k,v in d.items() if k!="receipt_sha256"},
                    sort_keys=True,separators=(",",":"),allow_nan=False)
    assert hashlib.sha256(wire.encode()).hexdigest()==d["receipt_sha256"]
