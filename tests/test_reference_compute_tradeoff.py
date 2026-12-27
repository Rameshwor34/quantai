"""Compute profile is fixed, matched and separate from real market evidence."""
from copy import deepcopy

import numpy as np
import pytest

from quantai.research import reference_compute_tradeoff as m


def test_fixed_generated_support_and_candidate_repeatability():
    b=m.generated()
    assert tuple(len(x[3]) for x in b)==m.COUNTS
    a,_=m.evaluate(b,"ridge")
    f,_=m.evaluate(b,"shallow_forest")
    ff,_=m.evaluate(b,"shallow_forest")
    assert f==ff and len(a)==len(f)==4
    assert [(x["era"],x["train_rows"],x["held_rows"]) for x in a]==[(x["era"],x["train_rows"],x["held_rows"]) for x in f]


def test_independent_ridge_matches_exact_prior_model():
    rows=m.generated()[0][3]
    test=m.generated()[1][3]
    x,y=m._arrays(rows)
    xx,_=m._arrays(test)
    model=m.era.fit(rows)
    pred=m._predict("ridge",m._fit("ridge",x,y),xx)
    expected=np.array([float(model.predict(row.issue_label,row.feature_ticks)) for row in test])
    assert np.allclose(pred,expected,rtol=0,atol=1e-12)


def test_worker_timing_and_aggregate_validation():
    workers={arm:m.worker(arm) for arm in m.ARMS}
    runs=[deepcopy(workers[arm]) for arm in m.ORDER]
    combined=m.aggregate(runs)
    assert combined["scope"]=="generated_size_matched" and not combined["gpu_measured"]
    assert len(combined["matched_contrasts"])==4
    for arm in m.ARMS:
        obs=combined["operational_observations"][arm]
        assert obs["fresh_workers"]==3 and obs["sum_fit_wall_ns"]["median"]>0
        assert obs["separate_tracemalloc_peak_python_bytes"]["median"]>0
    # Never substitute a missing or corrupt worker, or combine scopes.
    with pytest.raises(ValueError):
        m.aggregate(runs[:-1])
    runs[0]["observations"]["arm"]="shallow_forest"
    with pytest.raises(ValueError,match="commitment"):
        m.aggregate(runs)
