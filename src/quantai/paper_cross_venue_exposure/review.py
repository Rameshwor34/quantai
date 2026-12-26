"""Independently verified local ledgers and conservative exposure intervals."""
from __future__ import annotations

import hashlib
from collections import Counter

from quantai.paper_status_reconciliation.ledger import audit_prefix, reconstruct
from quantai.paper_status_reconciliation.replay import Venue, replay
from quantai.paper_status_reconciliation.replay import study as status_study
from quantai.quote_stream.model import NS, canonical, clock, sha

from .model import normalize_minor, parse_plan

OPEN={"submit","ack","partial"}


def _local(v,at,age):
    cfg={"initial_cash_cents":v["initial_cash_minor"],"symbols":v["symbols"]}
    all_rows=[normalize_minor(e) for e in v["events"]]
    full,_=reconstruct(cfg,all_rows)
    audit_prefix(cfg,all_rows,full)
    expected={"cash_minor":full["cash_cents"],"holdings_lots":full["holdings_lots"],
              "fees_minor":full["fees_cents"],"filled_lots":full["filled_lots"]}
    if expected!=v["expected_full_ledger"]:
        raise ValueError("independent local currency expected ledger differs")
    rows=[normalize_minor(e) for e in v["events"] if clock(e["observed_at"])[0]<=at]
    ledger,orders=reconstruct(cfg,rows)
    audit_prefix(cfg,rows,ledger)
    eligible=[w for w in v["watermarks"] if clock(w["observed_at"])[0]<=at]
    certain=False
    if eligible:
        w=eligible[-1]
        when=clock(w["source_at"])[0]
        certain=(w["through_sequence"]==len(rows) and 0<=at-when<=age and
                 (not rows or clock(rows[-1]["source_at"])[0]<=when))
    return ledger,orders,rows,certain,False


def _usd(data,sequence,at):
    frames=data["frames"]
    if sequence>len(frames) or clock(frames[sequence-1]["observed_at"])[0]>at:
        raise ValueError("assessment uses unavailable future wire")
    if sequence<len(frames) and clock(frames[sequence]["observed_at"])[0]<at:
        raise ValueError("assessment omits earlier available wire")
    venues={v["venue"]:Venue(v) for v in data["venues"]}
    for f in frames[:sequence]:
        if f["kind"]!="review":
            venues[f["venue"]].apply(f)
    age=data["watermark_max_age_seconds"]*NS
    prior,_=replay(data,sequence)
    # M1680 summary is calculated at final wire observation time. Verify
    # prefix ledger evidence and recompute explicit freshness at assessment.
    out={}
    for k,v in venues.items():
        ledger=v.ledger
        if ledger!=prior["venue_summaries"][k]["known_prefix_ledger"]:
            raise ArithmeticError("independent USD venue source prefix differs")
        audit_prefix(v.config,v.known,ledger)
        out[k]=(ledger,v.orders,v.known,v.complete_at(at,age),v.tainted)
    return out


def _mark(marks,venue,symbol,at,age):
    rows=[m for m in marks if m["venue"]==venue and m["symbol"]==symbol and clock(m["observed_at"])[0]<=at]
    if not rows:
        return None
    m=rows[-1]
    if not 0<=at-clock(m["market_at"])[0]<=age:
        return None
    return m["minor_per_lot"]


def assess_venue(policy,evidence,marks,at,age):
    ledger,orders,rows,certain,tainted=evidence
    known_positions=ledger["holdings_lots"]
    symbols={v["symbol"]:v for v in policy["symbol_limits"]}
    if set(known_positions)!=set(symbols):
        raise ValueError("ledger and venue instrument scope differ")
    submitted=Counter()
    executed=Counter()
    known_reserve=Counter()
    pending_reserve=Counter()
    potential=Counter()
    for o in orders.values():
        symbol,side=o["symbol"],o["side"]
        if symbol not in symbols or (side=="buy" and o["limit"]>symbols[symbol]["buy_limit_minor"]):
            raise ValueError("known intent outside independent declared envelope")
        submitted[symbol,side]+=o["requested"]
        executed[symbol,side]+=o["filled"]
        if o["state"] in OPEN:
            remaining=o["requested"]-o["filled"]
            potential[symbol,side]+=remaining
            if side=="buy":
                obligation=remaining*(o["limit"]+symbols[symbol]["fee_cap_minor_per_lot"])
                (pending_reserve if o["state"]=="submit" else known_reserve)[symbol]+=obligation
    submits={r["order_id"]:r for r in rows if r["kind"]=="submit"}
    for r in rows:
        if r["kind"] in {"partial","executed"}:
            symbol=submits[r["order_id"]]["symbol"]
            if r["fee_cents"]>r["lots"]*symbols[symbol]["fee_cap_minor_per_lot"]:
                raise ValueError("known generated fee exceeds independent envelope")
    bounds=[]
    for key,s in sorted(symbols.items()):
        if submitted[key,"buy"]>s["authorized_buy_lots"] or submitted[key,"sell"]>s["authorized_sell_lots"]:
            raise ValueError("known submitted lots exceed declared independent envelope")
        # When coverage is uncertain but not contradictory, the closed
        # generated authorization envelope is a conditional bound, not a
        # claim an actual venue enforced it or current holdings are known.
        if tainted:
            buy=sell=lower=upper=None
            basis="unknown_contradictory_source"
            obligation_upper=None
        elif certain:
            buy,sell=potential[key,"buy"],potential[key,"sell"]
            lower=max(0,known_positions[key]-sell)
            upper=known_positions[key]+buy
            basis="fresh_confirmed_prefix_and_known_open_or_pending_intents"
            obligation_upper=known_reserve[key]+pending_reserve[key]
        else:
            buy=s["authorized_buy_lots"]-executed[key,"buy"]
            sell=s["authorized_sell_lots"]-executed[key,"sell"]
            lower=max(0,known_positions[key]-sell)
            upper=known_positions[key]+buy
            obligation_upper=buy*(s["buy_limit_minor"]+s["fee_cap_minor_per_lot"])
            basis="conditional_closed_generated_authorization_envelope"
        mark=_mark(marks,policy["venue"],key,at,age)
        bounds.append({"symbol":key,"basis":basis,"historical_prefix_held_lots":known_positions[key],
                       "current_held_lots":known_positions[key] if certain else None,
                       "guaranteed_lower_lots_within_stated_model":lower,"possible_upper_lots_within_stated_model":upper,
                       "additional_buy_lots_upper":buy,"additional_sell_lots_upper":sell,
                       "fresh_generated_mark_available":mark is not None,
                       "gross_lower_minor":None if mark is None or lower is None else lower*mark,
                       "gross_upper_minor":None if mark is None or upper is None else upper*mark,
                       "historical_accepted_buy_obligation_upper_minor":known_reserve[key],
                       "known_pending_buy_obligation_upper_minor":pending_reserve[key],
                       "possible_buy_obligation_lower_minor":0 if obligation_upper is not None else None,
                       "possible_buy_obligation_upper_minor":obligation_upper})
    gross=aggregate(bounds,"gross_lower_minor","gross_upper_minor")
    reserve=aggregate(bounds,"possible_buy_obligation_lower_minor","possible_buy_obligation_upper_minor")
    # Historical prefix obligations are a computed scenario cap, not broker
    # reservations. Cash suitability only evaluated on fresh complete ledger.
    cash_fit=(reserve["upper_minor"]<=ledger["cash_cents"] if certain and reserve["upper_minor"] is not None else None)
    return {"venue":policy["venue"],"currency":policy["currency"],"fresh_complete_ledger":certain,
            "contradiction_quarantine":tainted,"known_prefix_ledger_sha256":sha(ledger),
            "known_event_rows":len(rows),"independent_ledger_audit":True,
            "symbol_bounds":bounds,"gross_exposure":gross,"buy_obligation":reserve,
            "gross_limit_status":limit(gross,policy["gross_limit_minor"]),
            "reservation_limit_status":limit(reserve,policy["reservation_limit_minor"]),
            "isolated_cash_covers_possible_buy_obligation":cash_fit,
            "actual_reservation_or_execution_claimed":False}


def aggregate(values,lower,upper):
    a=[r[lower] for r in values]
    b=[r[upper] for r in values]
    return {"lower_minor":None if any(v is None for v in a) else sum(a),
            "upper_minor":None if any(v is None for v in b) else sum(b),
            "known_lower_contribution_minor":sum(v for v in a if v is not None),
            "unknown_component_count":sum(v is None for v in b)}


def limit(bounds,cap):
    low,high=bounds["lower_minor"],bounds["upper_minor"]
    if (low is not None and low>cap) or bounds["known_lower_contribution_minor"]>cap:
        status="lower_bound_exceeds_declared_limit"
    elif high is not None and high>cap:
        status="possible_upper_bound_exceeds_declared_limit"
    elif high is None:
        status="unknown_incomplete_exposure"
    else:
        status="within_declared_bound"
    return {"limit_minor":cap,"status":status}


def assess(plan,data,point):
    at=clock(point["as_of"])[0]
    age=plan["mark_max_age_seconds"]*NS
    values=_usd(data,point["wire_sequence"],at)
    for v in plan["local_ledgers"]:
        if v["venue"] in values:
            raise ValueError("local currency ledger overlaps existing USD status venue")
        values[v["venue"]]=_local(v,at,age)
    policies={v["venue"]:v for v in plan["venue_policies"]}
    if set(values)!=set(policies) or any(policies[v["venue"]]["currency"]!="USD" for v in data["venues"]):
        raise ValueError("source venue mapping must preserve USD and explicitly declare all local currencies")
    venues=[assess_venue(policies[k],values[k],plan["marks"],at,age) for k in sorted(values)]
    currencies=[]
    for c in plan["currencies"]:
        rows=[v for v in venues if v["currency"]==c["currency"]]
        if not rows:
            raise ValueError("declared currency lacks venue evidence")
        gross=aggregate([v["gross_exposure"] for v in rows],"lower_minor","upper_minor")
        gross["known_lower_contribution_minor"]=sum(v["gross_exposure"]["known_lower_contribution_minor"] for v in rows)
        reserve=aggregate([v["buy_obligation"] for v in rows],"lower_minor","upper_minor")
        reserve["known_lower_contribution_minor"]=sum(v["buy_obligation"]["known_lower_contribution_minor"] for v in rows)
        currencies.append({"currency":c["currency"],"minor_digits":c["minor_digits"],"gross":gross,
                           "buy_obligation":reserve,"gross_limit_status":limit(gross,c["gross_limit_minor"]),
                           "reservation_limit_status":limit(reserve,c["reservation_limit_minor"])})
    intent_scopes=Counter(o["intent_id"] for _,orders,_,_,_ in values.values() for o in orders.values())
    duplicate_intents=sum(v>1 for v in intent_scopes.values())
    conditions={"no_cross_venue_duplicate_logical_intent":duplicate_intents==0,
                "all_source_ledgers_fresh_complete":all(v["fresh_complete_ledger"] for v in venues),
                "all_venue_gross_limits_within_bound":all(v["gross_limit_status"]["status"]=="within_declared_bound" for v in venues),
                "all_reservation_limits_within_bound":all(v["reservation_limit_status"]["status"]=="within_declared_bound" for v in venues),
                "all_currency_gross_limits_within_bound":all(v["gross_limit_status"]["status"]=="within_declared_bound" for v in currencies),
                "all_currency_reservation_limits_within_bound":all(v["reservation_limit_status"]["status"]=="within_declared_bound" for v in currencies),
                "all_isolated_cash_checks_pass":all(v["isolated_cash_covers_possible_buy_obligation"] is True for v in venues)}
    return {"wire_sequence":point["wire_sequence"],"assessment_ns":str(at),"venues":venues,"currency_gross_buckets":currencies,
            "cross_venue_duplicate_logical_intent_count":duplicate_intents,
            "conditions":conditions,"review_status":"eligible_for_manual_exposure_review_only" if all(conditions.values()) else "hold_unknown_or_limit_condition",
            "actual_execution_authorized":False,"cross_currency_netting_or_fx_performed":False}


def study(plan,data,fixture_pin,expected_status_receipt):
    parse_plan(plan)
    if (plan["status_fixture_file_sha256"]!=fixture_pin or plan["status_receipt_sha256"]!=expected_status_receipt
            or hashlib.sha256(canonical(data)+b"\n").hexdigest()!=fixture_pin):
        raise ValueError("independent generated status source pins differ")
    source=status_study(data)
    if source["receipt_sha256"]!=expected_status_receipt:
        raise ValueError("independently rederived M1680 receipt differs")
    assessments=[assess(plan,data,p) for p in plan["assessments"]]
    body={"schema":"quantai.cross-venue-exposure.receipt.v1",
          "scope":"Generated cross-venue/currency exposure reconciliation only; no actual reservation, FX conversion, brokerage, price forecast, trade or clearance.",
          "plan_sha256":sha(plan),"status_fixture_file_sha256":fixture_pin,"status_receipt_sha256":expected_status_receipt,
          "bound_semantics":"nonnegative long-only inventory; fresh known state plus possible open/pending fills; stale/gap conditional closed generated authorization envelope only; contradiction means unknown; no empirical guarantee",
          "reservation_semantics":"hypothetical upper principal plus declared fee cap, never actual broker reservation",
          "valuation_semantics":"fresh independently declared local mark, no cross-venue funds or FX/currency net",
          "assessment_count":len(assessments),"assessments":assessments,"actual_execution_implemented":False}
    return {**body,"receipt_sha256":sha(body)}
