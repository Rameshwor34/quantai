"""In-memory protocol adversarial tests, no network or actual broker."""
from __future__ import annotations

import copy
import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.paper_transport_sandbox.model import parse_plan
from quantai.paper_transport_sandbox.replay import load_inputs, receipt_bytes, replay, study, verify_receipt
from quantai.paper_transport_sandbox.simulator import Sandbox
from quantai.quote_stream.model import sha

ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"scripts"/"fixtures"
PLAN="b24c49e6f3b73dfc65656434ad3d8bd8aee0ba2e9a5d828d8d0e38a73dc1de2a"
EXPORT="fa099f5a1af8f07ed448a0d08a26df263c4c6a9e29bce9bdef70e94378bd9ffb"
SIGNALS="67d0f3611546989efbcccf0e88a17e2b2b804811c7dbab556516b311c3dc587d"
QUOTES="3e2bb6c35e329a383250dfce9f9fdbb9837c50a1514eecd468570f0a6bd14cd0"
PAPER="3b1488eab6af438db86dcca0977d002b7fa918bcd77e67cdfb22e2360be4809a"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(FIX/"paper_transport_sandbox_plan.json",PLAN,FIX/"paper_neutral_export.json",EXPORT,
                       FIX/"multi_paper_signals.json",SIGNALS,FIX/"multi_paper_quotes.json",QUOTES,PAPER)


def frame(seq,stamp,kind,**payload):
    return {"wire_sequence":seq,"delivery_at":"2026-01-01T09:00:"+stamp+"Z","kind":kind,**payload}


def ref(export,seq):
    row=next(r for r in export["rows"] if r["sequence"]==seq)
    return {"source_sequence":seq,"source_sha256":sha(row)}


def test_full_source_and_checkpoint_exact(inputs):
    r=study(*inputs)
    assert r["wire_prefix_unchanged"] and r["resumed_equals_uninterrupted"]
    assert r["complete_source_ledger_matches_neutral"]
    assert not r["external_transport_implemented"] and not r["actual_execution_implemented"]
    p,f=r["checkpoint"],r["final"]
    assert (p["wire_frames"],p["source_rows_known"],p["ambiguous_command_count"])==(36,19,1)
    assert p["full_ledger"] is None and p["known_prefix_ledger"]["cash_cents"]==2974
    assert (f["wire_frames"],f["source_rows_known"],f["ambiguous_command_count"])==(44,24,0)
    assert f["full_ledger"]["cash_cents"]==3467 and f["full_ledger"]["fees_cents"]==18
    assert f["full_ledger"]["holdings_lots"]=={"ALPHA":2,"BETA":1}


def test_retry_conflict_no_new_intent(inputs):
    t=replay(inputs[1],inputs[0]["frames"][:6])
    assert t.trace[4]["outcome"]=="idempotent_command_retry"
    assert t.trace[5]["outcome"]=="conflicting_command_id_refused"
    assert t.trace[3]["outcome"]=="cancel_without_known_open_order_refused"
    assert t.trace[4]["state_sha256"]==t.trace[5]["state_sha256"]
    assert t.summary()["recorded_intent_count"]==1
    assert t.summary()["ambiguous_command_count"]==1


def test_future_source_refused_and_out_of_order_recovered(inputs):
    t=replay(inputs[1],inputs[0]["frames"][:11])
    assert t.trace[6]["outcome"]=="source_not_yet_observable"
    assert t.trace[8]["outcome"]=="out_of_order_source_refused_recovery_required"
    assert t.trace[9]["outcome"]=="contiguous_recovery_applied"
    assert t.trace[10]["outcome"]=="idempotent_source_redelivery"
    assert t.trace[9]["state_sha256"]==t.trace[10]["state_sha256"]
    assert t.summary()["source_rows_known"]==4


def test_atomic_bad_recovery_batch(inputs):
    export=inputs[1]
    t=replay(export,inputs[0]["frames"][:8])
    before=t.state_digest()
    bad=ref(export,3)
    bad["source_sha256"]="0"*64
    result=t.apply(frame(9,"03","recover",references=[ref(export,2),bad]))
    assert result["outcome"]=="source_digest_mismatch"
    assert t.state_digest()==before and len(t.received)==1


def test_noncontiguous_recovery_refusal(inputs):
    t=replay(inputs[1],inputs[0]["frames"][:38])
    assert t.trace[-1]["outcome"]=="noncontiguous_recovery_refused"
    assert t.summary()["source_rows_known"]==20


def test_cancel_timeout_only_explicit_terminal_resolves(inputs):
    t=replay(inputs[1],inputs[0]["frames"][:36])
    assert t.commands["cancel-sell-a"]["state"]=="timeout_ambiguous"
    assert t.trace[34]["outcome"]=="idempotent_command_retry"
    for f in inputs[0]["frames"][36:40]:
        t.apply(f)
    assert t.commands["cancel-sell-a"]["state"]=="terminal_observed_cause_unknown"
    assert t.summary()["ambiguous_command_count"]==0


def test_cancel_after_known_filled_order_refused(inputs):
    t=replay(inputs[1],inputs[0]["frames"][:22])
    out=t.apply(frame(23,"10.1","command",command={"action":"cancel","command_id":"later-cancel","order_id":"buy-a"}))
    assert out["outcome"]=="cancel_without_known_open_order_refused"


def test_source_submit_lacks_intent_or_differs(inputs):
    export=inputs[1]
    t=Sandbox(export)
    out=t.apply(frame(1,"02","deliver",reference=ref(export,1)))
    assert out["outcome"]=="source_without_known_submit_intent_refused"
    cmd=copy.deepcopy(inputs[0]["frames"][0]["command"])
    cmd["lots"]=5
    t.apply(frame(2,"02","command",command=cmd))
    out=t.apply(frame(3,"02","deliver",reference=ref(export,1)))
    assert out["outcome"]=="source_submit_intent_mismatch_refused"
    assert t.summary()["source_rows_known"]==0


def test_late_intent_cannot_cause_earlier_source_submit(inputs):
    t=Sandbox(inputs[1])
    cmd=inputs[0]["frames"][0]["command"]
    t.apply(frame(1,"03","command",command=cmd))
    assert t.apply(frame(2,"03","deliver",reference=ref(inputs[1],1)))["outcome"]=="source_submit_intent_mismatch_refused"


def test_wire_order_and_non_synthetic_mode_rejected(inputs):
    bad=copy.deepcopy(inputs[0])
    bad["frames"][1]["wire_sequence"]=1
    with pytest.raises(ValueError):
        parse_plan(bad)
    bad=copy.deepcopy(inputs[0])
    bad["mode"]="live"
    with pytest.raises(ValueError):
        parse_plan(bad)
    bad=copy.deepcopy(inputs[0])
    bad["frames"][0]["command"]["endpoint"]="not-permitted"
    with pytest.raises(ValueError):
        parse_plan(bad)


def test_explicit_source_pins_and_immutable_export(inputs):
    before=sha(inputs[1])
    study(*inputs)
    assert sha(inputs[1])==before
    with pytest.raises(ValueError):
        study(*inputs[:-1],"0"*64)
    with pytest.raises(ValueError):
        study(*inputs[:-2],"0"*64,inputs[-1])


def test_restart_and_mismatching_wire_clock(inputs):
    t=replay(inputs[1],inputs[0]["frames"][:2])
    before=t.state_digest()
    bad=copy.deepcopy(inputs[0]["frames"][2])
    bad["delivery_at"]="2026-01-01T09:00:01Z"
    with pytest.raises(ValueError):
        t.apply(bad)
    assert t.state_digest()==before and t.wire_sequence==2


def test_receipt_exact_and_no_raw_ids(inputs,tmp_path):
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    assert b'"command_id"' not in raw and b'"order_id"' not in raw and b'"event_id"' not in raw
    p=tmp_path/"receipt.json"
    p.write_bytes(raw)
    assert verify_receipt(p,hashlib.sha256(raw).hexdigest(),*inputs)["resumed_equals_uninterrupted"]
    p.write_bytes(raw+b" ")
    with pytest.raises(ValueError):
        verify_receipt(p,hashlib.sha256(raw+b" ").hexdigest(),*inputs)


def test_cli_no_overwrite(tmp_path):
    p=tmp_path/"receipt.json"
    p.write_bytes(b"retain")
    cmd=[sys.executable,"-I","-B",str(ROOT/"scripts"/"audit_paper_transport.py"),"run",
         "--plan",str(FIX/"paper_transport_sandbox_plan.json"),"--expected-plan-sha256",PLAN,
         "--export",str(FIX/"paper_neutral_export.json"),"--expected-export-sha256",EXPORT,
         "--signals",str(FIX/"multi_paper_signals.json"),"--expected-signals-sha256",SIGNALS,
         "--quotes",str(FIX/"multi_paper_quotes.json"),"--expected-quotes-sha256",QUOTES,
         "--expected-paper-receipt-sha256",PAPER,"--out",str(p)]
    result=subprocess.run(cmd,capture_output=True,check=False,timeout=30)
    assert result.returncode==1 and p.read_bytes()==b"retain"
