"""Conservative global merge and shared actual paper ledger for fixed instruments."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from quantai.forward_paper.model import Signal
from quantai.paper.model import MAX_EVENTS, Halt, Instrument, Quote, Submit, event_document
from quantai.paper.orders import OPEN_STATES
from quantai.paper.risk import gross_proxy
from quantai.paper.simulator import PaperEngine
from quantai.quote_stream.admission import ADMISSION_CODES, Admission
from quantai.quote_stream.model import NS, Normalized, clock, sha
from quantai.quote_stream.model import Fixture as QuoteFixture
from quantai.quote_stream.paper_adapter import PAPER_CODES, project_quote

from .model import Fixture

DUPLICATE_QUOTES={"duplicate_exact_wire","duplicate_semantic"}
SIGNAL_CODES=(
    "paper_submitted","paper_risk_rejected","halted","redundant_halt","halt_priority_collision",
    "quote_clock_collision","signal_clock_collision","signal_arrival_out_of_order","duplicate_signal",
    "conflicting_signal","wrong_source_identity","unauthorized_halt","issue_after_availability",
    "stale_signal","latest_quote_unusable","evidence_not_before_issue","evidence_identity_mismatch",
    "stale_evidence","off_tick_signal","shared_exposure_quote_unusable","shared_exposure_quote_stale",
)
QUOTE_CODES=(*ADMISSION_CODES,"global_arrival_out_of_order")


@dataclass(frozen=True,slots=True)
class QuoteContext:
    stream_id:str
    at_ns:int
    status:str
    normalized:Normalized|None
    projection_status:str|None
    paper:Quote|None


@dataclass(frozen=True,slots=True)
class SignalContext:
    at_ns:int
    signal:Signal
    preliminary:str|None


@dataclass(frozen=True,slots=True)
class Witness:
    receipt:dict
    decision_trace:tuple[dict,...]
    paper_trace:tuple[dict,...]


def _select(fixture,quote_fixture):
    if type(fixture) is not Fixture or type(quote_fixture) is not QuoteFixture:
        raise ValueError("strict generated fixture pair required")
    if sha(quote_fixture.document())!=fixture.quote_fixture_sha256:
        raise ValueError("quote canonical identity mismatch")
    registry={s.stream_id:s for s in quote_fixture.streams}
    chosen={}
    for m in fixture.mappings:
        stream=registry.get(m.stream_id)
        keys=("source","schema","feed","wire_symbol","paper_symbol")
        if stream is None or stream.price_currency!="USD" or any(getattr(stream,k)!=getattr(m,k) for k in keys):
            raise ValueError("mapped generated stream identity/currency mismatch")
        chosen[stream.stream_id]=stream
    selected=[v for v in quote_fixture.envelopes if v.stream_id in chosen]
    if len(selected)+len(fixture.signals)>MAX_EVENTS or {e.stream_id for e in selected}!=set(chosen):
        raise ValueError("missing stream input or combined tape bound exceeded")
    return chosen,selected


def _quotes(chosen,selected):
    states={k:Admission(v) for k,v in chosen.items()}
    counts={k:Counter() for k in chosen}
    projections={k:Counter() for k in chosen}
    observations=[]
    global_arrival=None
    for envelope in selected:
        at,_=clock(envelope.arrival_at)
        key=envelope.stream_id
        if global_arrival is not None and at<global_arrival:
            counts[key]["global_arrival_out_of_order"]+=1
            continue
        global_arrival=at
        label,normal=states[key].admit(envelope)
        counts[key][label]+=1
        if label=="arrival_nonincreasing":
            continue
        proj,paper=None,None
        if normal is not None:
            proj,paper=project_quote(chosen[key],normal)
            projections[key][proj]+=1
        observations.append(QuoteContext(key,at,label,normal,proj,paper))
    return observations,counts,projections


def _signals(fixture):
    mapping={m.stream_id:m for m in fixture.mappings}
    seen={}
    frontier=None
    observations=[]
    late=[]
    for signal in fixture.signals:
        at,_=clock(signal.available_at)
        if frontier is not None and at<frontier:
            late.append(SignalContext(at,signal,"signal_arrival_out_of_order"))
            continue
        frontier=at
        old=seen.get(signal.signal_id)
        status=None
        if old is not None:
            status="duplicate_signal" if old==signal.content_sha256 else "conflicting_signal"
        else:
            seen[signal.signal_id]=signal.content_sha256
            m=mapping.get(signal.stream_id)
            issued,_=clock(signal.issued_at)
            if m is None or not m.matches(signal):
                status="wrong_source_identity"
            elif signal.action=="halt" and signal.stream_id!=fixture.halt_authority_stream_id:
                status="unauthorized_halt"
            elif issued>at:
                status="issue_after_availability"
            elif at-issued>fixture.max_signal_age_seconds*NS:
                status="stale_signal"
        observations.append(SignalContext(at,signal,status))
    return observations,late


def _max_age(fixture,stream):
    return min(fixture.max_evidence_age_seconds*NS,fixture.policy.max_quote_age_seconds*NS,stream.max_age_ns)


def _evidence(fixture,stream,signal,context):
    if context is None or context.paper is None or context.normalized is None:
        return "latest_quote_unusable"
    normal=context.normalized
    issued,_=clock(signal.issued_at)
    available,_=clock(signal.available_at)
    if normal.arrival_ns>=issued:
        return "evidence_not_before_issue"
    if (signal.evidence_sha256!=normal.content_sha256 or signal.evidence_event_at!=context.paper.event_at
            or signal.evidence_observed_at!=context.paper.observed_at):
        return "evidence_identity_mismatch"
    if available-normal.event_ns>_max_age(fixture,stream):
        return "stale_evidence"
    if signal.limit_cents%stream.paper_tick_cents_per_lot:
        return "off_tick_signal"
    return None


def _exposure_gate(fixture,engine,chosen,by_symbol,latest,at,*,candidate_symbol=None):
    symbols={k for k,v in engine.ledger.holdings.items() if v}
    symbols|={o.instruction.symbol for o in engine.orders.values()
              if o.state in OPEN_STATES and o.instruction.side=="buy"}
    if candidate_symbol is not None:
        symbols.add(candidate_symbol)
    for symbol in sorted(symbols):
        key=by_symbol[symbol]
        context=latest.get(key)
        if context is None or context.paper is None or context.normalized is None:
            return "shared_exposure_quote_unusable"
        if not 0<=at-context.normalized.event_ns<=_max_age(fixture,chosen[key]):
            return "shared_exposure_quote_stale"
    return None


def schedule(fixture:Fixture,quote_fixture:QuoteFixture)->Witness:
    chosen,selected=_select(fixture,quote_fixture)
    by_symbol={s.paper_symbol:k for k,s in chosen.items()}
    engine=PaperEngine(tuple(Instrument(s.paper_symbol,s.native_units_per_paper_lot,
                                       s.paper_tick_cents_per_lot,"USD") for s in chosen.values()),fixture.policy)
    quotes,admissions,projections=_quotes(chosen,selected)
    signals,late=_signals(fixture)
    times={}
    for quote in quotes:
        times.setdefault(quote.at_ns,{"quotes":[],"signals":[]})["quotes"].append(quote)
    for sig in signals:
        times.setdefault(sig.at_ns,{"quotes":[],"signals":[]})["signals"].append(sig)
    counts=Counter()
    risk_counts=Counter()
    paper_counts={k:Counter() for k in chosen}
    instrument_totals={k:Counter() for k in chosen}
    paper_events=[]
    decisions=[]
    latest={}
    known_gross=[]
    gross_unknown=0
    collision_groups=0
    same_time_no_fill=0

    def record(signal,label,reason=None):
        counts[label]+=1
        decisions.append({"signal_id":signal.signal_id,"available_at":signal.available_at,
                          "identity_sha256":signal.content_sha256,"status":label,"reason":reason})

    def apply(event):
        nonlocal gross_unknown
        result=engine.apply(event)
        paper_events.append({"event":event_document(event),"result":result})
        value=gross_proxy(engine.ledger,engine.orders.values(),engine.quotes,engine.policy,engine.clock)
        if value is None:
            gross_unknown+=1
        else:
            known_gross.append(value)
        return result

    def block(context,label):
        if context.paper is not None:
            paper_counts[context.stream_id][label]+=1
        if context.status not in DUPLICATE_QUOTES:
            latest[context.stream_id]=QuoteContext(context.stream_id,context.at_ns,context.status,
                                                    context.normalized,label,None)

    def observe(context):
        nonlocal same_time_no_fill
        key=context.stream_id
        if context.status in DUPLICATE_QUOTES:
            return
        latest[key]=context
        p=context.paper
        if p is None:
            return
        pending_buy=any(o.state in OPEN_STATES and o.instruction.symbol==p.symbol
                        and o.instruction.side=="buy" for o in engine.orders.values())
        if pending_buy and (gate:=_exposure_gate(fixture,engine,chosen,by_symbol,latest,context.at_ns)):
            # Do not feed a potentially fill-generating quote when another
            # held/pending instrument's latest source observation is unusable.
            # No fabricated mark or altered capacity/clock; conservative
            # suppression may also postpone a same-instrument sale.
            block(context,gate)
            return
        tied={o.order_id for o in engine.orders.values() if o.state in OPEN_STATES
              and o.instruction.symbol==p.symbol and o.instruction.at==p.event_at}
        result=apply(p)
        for fill in result["fills"]:
            order=engine.orders[fill["order_id"]]
            if fill["symbol"]!=p.symbol or order.instruction.symbol!=p.symbol or p.event_at<=order.instruction.at:
                raise ArithmeticError("cross-instrument or noncausal fill")
            values=instrument_totals[key]
            side=fill["side"]
            values[f"{side}_filled_lots"]+=fill["lots"]
            values[f"{side}_principal_cents"]+=fill["gross_cents"]
            values["fees_cents"]+=fill["fee_cents"]
            values["fill_events"]+=1
        if tied.intersection(f["order_id"] for f in result["fills"]):
            raise ArithmeticError("same-market-clock fill")
        same_time_no_fill+=len(tied)
        paper_counts[key]["applied"]+=1

    for at,group in sorted(times.items()):
        observations=group["quotes"]
        valid=[]
        for item in group["signals"]:
            if item.preliminary is not None:
                record(item.signal,item.preliminary)
            else:
                valid.append(item.signal)
        halts=[s for s in valid if s.action=="halt"]
        submissions=[s for s in valid if s.action=="submit"]
        if halts and not engine.halted:
            first=halts[0]
            apply(Halt(first.signal_id,first.available_at))
            record(first,"halted")
            for h in halts[1:]:
                record(h,"redundant_halt")
            for s in submissions:
                record(s,"halt_priority_collision")
            for o in observations:
                block(o,"halt_tie_suppression")
            continue
        for h in halts:
            record(h,"redundant_halt")
        if len(observations)>1:
            collision_groups+=1
            for o in observations:
                block(o,"global_quote_clock_collision")
        elif observations:
            observe(observations[0])
        if observations:
            for s in submissions:
                record(s,"quote_clock_collision")
            continue
        if len(submissions)>1:
            for s in submissions:
                record(s,"signal_clock_collision")
            continue
        for s in submissions:
            stream=chosen[s.stream_id]
            why=_evidence(fixture,stream,s,latest.get(s.stream_id))
            if why is None and s.side=="buy":
                why=_exposure_gate(fixture,engine,chosen,by_symbol,latest,at,candidate_symbol=stream.paper_symbol)
            if why is not None:
                record(s,why)
                continue
            result=apply(Submit(s.signal_id,s.available_at,stream.paper_symbol,s.side,s.lots,s.limit_cents,s.tif))
            if result["result"]=="rejected":
                risk_counts[result["reason"]]+=1
                record(s,"paper_risk_rejected",result["reason"])
            elif result["result"]=="open":
                record(s,"paper_submitted")
            else:
                raise ArithmeticError("unexpected shared paper order result")
    for item in late:
        record(item.signal,item.preliminary)
    if sum(counts.values())!=len(fixture.signals) or sum(sum(c.values()) for c in admissions.values())!=len(selected):
        raise ArithmeticError("complete input accounting failed")
    summary=engine.summary()
    end=max(times,default=None)
    terminal_nav=engine.ledger.cash
    rows=[]
    for key,stream in sorted(chosen.items()):
        values=instrument_totals[key]
        holdings=engine.ledger.holdings.get(stream.paper_symbol,0)
        if holdings!=values["buy_filled_lots"]-values["sell_filled_lots"]:
            raise ArithmeticError("per-instrument quantity reconciliation failed")
        context=latest.get(key)
        if holdings:
            if (context is None or context.paper is None or context.normalized is None
                    or not 0<=end-context.normalized.event_ns<=_max_age(fixture,stream)):
                terminal_nav=None
            elif terminal_nav is not None:
                terminal_nav+=holdings*context.paper.bid_cents
        if sum(projections[key].values())!=admissions[key]["admitted"] or sum(paper_counts[key].values())!=projections[key]["converted"]:
            raise ArithmeticError("per-instrument quote projection accounting failed")
        rows.append({"stream_id":key,"source":stream.source,"schema":stream.schema,"feed":stream.feed,
                     "size_unit_contract":stream.size_unit_contract,
                     "admission_counts":{k:admissions[key][k] for k in QUOTE_CODES},
                     "projection_counts":{k:projections[key][k] for k in PAPER_CODES},
                     "paper_quote_outcomes":dict(sorted(paper_counts[key].items())),
                     "buy_filled_lots":values["buy_filled_lots"],"sell_filled_lots":values["sell_filled_lots"],
                     "buy_principal_cents":values["buy_principal_cents"],"sell_principal_cents":values["sell_principal_cents"],
                     "fees_cents":values["fees_cents"],"fill_events":values["fill_events"],
                     "ending_lots":holdings,"reserved_sell_lots":engine.ledger.reserved_lots(engine.orders.values(),stream.paper_symbol)})
    for key,paper_key in (("buy_principal_cents","principal_buy_cents"),("sell_principal_cents","principal_sell_cents"),
                          ("fees_cents","fees_cents"),("fill_events","fill_events")):
        if sum(row[key] for row in rows)!=summary[paper_key]:
            raise ArithmeticError("per-instrument aggregate money/fill identity failed")
    body={
        "schema":"quantai.multi-paper.receipt.v1","mode":"generated-offline-multi-paper",
        "scope":"Generated fixed signal intent and quote capacity only; no broker, real orders, actual fills or alpha claims.",
        "signal_fixture_sha256":sha(fixture.document()),"quote_fixture_sha256":fixture.quote_fixture_sha256,
        "quote_fixture_file_sha256":fixture.quote_fixture_file_sha256,
        "selected_quote_envelopes":len(selected),"ignored_other_stream_envelopes":len(quote_fixture.envelopes)-len(selected),
        "signals":len(fixture.signals),"signal_counts":{k:counts[k] for k in SIGNAL_CODES},
        "paper_risk_reasons":dict(sorted(risk_counts.items())),
        "global_quote_collision_groups":collision_groups,
        "same_market_time_open_order_observations_no_fill":same_time_no_fill,
        "processed_engine_gross_proxy":{"known_samples":len(known_gross),"unknown_samples":gross_unknown,
                                        "max_known_cents":max(known_gross,default=None)},
        "shared_policy":{"max_gross_cents":fixture.policy.max_gross_cents,
                         "max_positions":fixture.policy.max_positions,"max_open_orders":fixture.policy.max_open_orders},
        "mapped_instruments":rows,"paper_summary_at_last_engine_event":summary,
        "last_engine_clock":engine.clock,"last_chronological_input_ns":str(end) if end is not None else None,
        "forward_terminal_nav_cents":terminal_nav,"decision_trace_sha256":sha(decisions),
        "paper_event_trace_sha256":sha(paper_events),
    }
    return Witness({**body,"receipt_sha256":sha(body)},tuple(decisions),tuple(paper_events))
