"""Flagged candidate coverage is not source or corporate-action certification."""
from __future__ import annotations

import hashlib
import json

import numpy as np
import pandas as pd
import pytest

from quantai.data.audit import flagged_discrepancy_review
from scripts.review_flagged_equity_discrepancies import main


def panels():
    days = pd.date_range("2025-01-02", periods=5)
    a = pd.concat([pd.DataFrame({"date": days, "ticker": t, "close": prices}) for t, prices in {
        "agree": [100,100,50,50,50], "different": [100,100,50,50,50],
        "unmatched": [100,100,50,50,50], "gap": [100,100,50,50,50],
        "duplicate": [100,100,50,50,50], "invalid": [100,100,50,50,50],
        "spike": [100,100,400,100,100]}.items()], ignore_index=True)
    b = a[a["ticker"] != "unmatched"].copy()
    b.loc[b["ticker"].eq("different"), "close"] = 100
    b = b[~(b["ticker"].eq("gap") & b["date"].eq(days[1]))].copy()
    b = pd.concat([b, b[b["ticker"].eq("duplicate")].iloc[[0]]], ignore_index=True)
    b.loc[b["ticker"].eq("invalid") & b["date"].eq(days[2]), "close"] = np.nan
    return a, b


def test_exhaustive_candidate_review_and_reversion_disclosed():
    a,b = panels()
    out = flagged_discrepancy_review(a,b)
    assert out["candidate_count"] == out["unresolved_corporate_action_candidates"] == 7
    assert out["candidate_partition"] == {"comparison_agreement":2,"comparison_disagreement":1,
                                          "no_secondary_current_label":1,"different_predecessor":1,
                                          "secondary_duplicate_labels":1,"invalid_price":1}
    assert out["bad_tick_reversion_leg_partition"] == {"comparison_agreement":1}
    assert out["auto_corrected_candidates"] == 0
    assert sum(sum(v.values()) for v in out["partition_by_candidate_kind"].values()) == 7
    assert "ticker" not in out and "dates" not in out
    json.dumps(out, allow_nan=False)


def test_primary_ambiguity_or_nonfinite_prices_rejected():
    a,b=panels()
    with pytest.raises(ValueError,match="unique labels"):
        flagged_discrepancy_review(pd.concat([a,a.iloc[[0]]]),b)
    a["close"] = a["close"].astype(float)
    a.loc[0,"close"]=np.inf
    with pytest.raises(ValueError,match="finite prices"):
        flagged_discrepancy_review(a,b)


def test_date_labels_not_silently_rounded():
    a,b=panels()
    b["date"]+=pd.Timedelta(hours=3)
    with pytest.raises(ValueError,match="native date labels"):
        flagged_discrepancy_review(a,b)


def test_local_entry_point_pins_comparison_and_labels_output_private(tmp_path,capsys):
    a,b=panels()
    pa,pb=tmp_path/"primary.csv",tmp_path/"comparison.csv"
    a.to_csv(pa,index=False)
    b.rename(columns={"ticker":"Name"}).to_csv(pb,index=False)
    def sha(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()
    args=["--primary",str(pa),"--comparison",str(pb),"--primary-sha256",sha(pa),
          "--comparison-sha256",sha(pb),"--comparison-ticker-column","Name",
          "--primary-source","synthetic A","--comparison-source","synthetic B",
          "--local-research-rights-declared"]
    assert main(args)==0
    result=json.loads(capsys.readouterr().out)
    assert result["candidate_count"]==7 and result["public_release_cleared"] is False
    pb.write_text(pb.read_text()+"\n")
    with pytest.raises(SystemExit):
        main(args)
