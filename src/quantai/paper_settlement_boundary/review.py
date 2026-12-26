"""Independent fixed-fill obligations, observed settlements and cash/quantity conservation."""
from __future__ import annotations

import hashlib
from collections import Counter

from quantai.paper_action_entitlement.review import study as action_study
from quantai.paper_tiered_fee_parity.review import study as fee_study
from quantai.quote_stream.model import canonical, clock, sha

from .model import day, parse_fixture


def obligations(data,fee):
    tier=next((r for r in fee["fee_scenarios"] if r["scenario_id"]=="tiered"),None)
    if tier is None or not tier["fee_aware_same_fill_feasible"]:
        raise ValueError("exact feasible generated tiered source witness required")
    fills=tier["incremental_fill_fee_trace"]
    if len(fills)!=len(data["obligations"]):
        raise ValueError("explicit obligation coverage differs from fixed fills")
    markets={r["symbol"]:r for r in data["calendars"]}
    out={}
    for f,o in zip(fills,data["obligations"],strict=True):
        if f["symbol"] not in markets:
            raise ValueError("missing declared fictional market calendar")
        m=markets[f["symbol"]]
        trade_day=clock(f["at"])[1][:10]
        dates={r["date"]:r["open"] for r in m["sessions"]}
        later=[r["date"] for r in m["sessions"] if r["date"]>trade_day and r["open"]]
        lag=m["session_lag"]
        if (m["market"]!=o["market"] or not dates.get(trade_day) or len(later)<lag
                or o["due_date"]!=later[lag-1]):
            raise ValueError("explicit due date inconsistent with declared fictional session calendar")
        delta=(-f["principal_cents"] if f["side"]=="buy" else f["principal_cents"])-f["incremental_fee_cents"]
        if (f["side"]=="buy" and delta>=0) or (f["side"]=="sell" and delta<0):
            raise ValueError("unsupported fee/cash direction")
        out[o["fill_ordinal"]]={**f,"market":o["market"],"due_date":o["due_date"],"cash_delta_cents":delta}
    return out


def economic(r):
    return {k:v for k,v in r.items() if k!="observed_at"}


def evaluate_window(data,w,obs,opening_cash,action):
    at=clock(w["at"])[0]
    review_day=day(clock(w["at"])[1][:10])
    active={k:f for k,f in obs.items() if clock(f["at"])[0]<=at}
    rows=[r for r in data["settlement_observations"] if clock(r["observed_at"])[0]<=at]
    unique={}
    conflicts=set()
    counts=Counter()
    for r in rows:
        k=r["id"]
        if k in unique:
            if economic(unique[k])==economic(r):
                counts["idempotent_settlement_redelivery"]+=1
            else:
                conflicts.add(k)
                counts["conflicting_settlement_identity"]+=1
        else:
            unique[k]=r
    # Retain explicit delivery ordering, rather than sort and silently repair
    # late contradictory source histories within an obligation.
    sessions={m["market"]:{r["date"]:r["open"] for r in m["sessions"]} for m in data["calendars"]}
    settled=set()
    failed=set()
    unknown=set()
    last_source={}
    units=Counter({s["symbol"]:0 for s in data["calendars"]})
    economic_units=Counter(units)
    cash=opening_cash
    econ_cash=opening_cash
    for f in active.values():
        econ_cash+=f["cash_delta_cents"]
        economic_units[f["symbol"]]+=f["units"] if f["side"]=="buy" else -f["units"]
    for k,r in unique.items():
        n=r["fill_ordinal"]
        f=active.get(n)
        source=clock(r["source_at"])[0]
        if (k in conflicts or f is None or n in unknown or (f is not None and
                (r["symbol"]!=f["symbol"] or r["side"]!=f["side"] or source<clock(f["at"])[0]
                 or day(clock(r["source_at"])[1][:10])<day(f["due_date"])
                 or not sessions[f["market"]].get(clock(r["source_at"])[1][:10],False)))
                or (n in last_source and source<last_source[n])):
            unknown.add(n)
            counts["settlement_scope_clock_or_identity_unknown"]+=1
            continue
        last_source[n]=source
        if n in settled:
            unknown.add(n)
            counts["distinct_claim_after_settlement_unknown"]+=1
            continue
        if r["status"]=="failed":
            failed.add(n)
            counts["explicit_failed_settlement_no_transfer"]+=1
            continue
        if r["units"]!=f["units"] or r["cash_delta_cents"]!=f["cash_delta_cents"]:
            unknown.add(n)
            counts["explicit_settlement_amount_or_units_discrepancy"]+=1
            continue
        updated=units[f["symbol"]]+(f["units"] if f["side"]=="buy" else -f["units"])
        if updated<0 or cash+f["cash_delta_cents"]<0:
            unknown.add(n)
            counts["settlement_inventory_or_cash_feasibility_unknown"]+=1
            continue
        units[f["symbol"]]=updated
        cash+=f["cash_delta_cents"]
        settled.add(n)
        if n in failed:
            counts["observed_recovery_after_failed_settlement"]+=1
        counts["explicit_settlement_transfer_matched"]+=1
    pending=set(active)-settled
    payables=sum(-active[n]["cash_delta_cents"] for n in pending if active[n]["cash_delta_cents"]<0)
    receivables=sum(active[n]["cash_delta_cents"] for n in pending if active[n]["cash_delta_cents"]>0)
    pending_units=Counter()
    for n in pending:
        f=active[n]
        pending_units[f["symbol"]]+=f["units"] if f["side"]=="buy" else -f["units"]
    if cash-payables+receivables!=econ_cash or any(units[s]+pending_units[s]!=economic_units[s] for s in units):
        raise ArithmeticError("trade/settled/pending cash or unit conservation differs")
    # These are generated cash classifications, not buying power or netting
    # across markets. Gross payables and receivables retained separately.
    buckets=[]
    for m in data["calendars"]:
        ks=[n for n in pending if active[n]["market"]==m["market"]]
        buckets.append({"market":m["market"],"pending_payable_cents":sum(-active[n]["cash_delta_cents"] for n in ks if active[n]["cash_delta_cents"]<0),
                        "pending_receivable_cents":sum(active[n]["cash_delta_cents"] for n in ks if active[n]["cash_delta_cents"]>0)})
    if sum(x["pending_payable_cents"] for x in buckets)!=payables or sum(x["pending_receivable_cents"] for x in buckets)!=receivables:
        raise ArithmeticError("market cash bucket conservation differs")
    earlier=[r for r in action["windows"] if clock(r["review_at"])[0]<=at]
    last=earlier[-1] if earlier else None
    # Prior action review assumes settled opening before our independently
    # observed delayed settlement. Explicitly not composable; retain historical
    # action review evidence separately and do not credit its cash or rights.
    separate=None if last is None else {"historical_review_at":last["review_at"],"review_sha256":sha(last),
                                       "explicit_action_cash_credits_not_included_cents":last["explicit_cash_credits_diagnostic_cents"],
                                       "unpaid_dividend_entitlement_not_included_cents":sum(v["amount_cents"] for v in last["unpaid_dividend_entitlements"])}
    complete=w["settlement_coverage"]=="complete_generated_scope" and not unknown and not conflicts
    overdue=sum(review_day>day(active[n]["due_date"]) for n in pending)
    return {"review_id":w["id"],"review_at":clock(w["at"])[1],"settlement_coverage":w["settlement_coverage"],
            "observed_receipt_prefix_sha256":sha(rows),"observed_receipt_rows":len(rows),"active_trade_obligations":len(active),
            "matched_settlement_count":len(settled),"pending_obligation_count":len(pending),
            "pending_failed_obligation_count":len(failed&pending),"pending_past_due_date_count":overdue,
            "unknown_obligation_count":len(unknown),"outcome_counts":dict(sorted(counts.items())),
            "trade_economic_cash_cents":econ_cash,"settled_cash_diagnostic_cents":cash,
            "pending_gross_payable_cents":payables,"pending_gross_receivable_cents":receivables,
            "pending_by_market":buckets,"settled_units_diagnostic":dict(sorted(units.items())),
            "trade_economic_units":dict(sorted(economic_units.items())),"pending_net_units":{s:pending_units[s] for s in sorted(units)},
            "exact_cash_and_units_conservation":True,
            "conditional_generated_settled_ledger":None if not complete else {"cash_cents":cash,"units":dict(sorted(units.items()))},
            "corporate_action_historical_review_separate":separate,"corporate_action_cash_or_units_merged":False,
            "buying_power_or_available_cash_inferred":False}


def study(data,fixture_pin,fee_data,fee_pin,action_data,action_pin):
    parse_fixture(data)
    if hashlib.sha256(canonical(data)+b"\n").hexdigest()!=fixture_pin:
        raise ValueError("independent settlement fixture differs")
    if (data["fee_source_file_sha256"],data["action_source_file_sha256"])!=(fee_pin,action_pin):
        raise ValueError("independent source file pins differ")
    fee=fee_study(fee_data,fee_pin)
    action=action_study(action_data,action_pin,fee_data,fee_pin)
    if (fee["receipt_sha256"],action["receipt_sha256"])!=(data["fee_source_receipt_sha256"],data["action_source_receipt_sha256"]):
        raise ValueError("independently rederived predecessor receipt differs")
    obs=obligations(data,fee)
    final_tier=next(r for r in fee["fee_scenarios"] if r["scenario_id"]=="tiered")["fee_aware_ledger"]
    final_units=Counter({m["symbol"]:0 for m in data["calendars"]})
    for f in obs.values():
        final_units[f["symbol"]]+=f["units"] if f["side"]=="buy" else -f["units"]
    if (dict(final_units)!=final_tier["holdings_source_units"]
            or fee_data["initial_cash_cents"]+sum(f["cash_delta_cents"] for f in obs.values())!=final_tier["cash_cents"]):
        raise ArithmeticError("full economic obligations differ from fixed-fill source ledger")
    # Generated action opening scope is intentionally incompatible: all
    # stated trade fills have due dates strictly after that assumed opening.
    opening_day=clock(action_data["opening"]["at"])[1][:10]
    if not all(f["due_date"]>opening_day for f in obs.values()):
        raise ValueError("fixture does not establish explicit action opening incompatibility")
    rows=[evaluate_window(data,w,obs,fee_data["initial_cash_cents"],action) for w in data["reviews"]]
    body={"schema":"quantai.generated-settlement-boundary.receipt.v1","scope":"generated-only trade cash vs explicitly observed settlement",
          "fixture_file_sha256":fixture_pin,"fee_source_receipt_sha256":fee["receipt_sha256"],
          "action_source_receipt_sha256":action["receipt_sha256"],"calendar_is_fictional":True,
          "settlement_clock_inferred":False,"action_opening_scope_incompatible_with_delayed_settlement":True,
          "windows":rows,"actual_account_access":False,"actual_order_authorized":False}
    return {**body,"receipt_sha256":sha(body)}
