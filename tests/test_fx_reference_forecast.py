"""Synthetic-only FX reference endpoint, timing, ridge and cluster controls."""
from __future__ import annotations

import math
import subprocess
import sys
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

from quantai.data.ecb_reference_fx import Archive, ReferenceRow
from quantai.research.fx_reference_forecast import (
    DESIGN,
    PAIRS,
    MonthFeatures,
    MonthSample,
    _chronology,
    _endpoint,
    _errors,
    _months,
    _shift,
    audit_fx_forecast,
    build_features,
    digest,
    fit_ridge,
    monthly_endpoints,
    prepare_cohorts,
    run_mode,
    sample,
)


def generated() -> Archive:
    rows = []
    for i, month in enumerate(_months(date(1999,1,1),date(2025,12,1))):
        end = _shift(month,1)-timedelta(days=1)
        while end.weekday() >= 5:
            end -= timedelta(days=1)
        values = {"EUR": Fraction(1)}
        for j, quote in enumerate(PAIRS):
            values[quote] = Fraction(200 + (i*(j+1))%37 + i//(j+2), 10+j)
        rows.append(ReferenceRow(end,values))
    return Archive(tuple(rows),datetime(2026,12,26,4,tzinfo=UTC),"","","",0,0)


def test_frozen_design_digest():
    assert digest(DESIGN) == "50b0f179f69cf64d02e2200d5b41da8abc7d7941ac7518859b84a7394b35d059"


def test_endpoint_joint_observation_and_staleness():
    old = ReferenceRow(date(2024,1,29), {"EUR":Fraction(1),**dict.fromkeys(PAIRS,Fraction(2))})
    incomplete = ReferenceRow(date(2024,1,31),{**old.rates,"CHF":None})
    history = Archive((old,incomplete),datetime(2024,2,5,tzinfo=UTC),"","","",0,0)
    endpoints,last_days = monthly_endpoints(history)
    assert endpoints[date(2024,1,1)] == old
    assert last_days[date(2024,1,1)] == incomplete.day
    stale = replace(old,day=date(2024,1,20))
    with pytest.raises(ValueError,match="stale"):
        _endpoint({date(2024,1,1):stale},date(2024,1,1))
    with pytest.raises(ValueError,match="missing"):
        _endpoint({},date(2024,1,1))
    with pytest.raises(ValueError,match="unordered"):
        monthly_endpoints(replace(history,rows=(incomplete,old)))
    with pytest.raises(ValueError,match="nonempty"):
        monthly_endpoints(replace(history,rows=()))


def test_incomplete_trailing_month_and_explicit_eur_base():
    history = generated()
    current = ReferenceRow(date(2026,12,25),history.rows[-1].rates)
    endpoints,_ = monthly_endpoints(replace(history,rows=history.rows+(current,)))
    assert date(2026,12,1) not in endpoints
    bad = replace(history.rows[0],rates={**history.rows[0].rates,"EUR":Fraction(2)})
    with pytest.raises(ValueError,match="identity"):
        monthly_endpoints(replace(history,rows=(bad,*history.rows[1:])))


def test_proxy_clock_and_quote_direction_hand_oracle():
    history = generated()
    endpoints,_ = monthly_endpoints(history)
    issue = date(2020,5,1)
    low = sample(history,endpoints,issue,1)
    high = sample(history,endpoints,issue,7)
    assert low.feature.issue == datetime(2020,5,5,tzinfo=UTC)
    assert low.feature.source_month == date(2020,4,1)
    assert high.feature.source_month == date(2020,3,1)
    assert low.target_month == date(2020,6,1)
    assert low.label_available_proxy > low.feature.issue
    assert low.label_available_proxy >= datetime(2020,7,1,tzinfo=UTC)
    assert build_features(history,endpoints,issue,None) is None
    for i,currency in enumerate(PAIRS):
        last = endpoints[date(2020,4,1)].rates[currency]
        prev = endpoints[date(2020,3,1)].rates[currency]
        first = endpoints[date(2020,1,1)].rates[currency]
        assert low.feature.values[i][0] == pytest.approx(math.log(float(last/prev)))
        assert low.feature.values[i][1] == pytest.approx(math.log(float(last/first)))
        target = endpoints[date(2020,6,1)].rates[currency]
        base = endpoints[date(2020,5,1)].rates[currency]
        assert low.labels[i] == pytest.approx(math.log(float(target/base)))
    with pytest.raises(ValueError,match="lag"):
        build_features(history,endpoints,issue,4)


def test_future_label_mutation_and_prefix_invariance():
    history = generated()
    endpoints,_ = monthly_endpoints(history)
    month = date(2018,4,1)
    before = sample(history,endpoints,month,2)
    future_day = date(2018,5,1)
    row = endpoints[future_day]
    changed = {**endpoints, future_day:replace(row,rates={**row.rates,"USD":row.rates["USD"]*2})}
    after = sample(history,changed,month,2)
    assert before.feature == after.feature
    assert before.labels[0] != after.labels[0]
    assert before.labels[1:] == after.labels[1:]
    prefix = {m:r for m,r in endpoints.items() if m<=before.feature.source_month}
    assert build_features(history,prefix,month,2) == before.feature


def test_fixed_common_support_and_earlier_labels():
    history=generated()
    endpoints,_ = monthly_endpoints(history)
    cohorts = prepare_cohorts(history,endpoints)
    for lag in (1,2,7):
        mode = cohorts[lag]
        assert [len(mode[key]) for key in ("train","tune","holdout")] == [117,81,107]
        assert mode["train"][-1].label_available_proxy < mode["tune"][0].feature.issue
        assert mode["tune"][-1].label_available_proxy < mode["holdout"][0].feature.issue
        assert [r.labels for r in mode["holdout"]] == [r.labels for r in cohorts[2]["holdout"]]
    broken = endpoints.copy()
    del broken[date(1999,12,1)]
    with pytest.raises(ValueError,match="monthly joint endpoint"):
        prepare_cohorts(history,broken)


def test_wrong_chronology_fails():
    now = datetime(2024,1,5,tzinfo=UTC)
    f = MonthFeatures(now,date(2023,12,1),tuple((0.,)*5 for _ in PAIRS))
    row = MonthSample(f,date(2024,2,1),now+timedelta(days=60),(0.,)*4)
    later = replace(row,feature=replace(f,issue=now+timedelta(days=30)))
    with pytest.raises(ValueError,match="availability"):
        _chronology((row,),(later,))


def test_ridge_hand_solution_feature_only_prediction_and_finite_controls():
    now = datetime(2024,1,5,tzinfo=UTC)
    feats = tuple(MonthFeatures(now,date(2023,12,1),tuple((v,0.,0.,0.,0.) for _ in PAIRS))
                  for v in (-1.,1.))
    rows = tuple(MonthSample(f,date(2024,2,1),now+timedelta(days=60),(2*f.values[0][0],)*4) for f in feats)
    model = fit_ridge(rows,0,1.0)
    assert model.slopes[0] == pytest.approx(4/3)
    assert model.predict(feats) == pytest.approx([-4/3,4/3])
    with pytest.raises(ValueError,match="nonempty"):
        fit_ridge((),0,1.0)
    with pytest.raises(ValueError,match="prespecified"):
        fit_ridge(rows,0,True)
    with pytest.raises(ValueError,match="invalid paired"):
        _errors(np.array([]),np.array([]))
    with pytest.raises(ValueError,match="invalid paired"):
        _errors(np.array([0.]),np.array([math.inf]))


def test_holdout_label_mutation_no_tune_selection_and_clustered_aggregation():
    history=generated()
    endpoints,_=monthly_endpoints(history)
    cohort = prepare_cohorts(history,endpoints)[2]
    first = run_mode(cohort)
    changed = {**cohort,"holdout":tuple(replace(row,labels=(-10*row.labels[0],*row.labels[1:])) for row in cohort["holdout"])}
    second = run_mode(changed)
    for currency in PAIRS:
        a,b = first["currency_metrics"][currency],second["currency_metrics"][currency]
        assert a["selected_alpha"] == b["selected_alpha"]
        assert a["tune_candidate_rmse"] == b["tune_candidate_rmse"]
    assert first["holdout_equal_currency_month_metrics"] != second["holdout_equal_currency_month_metrics"]
    assert first["holdout_month_clusters"] == 107
    assert first["monthly_cluster_block_sensitivity"]["valid_draws"] == 1000
    agg = first["holdout_equal_currency_month_metrics"]["ridge"]
    assert agg["paired_currency_rows"] == 428
    raw = [item["holdout_metrics"]["ridge"]["rmse"]**2 for item in first["currency_metrics"].values()]
    assert agg["rmse"]**2 == pytest.approx(math.fsum(raw)/4,abs=1e-12)
    paired = [item["ridge_minus_zero_mse"] for item in first["currency_metrics"].values()]
    assert first["ridge_minus_zero_month_mean_mse"] == pytest.approx(math.fsum(paired)/4,abs=1e-12)


def test_unpinned_actual_source_rejected(tmp_path):
    (tmp_path/"eurofxref-hist.zip").write_bytes(b"bad")
    (tmp_path/"ecb-source-receipt.json").write_bytes(b"{}")
    with pytest.raises(ValueError,match="SHA-256"):
        audit_fx_forecast(tmp_path)


def test_isolated_cli_help():
    script=Path(__file__).resolve().parents[1]/"scripts/audit_fx_reference_forecast.py"
    result=subprocess.run([sys.executable,"-I","-B",str(script),"--help"],capture_output=True,check=True)
    assert b"--source-dir" in result.stdout
