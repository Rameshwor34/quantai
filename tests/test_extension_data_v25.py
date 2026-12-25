from __future__ import annotations

import pandas as pd
import pytest

from quantai.data.equity_spy_weight_observability import annual_weights, weight_coverage


def fixture():
    days=pd.date_range("2017-01-01",periods=4)
    f=pd.DataFrame({"date":days,"ticker":"A","close":[1.,2.,3.,4.],"volume":[1.,0.,1.,1.],
                    "source_id":["x","x","y","y"],"identity_seam":[False,False,True,False],
                    "vendor_conflict_assumed":False,"price_basis":"legacy_cache_basis_unverified"})
    m=pd.DataFrame({"ticker":["A"],"start":[days[0]],"end":[days[2]]})
    return f,m,days


def test_m961_duplicate_weight_preserved_not_renormalized():
    f=pd.DataFrame({"Ticker":["A","A","B","C"],"Weight":[20.,30.,40.,0.]})
    weights,q=annual_weights(f,"exact")
    assert q["raw_rows"]==4 and q["reported_weight_total"]==90.
    assert q["residual_to_100"]==10.
    assert q["ambiguous_duplicate_weight"]==50.
    assert weights.to_dict()=={"B":40.,"C":0.}


@pytest.mark.parametrize("bad",[-1.,float("inf"),101.,None])
def test_m961_invalid_reported_weight(bad):
    with pytest.raises(ValueError):
        annual_weights(pd.DataFrame({"Ticker":["A"],"Weight":[bad]}),"exact")


def test_m962_punctuation_collision_no_alias_guess():
    f=pd.DataFrame({"Ticker":["A/B","A.B","C/D"],"Weight":[10.,20.,70.]})
    a,_=annual_weights(f,"exact")
    b,q=annual_weights(f,"slash_to_dot")
    assert len(a)==3 and b.to_dict()=={"C.D":70.}
    assert q["ambiguous_duplicate_weight"]==30.
    assert q["mapping_changed_rows"]==2


def test_m963_weighted_calendar_support_and_missing():
    f,m,days=fixture()
    w=pd.Series({"A":50.,"B":20.})
    q=weight_coverage(w,100.,f,m,days)
    assert q["static_any_priced_name_weight"]==50.
    assert q["daily"]["observed_weight"]["mean_fraction_total_reported"]==.5
    assert q["daily"]["positive_volume_weight"]["mean_weight"]==37.5
    assert q["daily"]["same_source_adjacent_weight"]["mean_weight"]==pytest.approx(100/3)
    assert q["daily"]["unobserved_or_ambiguous_weight"]["mean_weight"]==50.


def test_m964_membership_and_strict_basis_independent():
    f,m,days=fixture()
    q=weight_coverage(pd.Series({"A":80.}),100.,f,m,days)
    assert q["daily"]["observed_member_weight"]["mean_weight"]==60.
    assert q["daily"]["same_source_member_adjacent_weight"]["mean_weight"]==pytest.approx(80/3)
    assert q["daily"]["strict_basis_observed_weight"]["mean_weight"]==0.


def test_m965_missing_session_and_no_compressed_gap():
    f,m,days=fixture()
    q=weight_coverage(pd.Series({"A":80.}),100.,f.drop(1),m,days)
    assert q["daily"]["observed_weight"]["mean_weight"]==60.
    assert q["daily"]["same_source_adjacent_weight"]["mean_weight"]==pytest.approx(80/3)


def test_m965_no_mass_denominator_invalid():
    f,m,days=fixture()
    with pytest.raises(ValueError):
        weight_coverage(pd.Series({"A":80.}),70.,f,m,days)


def test_m966_fixture_hash_receipt(monkeypatch,tmp_path):
    import quantai.data.equity_spy_weight_observability as module
    f,m,_=fixture()
    root=tmp_path/"raw/real"
    root.mkdir(parents=True)
    for name in ("equities_provenance.parquet","equities_candidate_membership.parquet","equities_provenance.json"):
        (root/name).write_text("fixture")
    pd.DataFrame({"Ticker":["A"],"Weight":[100.]}).to_csv(tmp_path/"2016.csv",index=False)
    monkeypatch.setattr(module,"YEARS",(2017,))
    monkeypatch.setattr(module,"audit_reconstruction",lambda *args:{"verified_source_files":1,"metadata_sha256":"test"})
    monkeypatch.setattr(module,"read_table",lambda p:m if p.name=="equities_candidate_membership.parquet" else f)
    a=module.audit_spy_weights(tmp_path,tmp_path,tmp_path)
    assert a==module.audit_spy_weights(tmp_path,tmp_path,tmp_path)
    assert a["years"]["2017"]["exact"]["daily"]["observed_weight"]["mean_weight"]==100.
