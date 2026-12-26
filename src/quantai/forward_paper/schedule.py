"""Causal merge of one selected quote stream and explicit signal arrivals."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from quantai.paper.model import MAX_EVENTS, Halt, Instrument, Quote, Submit, event_document
from quantai.paper.simulator import PaperEngine
from quantai.quote_stream.admission import ADMISSION_CODES, Admission
from quantai.quote_stream.model import NS, Normalized, clock, sha
from quantai.quote_stream.model import Fixture as QuoteFixture
from quantai.quote_stream.paper_adapter import PAPER_CODES, project_quote

from .model import Fixture, Signal

SIGNAL_CODES=(
    "paper_submitted","paper_risk_rejected","halted","redundant_halt","halt_priority_collision",
    "quote_clock_collision","signal_clock_collision","signal_arrival_out_of_order","duplicate_signal",
    "conflicting_signal","wrong_source_identity","issue_after_availability","stale_signal",
    "latest_quote_unusable","evidence_not_before_issue","evidence_identity_mismatch",
    "stale_evidence","off_tick_signal",
)
DUPLICATE_QUOTE_CODES={"duplicate_exact_wire","duplicate_semantic"}


@dataclass(frozen=True,slots=True)
class QuoteObservation:
    at_ns:int
    status:str
    normalized:Normalized|None
    projection_status:str|None
    projected:Quote|None


@dataclass(frozen=True,slots=True)
class SignalObservation:
    at_ns:int
    signal:Signal
    preliminary_status:str|None


@dataclass(frozen=True,slots=True)
class Witness:
    receipt:dict
    decision_trace:tuple[dict,...]
    paper_trace:tuple[dict,...]


def _identity(fixture:Fixture,signal:Signal):
    keys=("strategy_id","stream_id","source","schema","feed","wire_symbol")
    return all(getattr(signal,k)==getattr(fixture,k) for k in keys)


def _selected(fixture:Fixture,quote_fixture:QuoteFixture):
    if type(fixture) is not Fixture or type(quote_fixture) is not QuoteFixture:
        raise ValueError("strict generated fixtures required")
    if sha(quote_fixture.document())!=fixture.quote_fixture_sha256:
        raise ValueError("quote fixture canonical identity mismatch")
    stream=next((s for s in quote_fixture.streams if s.stream_id==fixture.stream_id),None)
    keys=("source","schema","feed","wire_symbol","paper_symbol")
    if stream is None or stream.price_currency!="USD" or any(getattr(stream,k)!=getattr(fixture,k) for k in keys):
        raise ValueError("selected stream identity/currency mismatch")
    source=[e for e in quote_fixture.envelopes if e.stream_id==stream.stream_id]
    if not source or len(source)+len(fixture.signals)>MAX_EVENTS:
        raise ValueError("selected tape missing or exceeds bounded combined event count")
    return stream,source


def _quote_tape(stream,envelopes):
    state=Admission(stream)
    observations=[]
    projection_counts=Counter()
    for envelope in envelopes:
        status,normal=state.admit(envelope)
        if status=="arrival_nonincreasing":
            # This record has no admissible new observation clock. Inserting
            # it into old time would rewrite previously processed signals.
            continue
        at,_=clock(envelope.arrival_at)
        label,paper=None,None
        if normal is not None:
            label,paper=project_quote(stream,normal)
            projection_counts[label]+=1
        observations.append(QuoteObservation(at,status,normal,label,paper))
    return observations,state.counts,projection_counts


def _signal_tape(fixture):
    prior=None
    seen={}
    chronological=[]
    nonchronological=[]
    for signal in fixture.signals:
        at,_=clock(signal.available_at)
        if prior is not None and at<prior:
            nonchronological.append(SignalObservation(at,signal,"signal_arrival_out_of_order"))
            continue
        prior=at
        previous=seen.get(signal.signal_id)
        if previous is not None:
            status="duplicate_signal" if previous==signal.content_sha256 else "conflicting_signal"
        else:
            seen[signal.signal_id]=signal.content_sha256
            issued,_=clock(signal.issued_at)
            status=None
            if not _identity(fixture,signal):
                status="wrong_source_identity"
            elif issued>at:
                status="issue_after_availability"
            elif at-issued>fixture.max_signal_age_seconds*NS:
                status="stale_signal"
        chronological.append(SignalObservation(at,signal,status))
    return chronological,nonchronological


def _submit_rejection(fixture,stream,signal,last):
    # Use only last source observation available strictly before issue. A
    # quarantined/irreducible latest observation invalidates old evidence;
    # duplicates do not refresh the preceding observed clock.
    if last is None or last.projected is None or last.normalized is None:
        return "latest_quote_unusable"
    normal=last.normalized
    issued,_=clock(signal.issued_at)
    available,_=clock(signal.available_at)
    if normal.arrival_ns>=issued:
        return "evidence_not_before_issue"
    if (signal.evidence_sha256!=normal.content_sha256 or signal.evidence_event_at!=last.projected.event_at
            or signal.evidence_observed_at!=last.projected.observed_at):
        return "evidence_identity_mismatch"
    max_age=min(fixture.max_evidence_age_seconds*NS,stream.max_age_ns,
                fixture.policy.max_quote_age_seconds*NS)
    if available-normal.event_ns>max_age:
        return "stale_evidence"
    if signal.limit_cents%stream.paper_tick_cents_per_lot:
        return "off_tick_signal"
    return None


def schedule(fixture:Fixture,quote_fixture:QuoteFixture)->Witness:
    stream,source=_selected(fixture,quote_fixture)
    quotes,admission_counts,projection_counts=_quote_tape(stream,source)
    signals,nonchronological=_signal_tape(fixture)
    engine=PaperEngine((Instrument(stream.paper_symbol,stream.native_units_per_paper_lot,
                                   stream.paper_tick_cents_per_lot,"USD"),),fixture.policy)
    times={}
    for quote in quotes:
        times.setdefault(quote.at_ns,{"quote":None,"signals":[]})["quote"]=quote
    for signal in signals:
        times.setdefault(signal.at_ns,{"quote":None,"signals":[]})["signals"].append(signal)
    counts=Counter()
    risk_counts=Counter()
    decisions=[]
    paper_events=[]
    quote_applied=0
    suppressed=0
    same_event_eligible_no_fill=0
    latest=None

    def record(signal,status,reason=None):
        counts[status]+=1
        decisions.append({"signal_id":signal.signal_id,"available_at":signal.available_at,
                          "identity_sha256":signal.content_sha256,"status":status,"reason":reason})

    def apply(event):
        result=engine.apply(event)
        paper_events.append({"event":event_document(event),"result":result})
        return result

    def handle_quote(observation):
        nonlocal latest,quote_applied,same_event_eligible_no_fill
        if observation is None:
            return
        if observation.status in DUPLICATE_QUOTE_CODES:
            # Neither refresh nor invalidate already observed quote.
            return
        latest=observation
        if observation.projected is not None:
            p=observation.projected
            # Independent causal witness: an equal-time market event cannot
            # fill even when delivery occurs after order submission.
            tied={o.order_id for o in engine.orders.values()
                  if o.state in {"open","partial"} and o.instruction.at==p.event_at}
            result=apply(p)
            for fill in result["fills"]:
                order=engine.orders[fill["order_id"]]
                if p.event_at<=order.instruction.at:
                    raise ArithmeticError("causal paper fill violation")
            if tied.intersection(f["order_id"] for f in result["fills"]):
                raise ArithmeticError("same-market-time fill")
            same_event_eligible_no_fill+=len(tied)
            quote_applied+=1

    for at,group in sorted(times.items()):
        observation=group["quote"]
        valid=[]
        for candidate in group["signals"]:
            if candidate.preliminary_status is not None:
                record(candidate.signal,candidate.preliminary_status)
            else:
                valid.append(candidate.signal)
        halts=[s for s in valid if s.action=="halt"]
        submissions=[s for s in valid if s.action=="submit"]
        if halts and not engine.halted:
            first=halts[0]
            # Stopping dominates coincident quote. Do not reorder to a
            # fabricated millisecond or allow an ambiguous same-time fill.
            apply(Halt(first.signal_id,first.available_at))
            record(first,"halted")
            for h in halts[1:]:
                record(h,"redundant_halt")
            for s in submissions:
                record(s,"halt_priority_collision")
            if observation is not None and observation.projected is not None:
                suppressed+=1
                latest=QuoteObservation(at,observation.status,observation.normalized,
                                        "suppressed_by_halt_tie",None)
            else:
                handle_quote(observation)
            continue
        for h in halts:
            record(h,"redundant_halt")
        handle_quote(observation)
        if observation is not None:
            for s in submissions:
                record(s,"quote_clock_collision")
            continue
        if len(submissions)>1:
            for s in submissions:
                record(s,"signal_clock_collision")
            continue
        for s in submissions:
            rejection=_submit_rejection(fixture,stream,s,latest)
            if rejection is not None:
                record(s,rejection)
                continue
            result=apply(Submit(s.signal_id,s.available_at,stream.paper_symbol,s.side,s.lots,
                                s.limit_cents,s.tif))
            if result["result"]=="rejected":
                risk_counts[result["reason"]]+=1
                record(s,"paper_risk_rejected",result["reason"])
            elif result["result"]=="open":
                record(s,"paper_submitted")
            else:
                raise ArithmeticError("unexpected paper submission outcome")
    for candidate in nonchronological:
        record(candidate.signal,candidate.preliminary_status)
    if sum(counts.values())!=len(fixture.signals):
        raise ArithmeticError("signal schedule did not account for each input")
    if sum(admission_counts.values())!=len(source) or sum(projection_counts.values())!=admission_counts["admitted"]:
        raise ArithmeticError("quote admission accounting mismatch")
    if quote_applied+suppressed!=projection_counts["converted"]:
        raise ArithmeticError("projected quote accounting mismatch")
    summary=engine.summary()
    # Engine marks are as-of its last actually processed event, not necessarily
    # the end of all upstream observations. Do not mislabel stale end-of-tape NAV.
    end=max(times,default=None)
    terminal_nav=None
    if end is not None:
        holdings=engine.ledger.holdings.get(stream.paper_symbol,0)
        if not holdings:
            terminal_nav=engine.ledger.cash
        elif latest is not None and latest.projected is not None and latest.normalized is not None:
            age_ns=end-latest.normalized.event_ns
            if age_ns<=min(fixture.max_evidence_age_seconds*NS,stream.max_age_ns,
                           fixture.policy.max_quote_age_seconds*NS):
                terminal_nav=engine.ledger.cash+holdings*latest.projected.bid_cents
    body={
        "schema":"quantai.forward-paper.receipt.v1","mode":"generated-offline-forward-paper",
        "scope":("Declared generated signal decisions and quote capacity assumptions only; no learned alpha, "
                 "recommendations, broker, real orders, real fills, or validated liquidity."),
        "signal_fixture_sha256":sha(fixture.document()),"quote_fixture_sha256":fixture.quote_fixture_sha256,
        "quote_fixture_file_sha256":fixture.quote_fixture_file_sha256,
        "selected_stream":{"source":stream.source,"schema":stream.schema,"feed":stream.feed,
                           "price_currency":stream.price_currency,"size_unit_contract":stream.size_unit_contract},
        "selected_envelopes":len(source),"ignored_other_stream_envelopes":len(quote_fixture.envelopes)-len(source),
        "quote_admission_counts":{k:admission_counts[k] for k in ADMISSION_CODES},
        "quote_projection_counts":{k:projection_counts[k] for k in PAPER_CODES},
        "signals":len(fixture.signals),"signal_counts":{k:counts[k] for k in SIGNAL_CODES},
        "paper_risk_reasons":dict(sorted(risk_counts.items())),
        "paper_quotes_applied":quote_applied,"paper_quotes_suppressed_by_halt_tie":suppressed,
        "same_market_time_open_order_observations_no_fill":same_event_eligible_no_fill,
        "paper_summary_at_last_engine_event":summary,
        "last_engine_clock":engine.clock,"last_chronological_input_ns":str(end) if end is not None else None,
        "forward_terminal_nav_cents":terminal_nav,"decision_trace_sha256":sha(decisions),
        "paper_event_trace_sha256":sha(paper_events),
    }
    return Witness({**body,"receipt_sha256":sha(body)},tuple(decisions),tuple(paper_events))
