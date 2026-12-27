"""Synthetic controls for prior-only analogue sensitivity and exact identities."""
from datetime import date, timedelta
from fractions import Fraction as F

import pytest

from quantai.research import reference_era_stability as era
from quantai.research.reference_model_interpretation import (
    GROUPS,
    Features,
    PriorSupport,
    _leave_quarter,
    _run_held,
    conditional_predictions,
    local_contributions,
)


def fixture():
    base = date(2020,1,1)
    rows = tuple(era.Sample(base+timedelta(days=i),base+timedelta(days=i+1),
                            ((i%5-2)*era.SCALE,(i%3-1)*era.SCALE,(i%7-3)*era.SCALE),
                            (i%4-1)*era.SCALE) for i in range(84))
    prior = PriorSupport.from_features(tuple(Features(r.issue_label,r.feature_ticks) for r in rows))
    return rows, prior, era.fit(rows)


def test_exact_local_and_replacement_prediction_feature_only():
    rows,support,model = fixture()
    query = Features(date(2021,1,1),rows[23].feature_ticks)
    local = local_contributions(model,query)
    assert local["prediction"] == local["base"]+sum(local["contributions"])
    assert local["prediction"] == local["base"]+sum(local["groups"].values())
    for group,indices in GROUPS.items():
        state,donors = support.donors(query,group)
        assert state == "supported_conditional_analogue" and len(donors) == 16
        state,preds = conditional_predictions(model,support,query,group)
        assert state == "supported_conditional_analogue"
        for donor,pred in zip(donors,preds,strict=True):
            hybrid = tuple(donor.ticks[j] if j in indices else query.ticks[j] for j in range(3))
            assert pred == model.predict(query.issue_label,hybrid)
            # Key condition: only selected group replaced, rates always together.
            assert pred-local["prediction"] == sum(model.slopes[j]*F(hybrid[j]-query.ticks[j],
                era.SCALE*era.FEATURE_SCALE_BP[j]) for j in indices)


def test_date_and_outside_coordinate_refusals():
    rows,support,model = fixture()
    with pytest.raises(ValueError):
        local_contributions(model,Features(rows[-1].issue_label,rows[0].feature_ticks))
    with pytest.raises(ValueError):
        support.donors(Features(rows[-1].issue_label,rows[0].feature_ticks),"rates_2y_10y")
    query = Features(date(2021,1,1),(10**9,0,0))
    assert conditional_predictions(model,support,query,"rates_2y_10y") == ("outside_prior_coordinate_range",())


def test_joint_off_manifold_within_coordinate_box():
    base = date(2020,1,1)
    features = tuple(Features(base+timedelta(days=i),
                              ((1 if i%2 else -1)*era.SCALE*10,(1 if i%2 else -1)*era.SCALE*10,0))
                     for i in range(60))
    prior = PriorSupport.from_features(features)
    query = Features(date(2021,1,1),(10*era.SCALE,-10*era.SCALE,0))
    assert prior.original_status(query) == "no_prior_full_vector_nearby"
    assert prior.donors(query,"rates_2y_10y") == ("no_prior_full_vector_nearby",())


def test_few_complement_donors_withheld():
    base = date(2020,1,1)
    rows = tuple(Features(base+timedelta(days=i),(0,0,i*100*era.SCALE)) for i in range(60))
    prior = PriorSupport.from_features(rows)
    query = Features(date(2021,1,1),rows[-1].ticks)
    assert prior.original_status(query) == "supported_original"
    assert prior.donors(query,"rates_2y_10y") == ("insufficient_prior_complement_donors",())
    assert prior.donors(query,"dollar_reference")[0] == "supported_conditional_analogue"


def test_held_support_selection_unchanged_by_target_mutation_and_common_cohort():
    rows,_,_ = fixture()
    held = tuple(era.Sample(date(2021,1,1)+timedelta(days=i*7),
                            date(2021,1,2)+timedelta(days=i*7),
                            rows[i].feature_ticks if i!=5 else (10**9,0,0),i*100)
                 for i in range(31))
    changed = tuple(era.Sample(r.issue_label,r.target_end,r.feature_ticks,r.target_ticks+10**6) for r in held)
    prior = {"expanding_prior":rows,"previous_era":rows}
    a,b = _run_held(held,prior),_run_held(changed,prior)
    assert a["common_supported_issues"] == b["common_supported_issues"] == 30
    for arm in a["arms"]:
        assert a["arms"][arm]["first_common_local_example"] == b["arms"][arm]["first_common_local_example"]
        for group in GROUPS:
            x,y = a["arms"][arm]["groups"][group],b["arms"][arm]["groups"][group]
            assert x["status_counts"] == y["status_counts"]
            assert x["common_sensitivity"]["mean_abs_donor_prediction_change_bp"] == y["common_sensitivity"]["mean_abs_donor_prediction_change_bp"]
            assert x["common_sensitivity"]["common_issues"] == 30


def test_quarter_leave_out_exact_and_thin():
    days = [date(2020,1,1),date(2020,2,1),date(2020,4,1),date(2020,7,1),date(2020,10,1)]
    values = [F(1),F(3),F(6),F(8),F(10)]
    assert _leave_quarter(days,values) == {"quarter_count":4,"min":"9/2","max":"8"}
    assert _leave_quarter(days[:3],values[:3])["min"] is None


def test_redacted_contains_only_support_and_commitments():
    import json
    import runpy
    from pathlib import Path

    rows,_,_ = fixture()
    held = tuple(era.Sample(date(2021,1,1)+timedelta(days=i*7),
                            date(2021,1,2)+timedelta(days=i*7),rows[i].feature_ticks,i*10)
                 for i in range(30))
    result = _run_held(held,{"expanding_prior":rows,"previous_era":rows})
    result.update(era="fictional",status="retrospective_interpretation")
    report = {"design_sha256":"a"*64,"receipt_sha256":"b"*64,"era_results":[result]}
    script = Path(__file__).resolve().parents[1]/"scripts/audit_reference_model_interpretation.py"
    redacted = runpy.run_path(str(script))["redacted"](report,json.dumps(report).encode())
    serialized = json.dumps(redacted)
    assert redacted["eras"][0]["common_supported_issues"] == 30
    assert "slopes" not in serialized and "prediction_bp" not in serialized and "mse" not in serialized
    assert "first_common_local_example" not in serialized and not redacted["causal_claim"]
