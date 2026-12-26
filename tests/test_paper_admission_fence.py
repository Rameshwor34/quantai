"""Generated crash/restart identity scope and evidence-boundary adversarial tests."""
from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path

import pytest

from quantai.paper_admission_fence.model import parse_fixture
from quantai.paper_admission_fence.registry import Registry
from quantai.paper_admission_fence.replay import load_inputs, receipt_bytes, run_registry, study, verify
from quantai.quote_stream.model import canonical, sha

F=Path(__file__).resolve().parents[1]/"scripts"/"fixtures"
P="c599fe714f50db6bd2b12af425a291bbdf3217856354b572a8a6c2f0b974d5b7"
C="a334529fa4bbb99bd25aaffe44f6cff5c76fb522d79a16ce7f0df1c81c4aca6a"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(F/"paper_admission_fence.json",P,F/"paper_evidence_chain_plan.json",C,F)


def test_epoch_fence_and_ambiguous_checkpoint(inputs):
    full,prefix,doc=run_registry(inputs[0])
    assert prefix.summary()["reported_state_counts"]=={"timeout_unknown":1}
    assert full.trace[6]["outcome"]=="writer_epoch_advanced_old_writer_fenced"
    assert full.trace[7]["outcome"]=="stale_writer_refused"
    assert full.trace[8]["outcome"]=="idempotent_existing_identity_no_new_reservation"
    assert full.trace[9]["outcome"]=="alternate_client_for_existing_logical_intent_refused"
    assert inputs[0]["events"][6]["previous_checkpoint_sha256"]==sha(doc)


def test_delayed_ack_and_terminal_do_not_erase_identity(inputs):
    full,_,_=run_registry(inputs[0])
    assert full.trace[11]["outcome"]=="delayed_source_evidence_admitted_without_writer_authority"
    assert full.trace[13]["gates"]["no_unknown_pending_or_open_identity"] is False
    assert full.trace[17]["outcome"]=="local_identity_review_conditions_met_only"
    assert full.trace[18]["gates"]["client_identifier_never_reserved"] is False
    assert full.summary()["immutable_reserved_client_count"]==2


def test_mismatched_epoch_checkpoint_never_advances(inputs):
    full,_,_=run_registry(inputs[0])
    assert full.trace[21]["outcome"]=="takeover_refused_checkpoint_or_epoch"
    assert full.summary()["writer_epoch"]==2


def test_late_conflicts_and_unmatched_identity_block(inputs):
    full,_,_=run_registry(inputs[0])
    assert full.summary()["quarantined_identity_count"]==3
    assert full.trace[28]["gates"]["no_conflicting_identity"] is False
    assert full.trace[-1]["gates"]["complete_fresh_current_epoch_coverage"] is False
    assert full.trace[-1]["gates"]["no_conflicting_identity"] is False


def test_exact_older_ack_redelivery_after_terminal_is_idempotent(inputs):
    events=inputs[0]["events"]
    r=Registry(5)
    for e in events[:16]:
        r.apply(e)
    duplicate=deepcopy(events[11])
    duplicate["ordinal"]=17
    duplicate["observed_at"]="2026-01-04T09:00:15Z"
    assert r.apply(duplicate)["outcome"]=="idempotent_source_redelivery"
    assert r.rows["client-a"]["reported_state"]=="terminal_canceled"
    assert not r.tainted


def test_missing_source_version_quarantines_without_inventing_history(inputs):
    r=Registry(5)
    for e in inputs[0]["events"][:11]:
        r.apply(e)
    gap=deepcopy(inputs[0]["events"][11])
    gap["source_version"]=2
    assert r.apply(gap)["outcome"]=="source_version_payload_or_terminal_conflict_quarantined"
    assert r.rows["client-a"]["reported_state"]=="timeout_unknown"
    assert r.rows["client-a"]["source_version"]==0


def test_partial_coverage_cannot_establish_registry_clearance(inputs):
    r=Registry(5)
    for e in inputs[0]["events"][:16]:
        r.apply(e)
    e=deepcopy(inputs[0]["events"][16])
    e["complete_registry_scope"]=False
    assert r.apply(e)["outcome"]=="incomplete_or_stale_coverage_withheld"
    assert r.apply(inputs[0]["events"][17])["gates"]["complete_fresh_current_epoch_coverage"] is False


def test_checkpoint_identity_removed_cannot_authenticate_takeover(inputs):
    _,_,doc=run_registry(inputs[0])
    doc["rows"].clear()
    restored=Registry.reconstruct(doc,5)
    assert restored.apply(inputs[0]["events"][6])["outcome"]=="takeover_refused_checkpoint_or_epoch"


def test_source_clock_and_fixture_pin_refusal(inputs):
    data=deepcopy(inputs[0])
    data["events"][11]["source_at"]="2026-01-04T09:01:00Z"
    with pytest.raises(ValueError,match="future source"):
        parse_fixture(data)
    with pytest.raises(ValueError,match="registry source"):
        study(inputs[0],"0"*64,inputs[2])


def test_independently_verified_historical_receipt_not_current(inputs):
    result=study(*inputs)
    assert result["independent_checkpoint_continuation_matches"]
    assert result["scope_wide_submission_review_withheld"]
    assert result["current_chain_label"]=="revision_requires_review_no_current_reconciliation"
    assert [r["ordinal"] for r in result["reviews"] if r["local_review_status"]=="local_identity_review_conditions_met_only"]==[3,18,26]
    assert all(r["new_submission_authorized"] is False for r in result["reviews"])
    data=deepcopy(inputs[0])
    data["historical_chain_receipt_sha256"]="0"*64
    newpin=hashlib.sha256(canonical(data)+b"\n").hexdigest()
    with pytest.raises(ValueError,match="historical chain differs"):
        study(data,newpin,inputs[2])


def test_local_prefix_does_not_depend_on_future_suffix(inputs):
    full,prefix,_=run_registry(inputs[0])
    data=deepcopy(inputs[0])
    data["events"][-1]["payload_sha256"]="b"*64
    revised,pre,_=run_registry(data)
    assert pre.trace==prefix.trace
    assert revised.trace[:-1]==full.trace[:-1]


def test_exact_redacted_receipt_and_tamper(inputs,tmp_path):
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    assert b"client-a" not in raw and b"intent-a" not in raw
    f=tmp_path/"receipt.json"
    f.write_bytes(raw)
    expected=hashlib.sha256(raw).hexdigest()
    assert verify(f,expected,*inputs)["actual_order_authorized"] is False
    f.write_bytes(raw.replace(b"scope_wide_submission_review_withheld",b"scope_wide_submission_allowed"))
    with pytest.raises(ValueError,match="replay differs"):
        verify(f,hashlib.sha256(f.read_bytes()).hexdigest(),*inputs)
