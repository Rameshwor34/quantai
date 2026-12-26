from __future__ import annotations

from datetime import UTC, date, datetime
from fractions import Fraction

import pytest

from quantai.data.ecb_reference_fx import ReferenceRow
from quantai.data.macro_fx_alignment import (
    Snapshot,
    _corr_exact,
    _pair_currency,
    baseline_status,
    build_snapshots,
    monthly_comparison,
    relationship,
    select_covariate,
    target_change,
)

CAPTURE=datetime(2026,12,26,4,32,51,840630,tzinfo=UTC)


def _row(day,usd=2,jpy=200):
    return ReferenceRow(day,{"USD":Fraction(usd),"EUR":Fraction(1),"JPY":None if jpy is None else Fraction(jpy)})


def _snap(m,day,fx=100,rate=10000,direct=12000,matched_day=None):
    return Snapshot(m,day,Fraction(fx),matched_day or day,Fraction(fx),rate,direct)


def test_direction_and_no_implicit_mapping():
    jan=date(2024,1,1)
    rows=(_row(date(2024,1,30),2,200),_row(date(2024,1,31),2,220))
    snapshot,overlap=build_snapshots("JP",rows,{rows[0].day:30000},{rows[0].day:10000},
                                     {jan:35000},{jan:10000},jan,jan)
    s=snapshot[jan]
    assert s.terminal_fx==110 and s.matched_fx==100
    assert s.matched_rate_ticks==20000 and s.direct_rate_ticks==25000
    out=monthly_comparison(snapshot,jan,jan)
    assert overlap["all_three_joint_dates"]==1
    assert out["last_match_earlier_than_terminal"]==1
    assert out["max_absolute_mechanical_difference_bp"]==50
    with pytest.raises(ValueError):
        _pair_currency("DE")


def test_missing_quote_does_not_become_zero_or_backfill_terminal():
    jan=date(2024,1,1)
    rows=(_row(date(2024,1,30)),_row(date(2024,1,31),jpy=None))
    m,_=build_snapshots("JP",rows,{r.day:100 for r in rows},{r.day:0 for r in rows},{jan:100},{jan:0},jan,jan)
    assert m[jan].terminal_fx is None
    assert m[jan].matched_day==rows[0].day
    assert monthly_comparison(m,jan,jan)["terminal_quote_missing"]==1
    with pytest.raises(ValueError):
        build_snapshots("JP",tuple(reversed(rows)),{},{},{},{},jan,jan)


def test_exact_adjacent_month_reference_change_and_no_gap_bridge():
    jan,feb,mar=(date(2024,i,1)for i in(1,2,3))
    m={jan:_snap(jan,date(2024,1,31),100),feb:_snap(feb,date(2024,2,29),125),mar:_snap(mar,date(2024,3,28),100)}
    assert target_change(m,feb)==25 and target_change(m,mar)==-20
    del m[feb]
    assert target_change(m,mar)is None


def test_rate_clock_no_same_label_or_fallback_to_older_missing():
    jan,feb,mar,apr=(date(2024,i,1)for i in(1,2,3,4))
    m={jan:_snap(jan,date(2024,1,31),rate=5000),feb:_snap(feb,date(2024,2,29),rate=-2500),
       mar:_snap(mar,date(2024,3,28),rate=900000),apr:_snap(apr,date(2024,4,30),rate=999999)}
    issue=datetime(2024,4,1,tzinfo=UTC)
    state,p=select_covariate(m,issue,CAPTURE,"retrospective_emulation",7,1,jan,apr)
    assert state=="supported"and p.month==feb
    assert p.matched_bp==-25
    assert select_covariate(m,issue,CAPTURE,"capture_only",None,None,jan,apr)==("rate_clock_unavailable",None)
    del m[feb]
    assert select_covariate(m,issue,CAPTURE,"retrospective_emulation",7,1,jan,apr)==("rate_pair_missing",None)


def test_match_staleness_and_invalid_match_day():
    feb=date(2024,2,1)
    apr=date(2024,4,1)
    issue=datetime(2024,4,1,tzinfo=UTC)
    snap=_snap(feb,date(2024,2,29),matched_day=date(2024,2,1))
    assert select_covariate({feb:snap},issue,CAPTURE,"retrospective_emulation",7,1,feb,apr)==("matched_row_stale_within_month",None)
    snap=_snap(feb,date(2024,2,29),matched_day=date(2024,3,1))
    with pytest.raises(ValueError):
        select_covariate({feb:snap},issue,CAPTURE,"retrospective_emulation",7,1,feb,apr)


def test_reference_baseline_independent_clock_no_future_leak():
    feb,mar=date(2024,2,1),date(2024,3,1)
    months={feb:_snap(feb,date(2024,2,29),100)}
    issue=datetime(2024,3,1,tzinfo=UTC)
    assert baseline_status(months,mar,issue,CAPTURE,"retrospective_emulation",1)=="supported"
    assert baseline_status(months,mar,issue,CAPTURE,"retrospective_emulation",7)=="baseline_clock_unavailable"
    assert baseline_status(months,mar,issue,CAPTURE,"capture_only",None)=="baseline_clock_unavailable"
    with pytest.raises(ValueError):
        baseline_status(months,mar,datetime(2024,3,2,tzinfo=UTC),CAPTURE,"retrospective_emulation",1)


def test_correlation_exact_minimum_sample_and_constant_control():
    xs=list(map(Fraction,range(12)))
    assert _corr_exact(xs,[2*x+1 for x in xs])==1
    assert _corr_exact(xs,[-2*x+1 for x in xs])==-1
    assert _corr_exact(xs[:11],xs[:11])is None
    assert _corr_exact(xs,[Fraction(1)]*12)is None
    with pytest.raises(ValueError):
        _corr_exact(xs,xs[:11])


def test_target_missing_independent_of_inputs():
    jan,feb,mar=(date(2024,i,1)for i in(1,2,3))
    m={jan:_snap(jan,date(2024,1,31)),feb:_snap(feb,date(2024,2,29))}
    out=relationship(m,CAPTURE,"retrospective_emulation",7,1,mar,mar)
    assert out["both_inputs_supported"]==1
    assert out["target_missing"]==1
    assert out["descriptive_triplets"]==0
    assert out["correlation_direct_vs_reference_change_common_support"]is None



def test_identical_label_support_selection_does_not_change_clock_or_covariate():
    jan,feb,mar,apr=(date(2024,i,1)for i in(1,2,3,4))
    m={jan:_snap(jan,date(2024,1,31)),feb:_snap(feb,date(2024,2,29)),
       mar:_snap(mar,date(2024,3,28)),apr:_snap(apr,date(2024,4,30))}
    observed=set()
    original=relationship(m,CAPTURE,"retrospective_emulation",7,1,mar,apr,support_sink=observed)
    assert original["descriptive_triplets"]==2 and observed=={mar,apr}
    subset=relationship(m,CAPTURE,"retrospective_emulation",7,1,mar,apr,allowed_labels={apr})
    assert subset["target_months"]==subset["descriptive_triplets"]==1
    assert subset["minimum_rate_source_age_months"]==subset["maximum_rate_source_age_months"]==2
    empty=relationship(m,CAPTURE,"retrospective_emulation",7,1,mar,apr,allowed_labels=set())
    assert empty["descriptive_triplets"]==0 and empty["correlation_direct_vs_reference_change_common_support"] is None

def test_strict_capture_waits_for_both_sources_and_completed_month():
    from quantai.data.bis_policy_rate import CAPTURE as BIS_CAPTURE

    nov,dec=date(2026,11,1),date(2026,12,1)
    m={nov:_snap(nov,date(2026,11,30)),dec:_snap(dec,date(2026,12,24))}
    # ECB was retrieved first. The pair is not available until the later BIS retrieval.
    assert select_covariate(m,CAPTURE,CAPTURE,"capture_only",None,None,nov,dec)==("rate_clock_unavailable",None)
    state,match=select_covariate(m,BIS_CAPTURE,CAPTURE,"capture_only",None,None,nov,nov)
    assert state=="supported" and match.month==nov
