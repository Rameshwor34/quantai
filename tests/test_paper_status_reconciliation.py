"""Generated adversarial multi-venue uncertainty and independent ledger tests."""
from __future__ import annotations

import copy
import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.paper_status_reconciliation.ledger import audit_prefix
from quantai.paper_status_reconciliation.model import load_fixture, parse_fixture
from quantai.paper_status_reconciliation.replay import Venue, receipt_bytes, study, verify_receipt

ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"scripts"/"fixtures"/"paper_status_reconciliation.json"
PIN="ccebd993a57efeb10abb858cc1d1b6962f3761c3726120269cf580e6b8d1fa91"


@pytest.fixture(scope="module")
def data():
    return load_fixture(FIX,PIN)


@pytest.fixture(scope="module")
def result(data):
    return study(data)


def test_gap_cancel_not_confirmed(result):
    r=result["full"]["failover_reviews"][0]
    assert r["source_status"]=="unknown_or_unconfirmed"
    assert r["confirmed_terminal_kind"] is None and r["confirmed_requested_residual_lots"] is None
    assert not r["conditions"]["source_fresh_complete"]


def test_contiguous_recovery_then_manual_review_only(result):
    r=result["full"]["failover_reviews"][1]
    assert r["source_status"]=="confirmed_terminal" and r["confirmed_terminal_kind"]=="cancel"
    assert r["confirmed_requested_residual_lots"]==2
    assert r["decision"]=="eligible_for_manual_review_only"
    assert not r["actual_reroute_authorized"] and not r["actual_order_performed"]


def test_cross_venue_logical_intent_collision_even_rejected(result):
    r=result["full"]["failover_reviews"][2]
    assert r["confirmed_terminal_kind"]=="cancel"
    assert r["unmet_conditions"]==["logical_intent_unique_across_venues"]
    assert r["decision"]=="hold_unknown_or_unmet_review_conditions"


def test_stale_watermark_reverts_to_unknown(result):
    r=result["full"]["failover_reviews"][3]
    assert not r["conditions"]["source_fresh_complete"] and not r["conditions"]["target_fresh_complete"]
    assert r["confirmed_terminal_kind"] is None


def test_contradiction_isolated_not_cross_netting(result):
    p,s=result["full"]["venue_summaries"].values()
    assert p["contradiction_quarantine"] and p["ledger_at_fresh_watermark"] is None
    assert not s["contradiction_quarantine"] and s["fresh_complete_watermark"]
    assert p["known_prefix_ledger"]["cash_cents"]==798
    assert s["ledger_at_fresh_watermark"]["cash_cents"]==898
    assert p["known_prefix_ledger"]["holdings_lots"]==s["known_prefix_ledger"]["holdings_lots"]=={"A":2}
    assert p["independent_event_and_ledger_audit"] and s["independent_event_and_ledger_audit"]
    assert all(r["confirmed_terminal_kind"] is None for r in result["full"]["failover_reviews"][-2:])


def test_exact_duplicate_future_and_reordered_counts(result):
    p=result["full"]["venue_summaries"]["generated-primary"]["outcome_counts"]
    assert p["idempotent_source_redelivery"]==1
    assert p["future_source_claim_refused"]==1
    assert p["noncontiguous_source_refused"]==1
    assert p["conflicting_source_claim_quarantine"]==1
    assert p["venue_contradiction_quarantine"]==1
    assert result["exact_prefix_invariant"]


def test_late_receipt_contradicts_watermark(data):
    v=Venue(data["venues"][0])
    v.apply(data["frames"][0])
    v.apply(data["frames"][1])
    wm={"kind":"watermark","venue":"generated-primary","epoch":"epoch-1","through_sequence":2,
        "source_at":"2026-01-01T09:00:03Z","observed_at":"2026-01-01T09:00:03Z"}
    assert v.apply(wm)=="watermark_observed"
    f=copy.deepcopy(data["frames"][2])
    f["observed_at"]="2026-01-01T09:00:04Z"
    assert v.apply(f)=="source_claim_contradicts_watermark_quarantine"
    assert v.tainted and len(v.known)==2


def test_epoch_mismatch_cannot_shift_sequence_namespace(data):
    v=Venue(data["venues"][0])
    f=copy.deepcopy(data["frames"][0])
    f["epoch"]="different-epoch"
    assert v.apply(f)=="epoch_mismatch_quarantine"
    assert v.tainted and not v.known


def test_atomic_invalid_recovery_batch(data):
    v=Venue(data["venues"][0])
    for f in data["frames"][:3]:
        v.apply(f)
    batch=copy.deepcopy(data["frames"][9])
    batch["events"][1]["kind"]="reject"
    # cancel/reject share explicit reason structure but rejection after ack is contradictory.
    assert v.apply(batch)=="lifecycle_or_ledger_contradiction_quarantine"
    assert len(v.known)==3 and v.ledger["filled_lots"]==1


def test_independent_ledger_dedup_audit(data):
    v=Venue(data["venues"][0])
    for f in data["frames"][:3]:
        v.apply(f)
    ledger=copy.deepcopy(v.ledger)
    ledger["cash_cents"]+=1
    with pytest.raises(ArithmeticError):
        audit_prefix(v.config,v.known,ledger)
    with pytest.raises(ArithmeticError):
        audit_prefix(v.config,v.known+[v.known[-1]],v.ledger)


def test_wrong_mode_fields_or_wire_sequence_rejected(data):
    a=copy.deepcopy(data)
    a["mode"]="live"
    with pytest.raises(ValueError):
        parse_fixture(a)
    a=copy.deepcopy(data)
    a["frames"][1]["wire_sequence"]=1
    with pytest.raises(ValueError):
        parse_fixture(a)
    a=copy.deepcopy(data)
    a["venues"][0]["endpoint"]="not-permitted"
    with pytest.raises(ValueError):
        parse_fixture(a)


def test_pin_receipt_repeat_no_raw_order_id(data,tmp_path):
    with pytest.raises(ValueError):
        load_fixture(FIX,"0"*64)
    raw=receipt_bytes(data)
    assert raw==receipt_bytes(data)
    for field in (b'"event_id"',b'"order_id"',b'"intent_id"'):
        assert field not in raw
    p=tmp_path/"receipt.json"
    p.write_bytes(raw)
    assert verify_receipt(p,hashlib.sha256(raw).hexdigest(),data)["exact_prefix_invariant"]
    p.write_bytes(raw+b" ")
    with pytest.raises(ValueError):
        verify_receipt(p,hashlib.sha256(raw+b" ").hexdigest(),data)


def test_cli_no_overwrite(tmp_path):
    p=tmp_path/"receipt.json"
    p.write_bytes(b"retain")
    cmd=[sys.executable,"-I","-B",str(ROOT/"scripts"/"audit_paper_status_reconciliation.py"),"run",
         "--fixture",str(FIX),"--expected-fixture-sha256",PIN,"--out",str(p)]
    result=subprocess.run(cmd,capture_output=True,check=False,timeout=30)
    assert result.returncode==1 and p.read_bytes()==b"retain"
