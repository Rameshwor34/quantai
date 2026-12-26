"""Fixed stress grid with exact causal prefix and observed-holdout accounting."""
from __future__ import annotations

import hashlib
from dataclasses import replace

from quantai.multi_paper.schedule import schedule
from quantai.paper.model import event_document
from quantai.quote_stream.model import NS, canonical, clock, normalize, sha
from quantai.quote_stream.paper_adapter import project_quote

from .transform import _rebind, transform

SCOPE=("Fixed generated sensitivity grid, no model/strategy selection, actual market evidence, live orders, "
       "profitability recommendation, broker, or verified liquidity. Holdout is a declared generated suffix only.")


def _file_pin(document,expected):
    raw=canonical(document)
    return expected in {hashlib.sha256(raw).hexdigest(),hashlib.sha256(raw+b"\n").hexdigest()}


def _prefix_count(values,cut):
    count=next((i for i,t in enumerate(values) if t>cut),len(values))
    if not count or any(t<=cut for t in values[count:]):
        raise ValueError("cutoff must identify complete contiguous arrival prefix")
    return count


def prefix_pair(signals,quotes,cut):
    ns=_prefix_count([clock(v.available_at)[0] for v in signals.signals],cut)
    nq=_prefix_count([clock(v.arrival_at)[0] for v in quotes.envelopes],cut)
    q=replace(quotes,envelopes=quotes.envelopes[:nq])
    s=_rebind(signals,q,signals=signals.signals[:ns])
    return s,q


def _chron(witness):
    return tuple(v for v in witness.decision_trace if v["status"]!="signal_arrival_out_of_order")


def _late(witness):
    return tuple(v for v in witness.decision_trace if v["status"]=="signal_arrival_out_of_order")


def _prefix_proof(pre,full):
    if (_chron(pre)!=_chron(full)[:len(_chron(pre))] or _late(pre)!=_late(full)[:len(_late(pre))]
            or pre.paper_trace!=full.paper_trace[:len(pre.paper_trace)]):
        raise ArithmeticError("stress scenario cutoff changed earlier causal trace")
    return {"chronological_decision_prefix_equal":True,"late_rejection_prefix_equal":True,
            "paper_event_prefix_equal":True,"prefix_decision_count":len(pre.decision_trace),
            "prefix_paper_event_count":len(pre.paper_trace)}


def audit_paper_events(signals,quotes,witness,cut):
    """Independently check applied quote membership, fill clocks and per-side bounds."""
    selected={m.stream_id for m in signals.mappings}
    streams={s.stream_id:s for s in quotes.streams if s.stream_id in selected}
    by_symbol={s.paper_symbol:s for s in streams.values()}
    # Independent superset of structurally valid fresh projectable quote
    # events. The scheduler additionally applies chronology, duplicates,
    # source collision and shared exposure gates; no applied quote can lack a
    # matching exact current transformed input.
    eligible=set()
    for envelope in quotes.envelopes:
        stream=streams.get(envelope.stream_id)
        if stream is None:
            continue
        try:
            normal=normalize(stream,envelope)
            _,paper=project_quote(stream,normal)
        except (ValueError,ArithmeticError):
            continue
        if paper is not None:
            eligible.add(sha(event_document(paper)))
    submits={}
    total_fills=0
    holdout_fills=0
    holdout_symbols={k:0 for k in selected}
    checked_quotes=0
    native_stale_quotes=0
    for row in witness.paper_trace:
        event=row["event"]
        fills=row["result"]["fills"]
        if event["kind"]=="submit":
            submits[event["command_id"]]=event
        if event["kind"]!="quote":
            if fills:
                raise ArithmeticError("fill outside quote event")
            continue
        checked_quotes+=1
        if sha(event) not in eligible:
            raise ArithmeticError("applied quote lacks exact transformed input")
        stream=by_symbol[event["symbol"]]
        event_ns,_=clock(event["event_at"])
        observed_ns,_=clock(event["observed_at"])
        if not 0<=observed_ns-event_ns<=stream.max_age_ns:
            raise ArithmeticError("stale or future applied quote")
        if observed_ns-event_ns>signals.policy.max_quote_age_seconds*NS:
            native_stale_quotes+=1
            if fills:
                raise ArithmeticError("fill on stale native paper quote")
        sides={"buy":0,"sell":0}
        for fill in fills:
            instruction=submits[fill["order_id"]]
            if (instruction["symbol"]!=event["symbol"] or fill["symbol"]!=event["symbol"]
                    or fill["side"]!=instruction["side"] or event["event_at"]<=instruction["at"]):
                raise ArithmeticError("cross-symbol or noncausal fill")
            side=fill["side"]
            price=event["ask_cents"] if side=="buy" else event["bid_cents"]
            if (fill["price_cents"]!=price or fill["gross_cents"]!=fill["lots"]*price
                    or fill["fee_cents"]!=fill["lots"]*signals.policy.fee_cents_per_lot):
                raise ArithmeticError("per-fill arithmetic mismatch")
            if (side=="buy" and price>instruction["limit_cents"]) or (side=="sell" and price<instruction["limit_cents"]):
                raise ArithmeticError("fill violates order limit")
            sides[side]+=fill["lots"]
            total_fills+=1
            if observed_ns>cut:
                holdout_fills+=1
                holdout_symbols[stream.stream_id]+=1
        if sides["buy"]>event["ask_capacity_lots"] or sides["sell"]>event["bid_capacity_lots"]:
            raise ArithmeticError("fill exceeded stipulated side capacity")
    summary=witness.receipt["paper_summary_at_last_engine_event"]
    if total_fills!=summary["fill_events"]:
        raise ArithmeticError("independent fill count mismatch")
    return {"checked_applied_quotes":checked_quotes,"checked_fill_events":total_fills,
            "holdout_fill_events":holdout_fills,"holdout_fill_events_by_stream":dict(sorted(holdout_symbols.items())),
            "source_stale_or_missing_applied_quotes":0,"native_stale_applied_quotes_without_fills":native_stale_quotes,
            "native_stale_quote_fills":0,"noncausal_or_cross_symbol_fills":0,
            "side_capacity_breaches":0}


def _difference(pre,full,proof):
    a=pre.receipt["paper_summary_at_last_engine_event"]
    b=full.receipt["paper_summary_at_last_engine_event"]
    flow_keys=("principal_buy_cents","principal_sell_cents","fees_cents","filled_lots","fill_events")
    changes={k:b[k]-a[k] for k in flow_keys}
    if any(v<0 for v in changes.values()) or changes["fill_events"]!=proof["holdout_fill_events"]:
        raise ArithmeticError("holdout monotonic counters disagree")
    cash_change=b["ending_cash_cents"]-a["ending_cash_cents"]
    if cash_change!=-changes["principal_buy_cents"]+changes["principal_sell_cents"]-changes["fees_cents"]:
        raise ArithmeticError("holdout cash flow accounting mismatch")
    status={k:full.receipt["signal_counts"][k]-v for k,v in pre.receipt["signal_counts"].items()}
    if any(v<0 for v in status.values()):
        raise ArithmeticError("holdout signal status counter decreased")
    per_stream=[]
    for p,f in zip(pre.receipt["mapped_instruments"],full.receipt["mapped_instruments"],strict=True):
        if p["stream_id"]!=f["stream_id"]:
            raise ArithmeticError("holdout source mismatch")
        keys=("buy_filled_lots","sell_filled_lots","buy_principal_cents","sell_principal_cents","fees_cents","fill_events")
        diffs={k:f[k]-p[k] for k in keys}
        if (any(v<0 for v in diffs.values()) or diffs["fill_events"]!=proof["holdout_fill_events_by_stream"][f["stream_id"]]
                or f["ending_lots"]-p["ending_lots"]!=diffs["buy_filled_lots"]-diffs["sell_filled_lots"]):
            raise ArithmeticError("holdout per-stream quantity/fill accounting mismatch")
        per_stream.append({"stream_id":f["stream_id"],**diffs,"ending_lots_change":f["ending_lots"]-p["ending_lots"]})
    pa,pb=pre.receipt["forward_terminal_nav_cents"],full.receipt["forward_terminal_nav_cents"]
    return {"cash_change_cents":cash_change,**changes,"signal_status_counts":status,"instruments":per_stream,
            "source_aware_nav_change_cents":None if pa is None or pb is None else pb-pa}


def _stage_summary(witness):
    r=witness.receipt
    return {"receipt_sha256":r["receipt_sha256"],"decision_trace_sha256":r["decision_trace_sha256"],
            "paper_event_trace_sha256":r["paper_event_trace_sha256"],"signal_counts":r["signal_counts"],
            "paper_risk_reasons":r["paper_risk_reasons"],"mapped_instruments":r["mapped_instruments"],
            "processed_engine_gross_proxy":r["processed_engine_gross_proxy"],
            "paper_summary_at_last_engine_event":r["paper_summary_at_last_engine_event"],
            "forward_terminal_nav_cents":r["forward_terminal_nav_cents"],"last_engine_clock":r["last_engine_clock"],
            "global_quote_collision_groups":r["global_quote_collision_groups"]}


def run_study(plan,signals,quotes,signal_pin,quote_pin):
    if (plan.signal_file_sha256!=signal_pin or plan.quote_file_sha256!=quote_pin
            or not _file_pin(signals.document(),signal_pin) or not _file_pin(quotes.document(),quote_pin)
            or signals.quote_fixture_file_sha256!=quote_pin or signals.quote_fixture_sha256!=sha(quotes.document())):
        raise ValueError("stress plan exact source pair pins differ")
    cut,stamp=clock(plan.cutoff_at)
    results=[]
    baseline_prefix=None
    for case in plan.cases:
        s,q,change_counts=transform(signals,quotes,case)
        ps,pq=prefix_pair(s,q,cut)
        pre=schedule(ps,pq)
        if pre.receipt["last_chronological_input_ns"]!=str(cut):
            raise ValueError("cutoff must match a complete actual selected observation boundary")
        full=schedule(s,q)
        proof=_prefix_proof(pre,full)
        if baseline_prefix is None:
            baseline_prefix=pre
        elif not case.ex_ante_changed:
            if pre.paper_trace!=baseline_prefix.paper_trace or pre.decision_trace!=baseline_prefix.decision_trace:
                raise ArithmeticError("prospective-only case changed baseline prefix")
            proof["prospective_only_baseline_prefix_equal"]=True
        checks=audit_paper_events(s,q,full,cut)
        delta=_difference(pre,full,checks)
        results.append({"case":case.document(),"transformation_counts":change_counts,
                        "transformed_signal_sha256":sha(s.document()),"transformed_quote_sha256":sha(q.document()),
                        "prefix_proof":proof,"independent_fill_checks":checks,
                        "prefix":_stage_summary(pre),"full":_stage_summary(full),"observed_holdout":delta})
    body={"schema":"quantai.multi-paper.stress-receipt.v1","scope":SCOPE,
          "plan_sha256":sha(plan.document()),"signal_file_sha256":signal_pin,"quote_file_sha256":quote_pin,
          "cutoff_at":stamp,"cutoff_ns":str(cut),"cases_count":len(results),"selection_performed":False,
          "scenarios":results}
    return {**body,"receipt_sha256":sha(body)}
