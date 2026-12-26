"""Generated cancel/replace race, lineage quantity and prior clock controls."""
from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path

import pytest

from quantai.paper_replace_lineage.model import parse_fixture
from quantai.paper_replace_lineage.replay import load_inputs, receipt_bytes, verify
from quantai.paper_replace_lineage.review import Review, study
from quantai.quote_stream.model import canonical

F=Path(__file__).resolve().parents[1]/"scripts"/"fixtures"
P="62e79afeb144fb87406564532077c5709bcc8e5c7eb390f4664d2853bc5bcebe"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(F/"paper_replace_lineage.json",P)


def variant(d):
    return study(d,hashlib.sha256(canonical(d)+b"\n").hexdigest())


def test_pending_replace_old_active_and_intervening_fill(inputs):
    first,second,rejected,*_=study(*inputs)["windows"]
    assert first["roots"][0]["active_or_unacknowledged_units"]==7
    assert first["roots"][0]["pending_replace_intent_count"]==1
    assert second["roots"][0]["explicit_filled_units"]==5
    assert second["roots"][0]["stale_pending_replace_intent_count"]==1
    assert second["roots"][0]["active_or_unacknowledged_units"]==5
    assert rejected["roots"][0]["pending_replace_intent_count"]==0
    assert rejected["roots"][0]["active_or_unacknowledged_units"]==5


def test_terminal_awaiting_successor_then_new_priority(inputs):
    terminal,accepted,duplicate,closed=study(*inputs)["windows"][3:7]
    assert terminal["roots"][0]["terminal_awaiting_successor_units"]==5
    assert terminal["roots"][0]["accepted_successor_count"]==0
    assert accepted["roots"][0]["terminal_awaiting_successor_units"]==0
    assert accepted["roots"][0]["active_or_unacknowledged_units"]==5
    assert accepted["roots"][0]["accepted_successor_count"]==1
    assert len(set(accepted["roots"][0]["observed_acceptance_clocks_ns"]))==2
    assert accepted["roots"][0]["priority_inheritance_inferred"] is False
    assert duplicate["outcome_counts"]["idempotent_event_redelivery"]==1
    assert closed["roots"][0]["conditional_lineage_summary"]=={"filled_units":8,"active_units":0,
                                                                "awaiting_successor_units":0,"closed_unfilled_units":2}


def test_premature_successor_quarantines_only_affected_root(inputs):
    conflict=study(*inputs)["windows"][-2]
    assert conflict["tainted_root_count"]==1
    assert conflict["roots"][1]["conditional_lineage_summary"] is None
    assert conflict["roots"][1]["accepted_successor_count"]==0
    assert conflict["roots"][0]["conditional_complete_lineage_known"]
    assert study(*inputs)["windows"][-1]["outcome_counts"]["quarantined_lineage_event_refused"]==1


def test_early_source_ack_even_observed_later_rejected(inputs):
    d=deepcopy(inputs[0])
    d["events"][8]["source_at"]="2026-01-11T09:00:07Z"
    r=variant(d)["windows"][4]["roots"][0]
    assert r["accepted_successor_count"]==0
    assert r["conditional_lineage_summary"] is None


def test_stale_requested_residual_cannot_be_reused(inputs):
    r=Review()
    for e in inputs[0]["events"][:5]:
        r.apply(e)
    # Original 7-unit attempt is still pending, but residual is 5.
    e=deepcopy(inputs[0]["events"][7])
    e.update(ordinal=6,source_at="2026-01-11T09:00:06Z",observed_at="2026-01-11T09:00:06Z")
    r.apply(e)
    ack=deepcopy(inputs[0]["events"][8])
    ack.update(ordinal=7,intent_id="replace-a1",successor_id="next-a1",units=7,
               source_at="2026-01-11T09:00:07Z",observed_at="2026-01-11T09:00:07Z")
    assert r.apply(ack)=="premature_or_stale_successor_ack_unknown"
    assert "next-a1" not in r.orders


def test_rejected_successor_identity_not_reusable(inputs):
    d=deepcopy(inputs[0])
    d["events"][6]["successor_id"]="next-a1"
    r=variant(d)["windows"][3]["roots"][0]
    assert r["conditional_lineage_summary"] is None
    assert r["accepted_successor_count"]==0


def test_multi_generation_quantity_not_double_counted(inputs):
    r=Review()
    for e in inputs[0]["events"][:11]:
        r.apply(e)
    def event(n,id,kind,**kw):
        at=f"2026-01-11T09:00:{n:02d}Z"
        return dict(ordinal=n,id=id,kind=kind,source_at=at,observed_at=at,**kw)
    r.apply(event(12,"rep-next","replace_intent",order_id="next-a2",successor_id="next-a3",units=2))
    r.apply(event(13,"cancel-next","cancel_confirm",order_id="next-a2",residual_units=2))
    r.apply(event(14,"ack-next-a3","successor_ack",intent_id="rep-next",successor_id="next-a3",units=2))
    r.apply(event(15,"fill-next-a3","fill",order_id="next-a3",units=2))
    s=r.summary("complete_generated_scope")["roots"][0]
    assert s["accepted_successor_count"]==2
    assert s["conditional_lineage_summary"]=={"filled_units":10,"active_units":0,"awaiting_successor_units":0,"closed_unfilled_units":0}


def test_wrong_terminal_residual_and_fill_after_terminal(inputs):
    d=deepcopy(inputs[0])
    d["events"][7]["residual_units"]=6
    assert variant(d)["windows"][3]["roots"][0]["conditional_lineage_summary"] is None
    r=Review()
    for e in inputs[0]["events"][:8]:
        r.apply(e)
    fill=deepcopy(inputs[0]["events"][9])
    fill.update(ordinal=9,order_id="root-a",source_at="2026-01-11T09:00:09Z",observed_at="2026-01-11T09:00:09Z")
    assert r.apply(fill)=="fill_without_active_acceptance_or_residual_unknown"


def test_conflicting_redelivery_quarantines_and_no_new_successor(inputs):
    d=deepcopy(inputs[0])
    d["events"][10]["units"]=4
    r=variant(d)["windows"][5]
    assert r["outcome_counts"]["conflicting_event_identity"]==1
    assert r["roots"][0]["accepted_successor_count"]==1
    assert r["roots"][0]["conditional_lineage_summary"] is None


def test_partial_scope_and_future_suffix_invariance(inputs):
    d=deepcopy(inputs[0])
    d["events"][-1]["residual_units"]=5
    a=study(*inputs)["windows"][0]
    assert variant(d)["windows"][0]==a
    assert all(x["conditional_lineage_summary"] is None for x in variant(d)["windows"][-1]["roots"])


def test_strict_clock_and_review_cut_rejected(inputs):
    d=deepcopy(inputs[0])
    d["events"][1]["source_at"]="2026-01-11T09:00:03Z"
    with pytest.raises(ValueError,match="clock invalid"):
        parse_fixture(d)
    d=deepcopy(inputs[0])
    d["reviews"][0]["at"]="2026-01-11T09:00:06Z"
    with pytest.raises(ValueError,match="review cut"):
        parse_fixture(d)


def test_receipt_exact_and_no_order(inputs,tmp_path):
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    assert b"root-a" not in raw and b"next-a2" not in raw
    f=tmp_path/"receipt.json"
    f.write_bytes(raw)
    pin=hashlib.sha256(raw).hexdigest()
    r=verify(f,pin,*inputs)
    assert r["actual_order_or_fill_generated"] is False and r["actual_order_authorized"] is False
    f.write_bytes(raw.replace(b"explicit_filled_units",b"forged_filled_units"))
    with pytest.raises(ValueError,match="exact lineage recomputation"):
        verify(f,hashlib.sha256(f.read_bytes()).hexdigest(),*inputs)
