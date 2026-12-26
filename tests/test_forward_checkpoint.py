"""Independent exact cut, append-only recovery, and aggregate CLI witnesses."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from quantai.forward_checkpoint.core import (
    checkpoint,
    checkpoint_bytes,
    continuation_bytes,
    resume,
    validate_checkpoint,
)
from quantai.forward_checkpoint.local import load_checkpoint, verify_continuation
from quantai.forward_paper.replay import load_pair
from quantai.forward_paper.schedule import schedule
from quantai.quote_stream.model import canonical, sha

ROOT=Path(__file__).resolve().parents[1]
PREFIX_S=ROOT/"scripts/fixtures/forward_checkpoint_signals.json"
PREFIX_Q=ROOT/"scripts/fixtures/forward_checkpoint_quotes.json"
FULL_S=ROOT/"scripts/fixtures/forward_paper_signals.json"
FULL_Q=ROOT/"scripts/fixtures/forward_paper_quotes.json"
PS="63afdccad61c806055ac2ad681c2992f0f9fd334559ebea6d6b25eda3cc50de5"
PQ="1772dd93fd16139e91901e9889e55c993f4ab007f07ce3277262ba3c0b8c7dea"
FS="19ca2f73c6eda9db5d5f46f08ae9d5abd9acab0a875522ad76864a38bc48faf5"
FQ="4632e21af67990d15685f3e82bdaa0d1106e3f462cd76bfbbfdc2ff31daf3fbe"


def stamp(n):
    return f"2026-01-01T09:00:{n:02d}Z"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def prefix():
    return load_pair(PREFIX_S,PS,PREFIX_Q,PQ)


def full():
    return load_pair(FULL_S,FS,FULL_Q,FQ)


def pair(original,quotes,**changes):
    """Independently canonical-pin generated test variants."""
    qpin=digest(canonical(quotes.document())+b"\n")
    s=replace(original,quote_fixture_file_sha256=qpin,quote_fixture_sha256=sha(quotes.document()),**changes)
    spin=digest(canonical(s.document())+b"\n")
    return s,quotes,spin,qpin


def cp_prefix():
    return checkpoint(*prefix(),PS,PQ,stamp(12))


def test_buy_partial_checkpoint_from_full_fixture_is_exact_cut_not_hindsight():
    s,q=full()
    saved=checkpoint(s,q,FS,FQ,stamp(4))
    assert saved["cut_prefix"]["signal_rows"]==3 and saved["cut_prefix"]["quote_rows"]==4
    aggregate=saved["aggregate_at_cut"]
    ledger=aggregate["paper_summary_at_last_engine_event"]
    # buy 2 at 1000 cents plus 4 fee; 3 unfilled lots at limit+fee reserved.
    assert ledger["filled_lots"]==2 and ledger["states"]["partial"]==1
    assert ledger["ending_cash_cents"]==97996 and ledger["reserved_cash_cents"]==3006
    assert ledger["open_unfilled_lots"]==3 and ledger["ending_bid_nav_cents"]==99976
    assert aggregate["last_engine_clock"]==stamp(4) and not ledger["halted"]
    result=resume(saved,digest(checkpoint_bytes(saved)),s,q,FS,FQ)
    assert result["appended_signal_rows"]==result["appended_quote_rows"]==0
    assert result["full_replay_receipt"]==schedule(s,q).receipt


def test_sell_reservation_cut_and_partial_sale_then_actual_halt():
    s,q=full()
    at10=checkpoint(s,q,FS,FQ,stamp(10))
    old=at10["aggregate_at_cut"]["paper_summary_at_last_engine_event"]
    # Sale accepted but not yet filled; existing engine's inventory gate
    # reserves its 3 pending lots, and aggregates report open quantities.
    assert old["filled_lots"]==5 and old["open_unfilled_lots"]==3
    assert old["states"]["open"]==1 and old["ending_cash_cents"]==94990
    saved=cp_prefix()
    marked=saved["aggregate_at_cut"]["paper_summary_at_last_engine_event"]
    assert marked["filled_lots"]==7 and marked["open_unfilled_lots"]==1
    assert marked["states"]["partial"]==1 and marked["ending_cash_cents"]==96976
    assert marked["ending_bid_nav_cents"]==99961 and marked["fees_cents"]==14
    assert not marked["halted"]
    result=resume(saved,digest(checkpoint_bytes(saved)),s,q,FS,FQ)
    final=result["full_replay_receipt"]["paper_summary_at_last_engine_event"]
    assert final["halted"] and final["closed_unfilled_lots"]==1 and final["open_unfilled_lots"]==0
    assert final["ending_cash_cents"]==96976 and final["ending_bid_nav_cents"]==99946
    assert final["cash_residual_cents"]==final["max_position_residual_lots"]==0
    assert result["full_replay_receipt"]["forward_terminal_nav_cents"] is None


def test_independently_pinned_append_and_exact_uninterrupted_receipt():
    saved=cp_prefix()
    s,q=full()
    c=resume(saved,digest(checkpoint_bytes(saved)),s,q,FS,FQ)
    assert c["appended_signal_rows"]==12 and c["appended_quote_rows"]==4
    assert c["original_full_input_prefix_unchanged"] and c["exact_rebuilt_checkpoint"]
    assert c["full_replay_receipt"]==schedule(s,q).receipt
    proof=c["cutoff_trace_prefix_proof"]
    assert proof=={"chronological_decision_prefix_equal":True,"late_rejection_prefix_equal":True,
                   "paper_event_prefix_equal":True,"prior_chronological_decisions":9,
                   "prior_late_rejections":0,"prior_paper_events":9}
    assert c["original_full_trace_prefix_proof"]==proof


def test_invalid_cut_before_signal_between_events_after_end_or_split_suffix():
    s,q=full()
    for invalid in (stamp(0),"2026-01-01T09:00:11.5Z",stamp(25),stamp(20)):
        with pytest.raises(ValueError):
            checkpoint(s,q,FS,FQ,invalid)
    with pytest.raises(ValueError):
        checkpoint(s,q,FS,FQ,"2026-01-01T09:00:12+00:00")
    with pytest.raises(ValueError):
        checkpoint(s,q,"0"*64,FQ,stamp(12))


def test_changed_quote_prefix_even_lexical_equivalence_refused():
    saved=cp_prefix()
    s,q=full()
    old=q.envelopes[0]
    changed=replace(q,envelopes=(replace(old,payload_json=" "+old.payload_json),)+q.envelopes[1:])
    with pytest.raises(ValueError,match="pin"):
        resume(saved,digest(checkpoint_bytes(saved)),*pair(s,changed))


def test_changed_signal_prefix_and_registry_refused():
    saved=cp_prefix()
    s,q=full()
    first=replace(s.signals[0],limit_cents=1005)
    with pytest.raises(ValueError,match="pin"):
        resume(saved,digest(checkpoint_bytes(saved)),*pair(s,q,signals=(first,)+s.signals[1:]))
    # Registry metadata altered while payloads are identical.
    changed=replace(q,streams=(replace(q.streams[0],synthetic_capacity_limit_lots=3),)+q.streams[1:])
    with pytest.raises(ValueError,match="pin"):
        resume(saved,digest(checkpoint_bytes(saved)),*pair(s,changed))


def test_old_full_future_suffix_is_also_committed_not_rewritten():
    s,q=full()
    saved=checkpoint(s,q,FS,FQ,stamp(4))
    changed=replace(q,envelopes=q.envelopes[:-1]+(replace(q.envelopes[-1],payload_json="{}"),))
    # This row was after the cutoff but already supplied, so mutation fails.
    with pytest.raises(ValueError,match="pin"):
        resume(saved,digest(checkpoint_bytes(saved)),*pair(s,changed))
    with pytest.raises(ValueError):
        resume(saved,digest(checkpoint_bytes(saved)),*prefix(),PS,PQ)


def test_new_same_frontier_or_historical_arrival_refused():
    s,q=prefix()
    saved=cp_prefix()
    changed=replace(q,envelopes=q.envelopes+(replace(q.envelopes[-1],arrival_at=stamp(12)),))
    with pytest.raises(ValueError,match="strictly after"):
        resume(saved,digest(checkpoint_bytes(saved)),*pair(s,changed))
    late=replace(s.signals[0],available_at=stamp(11))
    with pytest.raises(ValueError,match="strictly after"):
        resume(saved,digest(checkpoint_bytes(saved)),*pair(s,q,signals=s.signals+(late,)))


def test_frontier_is_entire_original_input_not_only_cut():
    s,q=full()
    saved=checkpoint(s,q,FS,FQ,stamp(4))
    new=replace(q,envelopes=q.envelopes+(replace(q.envelopes[-1],arrival_at=stamp(23)),))
    # 23 is after cut=4 but <= already supplied combined frontier=24.
    with pytest.raises(ValueError,match="strictly after"):
        resume(saved,digest(checkpoint_bytes(saved)),*pair(s,new))


def test_later_duplicate_conflict_and_out_of_order_suffix_cannot_rewrite():
    s,q=full()
    saved=checkpoint(s,q,FS,FQ,stamp(4))
    first=q.envelopes[0]
    duplicate=replace(first,arrival_at=stamp(25))
    payload=json.loads(first.payload_json)
    payload["ap"]=10.05
    conflict=replace(first,arrival_at=stamp(26),payload_json=json.dumps(payload))
    extended=replace(q,envelopes=q.envelopes+(duplicate,conflict))
    d=replace(s.signals[0],available_at=stamp(25))
    c=replace(s.signals[0],available_at=stamp(27),limit_cents=1005)
    late=replace(s.signals[0],signal_id="late-suffix",available_at=stamp(26))
    result=resume(saved,digest(checkpoint_bytes(saved)),*pair(s,extended,signals=s.signals+(d,c,late)))
    raw=result["full_replay_receipt"]
    assert raw["quote_admission_counts"]["duplicate_exact_wire"]==1
    assert raw["quote_admission_counts"]["timestamp_conflict"]==1
    assert raw["signal_counts"]["duplicate_signal"]==2 and raw["signal_counts"]["conflicting_signal"]==2
    assert raw["signal_counts"]["signal_arrival_out_of_order"]==2
    assert raw["paper_event_trace_sha256"]==schedule(s,q).receipt["paper_event_trace_sha256"]
    assert result["original_full_trace_prefix_proof"]["late_rejection_prefix_equal"]


def test_late_signal_group_commitment_survives_later_chronological_append():
    s,q=full()
    # Prior tape ending at 04 already has one late rejected signal. Scheduler
    # stores late rejections at the end, so compare two decision partitions.
    oldq=replace(q,envelopes=q.envelopes[:4])
    late=replace(s.signals[0],signal_id="old-late",available_at=stamp(3))
    old=pair(s,oldq,signals=s.signals[:3]+(late,))
    saved=checkpoint(*old,stamp(4))
    newq=replace(q,envelopes=q.envelopes[:5])
    new=pair(old[0],newq,signals=old[0].signals+(s.signals[3],))
    c=resume(saved,digest(checkpoint_bytes(saved)),*new)
    assert c["cutoff_trace_prefix_proof"]["prior_late_rejections"]==1
    assert c["cutoff_trace_prefix_proof"]["chronological_decision_prefix_equal"]
    assert c["cutoff_trace_prefix_proof"]["late_rejection_prefix_equal"]
    assert c["full_replay_receipt"]["signal_counts"]["signal_arrival_out_of_order"]==1


def test_checkpoint_and_continuation_tamper_with_recomputed_self_hash(tmp_path):
    saved=cp_prefix()
    raw=checkpoint_bytes(saved)
    cp=tmp_path/"cp.json"
    cp.write_bytes(raw)
    with pytest.raises(ValueError,match="independent"):
        load_checkpoint(cp,"0"*64)
    assert load_checkpoint(cp,digest(raw))==saved
    # Alter aggregate then recompute self hash; independent exact source
    # recomposition still rejects the fabricated checkpoint.
    changed=json.loads(raw)
    changed["aggregate_at_cut"]["paper_summary_at_last_engine_event"]["ending_cash_cents"]+=1
    changed["checkpoint_sha256"]=sha({k:v for k,v in changed.items() if k!="checkpoint_sha256"})
    assert validate_checkpoint(changed)==changed
    with pytest.raises(ValueError,match="recomposition"):
        resume(changed,digest(checkpoint_bytes(changed)),*full(),FS,FQ)
    c=resume(saved,digest(raw),*full(),FS,FQ)
    output=tmp_path/"resume.json"
    data=continuation_bytes(c)
    output.write_bytes(data)
    assert verify_continuation(output,digest(data),c)==c
    changed_receipt=json.loads(data)
    changed_receipt["appended_quote_rows"]+=1
    tamper=canonical(changed_receipt)+b"\n"
    output.write_bytes(tamper)
    with pytest.raises(ValueError,match="recomposition"):
        verify_continuation(output,digest(tamper),c)


def test_checkpoint_and_continuation_export_aggregate_only_and_no_raw_events():
    saved=cp_prefix()
    raw=checkpoint_bytes(saved)
    resumed=continuation_bytes(resume(saved,digest(raw),*full(),FS,FQ))
    for data in (raw,resumed):
        for token in (b'"signal_id"',b'"order_id"',b'"wire_symbol"',b'"payload_json"',b'"paper_trace"',
                      b'"decision_trace"',b'"holdings"'):
            assert token not in data
    assert raw==checkpoint_bytes(cp_prefix())


def test_actual_cli_checkpoint_resume_verify_no_overwrite(tmp_path):
    cmd=[sys.executable,"-I","-B",str(ROOT/"scripts/audit_forward_checkpoint.py")]
    p_args=["--signals",str(PREFIX_S),"--expected-signals-sha256",PS,"--quotes",str(PREFIX_Q),
            "--expected-quotes-sha256",PQ]
    f_args=["--signals",str(FULL_S),"--expected-signals-sha256",FS,"--quotes",str(FULL_Q),
            "--expected-quotes-sha256",FQ]
    original={p:p.read_bytes() for p in (PREFIX_S,PREFIX_Q,FULL_S,FULL_Q)}
    cp=tmp_path/"checkpoint.json"
    out=tmp_path/"continued.json"
    def run(args):
        return subprocess.run(cmd+args,capture_output=True,text=True,check=False)
    result=run(["checkpoint",*p_args,"--cutoff",stamp(12),"--out",str(cp)])
    assert result.returncode==0,result.stderr
    raw=cp.read_bytes()
    cp_args=["--checkpoint",str(cp),"--expected-checkpoint-sha256",digest(raw)]
    result=run(["verify-checkpoint",*p_args,*cp_args])
    assert result.returncode==0,result.stderr
    result=run(["resume",*f_args,*cp_args,"--out",str(out)])
    assert result.returncode==0,result.stderr
    data=out.read_bytes()
    result=run(["verify-resume",*f_args,*cp_args,"--receipt",str(out),"--expected-receipt-sha256",digest(data)])
    assert result.returncode==0,result.stderr
    assert run(["checkpoint",*p_args,"--cutoff",stamp(12),"--out",str(cp)]).returncode!=0
    assert run(["resume",*f_args,*cp_args,"--out",str(out)]).returncode!=0
    assert cp.read_bytes()==raw and out.read_bytes()==data
    assert {p:p.read_bytes() for p in original}==original
