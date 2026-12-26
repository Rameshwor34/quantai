"""Generated venue-session/TIF and delayed terminal hand/adversarial evidence tests."""
from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path

import pytest

from quantai.paper_session_tif_evidence.model import parse_fixture
from quantai.paper_session_tif_evidence.replay import load_inputs, receipt_bytes, verify
from quantai.paper_session_tif_evidence.review import Review, study
from quantai.quote_stream.model import canonical

F=Path(__file__).resolve().parents[1]/"scripts"/"fixtures"
P="5b458433338222113a1776fae9c8b188f06abbcea45b90c2b35b493ede990f0f"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(F/"paper_session_tif_evidence.json",P)


def variant(d):
    return study(d,hashlib.sha256(canonical(d)+b"\n").hexdigest())


def order(w,tif):
    return next(r for r in w["orders"] if r["tif"]==tif)


def test_overnight_day_does_not_expire_at_midnight(inputs):
    early=study(*inputs)["windows"][0]
    day=order(early,"DAY")
    assert day["supplied_filled_units"]==2 and day["outstanding_or_unknown_units"]==3
    assert day["venue_open_at_review"] is True
    assert day["conditional_observed_order_state"]=="active"


def test_day_expiry_requires_explicit_observation(inputs):
    windows=study(*inputs)["windows"]
    pending=order(windows[6],"DAY")
    closed=order(windows[7],"DAY")
    assert pending["review_state"]=="deadline_passed_terminal_observation_unknown"
    assert pending["explicit_terminal_residual_units"]==0
    assert pending["conditional_observed_order_state"] is None
    assert closed["explicit_terminal_residual_units"]==3 and closed["outstanding_or_unknown_units"]==0


def test_ioc_partial_then_explicit_terminal(inputs):
    windows=study(*inputs)["windows"]
    pending=order(windows[1],"IOC")
    closed=order(windows[3],"IOC")
    assert pending["supplied_filled_units"]==2
    assert pending["review_state"]=="deadline_passed_terminal_observation_unknown"
    assert closed["explicit_terminal_residual_units"]==2
    assert closed["supplied_filled_units"]==2


def test_fok_full_none_and_bad_partial(inputs):
    final=study(*inputs)["windows"][-1]
    fok=[r for r in final["orders"] if r["tif"]=="FOK"]
    assert sorted((r["supplied_filled_units"],r["explicit_terminal_residual_units"],r["outstanding_or_unknown_units"])
                  for r in fok)==[(0,0,3),(0,3,0),(3,0,0)]
    assert final["outcome_counts"]["partial_fok_claim_unknown"]==1


def test_gtc_persists_across_closed_and_next_session(inputs):
    windows=study(*inputs)["windows"]
    closed_session=order(windows[6],"GTC")
    reopened=order(windows[8],"GTC")
    assert closed_session["review_state"]=="outside_declared_open_session_no_expiry_inferred"
    assert closed_session["outstanding_or_unknown_units"]==3
    assert reopened["supplied_filled_units"]==1
    assert order(windows[-1],"GTC")["explicit_terminal_residual_units"]==2


def test_early_day_expiry_quarantined(inputs):
    d=deepcopy(inputs[0])
    d["events"][18]["source_at"]="2026-01-12T00:04:59Z"
    r=variant(d)["windows"][7]
    assert r["outcome_counts"]["day_expiry_before_session_deadline_unknown"]==1
    assert order(r,"DAY")["conditional_observed_order_state"] is None


def test_fill_at_exact_deadline_refused(inputs):
    r=Review(inputs[0]["sessions"])
    for e in inputs[0]["events"][:7]:
        r.apply(e)
    fill=deepcopy(inputs[0]["events"][7])
    fill["source_at"]=fill["observed_at"]="2026-01-12T00:02:13Z"
    assert r.apply(fill)=="fill_outside_known_active_session_deadline_or_residual_unknown"
    assert r.orders["ioc-order"]["filled"]==0


def test_closed_session_fill_not_admitted_even_gtc(inputs):
    r=Review(inputs[0]["sessions"])
    for e in inputs[0]["events"][:19]:
        r.apply(e)
    fill=deepcopy(inputs[0]["events"][19])
    fill["source_at"]=fill["observed_at"]="2026-01-12T00:10:00Z"
    assert r.apply(fill)=="fill_outside_known_active_session_deadline_or_residual_unknown"
    assert r.orders["gtc-order"]["filled"]==0


def test_immediate_ack_requires_explicit_deadline(inputs):
    d=deepcopy(inputs[0])
    d["events"][6]["immediate_deadline_at"]=None
    r=variant(d)["windows"][1]
    assert r["outcome_counts"]["missing_explicit_immediate_deadline_unknown"]==1
    assert order(r,"IOC")["conditional_observed_order_state"] is None


def test_duplicate_terminal_and_conflicting_redelivery(inputs):
    final=study(*inputs)["windows"][-1]
    assert final["outcome_counts"]["idempotent_event_redelivery"]==1
    d=deepcopy(inputs[0])
    d["events"][-1]["residual_units"]=2
    final=variant(d)["windows"][-1]
    assert final["outcome_counts"]["conflicting_event_identity_unknown"]==1
    assert order(final,"DAY")["conditional_observed_order_state"] is None


def test_future_source_and_session_overlap_rejected(inputs):
    d=deepcopy(inputs[0])
    d["events"][0]["source_at"]="2026-01-11T23:59:00Z"
    with pytest.raises(ValueError,match="clock invalid"):
        parse_fixture(d)
    d=deepcopy(inputs[0])
    d["sessions"][1]["open_at"]="2026-01-12T00:04:00Z"
    with pytest.raises(ValueError,match="nonoverlapping"):
        parse_fixture(d)


def test_exact_receipt_prefix_and_no_execution(inputs,tmp_path):
    r=study(*inputs)
    assert r["independent_prefix_replay_verified"]
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    f=tmp_path/"receipt.json"
    f.write_bytes(raw)
    pin=hashlib.sha256(raw).hexdigest()
    assert verify(f,pin,*inputs)["actual_order_or_fill_generated"] is False
    f.write_bytes(raw.replace(b"deadline_passed_terminal_observation_unknown",b"automatically_cancelled"))
    with pytest.raises(ValueError,match="exact session recomputation"):
        verify(f,hashlib.sha256(f.read_bytes()).hexdigest(),*inputs)
