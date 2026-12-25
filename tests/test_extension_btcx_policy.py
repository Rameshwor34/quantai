import itertools
import json

import numpy as np
import pytest

from quantai.btcx.policy_audit import (
    calibrated_policy_audit,
    compare_rankings_by_time,
    fit_development_calibration,
    quality_by_support,
    queue_metrics,
    review_weights,
    temporal_policy_audit,
    unknown_label_bounds,
)


def development():
    y=np.tile([0,1],20)
    p=np.where(y==1,.65,.35)
    t=np.repeat(np.arange(28,33),8)
    return y,p,t


def test_monotone_calibrator_and_support_gates():
    y,p,t=development()
    cal=fit_development_calibration(y,p,t)
    assert cal.slope>=0
    assert cal.dev_n==40 and cal.dev_positive==20
    assert np.all(np.diff(cal.apply(np.linspace(0,1,101)))>=0)
    assert cal.apply([.35])[0]<.35
    assert cal.apply([.65])[0]>.65
    with pytest.raises(ValueError,match="development-only"):
        fit_development_calibration(y,p,np.full(len(t),35))
    with pytest.raises(ValueError,match="support"):
        fit_development_calibration(y[:8],p[:8],t[:8])
    with pytest.raises(ValueError,match="support"):
        fit_development_calibration(np.zeros(40),p,t)


def test_calibrator_ignores_all_test_label_changes():
    y,p,t=development()
    y=np.r_[y,[0,1,-1,0,1,-1]]
    p=np.r_[p,[.1,.9,.8,.3,.7,.6]]
    t=np.r_[t,[35,35,35,43,43,43]]
    a=calibrated_policy_audit(y,p,t,budget=1)
    y[t>=35]=1
    b=calibrated_policy_audit(y,p,t,budget=1)
    assert a["calibrator"]==b["calibrator"]
    assert not a["decision_valid"]
    assert a["raw"]["regimes"]["post"]["n_unknown"]==1
    json.dumps(a,allow_nan=False)


def test_quality_explicit_clipping_and_unknowns():
    r=quality_by_support([0,1,-1],[1,0,.25],bins=5)
    assert r["n_known"]==2 and r["n_unknown"]==1
    q=r["quality"]
    assert q["brier_score"]==1
    assert q["log_loss_clipped_count"]==2
    assert q["clipped_log_loss"]==pytest.approx(-np.log(1e-6))
    assert sum(b["n"] for b in q["bins"])==2
    assert sum(b["n_positive"] for b in q["bins"])==1
    assert sum(b["n_negative"] for b in q["bins"])==1
    assert quality_by_support([-1],[.3])["quality"] is None


def test_tie_budget_exact_expected_review_counts():
    y=[1,0,-1,0]
    p=[.9,.5,.5,.5]
    w=review_weights(p,2)
    np.testing.assert_allclose(w,[1,1/3,1/3,1/3])
    x=queue_metrics(y,p,budget=2)
    assert x["expected_known_positive_reviewed"]==1
    assert x["expected_unknown_reviewed"]==pytest.approx(1/3)
    assert x["known_review_precision_ratio_of_expected_counts"]==pytest.approx(.6)
    assert x["known_positive_expected_recall"]==1
    perm=[2,1,0,3]
    z=queue_metrics(np.asarray(y)[perm],np.asarray(p)[perm],budget=2)
    assert z["unknown_assignment_bounds"]==x["unknown_assignment_bounds"]
    assert queue_metrics(y,p,budget=0)["unknown_assignment_bounds"]["expected_precision_lower"] is None


def test_unknown_bounds_match_exhaustive_assignments():
    y=np.array([1,0,-1,-1,-1,-1])
    w=np.array([.7,.3,.1,.4,.8,.7])
    bounds=unknown_label_bounds(y,w)
    vals=[]
    for assignment in itertools.product([0,1],repeat=4):
        yy=np.r_[y[:2],assignment]
        tp=w[yy==1].sum()
        vals.append((tp/w.sum(),tp/yy.sum()))
    assert bounds["expected_precision_lower"]==pytest.approx(min(a for a,b in vals))
    assert bounds["expected_precision_upper"]==pytest.approx(max(a for a,b in vals))
    assert bounds["expected_recall_lower"]==pytest.approx(min(b for a,b in vals))
    assert bounds["expected_recall_upper"]==pytest.approx(max(b for a,b in vals))
    assert unknown_label_bounds([0],[1])["expected_recall_lower"] is None
    assert unknown_label_bounds([-1,-1],[0,1])["expected_recall_upper"]==1


def test_per_time_regime_support_and_paired_rankings():
    y=[1,0,-1,1,0,-1]
    a=[.9,.1,.4,.1,.9,.4]
    b=[.9,.1,.4,.9,.1,.4]
    t=[35,35,35,43,43,43]
    x=temporal_policy_audit(y,a,t,budget=1)
    assert x["regimes"]["pre"]["known_average_precision"]==1
    assert x["regimes"]["post"]["known_average_precision"]==.5
    assert x["per_step"][1]["actual_budget"]==0
    r=compare_rankings_by_time(y,a,b,t,budget=1)
    assert r["supported_steps"]==2
    assert r["macro_known_ap_delta"]==.25
    assert r["rows"][8]["expected_overlap_fraction_independent_ties"]==0
    assert r["rows"][8]["expected_known_positive_delta_b_minus_a"]==1


@pytest.mark.parametrize("fn",[
    lambda: review_weights([np.nan],2),
    lambda: review_weights([.2],-1),
    lambda: queue_metrics([2],[.5],budget=1),
    lambda: quality_by_support([-1,0],[.2]),
    lambda: temporal_policy_audit([1],[.9],[27],budget=1),
    lambda: compare_rankings_by_time([1],[.8],[.7],[34],budget=1),
])
def test_invalid_inputs(fn):
    with pytest.raises(ValueError):
        fn()
