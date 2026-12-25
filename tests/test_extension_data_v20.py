from __future__ import annotations

import pandas as pd
import pytest

from quantai.data.crypto_joint_rank_availability import cell, joint_study, matrices, month_cells


def fixture():
    dates = pd.date_range("2019-12-01","2020-04-30")
    data = {}
    for name, volume in [("A",1.),("B",2.),("C",0.)]:
        d = pd.DataFrame({"date": dates,"price":1.,"volume_usd":volume,
                          "eod_completion":dates.tz_localize("UTC")+pd.Timedelta(days=1,hours=1),
                          "eod_state":"valid_completion"})
        data[name] = d
    data["A"].loc[data["A"]["date"].eq("2020-02-29"),"volume_usd"] = 1000.
    data["C"].loc[data["C"]["date"].eq("2020-02-27"),"volume_usd"] = 2000.
    return data


def cells(data, month="2020-03-01"):
    _,v,c,s=matrices(data)
    return month_cells(v,c,s,month,top_n=1)


def test_m761_clock_validation():
    d=fixture()
    d["A"].loc[0,"eod_state"]="missing_completion"
    with pytest.raises(ValueError,match="state"):
        matrices(d)


def test_m761_clock_before_event_rejected():
    d=fixture()
    d["A"].loc[0,"eod_completion"]=pd.Timestamp("2019-12-01",tz="UTC")
    with pytest.raises(ValueError,match="precedes"):
        matrices(d)


def test_m762_matched_lag_and_no_backfill():
    r=cells(fixture())
    assert len(r)==18
    assert r[cell(0,True,"mean")]["selected"]==set()
    assert r[cell(1,True,"mean")]["selected"]=={"C"}
    assert r[cell(1,False,"mean")]["selected"]=={"C"}
    assert r[cell(1,True,"mean")]["rank_end"]==pd.Timestamp("2020-02-28")


def test_m763_same_support_and_score_zero():
    r=cells(fixture())
    assert r[cell(0,False,"mean")]["selected"]=={"C"}
    assert r[cell(0,False,"median")]["selected"]=={"B"}
    assert r[cell(0,False,"trimmed_mean")]["selected"]=={"B"}
    assert r[cell(0,False,"median")]["zero_robust_score"]==1
    assert r[cell(0,False,"median")]["eligible"]==r[cell(0,False,"mean")]["eligible"]


def test_m764_empty_cells_distinct_coverage():
    r=joint_study(fixture(),start="2020-03-01",end="2020-03-31",top_n=1)
    assert r["cells"][cell(0,True,"mean")]["empty_months"]==1
    assert r["cells"][cell(0,False,"mean")]["planned_member_days"]==31
    assert r["cells"][cell(0,False,"mean")]["observed_member_days"]==31
    assert r["cells"][cell(0,False,"mean")]["positive_volume_member_days"]==0


def test_m765_future_mutation_invariance_and_exact_contrast():
    d=fixture()
    baseline=cells(d)
    for f in d.values():
        at=f["date"].ge("2020-03-01")
        f.loc[at,"volume_usd"]+=1e9
        f.loc[at,"eod_completion"]+=pd.Timedelta(days=30)
    assert baseline==cells(d)
    r=joint_study(d,start="2020-03-01",end="2020-03-31",top_n=1)
    contrast=r["paired_selection_contrasts"][f"{cell(0,False,'mean')}__vs__{cell(0,True,'mean')}"]
    assert contrast["left_only"]==1
    assert contrast["right_only"]==0
    assert contrast["pooled_jaccard"]==0


def test_m766_fixture_archive_deterministic(tmp_path):
    from quantai.data.crypto_joint_rank_availability import audit_joint
    for name,f in fixture().items():
        pd.DataFrame({"time":f["date"],"PriceUSD":f["price"],"volume_reported_spot_usd_1d":f["volume_usd"],
                      "AssetEODCompletionTime":f["eod_completion"].astype("int64")//10**6}).to_csv(tmp_path/f"{name.lower()}.csv",index=False)
    options={"start":"2020-03-01","end":"2020-03-31","top_n":1}
    a=audit_joint(tmp_path,**options)
    assert a==audit_joint(tmp_path,**options)
    assert a["inventory"]["files_examined"]==3
