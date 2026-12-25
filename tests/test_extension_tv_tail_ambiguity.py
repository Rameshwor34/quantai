import hashlib
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantai.portfolio.nested_tail_risk import weighted_loss_tail
from quantai.portfolio.tv_tail_ambiguity import (
    extremal_probability,
    run_tv_ambiguity_study,
    tv_minimax_weights,
    tv_tail_bounds,
    worst_es_formula,
)


def test_weighted_extremal_cdf_and_independent_lp_oracle():
    loss=np.array([0.,2.,10.])
    p=np.array([.5,.4,.1])
    lo,_=extremal_probability(loss,p,delta=.2,upper_loss=False)
    hi,_=extremal_probability(loss,p,delta=.2,upper_loss=True)
    assert lo.tolist()==pytest.approx([.7,.3,0.])
    assert hi.tolist()==pytest.approx([.3,.4,.3])
    d=tv_tail_bounds(loss,p,alpha=.75,delta=.1)
    # Nominal top mass .25 = .1*10+.15*2; transfer .1 to 10.
    assert d["signed_es_bounds"][1]==pytest.approx((.2*10+.05*2)/.25)
    assert d["independent_upper_lp"]["upper_es"]==pytest.approx(d["signed_es_bounds"][1])
    assert d["formula_error"]<1e-10


def test_lower_and_upper_exact_small_probability_grid():
    loss=np.array([-2.,1.,4.])
    nominal=np.array([.4,.3,.3])
    delta=.2
    values=[]
    for i,j,k in itertools.product(range(11),repeat=3):
        if i+j+k!=10:
            continue
        q=np.array([i,j,k],dtype=float)/10
        if np.abs(q-nominal).sum()/2<=delta+1e-12:
            values.append(weighted_loss_tail(loss,q,alpha=.5)["signed_es"])
    d=tv_tail_bounds(loss,nominal,alpha=.5,delta=delta)
    assert d["signed_es_bounds"]==pytest.approx([min(values),max(values)])


def test_zero_radius_saturation_ties_and_zero_mass_support():
    loss=[-3.,-1.,-1.,4.]
    p=[.5,.4,.1,0.]
    zero=tv_tail_bounds(loss,p,alpha=.95,delta=0.)
    assert zero["signed_es_bounds"]==pytest.approx([-1.,-1.])
    assert worst_es_formula(loss,p,alpha=.95,delta=.05)==pytest.approx(4.)
    d=tv_tail_bounds(loss,p,alpha=.95,delta=.05)
    assert d["signed_es_bounds"][1]==pytest.approx(4.)
    tied=tv_tail_bounds([2.,2.],[.3,.7],alpha=.95,delta=.5)
    assert tied["signed_es_bounds"]==pytest.approx([2.,2.])
    with pytest.raises(ValueError):
        tv_tail_bounds(loss,p,alpha=.95,delta=-.01)


def test_analytic_box_minimax_and_radius_monotonicity():
    x=pd.DataFrame({"a":[-.2,0.,0.],"b":[0.,-.1,0.]})
    # Saturation minimizes max loss .2*w_a = .1*w_b.
    w,d=tv_minimax_weights(x,alpha=.5,delta=.5,bounds=(0.,1.))
    assert w.tolist()==pytest.approx([1/3,2/3])
    assert d["independent_worst_es"]==pytest.approx(1/15)
    values=[]
    for delta in (0.,.1,.5):
        _,cert=tv_minimax_weights(x,alpha=.5,delta=delta,bounds=(0.,1.))
        values.append(cert["independent_worst_es"])
        assert max(cert["max_residuals"].values())<1e-7
    assert values==sorted(values)
    with pytest.raises(ValueError):
        tv_minimax_weights(x,alpha=.5,delta=.1,bounds=(0.,.4))


def test_actual_three_panel_fixed_tv_grid_and_strict_receipt():
    root=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns"
    report=run_tv_ambiguity_study(root)
    assert len(report["panels"])==3
    count=0
    for panel in report["panels"]:
        assert len(panel["rebalances"])==4
        for row in panel["rebalances"]:
            assert row["train_end"]<row["heldout_start"]
            assert len(row["policies"])==4
            count+=len(row["policies"])
            for r in row["policies"].values():
                for risk in (r["training_tv"],r["heldout_hindsight_tv"]):
                    assert len(risk)==3
                    assert all(v["upper_lp_error"]<1e-7 for v in risk)
                    assert [v["signed_es_bounds"][1] for v in risk]==sorted(v["signed_es_bounds"][1] for v in risk)
                    assert [v["signed_es_bounds"][0] for v in risk]==sorted((v["signed_es_bounds"][0] for v in risk),reverse=True)
    assert count==48
    wire=json.dumps({k:v for k,v in report.items() if k!="receipt_sha256"},
                    sort_keys=True,separators=(",",":"),allow_nan=False)
    assert hashlib.sha256(wire.encode()).hexdigest()==report["receipt_sha256"]
