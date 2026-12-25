import json

import numpy as np
import pytest

from quantai.btcx.selection_weighting import (
    METRICS,
    additive_design_truth,
    exact_mask_witness,
    generated_population,
    generated_propensities,
    run_generated_campaign,
    weighted_evaluation,
)


def test_exact_mask_enumeration_unbiased_additive_design_and_variance():
    x=exact_mask_witness()
    assert x["masks"]==32 and x["violations"]==0
    assert x["additive_expectation_checks"]==x["additive_variance_checks"]==x["misspecified_expectation_checks"]==7
    assert x["probability_mass"]==pytest.approx(1)
    for k in METRICS:
        assert x["oracle_design"][k]["ht_design_bias"]==pytest.approx(0,abs=1e-12)
    assert abs(x["misspecified_design"]["prevalence"]["ht_design_bias"])>.01
    assert abs(x["hajek_conditional_bias_vs_population"])>.01


def test_ht_not_clipped_and_empty_mask_ratios_undefined():
    r=weighted_evaluation([1,-1],[.9,.1],[.1,.5])
    assert r["ht_per_population_unit"]["prevalence"]==5
    assert r["hajek_mean"]["prevalence"]==1
    assert r["selected_weight_ess"]==1
    assert r["weighted_threshold_ratios"]["recall"]==1
    assert r["hajek_ece_fixed_population_bins"] is None
    empty=weighted_evaluation([-1,-1],[.9,.1],[.2,.5])
    assert empty["ht_per_population_unit"]["prevalence"]==0
    assert empty["hajek_mean"] is None
    assert empty["weighted_threshold_ratios"]["f1"] is None


def test_analytic_single_outcome_variance_and_misspecified_bias():
    y=[1,0]
    p=[.8,.2]
    r=additive_design_truth(y,p,[.25,.5])
    assert r["prevalence"]["ht_design_expectation"]==.5
    assert r["prevalence"]["ht_design_variance"]==pytest.approx(.75)
    wrong=additive_design_truth(y,p,[.25,.5],used_pi=[.5,.5])
    assert wrong["prevalence"]["ht_design_expectation"]==.25
    assert wrong["prevalence"]["ht_design_bias"]==-.25


def test_all_observed_equal_propensity_one_matches_oracle():
    y=[1,0,1,0]
    p=[.8,.2,.4,.6]
    r=weighted_evaluation(y,p,[1.]*4)
    assert r["ht_per_population_unit"]==r["hajek_mean"]==r["observed_mean"]
    assert r["weighted_threshold_ratios"]==r["observed_threshold_ratios"]
    assert r["ht_ece_absolute_plugin"]==pytest.approx(r["hajek_ece_fixed_population_bins"])
    assert r["selected_weight_ess"]==4


def test_propensity_positivity_and_invalid_scores():
    with pytest.raises(ValueError,match="positive propensity"):
        weighted_evaluation([1,-1],[.9,.1],[.5,0])
    with pytest.raises(ValueError,match="floor"):
        weighted_evaluation([1,-1],[.9,.1],[.5,1e-9])
    with pytest.raises(ValueError):
        weighted_evaluation([1,-1],[1.1,.1],[.5,.5])


def test_fixed_generated_population_and_selection_mechanisms():
    y,p,t=generated_population()
    yy,pp,tt=generated_population()
    np.testing.assert_array_equal(y,yy)
    np.testing.assert_array_equal(p,pp)
    np.testing.assert_array_equal(t,tt)
    pi=generated_propensities(y,p,t,"label_dependent_oracle_mnar")
    assert pi[y==1].mean()<pi[y==0].mean()
    assert np.all(generated_propensities(y,p,t,"mcar")==.55)


def test_bounded_campaign_retains_all_mechanisms_and_windows():
    a=run_generated_campaign(draws=12)
    assert a["population_n"]==120 and len(a["records"])==6
    assert not a["decision_valid"]
    for r in a["records"]:
        assert r["estimators"]["oracle_ht"]["brier"]["defined_draws"]==12
        assert r["analytic_ht_design"]["oracle_ht"]["brier"]["ht_design_bias"]==pytest.approx(0,abs=1e-12)
    text=json.dumps(a,allow_nan=False)
    assert '"scores"' not in text and '"labels"' not in text
    with pytest.raises(ValueError):
        run_generated_campaign(draws=201)
