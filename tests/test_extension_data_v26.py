from __future__ import annotations

import pandas as pd
import pytest

from quantai.data.equity_delisted_archive_admission import (
    exact_coverage,
    inspect_archive,
    parse_filename,
    raw_fields_only,
)


def fixture():
    return pd.DataFrame({"TICKER":["A"]*3,"DATE":[20200101,20200102,20200103],
                         "OPEN":[1.,2.,3.],"HIGH":[1.,2.,3.],"LOW":[1.,2.,3.],"CLOSE":[1.,2.,3.],
                         "ADJ_CLOSE":[.5,1.,3.],"VOLUME":[1.,0.,1.],"DAYS_TO_DELISTING":[2,1,0],
                         "DATE_HISTORICAL_HIGH":[20200103,20200102,20200103],"OPAQUE":[1,2,3]})


def test_m1001_filename_reverse_and_extra_suffix():
    r=parse_filename("A_20200103_20200101_ARANDKEI.csv.csv")
    assert r["filename_reversed"] and r["double_csv_suffix"]
    with pytest.raises(ValueError):
        parse_filename("A.csv")


def test_m1001_duplicate_or_identity_conflict(tmp_path):
    p=tmp_path/"A_20200101_20200103_ARANDKEI.csv"
    f=fixture()
    pd.concat([f,f.iloc[:1]]).to_csv(p,index=False)
    with pytest.raises(ValueError,match="duplicate"):
        inspect_archive(p)
    f.loc[0,"TICKER"]="B"
    f.to_csv(p,index=False)
    with pytest.raises(ValueError,match="ticker"):
        inspect_archive(p)


def test_m1002_exact_endpoint_and_adjustment_disagreement(tmp_path):
    p=tmp_path/"A_20200101_20200103_ARANDKEI.csv"
    fixture().to_csv(p,index=False)
    _,r=inspect_archive(p)
    assert r["filename_endpoints_match"]
    assert r["adjusted_vs_close_different_valid_rows"]==2
    assert r["zero_volume_valid_rows"]==1
    assert r["days_to_delisting_matches_remaining_row_ordinal"]==3
    assert r["days_to_delisting_matches_inclusive_remaining_rows"]==0
    f=fixture()
    f["DAYS_TO_DELISTING"]+=1
    f.to_csv(p,index=False)
    assert inspect_archive(p)[1]["days_to_delisting_matches_inclusive_remaining_rows"]==3


def test_m1003_literal_overlap_no_identity_certification(tmp_path):
    p=tmp_path/"A_20200101_20200103_ARANDKEI.csv"
    fixture().to_csv(p,index=False)
    f,r=inspect_archive(p)
    cal=pd.date_range("2020-01-01",periods=3)
    membership=pd.DataFrame({"ticker":["A","B"],"start":["2020-01-01"]*2,"end":[None,None]})
    lineage=pd.DataFrame({"ticker":["A"],"date":[cal[0]]})
    q=exact_coverage({"A":f},{"A":r},membership,lineage,cal)
    assert q["expected_member_slots"]==6
    assert q["missing_member_slots"]==5
    assert q["literal_missing_matches"]==2
    assert q["structurally_consistent_missing_matches"]==2
    assert q["fully_admitted_missing_matches"]==0


def test_m1004_future_derived_not_admitted_and_terminal_extension(tmp_path):
    f=fixture()
    assert "DAYS_TO_DELISTING" not in raw_fields_only(f)
    assert "OPAQUE" not in raw_fields_only(f)
    p=tmp_path/"A_20200101_20200103_ARANDKEI.csv"
    f.to_csv(p,index=False)
    _,r=inspect_archive(p)
    assert r["days_to_delisting_first"]==2
    extended=pd.concat([f,f.iloc[-1:]],ignore_index=True)
    extended.loc[3,"DATE"]=20200104
    extended["DAYS_TO_DELISTING"]=[3,2,1,0]
    p=tmp_path/"A_20200101_20200104_ARANDKEI.csv"
    extended.to_csv(p,index=False)
    _,r2=inspect_archive(p)
    assert r2["days_to_delisting_first"]==3
    pd.testing.assert_frame_equal(raw_fields_only(f),raw_fields_only(extended).iloc[:3])


def test_m1005_derived_future_reference_and_bad_ohlc(tmp_path):
    p=tmp_path/"A_20200101_20200103_ARANDKEI.csv"
    f=fixture()
    f.loc[1,"HIGH"]=1.
    f.to_csv(p,index=False)
    _,r=inspect_archive(p)
    assert r["ohlc_inconsistent"]==1
    assert r["valid_rows"]==2
    assert r["derived_date_field_diagnostics"]["DATE_HISTORICAL_HIGH"]["future_date_references"]==1


def test_m1006_deterministic_negative_scope(tmp_path,monkeypatch):
    import quantai.data.equity_delisted_archive_admission as module
    archive=tmp_path/"archive"
    archive.mkdir()
    fixture().to_csv(archive/"A_20200101_20200103_ARANDKEI.csv",index=False)
    root=tmp_path/"raw/real"
    root.mkdir(parents=True)
    for name in ("equities_provenance.parquet","equities_candidate_membership.parquet","equities_provenance.json"):
        (root/name).write_text("fixture")
    monkeypatch.setattr(module,"audit_reconstruction",lambda *a:{"verified_source_files":1,"metadata_sha256":"test"})
    membership=pd.DataFrame({"ticker":["B"],"start":["2020-01-01"],"end":[None]})
    lineage=pd.DataFrame({"ticker":"B","date":pd.date_range("2020-01-01",periods=3)})
    monkeypatch.setattr(module,"read_table",lambda p:membership if p.name=="equities_candidate_membership.parquet" else lineage)
    a=module.audit_delisted(tmp_path,tmp_path,archive)
    assert a==module.audit_delisted(tmp_path,tmp_path,archive)
    assert a["coverage"]["literal_ticker_overlap"]==[]
    broken=fixture()
    broken.to_csv(archive/"B_20200101_20200103_ARANDKEI.csv",index=False)
    b=module.audit_delisted(tmp_path,tmp_path,archive)
    assert b["archive_reports"]["B"]["status"]=="quarantined"
    assert b["all_filename_literal_candidate_overlap"]==["B"]
    assert b["coverage"]["literal_ticker_overlap"]==[]
