"""Independent baseline shadow decision audit; no baseline mutation or fictitious fills."""
from __future__ import annotations

from collections import Counter

from quantai.multi_paper.schedule import schedule
from quantai.multi_paper_stress.study import _file_pin, _prefix_proof, audit_paper_events, prefix_pair
from quantai.multi_paper_tca.core import _latest, _source_contexts
from quantai.quote_stream.model import NS, clock, sha

from .breaker import Breaker, breached, portfolio_nav


def _at(event):
    return event["observed_at"] if event["kind"]=="quote" else event["at"]


def _ns(value):
    return clock(value)[0]


def audit(signals,quotes,limits,witness):
    audit_paper_events(signals,quotes,witness,-1)
    streams,contexts=_source_contexts(signals,quotes)
    by_symbol={v.paper_symbol:k for k,v in streams.items()}
    timeline={}
    # Native scheduler's chronological input groups include invalid and
    # duplicate observations; late-arriving rewrites are not clock advances.
    overall=None
    local={}
    for e in quotes.envelopes:
        if e.stream_id not in streams:
            continue
        ns=_ns(e.arrival_at)
        if overall is not None and ns<overall:
            continue
        overall=ns
        if e.stream_id in local and ns<=local[e.stream_id]:
            continue
        local[e.stream_id]=ns
        timeline[ns]=e.arrival_at
    for d in witness.decision_trace:
        if d["status"]!="signal_arrival_out_of_order":
            timeline[_ns(d["available_at"])]=d["available_at"]
    events={}
    for row in witness.paper_trace:
        ns=_ns(_at(row["event"]))
        if ns in events or ns not in timeline:
            raise ArithmeticError("unexpected native event clock")
        events[ns]=row
    if str(max(timeline))!=witness.receipt["last_chronological_input_ns"]:
        raise ArithmeticError("observed timeline diverges from native replay")
    cash=signals.policy.initial_cash_cents
    positions={s:0 for s in by_symbol}
    applied=Counter()
    breaker=Breaker(limits)
    trace=[]
    intent_counts=Counter()
    native_outcomes=Counter()
    fills_after_block=0
    principal_buy=principal_sell=fees=0

    def nav_at(ns):
        marks={}
        for symbol,key in by_symbol.items():
            ctx=_latest(contexts,key,ns,inclusive=True)
            if (ctx and ctx[1] is not None and ctx[2] is not None
                    and applied[sha(ctx[2])]==1
                    and 0<=ns-ctx[1].event_ns<=min(limits.mark_age_seconds*NS,
                                                  streams[key].max_age_ns,signals.policy.max_quote_age_seconds*NS)):
                marks[symbol]=ctx[2]["bid_cents"]
        return portfolio_nav(cash,positions,marks)

    for ns,stamp in sorted(timeline.items()):
        row=events.get(ns)
        event=None if row is None else row["event"]
        if event is not None and event["kind"]=="quote":
            applied[sha(event)]+=1
        before,missing_before=nav_at(ns)
        # Decision uses current observed quote and old holdings/cash only;
        # no fill outcome is used to decide whether it would be blocked.
        day=clock(stamp)[1][:10]
        reasons=[]
        if not breaker.allowed and breaker.last_ns is not None:
            reasons.append("prior_latch_or_pause")
        if before is None:
            reasons.append("missing_marks")
        elif before==0:
            reasons.append("zero_nav")
        else:
            if breaker.day==day and breaker.day_reference is not None and breached(
                    breaker.day_reference,before,limits.daily_loss_bps):
                reasons.append("daily_loss")
            if breaker.peak is not None and breached(breaker.peak,before,limits.peak_drawdown_bps):
                reasons.append("peak_drawdown")
        gate="would_block" if reasons else "would_allow"
        if event is not None and event["kind"]=="submit":
            intent_counts[gate]+=1
            native_outcomes[gate+":"+row["result"]["result"]]+=1
        fills=[] if row is None else row["result"]["fills"]
        if gate=="would_block":
            fills_after_block+=len(fills)
        for f in fills:
            symbol=f["symbol"]
            qty=f["lots"]
            fee=f["fee_cents"]
            gross=f["gross_cents"]
            fees+=fee
            if f["side"]=="buy":
                cash-=gross+fee
                positions[symbol]+=qty
                principal_buy+=gross
            elif f["side"]=="sell":
                cash+=gross-fee
                positions[symbol]-=qty
                principal_sell+=gross
            else:
                raise ArithmeticError("unknown baseline fill side")
            if cash<0 or positions[symbol]<0:
                raise ArithmeticError("baseline paper ledger underflow")
        after,missing_after=nav_at(ns)
        decision=breaker.observe(stamp,after,pre_nav=before)
        trace.append({**decision,"pre_baseline_nav_cents":before,"missing_before":list(missing_before),
                      "missing_after":list(missing_after),"shadow_gate":gate,"shadow_gate_reasons":reasons,
                      "baseline_native_event":None if event is None else event["kind"],
                      "baseline_fill_count":len(fills)})
    native=witness.receipt["paper_summary_at_last_engine_event"]
    if (cash!=native["ending_cash_cents"] or principal_buy!=native["principal_buy_cents"]
            or principal_sell!=native["principal_sell_cents"] or fees!=native["fees_cents"]
            or any(positions[v["paper_symbol"]]!=v["ending_lots"] for v in
                   ({**v,"paper_symbol":streams[v["stream_id"]].paper_symbol} for v in witness.receipt["mapped_instruments"]))):
        raise ArithmeticError("independent baseline ledger differs")
    counts=Counter(f for v in trace for f in v["flags"])
    known=[v["nav_cents"] for v in trace if v["nav_cents"] is not None]
    return {"baseline_receipt_sha256":witness.receipt["receipt_sha256"],"shadow_trace_sha256":sha(trace),
            "observations":len(trace),"known_nav_samples":len(known),"unknown_nav_samples":len(trace)-len(known),
            "min_known_nav_cents":min(known,default=None),"final_nav_cents":trace[-1]["nav_cents"],
            "last_gate_allows_next_intent":trace[-1]["allow_next_baseline_intent"],
            "flag_counts":dict(sorted(counts.items())),"native_submit_shadow_counts":dict(sorted(intent_counts.items())),
            "native_submit_shadow_by_baseline_result":dict(sorted(native_outcomes.items())),
            "baseline_fill_events_during_shadow_block":fills_after_block,
            "ending_baseline_cash_cents":cash,"ending_baseline_holdings_lots":positions,
            "baseline_fees_cents":fees,"baseline_ledger_reconciled":True},tuple(trace)


def recovery_oracle(limits):
    """Explicit direct generated NAV samples, not simulator output or market data."""
    values=(("2026-01-01T00:00:00Z",10000),("2026-01-01T00:00:01Z",9900),
            ("2026-01-01T00:00:02Z",10000),("2026-01-02T00:00:00Z",None),
            ("2026-01-02T00:00:01Z",10000),("2026-01-02T00:00:02Z",10000),
            ("2026-01-02T00:00:03Z",None),("2026-01-02T00:00:04Z",10000),
            ("2026-01-02T00:00:05Z",10000))
    b=Breaker(limits)
    samples=[b.observe(at,nav) for at,nav in values]
    return {"scope":"direct hand-generated NAV recovery oracle, not source or baseline market observations",
            "samples":len(samples),"allowed_vector":[v["allow_next_baseline_intent"] for v in samples],
            "trace_sha256":sha(samples)}


def run_audit(plan,signals,quotes,signal_pin,quote_pin):
    if (plan.signal_file_sha256!=signal_pin or plan.quote_file_sha256!=quote_pin
            or not _file_pin(signals.document(),signal_pin) or not _file_pin(quotes.document(),quote_pin)):
        raise ValueError("risk plan does not match independent source pins")
    cut,stamp=clock(plan.cutoff_at)
    ps,pq=prefix_pair(signals,quotes,cut)
    pre,full=schedule(ps,pq),schedule(signals,quotes)
    _prefix_proof(pre,full)
    if pre.receipt["last_chronological_input_ns"]!=str(cut):
        raise ValueError("cut must match actual prior observation boundary")
    a,p= audit(ps,pq,plan.limits,pre)
    b,f= audit(signals,quotes,plan.limits,full)
    if p!=f[:len(p)] or any(int(v["at_ns"])<=cut for v in f[len(p):]):
        raise ArithmeticError("future append changed shadow risk decision history")
    body={"schema":"quantai.paper-risk-audit.receipt.v1",
          "scope":"Hypothetical shadow audit only; baseline fills unchanged, no execution, recovery authority, broker or recommendations.",
          "plan_sha256":sha(plan.document()),"signal_file_sha256":signal_pin,"quote_file_sha256":quote_pin,
          "policy":plan.document()["limits"],"cutoff_at":stamp,
          "mark_definition":"latest comparable applied same-source fresh quote bid for each held lot, plus cash",
          "daily_reference":"first complete positive NAV observed each UTC day, not midnight settlement",
          "peak_reference":"running complete observed NAV high-water since research run start",
          "gate_scope":"all native submits, and baseline fills during blocked clock; no simulated liquidation or altered baseline",
          "prefix":a,"full":b,"causal_shadow_prefix_equal":True,"override_permitted":False,
          "recovery_oracle":recovery_oracle(plan.limits)}
    return {**body,"receipt_sha256":sha(body)}
