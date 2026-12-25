from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.data.equity_supervised_cohort_coverage import cohort_masks


def fixture():
    d=pd.date_range("2020-01-01",periods=10)
    f=pd.DataFrame({"date":d,"close":np.arange(10)+1.,"source_id":"x",
                    "identity_seam":False,"vendor_conflict_assumed":False,"price_basis":"legacy_cache_basis_unverified"})
    return f,d


def run(f,d,spans=None,**kwargs):
    return cohort_masks(f,d,spans or [(d[0],None)],lookback=2,horizon=2,
                        basis_policy=kwargs.get("basis_policy","all_declared_and_unverified"))


def test_m881_fixed_interior_cohort_and_no_invalid_horizon():
    f,d=fixture()
    m=run(f,d)
    assert np.flatnonzero(m["cohort"]).tolist()==list(range(2,8))
    with pytest.raises(ValueError,match="settings"):
        cohort_masks(f,d,[(d[0],None)],lookback=2,horizon=0,basis_policy="all_declared_and_unverified")


def test_m882_past_membership_and_missing_bar():
    f,d=fixture()
    m=run(f.drop(2),d,[(d[1],None)])
    assert m["feature_reasons"][3]=="missing_past_bar"
    assert not m["feature_ready"][4]
    assert m["feature_ready"][5]


def test_m882_strict_basis_legacy_excluded():
    f,d=fixture()
    m=run(f,d,basis_policy="strict_provider_declared_adjusted")
    assert not m["feature_ready"].any() and not m["target_ready"].any()


def test_m883_future_membership_restriction_distinct():
    f,d=fixture()
    m=run(f,d,[(d[0],d[5])])
    assert m["feature_ready"][5]
    assert m["target_ready"][5]
    assert not m["strict_target_ready"][5]
    assert not m["cohort"][6]


def test_m883_future_same_source_and_no_gap_bridge():
    f,d=fixture()
    f.loc[6:,"source_id"]="z"
    f.loc[6,"identity_seam"]=True
    m=run(f,d)
    assert not m["target_ready"][4]
    assert m["target_reasons"][4]=="target_identity_boundary"
    assert m["feature_ready"][4]
    assert not run(f.drop(5),d)["target_ready"][4]


def test_m884_seam_before_window_not_crossed():
    f,d=fixture()
    f.loc[3:,"source_id"]="z"
    f.loc[3,"identity_seam"]=True
    m=run(f,d)
    assert not m["feature_ready"][4]
    assert m["feature_ready"][5]


def test_m885_future_mutation_cannot_change_prior_feature():
    f,d=fixture()
    base=run(f,d)
    changed=f.drop(6)
    revised=run(changed,d)
    assert np.array_equal(base["feature_ready"][:6],revised["feature_ready"][:6])
    assert base["target_ready"][4] and not revised["target_ready"][4]


def test_m886_deterministic_small_audit(monkeypatch,tmp_path):
    import quantai.data.equity_supervised_cohort_coverage as module
    f,d=fixture()
    f["ticker"]="A"
    f["date"]=pd.date_range("2018-01-01",periods=10)
    member=pd.DataFrame({"ticker":["A"],"start":["2018-01-01"],"end":[None]})
    root=tmp_path/"raw/real"
    root.mkdir(parents=True)
    for name in ("equities_provenance.parquet","equities_candidate_membership.parquet","equities_provenance.json"):
        (root/name).write_text("fixture")
    monkeypatch.setattr(module,"YEARS",(2018,))
    monkeypatch.setattr(module,"LOOKBACKS",(2,))
    monkeypatch.setattr(module,"HORIZONS",(2,))
    monkeypatch.setattr(module,"audit_reconstruction",lambda *args:{"verified_source_files":1,"metadata_sha256":"fixture"})
    monkeypatch.setattr(module,"read_table",lambda path:member if path.name=="equities_candidate_membership.parquet" else f)
    a=module.audit_supervised_coverage(tmp_path,tmp_path)
    assert a==module.audit_supervised_coverage(tmp_path,tmp_path)
    c=a["years"][0]["cells"]["all_declared_and_unverified__L2__H2"]
    assert c["totals"]["feature_and_target_ready"]==6
    assert c["feature_reasons"]=={"feature_ready":6}
