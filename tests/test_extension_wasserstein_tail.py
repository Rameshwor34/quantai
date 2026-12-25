import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantai.portfolio.wasserstein_tail import (
    ceiling_transport_witness,
    run_wasserstein_study,
    scalar_wasserstein_es,
    surrogate_minimum_weights,
    vector_projection_bound,
)


def test_weighted_tail_transport_exact_formula_and_lp():
    d=scalar_wasserstein_es([0.,.2,.4],[.5,.4,.1],alpha=.75,radius=.02,ceiling=1.)
    nominal=(.1*.4+.15*.2)/.25
    assert d["nominal_es"]==pytest.approx(nominal)
    assert d["exact_worst_scalar_es"]==pytest.approx(nominal+.02/.25)
    assert d["independent_lp"]["upper_es"]==pytest.approx(nominal+.02/.25)
    assert d["transport_witness"]["transport_cost_used"]==pytest.approx(.02)
    assert d["transport_witness"]["new_ceiling_atom_probability"]>0


def test_zero_radius_saturation_ties_and_invalid_ceiling():
    a=scalar_wasserstein_es([-.1,.2,.2],[.5,.3,.2],alpha=.8,radius=0.,ceiling=.8)
    assert a["exact_worst_scalar_es"]==pytest.approx(.2)
    b=scalar_wasserstein_es([-.1,.2,.2],[.5,.3,.2],alpha=.8,radius=.5,ceiling=.8)
    assert b["exact_worst_scalar_es"]==pytest.approx(.8)
    assert b["saturated_at_ceiling"]
    assert b["transport_witness"]["transport_cost_used"]==pytest.approx(.12)
    c=scalar_wasserstein_es([.2,.4],[1.,0.],alpha=.8,radius=.01,ceiling=.4)
    assert c["exact_worst_scalar_es"]==pytest.approx(.25)
    with pytest.raises(ValueError):
        scalar_wasserstein_es([.9],[1.],alpha=.9,radius=.1,ceiling=.8)


def test_vector_projection_cost_and_upper_surrogate_not_exact_claim():
    w=pd.Series({"a":.8,"b":.2})
    x=pd.DataFrame({"a":[-.1,.1,-.2,.2],"b":[.05,-.05,.1,-.1]})
    perturbed=x.to_numpy()+np.array([[.01,-.04],[.02,0.],[-.01,.02],[0.,-.01]])
    delta=perturbed-x.to_numpy()
    scalar=np.abs(delta@w.to_numpy()).mean()
    vector=np.abs(delta).sum(axis=1).mean()
    assert scalar<=w.max()*vector
    d=vector_projection_bound(w,x,alpha=.9,radius=.01)
    assert d["projected_scalar_radius_upper"]==pytest.approx(.008)
    assert d["uncapped_vector_es_upper_surrogate"]-d["scalar_relaxation"]["nominal_es"]==pytest.approx(.08)
    dest,q,witness=ceiling_transport_witness([0.,.3],[.5,.5],alpha=.8,radius=.01,ceiling=1.)
    assert q.sum()==pytest.approx(1.)
    assert np.max(dest)==1.
    assert witness["transport_cost_used"]<=.01+1e-12


def test_analytic_max_weight_regularization_and_box_feasibility():
    x=pd.DataFrame({"a":[-.1]*4,"b":[-.1]*4})
    w,d=surrogate_minimum_weights(x,alpha=.95,radius=.01,bounds=(0.,1.))
    assert w.tolist()==pytest.approx([.5,.5])
    assert d["lp_objective"]==pytest.approx(.1+.01*.5/.05)
    assert d["status"]=="optimal_uncapped_upper_surrogate_only"
    assert max(d["max_residuals"].values())<1e-7
    with pytest.raises(ValueError):
        surrogate_minimum_weights(x,alpha=.95,radius=.01,bounds=(0.,.4))


def test_actual_pinned_grid_and_exact_transport_certificates():
    root=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns"
    d=run_wasserstein_study(root)
    n=0
    for p in d["panels"]:
        assert len(p["rebalances"])==4
        for row in p["rebalances"]:
            assert row["train_end"]<row["heldout_start"]
            assert len(row["policies"])==4
            n+=len(row["policies"])
            for r in row["policies"].values():
                for risks in (r["training_bounds"],r["heldout_hindsight_bounds"]):
                    assert len(risks)==3
                    assert all(q["scalar_relaxation"]["independent_lp_error"]<1e-7 for q in risks)
                    assert all(q["capped_vector_es_upper_bound"]<=1 for q in risks)
                    assert [q["capped_vector_es_upper_bound"] for q in risks]==sorted(q["capped_vector_es_upper_bound"] for q in risks)
    assert n==48
    wire=json.dumps({k:v for k,v in d.items() if k!="receipt_sha256"},sort_keys=True,separators=(",",":"),allow_nan=False)
    assert hashlib.sha256(wire.encode()).hexdigest()==d["receipt_sha256"]
