import copy
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from quantai.btcx.unknown_calibration_bounds import (
    exhaustive_synthetic_witness,
    generated_bins,
    population_calibration_bounds,
    prior_odds_mean_envelope,
    validate_bins,
)

spec=importlib.util.spec_from_file_location("unknown_cli",Path(__file__).resolve().parents[1]/"scripts"/"audit_btcx_unknown_calibration.py")
cli=importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


def test_exhaustive_ece_exact_and_brier_contains_all_assignments():
    r=exhaustive_synthetic_witness()
    assert r["unknown"]==7
    assert r["assignment_witnesses"]["unconstrained"]["assignments"]==128
    assert r["assignment_witnesses"]["exact_three"]["assignments"]==35
    for a in r["assignment_witnesses"].values():
        b=a["bounds"]
        assert a["exact_ece_range"]==pytest.approx(b["population_ece_bounds"])
        assert b["population_brier_relaxed_bounds"][0]<=a["exact_brier_range"][0]+1e-12
        assert b["population_brier_relaxed_bounds"][1]>=a["exact_brier_range"][1]-1e-12
        assert a["violations"]==0


def test_no_unknown_collapses_known_metrics():
    p=np.array([.05,.22,.57,.9])
    y=np.array([0,1,0,1])
    r=population_calibration_bounds(generated_bins(p,y))
    assert r["population_ece_bounds"]==pytest.approx([r["known_only"]["ece"]]*2)
    assert r["population_brier_relaxed_bounds"]==pytest.approx([float(np.mean((p-y)**2))]*2)
    assert r["population_prevalence_bounds"]==[.5,.5]
    assert r["population_calibration_in_large_signed_bias_bounds"]==pytest.approx([p.mean()-.5]*2)


def test_exact_count_range_and_all_unknown_support():
    bins=generated_bins([.1,.3,.8],[-1,-1,-1])
    r=population_calibration_bounds(bins,positive_count_range=[1,2])
    assert r["known_only"] is None
    assert r["population_prevalence_bounds"]==[1/3,2/3]
    assert r["population_calibration_in_large_signed_bias_bounds"]==pytest.approx([.4-2/3,.4-1/3])
    with pytest.raises(ValueError,match="outside support"):
        population_calibration_bounds(bins,positive_count_range=[0,4])


@pytest.mark.parametrize("field,value",[
    ("unknown_score_sum",.9),
    ("unknown_squared_score_sum",.1),
    ("known_positive",2),
    ("known_brier_sum",.8),
])
def test_invalid_moment_or_count_rejected(field,value):
    bins=generated_bins([.22,.24],[0,-1])
    bins[2][field]=value
    with pytest.raises(ValueError):
        validate_bins(bins)


def test_prior_shift_mean_envelope_both_curvatures_and_identity():
    p=np.array([.11,.13,.18,.52,.59,.99])
    bins=generated_bins(p,[0,1,-1,-1,1,0])
    for target,curvature in ((.1,"convex"),(.2,"linear"),(.5,"concave")):
        r=prior_odds_mean_envelope(bins,source_prior=.2,target_prior=target)
        ratio=r["odds_multiplier"]
        actual=np.mean(ratio*p/((1-p)+ratio*p))
        lo,hi=r["transformed_mean_probability_bounds"]
        assert lo-1e-12<=actual<=hi+1e-12
        assert r["curvature"]==curvature
    assert prior_odds_mean_envelope(bins,source_prior=.2,target_prior=.2)["transformed_mean_probability_bounds"]==pytest.approx([p.mean(),p.mean()])
    with pytest.raises(ValueError):
        prior_odds_mean_envelope(bins,source_prior=0,target_prior=.2)


def test_resource_cap_and_geometry():
    bins=generated_bins(np.full(1001,.55),np.full(1001,-1))
    with pytest.raises(ValueError,match="support budget"):
        validate_bins(bins)
    bins=generated_bins([.1],[0])
    bad=copy.deepcopy(bins)
    bad[0]["lower"]=False
    with pytest.raises(ValueError,match="geometry"):
        validate_bins(bad)


def test_strict_aggregate_cli_schema(tmp_path):
    p=tmp_path/"data.json"
    bins=generated_bins([.2,.7],[0,-1])
    p.write_text(json.dumps({"bins":bins,"positive_count_range":None,"prior_shift":None}))
    data,digest=cli.read_input(p)
    assert len(digest)==64 and population_calibration_bounds(data["bins"])["unknown_n"]==1
    p.write_text('{"bins":[],"bins":[],"positive_count_range":null,"prior_shift":null}')
    with pytest.raises(ValueError,match="duplicate"):
        cli.read_input(p)
    p.write_text('{"bins":[],"positive_count_range":NaN,"prior_shift":null}')
    with pytest.raises(ValueError,match="non-finite"):
        cli.read_input(p)
