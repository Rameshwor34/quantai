"""Exact forward-paper prefix commitment and append-only recomposition.

Checkpoint receipts contain aggregate state and hashes, never raw source rows,
signal IDs, positions, order/fill traces or mutable simulator snapshots.
"""
from __future__ import annotations

import hashlib
from dataclasses import replace

from quantai.forward_paper.model import MAX_SIGNALS, pin
from quantai.forward_paper.model import Fixture as SignalFixture
from quantai.forward_paper.schedule import schedule
from quantai.quote_stream.model import MAX_ENVELOPES, canonical, clock, exact_fields, sha
from quantai.quote_stream.model import Fixture as QuoteFixture

MAX_CHECKPOINT_BYTES=128*1024
MAX_CONTINUATION_BYTES=256*1024
CHECKPOINT_SCOPE=("Local generated-fixture prefix commitment; verify and recompose original inputs, "
                  "not serialized engine state, actual trades, broker, learned strategy, or verified market data.")
CONTINUATION_SCOPE=("Exact local append-only input verification and deterministic full replay; no live execution, "
                    "broker, recommendations, or incremental engine-state restoration.")


def _file_hash(value,*,newline=True):
    return hashlib.sha256(canonical(value)+(b"\n" if newline else b"")).hexdigest()


def _check_file_pin(document,expected):
    pin(expected)
    if expected not in {_file_hash(document),_file_hash(document,newline=False)}:
        raise ValueError("file pin cannot match canonical fixture representation")


def _check_pair(signals,quotes,signal_pin,quote_pin):
    if type(signals) is not SignalFixture or type(quotes) is not QuoteFixture:
        raise ValueError("strict existing forward fixture pair required")
    _check_file_pin(signals.document(),signal_pin)
    _check_file_pin(quotes.document(),quote_pin)
    if signals.quote_fixture_file_sha256!=quote_pin or signals.quote_fixture_sha256!=sha(quotes.document()):
        raise ValueError("signal fixture quote pins do not match exact quote fixture")


def _arrival_times(signals,quotes):
    return ([clock(row.available_at)[0] for row in signals.signals],
            [clock(row.arrival_at)[0] for row in quotes.envelopes])


def _cut_count(values,cut,kind):
    # Initial contiguous prefix only. Filtering an old timestamp from a
    # later delivery would reorder previously recorded input history.
    count=next((i for i,t in enumerate(values) if t>cut),len(values))
    if not count or any(t<=cut for t in values[count:]):
        raise ValueError(f"incomplete or noncontiguous {kind} cutoff")
    return count


def _pair_prefix(signals,quotes,signal_rows,quote_rows,*,original_quote_file_pin=None):
    if (type(signal_rows) is not int or type(quote_rows) is not int
            or not 1<=signal_rows<=len(signals.signals) or not 1<=quote_rows<=len(quotes.envelopes)):
        raise ValueError("invalid bounded fixture prefix counts")
    q=replace(quotes,envelopes=quotes.envelopes[:quote_rows])
    qpin=_file_hash(q.document()) if original_quote_file_pin is None else original_quote_file_pin
    _check_file_pin(q.document(),qpin)
    s=replace(signals,signals=signals.signals[:signal_rows],
              quote_fixture_sha256=sha(q.document()),quote_fixture_file_sha256=qpin)
    return s,q


def _at_cut(signals,quotes,cutoff):
    cut,stamp=clock(cutoff)
    sig_times,quote_times=_arrival_times(signals,quotes)
    n_sig=_cut_count(sig_times,cut,"signal")
    n_q=_cut_count(quote_times,cut,"quote")
    s,q=_pair_prefix(signals,quotes,n_sig,n_q)
    witness=schedule(s,q)
    if witness.receipt["last_chronological_input_ns"]!=str(cut):
        raise ValueError("cutoff is not a complete observed selected scheduler boundary")
    return s,q,witness,stamp,cut,max(*sig_times,*quote_times)


def _decision_groups(witness):
    return (tuple(v for v in witness.decision_trace if v["status"]!="signal_arrival_out_of_order"),
            tuple(v for v in witness.decision_trace if v["status"]=="signal_arrival_out_of_order"))


def _compare_prefix(earlier,later):
    """Exact trace prefixes; late-signal rejects are separately reported at end."""
    early_chron,early_late=_decision_groups(earlier)
    later_chron,later_late=_decision_groups(later)
    if (early_chron!=later_chron[:len(early_chron)]
            or early_late!=later_late[:len(early_late)]
            or earlier.paper_trace!=later.paper_trace[:len(earlier.paper_trace)]):
        raise ValueError("recomposed earlier causal trace does not match continuation")
    return {"chronological_decision_prefix_equal":True,"late_rejection_prefix_equal":True,
            "paper_event_prefix_equal":True,"prior_chronological_decisions":len(early_chron),
            "prior_late_rejections":len(early_late),"prior_paper_events":len(earlier.paper_trace)}


def checkpoint(signals,quotes,signal_pin,quote_pin,cutoff):
    """Commit aggregate replay at complete boundary and entire supplied input identity."""
    _check_pair(signals,quotes,signal_pin,quote_pin)
    s,q,witness,stamp,cut,frontier=_at_cut(signals,quotes,cutoff)
    chron,late=_decision_groups(witness)
    body={
        "schema":"quantai.forward-paper.checkpoint.v1","scope":CHECKPOINT_SCOPE,
        "cutoff_at":stamp,"cutoff_ns":str(cut),"original_combined_input_frontier_ns":str(frontier),
        "original_inputs":{"signals_file_sha256":signal_pin,"quotes_file_sha256":quote_pin,
                           "signals_sha256":sha(signals.document()),"quotes_sha256":sha(quotes.document()),
                           "signal_rows":len(signals.signals),"quote_rows":len(quotes.envelopes)},
        "cut_prefix":{"signal_rows":len(s.signals),"quote_rows":len(q.envelopes),
                      "signals_sha256":sha(s.document()),"quotes_sha256":sha(q.document()),
                      "quotes_recomposed_file_sha256":s.quote_fixture_file_sha256},
        "prefix_chronological_decision_sha256":sha(chron),"prefix_late_rejection_sha256":sha(late),
        "prefix_paper_event_sha256":sha(witness.paper_trace),
        "aggregate_at_cut":witness.receipt,
    }
    return {**body,"checkpoint_sha256":sha(body)}


def _count(value,maximum):
    if type(value) is not int or not 1<=value<=maximum:
        raise ValueError("invalid checkpoint row count")
    return value


def _ns_text(value):
    # Bounded nonnegative decimal nanoseconds for 1970..2100 UTC.
    if type(value) is not str or not 1<=len(value)<=19 or not value.isascii() or not value.isdecimal():
        raise ValueError("invalid checkpoint nanosecond string")
    number=int(value)
    if str(number)!=value or not 0<=number<=5*10**18:
        raise ValueError("invalid checkpoint nanosecond bound")
    return number


def validate_checkpoint(value):
    names={"schema","scope","cutoff_at","cutoff_ns","original_combined_input_frontier_ns",
           "original_inputs","cut_prefix","prefix_chronological_decision_sha256","prefix_late_rejection_sha256",
           "prefix_paper_event_sha256","aggregate_at_cut","checkpoint_sha256"}
    exact_fields(value,names)
    if value["schema"]!="quantai.forward-paper.checkpoint.v1" or value["scope"]!=CHECKPOINT_SCOPE:
        raise ValueError("unsupported checkpoint contract")
    cut,stamp=clock(value["cutoff_at"])
    if (stamp!=value["cutoff_at"] or _ns_text(value["cutoff_ns"])!=cut
            or _ns_text(value["original_combined_input_frontier_ns"])<cut):
        raise ValueError("inconsistent cutoff boundary")
    orig=exact_fields(value["original_inputs"],{"signals_file_sha256","quotes_file_sha256","signals_sha256",
                                                "quotes_sha256","signal_rows","quote_rows"})
    prefix=exact_fields(value["cut_prefix"],{"signals_sha256","quotes_sha256","quotes_recomposed_file_sha256",
                                            "signal_rows","quote_rows"})
    original_s,original_q=_count(orig["signal_rows"],MAX_SIGNALS),_count(orig["quote_rows"],MAX_ENVELOPES)
    if _count(prefix["signal_rows"],MAX_SIGNALS)>original_s or _count(prefix["quote_rows"],MAX_ENVELOPES)>original_q:
        raise ValueError("cut prefix exceeds original inputs")
    for name in ("signals_file_sha256","quotes_file_sha256","signals_sha256","quotes_sha256"):
        pin(orig[name])
    for name in ("signals_sha256","quotes_sha256","quotes_recomposed_file_sha256"):
        pin(prefix[name])
    for name in ("prefix_chronological_decision_sha256","prefix_late_rejection_sha256",
                 "prefix_paper_event_sha256","checkpoint_sha256"):
        pin(value[name])
    if type(value["aggregate_at_cut"]) is not dict:
        raise ValueError("invalid aggregate checkpoint")
    body={k:v for k,v in value.items() if k!="checkpoint_sha256"}
    if sha(body)!=value["checkpoint_sha256"]:
        raise ValueError("checkpoint canonical body commitment mismatch")
    return value


def resume(saved,checkpoint_file_sha256,signals,quotes,signal_pin,quote_pin):
    """Verify old entire input prefix, recompute exact cut and whole current replay.

    No engine state is restored and no input, checkpoint or old output is modified.
    """
    validate_checkpoint(saved)
    pin(checkpoint_file_sha256)
    if hashlib.sha256(checkpoint_bytes(saved)).hexdigest()!=checkpoint_file_sha256:
        raise ValueError("checkpoint file pin does not match canonical bytes")
    _check_pair(signals,quotes,signal_pin,quote_pin)
    orig=saved["original_inputs"]
    old_s,old_q=_pair_prefix(signals,quotes,orig["signal_rows"],orig["quote_rows"],
                            original_quote_file_pin=orig["quotes_file_sha256"])
    _check_pair(old_s,old_q,orig["signals_file_sha256"],orig["quotes_file_sha256"])
    if sha(old_s.document())!=orig["signals_sha256"] or sha(old_q.document())!=orig["quotes_sha256"]:
        raise ValueError("original full input prefix was changed")
    rebuilt=checkpoint(old_s,old_q,orig["signals_file_sha256"],orig["quotes_file_sha256"],saved["cutoff_at"])
    if canonical(rebuilt)!=canonical(saved):
        raise ValueError("checkpoint differs from independent exact prefix recomposition")
    frontier=_ns_text(saved["original_combined_input_frontier_ns"])
    current_s_times,current_q_times=_arrival_times(signals,quotes)
    if (any(v<=frontier for v in current_s_times[orig["signal_rows"]:])
            or any(v<=frontier for v in current_q_times[orig["quote_rows"]:])):
        raise ValueError("new rows must arrive strictly after prior combined input frontier")
    _,_,old_cut,_,_,_=_at_cut(old_s,old_q,saved["cutoff_at"])
    new_s,new_q,new_cut,_,_,_=_at_cut(signals,quotes,saved["cutoff_at"])
    if (sha(new_s.document())!=saved["cut_prefix"]["signals_sha256"]
            or sha(new_q.document())!=saved["cut_prefix"]["quotes_sha256"]
            or canonical(new_cut.receipt)!=canonical(saved["aggregate_at_cut"])):
        raise ValueError("future extension changed committed cutoff")
    full=schedule(signals,quotes)
    cut_proof=_compare_prefix(old_cut,full)
    old_full=schedule(old_s,old_q)
    original_proof=_compare_prefix(old_full,full)
    body={"schema":"quantai.forward-paper.continuation.v1","scope":CONTINUATION_SCOPE,
          "checkpoint_file_sha256":checkpoint_file_sha256,"checkpoint_sha256":saved["checkpoint_sha256"],
          "current_signals_file_sha256":signal_pin,"current_quotes_file_sha256":quote_pin,
          "appended_signal_rows":len(signals.signals)-orig["signal_rows"],
          "appended_quote_rows":len(quotes.envelopes)-orig["quote_rows"],
          "cutoff_at":saved["cutoff_at"],"original_full_input_prefix_unchanged":True,
          "exact_rebuilt_checkpoint":True,"cutoff_trace_prefix_proof":cut_proof,
          "original_full_trace_prefix_proof":original_proof,
          "full_replay_receipt":full.receipt}
    return {**body,"continuation_sha256":sha(body)}


def checkpoint_bytes(value):
    validate_checkpoint(value)
    data=canonical(value)+b"\n"
    if len(data)>MAX_CHECKPOINT_BYTES:
        raise ValueError("checkpoint exceeds byte bound")
    return data


def continuation_bytes(value):
    data=canonical(value)+b"\n"
    if len(data)>MAX_CONTINUATION_BYTES:
        raise ValueError("continuation exceeds byte bound")
    return data
