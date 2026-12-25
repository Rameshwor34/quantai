import copy
import itertools
import json

import numpy as np
import pytest

from quantai.btcx.as_issued_conformal import (
    conformal_quantile,
    finite_rank_witness,
    generate_events,
    issue_rows,
    prediction_sets,
    run_campaign,
    run_trial,
    selective_metrics,
    thresholds,
)


def test_finite_rank_exact_and_small_support_inclusion():
    x=conformal_quantile([.1,.2,.3,.4],.2,min_support=1)
    assert x["rank"]==4 and x["threshold"]==.4
    y=conformal_quantile([.1,.2,.3,.4],.1,min_support=1)
    assert y["rank"]==5 and y["threshold"]==1
    assert y["status"]=="finite_rank_include_class"
    q=conformal_quantile([.1],.2,min_support=5)
    assert q["threshold"]==1 and q["status"]=="small_support_include_class"
    assert finite_rank_witness()=={"0.1":{"rotations":5,"covered":5,"coverage":1.},
                                  "0.2":{"rotations":5,"covered":4,"coverage":.8}}


def test_set_prediction_empty_and_both_possible():
    q={"marginal":{"threshold":.2},"class_conditional":{"0":{"threshold":1.},"1":{"threshold":.2}}}
    np.testing.assert_array_equal(prediction_sets([.1,.5,.9],q,"marginal"),[[True,False],[False,False],[False,True]])
    np.testing.assert_array_equal(prediction_sets([.1,.5,.9],q,"class_conditional"),[[True,False],[True,False],[True,True]])
    t=thresholds([0,0,0],[.1,.2,.3],.2)
    assert t["class_conditional"]["1"]["status"]=="small_support_include_class"


def test_unknown_coverage_bounds_exhaustive():
    sets=np.array([[True,False],[False,False],[True,True],[False,True],[True,False]],dtype=bool)
    y=np.array([0,1,0,1,1])
    known=np.array([True,False,False,False,False])
    r=selective_metrics(sets,y,known)
    values=[]
    for a in itertools.product((0,1),repeat=4):
        truth=np.array([0,*a])
        values.append(np.mean(sets[np.arange(5),truth]))
    assert r["population_coverage_unknown_assignment_bounds"]==[min(values),max(values)]
    assert r["singleton"]==3 and r["both"]==1 and r["empty"]==1


def test_generated_as_issued_features_and_no_future_fit_shift():
    a=generate_events(seed=0,regime="stable",delay="short_independent")
    b=generate_events(seed=0,regime="shifted",delay="short_independent")
    ta,xa,ya,aa=issue_rows(a)
    tb,xb,yb,ab=issue_rows(b)
    np.testing.assert_array_equal(ta,tb)
    np.testing.assert_array_equal(ya,yb)
    np.testing.assert_array_equal(aa,ab)
    np.testing.assert_array_equal(xa[ta<=40],xb[tb<=40])
    assert np.any(xa[ta>=41]!=xb[tb>=41])
    ra,rb=run_trial(a),run_trial(b)
    assert ra["fit_sha256"]==rb["fit_sha256"]
    assert ra["calibration_sha256"]==rb["calibration_sha256"]


def test_test_label_perturbation_cannot_change_freezes():
    events=generate_events(seed=1,regime="stable",delay="positive_delayed")
    x=run_trial(events)
    changed=copy.deepcopy(events)
    for label in changed["labels"]:
        if label["event"]>=42:
            label["value"]=1-label["value"]
            label["available"]=100
    y=run_trial(changed)
    assert x["fit_sha256"]==y["fit_sha256"]
    assert x["calibration_sha256"]==y["calibration_sha256"]
    assert y["support"]["test_known"]==0
    assert y["evaluations"]["0.1"]["marginal"]["known_only"]["coverage"] is None


def test_campaign_all_scenarios_and_pair_parity():
    r=run_campaign()
    assert r["completed_trials"]==r["planned_trials"]==12
    assert len(r["frozen_pair_checks"])==6
    assert all(x["frozen_fit_and_calibration_equal"] for x in r["frozen_pair_checks"])
    assert not r["decision_valid"]
    for row in r["records"]:
        for methods in row["result"]["evaluations"].values():
            for m in methods.values():
                lo,hi=m["population_coverage_unknown_assignment_bounds"]
                oracle=m["generated_latent_oracle"]["coverage"]
                assert lo-1e-12<=oracle<=hi+1e-12
                assert m["empty"]+m["singleton"]+m["both"]==m["n"]
    encoded=json.dumps(r,allow_nan=False)
    assert '"predictions"' not in encoded and '"scores"' not in encoded and '"nodes"' not in encoded


@pytest.mark.parametrize("fn",[
    lambda: conformal_quantile([float("nan")],.1),
    lambda: conformal_quantile([.5],1.),
    lambda: generate_events(seed=-1),
    lambda: prediction_sets([1.1],{},"marginal"),
])
def test_invalid_inputs(fn):
    with pytest.raises(ValueError):
        fn()
