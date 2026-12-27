"""Count versus normalized weight coverage, with explicit observed calendar."""
from __future__ import annotations

import hashlib
import json

import pandas as pd
import pytest

from quantai.data.equity_membership_vintage import daily_member_weight_coverage
from scripts.audit_daily_equity_coverage import main


def fixture():
    days=pd.date_range("2025-01-02",periods=4)
    history=pd.DataFrame({"date":[days[0],days[-1]],"members":[frozenset({"A","B"}),frozenset({"A","B"})]})
    panel=pd.DataFrame({"date":[days[0],days[2],days[2],days[3]],"ticker":["A","A","B","B"],
                        "close":[1.,1.,2.,2.],"volume":[5,5,0,2]})
    w=pd.DataFrame({"date":[days[0],days[0],days[1],days[2],days[2]],
                    "ticker":["A","B","A","A","B"],"weight":[".8",".2",".5",".3",".7"]})
    return history,days,panel,w


def test_daily_counts_and_exact_weight_distinction():
    h,d,p,w=fixture()
    r=daily_member_weight_coverage(h,d,p,calendar_source="synthetic independent calendar",
                                   weights=w,weight_basis="declared_daily_index_weight")
    a,b,c,z=r["days"]
    assert a["priced_member_fraction"]==.5 and a["benchmark_weight_coverage"]==.8
    assert b["priced_member_fraction"]==0 and b["missing_members"]==2
    assert b["weights_status"]=="incomplete_member_weights" and b["benchmark_weight_coverage"] is None
    assert b["supplied_weight_mass"]=="0.5"
    assert c["benchmark_weight_coverage"]==1 and c["positive_volume_weight_coverage"]==.3
    assert z["weights_status"]=="no_same_date_weights" and z["benchmark_weight_coverage"] is None
    assert r["sessions_with_complete_weight_contract"]==2 and r["sessions_with_complete_price_count"]==1


def test_absent_weight_source_never_uses_count_as_proxy():
    h,d,p,_=fixture()
    out=daily_member_weight_coverage(h,d,p,calendar_source="fixture")
    assert all(x["benchmark_weight_coverage"] is None and x["weights_status"]=="not_supplied" for x in out["days"])


def test_incomplete_mass_no_renormalization_and_proxy_label():
    h,d,p,w=fixture()
    w.loc[1,"weight"]=".1"
    out=daily_member_weight_coverage(h,d,p,calendar_source="fixture",weights=w,weight_basis="declared_daily_replication_proxy")
    a=out["days"][0]
    assert a["supplied_weight_mass"]=="0.9" and a["priced_supplied_weight_mass"]=="0.8"
    assert a["benchmark_weight_coverage"] is None and a["weight_coverage_is_proxy"]
    w.loc[1,"weight"]=".3"
    with pytest.raises(ValueError,match="exceeds one"):
        daily_member_weight_coverage(h,d,p,calendar_source="fixture",weights=w,weight_basis="declared_daily_index_weight")


def test_weight_duplicate_nonmember_and_offcalendar_rejected():
    h,d,p,w=fixture()
    def run(w):
        return daily_member_weight_coverage(h,d,p,calendar_source="fixture",weights=w,weight_basis="declared_daily_index_weight")
    with pytest.raises(ValueError,match="duplicate"):
        run(pd.concat([w,w.iloc[[0]]]))
    bad=w.copy()
    bad.loc[0,"ticker"]="C"
    with pytest.raises(ValueError,match="not a declared member"):
        run(bad)
    bad=w.copy()
    bad.loc[0,"date"]=pd.Timestamp("2025-01-01")
    with pytest.raises(ValueError,match="off-calendar"):
        run(bad)


def test_local_entry_point_does_not_conflate_missing_calendar_or_weights(tmp_path,capsys):
    h,d,p,_=fixture()
    hist,cal,panel=tmp_path/"h.csv",tmp_path/"c.csv",tmp_path/"p.parquet"
    pd.DataFrame({"date":h.date,"tickers":["A,B","A,B"]}).to_csv(hist,index=False)
    pd.DataFrame({"date":d,"level":[1,1,1,1]}).to_csv(cal,index=False)
    p.to_parquet(panel,index=False)
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    args=["--history",str(hist),"--history-sha256",digest(hist),"--calendar",str(cal),"--calendar-sha256",digest(cal),
          "--panel",str(panel),"--panel-sha256",digest(panel),"--calendar-source","synthetic calendar",
          "--local-research-rights-declared"]
    assert main(args)==0
    r=json.loads(capsys.readouterr().out)
    assert r["days"][1]["expected_members"]==2 and r["days"][1]["priced_members"]==0
    assert r["public_release_cleared"] is False and r["sessions_with_complete_weight_contract"]==0
    cal.write_text(cal.read_text()+"\n")
    with pytest.raises(SystemExit):
        main(args)
