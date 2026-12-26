"""Explicit local counterfactual delivery and ex-ante policy transformations."""
from __future__ import annotations

import hashlib
from dataclasses import replace
from datetime import UTC, datetime

from quantai.quote_stream.model import NS, canonical, clock, sha

from .model import Case


def _in_window(value,change):
    return clock(change.start_at)[0]<=clock(value)[0]<=clock(change.end_at)[0]


def _delay(value,seconds,*,signal):
    original,_=clock(value)
    delayed=original+seconds*NS
    whole,fraction=divmod(delayed,NS)
    date=datetime.fromtimestamp(whole,tz=UTC).strftime("%Y-%m-%dT%H:%M:%S")
    if signal:
        if fraction:
            raise ValueError("unexpected fractional signal availability")
        out=date+"Z"
    else:
        out=date+f".{fraction:09d}Z"
    if clock(out)[0]!=delayed:
        raise ArithmeticError("exact delay clock conversion failed")
    return out


def _rebind(original,quotes,**changes):
    raw=canonical(quotes.document())+b"\n"
    quote_pin=(original.quote_fixture_file_sha256 if sha(quotes.document())==original.quote_fixture_sha256
               else hashlib.sha256(raw).hexdigest())
    return replace(original,quote_fixture_file_sha256=quote_pin,
                   quote_fixture_sha256=sha(quotes.document()),**changes)


def transform(signals,quotes,case:Case):
    """Preserve input delivery-array order; delay only declared arrival/availability.

    Delayed timestamps can now conflict with unchanged later rows; subsequent
    global chronology refusals are part of the explicit synthetic assumption.
    No signal evidence, issue, quote payload or market event time is rewritten.
    """
    if not case.changed:
        return signals,quotes,{"dropped_quote_rows":0,"delayed_quote_rows":0,"delayed_submit_signals":0,
                               "capacity_stream_overrides":0,"signal_issue_or_evidence_rewrites":0,
                               "quote_market_payload_rewrites":0,"array_order_preserved":True}
    mapped={m.stream_id for m in signals.mappings}
    caps={v.stream_id:v.synthetic_limit_lots for v in case.capacity_overrides}
    if not set(caps)<=mapped:
        raise ValueError("capacity override on unselected stream")
    if any(v is not None and v.stream_id not in mapped for v in (case.quote_disruption,case.signal_delay)):
        raise ValueError("disruption on unselected stream")
    streams=[]
    for s in quotes.streams:
        if s.stream_id in caps:
            if not caps[s.stream_id]<s.synthetic_capacity_limit_lots:
                raise ValueError("capacity stress must strictly reduce hypothetical cap")
            s=replace(s,synthetic_capacity_limit_lots=caps[s.stream_id])
        streams.append(s)
    policy=signals.policy
    updates={}
    if case.fee_cents_per_lot is not None:
        if case.fee_cents_per_lot==policy.fee_cents_per_lot:
            raise ValueError("fee stress must change assumption")
        updates["fee_cents_per_lot"]=case.fee_cents_per_lot
    if case.max_gross_cents is not None:
        if case.max_gross_cents>=policy.max_gross_cents:
            raise ValueError("gross stress must strictly tighten")
        updates["max_gross_cents"]=case.max_gross_cents
    new_age=signals.max_evidence_age_seconds
    if case.max_evidence_age_seconds is not None:
        if case.max_evidence_age_seconds>=new_age:
            raise ValueError("evidence-age stress must strictly tighten")
        new_age=case.max_evidence_age_seconds
    envelopes=[]
    dropped=delayed_quotes=delayed_signals=0
    quote_change=case.quote_disruption
    for e in quotes.envelopes:
        if quote_change is not None and e.stream_id==quote_change.stream_id and _in_window(e.arrival_at,quote_change):
            if quote_change.mode=="drop":
                dropped+=1
                continue
            delayed_quotes+=1
            e=replace(e,arrival_at=_delay(e.arrival_at,quote_change.delay_seconds,signal=False))
        envelopes.append(e)
    if quote_change is not None and not (dropped or delayed_quotes):
        raise ValueError("quote disruption did not match any original input")
    new_signals=[]
    delay=case.signal_delay
    for s in signals.signals:
        # Halt is not delayed; the later chronological check also rejects
        # a delay that would overtake an authorized halt.
        if delay is not None and s.action=="submit" and s.stream_id==delay.stream_id and _in_window(s.available_at,delay):
            delayed_signals+=1
            s=replace(s,available_at=_delay(s.available_at,delay.delay_seconds,signal=True))
        new_signals.append(s)
    if delay is not None and not delayed_signals:
        raise ValueError("signal delay did not match any original submit")
    # An unaffected authorized halt that was originally chronological must
    # not become out-of-order merely because a preceding simulated submit
    # was delayed. Refuse this disruption instead of disabling a stop gate.
    original_frontier=new_frontier=None
    for old,new in zip(signals.signals,new_signals,strict=True):
        if old.content_sha256!=new.content_sha256:
            raise ArithmeticError("signal intent/evidence changed")
        old_at,new_at=clock(old.available_at)[0],clock(new.available_at)[0]
        originally_chron=original_frontier is None or old_at>=original_frontier
        now_chron=new_frontier is None or new_at>=new_frontier
        if old.action=="halt" and old.stream_id==signals.halt_authority_stream_id and originally_chron and not now_chron:
            raise ValueError("signal delay would overtake authorized halt")
        if originally_chron:
            original_frontier=old_at
        if now_chron:
            new_frontier=new_at
    q=replace(quotes,streams=tuple(streams),envelopes=tuple(envelopes))
    s=_rebind(signals,q,policy=replace(policy,**updates),max_evidence_age_seconds=new_age,
              signals=tuple(new_signals))
    return s,q,{"dropped_quote_rows":dropped,"delayed_quote_rows":delayed_quotes,
                "delayed_submit_signals":delayed_signals,"capacity_stream_overrides":len(caps),
                "signal_issue_or_evidence_rewrites":0,"quote_market_payload_rewrites":0,
                "array_order_preserved":True}
