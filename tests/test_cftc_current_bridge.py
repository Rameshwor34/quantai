from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import pytest

from quantai.data import cftc_current_bridge as m
from quantai.data import cftc_position_source as base


def row(d, code="133741", oi=100):
    return base.Row(d,code,"FIXTURE",("CME","00","133"),"(CONTRACTS)",oi,{},(0,0,0,0),0)


def raw(day):
    r=["0"]*87
    r[:8]=["FIXTURE",day.strftime("%y%m%d"),day.isoformat(),"133741","CME ","00","133 ","100"]
    for _,i,k in base.SPECS[1].categories:
        r[i],r[i+1],r[k]="10","10","5"
    r[20:24]=["60","60","40","40"]
    r[24]="0"
    r[-6:]=["(CONTRACTS)","133741","CME ","133 ","X","FutOnly"]
    return r


@pytest.mark.parametrize("year", [2025,2026])
def test_exact_axis(year):
    assert len(m.axis(year))==52
    assert all(d.year==year for d in m.axis(year))


@pytest.mark.parametrize("d",[date(2025,11,10),date(2026,12,14),date(2026,12,16),date(2026,12,21)])
def test_actual_non_tuesday_preserved(d):
    assert m.parse_current_row(raw(d),d.year,frozenset(m.axis(d.year))).day==d


@pytest.mark.parametrize("d",[date(2025,11,11),date(2026,12,15),date(2026,12,22),date(2026,12,23)])
def test_unregistered_does_not_create_missing_label(d):
    with pytest.raises(ValueError):
        m.parse_current_row(raw(d),d.year,frozenset(m.axis(d.year)))


def test_wrong_scope_and_identity():
    d=date(2026,12,21)
    r=raw(d)
    r[-1]="Combined"
    with pytest.raises(ValueError):
        m.parse_current_row(r,d.year,frozenset(m.axis(d.year)))
    r=raw(d)
    r[-4]="OTHER"
    with pytest.raises(ValueError):
        m.parse_current_row(r,d.year,frozenset(m.axis(d.year)))


def test_capture_boundary_no_before_data():
    t=datetime(2026,12,26,6,0,tzinfo=UTC)
    rows=[row(d) for d in m.axis(2026)]
    assert m.view_status(rows,t,t-timedelta(microseconds=1))=={"status":"capture_not_observed_yet"}
    s=m.view_status(rows,t,t)
    assert s["status"]=="captured_snapshot_available"
    assert s["latest_schedule_expected_label_status"]=="expected_label_observed"
    assert s["due_schedule_labels_present"]==5
    assert not s["source_lateness_verified"]


def test_next_release_refresh_not_late():
    t=datetime(2026,12,26,6,0,tzinfo=UTC)
    rows=[row(d) for d in m.axis(2026)]
    future=datetime(2026,12,30,20,30,tzinfo=UTC)
    assert m.view_status(rows,t,future-timedelta(microseconds=1))["status"]=="captured_snapshot_available"
    s=m.view_status(rows,t,future)
    assert s["status"]=="captured_snapshot_refresh_required"
    assert s["newer_release_due_since_capture"] and not s["source_lateness_verified"]


def test_missing_expected_label_and_future_data():
    t=datetime(2026,12,26,6,0,tzinfo=UTC)
    rows=[row(d) for d in m.axis(2026) if d.day!=21 or d.month!=12]
    s=m.view_status(rows,t,t)
    assert s["latest_schedule_expected_label_status"]=="expected_label_not_observed"
    assert not s["source_lateness_verified"]
    with pytest.raises(ValueError):
        m.view_status(rows+[row(date(2026,12,28))],t,t)


@pytest.mark.parametrize("value",["2026-12-26T06:00:00","2026-12-26T07:00:00+01:00","2026-12-26"])
def test_clock_utc_required(value):
    with pytest.raises(ValueError):
        m.utc(value)


def test_intervals_separate_and_no_bridge():
    labels=tuple(date(2026,12,d) for d in (1,8,14,16,21))
    rows=[row(d) for d in labels]
    out=m.compare_intervals(rows,labels)
    assert out["pre_transition|7d"]["compared_exact_adjacent_source_label"]==1
    assert out["transition|6d"]["compared_exact_adjacent_source_label"]==1
    assert out["semiweekly|2d"]["compared_exact_adjacent_source_label"]==1
    assert out["semiweekly|5d"]["published_oi_change_mismatch"]==0
    out=m.compare_intervals([rows[0],*rows[2:]],labels)
    assert out["transition|13d"]["missing_source_label_between"]==1


def test_interval_quarantine_and_mismatch():
    labels=tuple(date(2026,12,d) for d in (14,16,21))
    rows=[row(d) for d in labels]
    rows[1]=replace(rows[1],provider_change=1)
    rows[2]=replace(rows[2],errors=(1,0,0,0))
    out=m.compare_intervals(rows,labels)
    assert out["semiweekly|2d"]["published_oi_change_mismatch"]==1
    assert out["semiweekly|5d"]["noncomparable_or_unreconciled"]==1


def test_summary_latest_selected_absent_and_quarantined():
    dates=m.axis(2026)
    rows=[row(d,c) for d in dates for c in m.CODES if d!=dates[-1] or c!="099741"]
    rows[-1]=replace(rows[-1],errors=(1,0,0,0))
    s=m.year_summary(rows,2026)
    assert s["selected_codes"]["099741"]["latest_label_status"]=="absent"
    assert s["selected_codes"]["13874A"]["latest_label_status"]=="quarantined"
    assert s["all_four_common_reconciled_labels"]==51


def test_missing_original_inputs(tmp_path):
    with pytest.raises((ValueError,OSError)):
        m.receipt_bytes(tmp_path,tmp_path)
