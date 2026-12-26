"""Observe two explicit generated FX cash legs, without executing any conversion."""
from __future__ import annotations

import hashlib
from collections import Counter
from fractions import Fraction

from quantai.quote_stream.model import canonical, clock, sha

from .model import parse_fixture


def economic(r):
    return {k:v for k,v in r.items() if k!="observed_at"}


def expected_destination(source_minor,source_digits,dest_digits,rate):
    return Fraction(source_minor*10**dest_digits,10**source_digits)*rate


def source_cash_bounds(opening,settled_legs):
    """Source-clock observed-leg feasibility, with conservative tie-order bounds.

    This is not an availability claim. For each currency and indistinguishable
    source-clock group, credit-first is best and debit-first worst for the
    intra-group low-water mark. No order is invented inside a tie.
    """
    groups={}
    for source,currency,delta in settled_legs:
        group=groups.setdefault((currency,source),[0,0])
        group[0]+=min(delta,0)
        group[1]+=max(delta,0)
    balances=dict(opening)
    best=dict(opening)
    worst=dict(opening)
    for (currency,_), (debit,credit) in sorted(groups.items()):
        before=balances[currency]
        after=before+debit+credit
        best[currency]=min(best[currency],before,after)
        worst[currency]=min(worst[currency],before+debit,after)
        balances[currency]=after
    status={c:("negative_in_all_supported_orders" if best[c]<0 else
               "same_clock_order_ambiguous" if worst[c]<0 else
               "nonnegative_for_all_supported_orders") for c in opening}
    return balances,best,worst,status

def evaluate(data,w):
    at=clock(w["at"])[0]
    rows=[r for r in data["events"] if clock(r["observed_at"])[0]<=at]
    seen={}
    quotes={}
    tainted_quotes=set()
    obligations={}
    tainted=set()
    counts=Counter()
    cash=dict(data["opening_balances_minor"])
    moved=Counter()
    settled_legs=[]
    digits=data["currency_minor_digits"]
    for r in rows:
        k=r["id"]
        kind=r["kind"]
        raw=economic(r)
        source=clock(r["source_at"])[0]
        observed=clock(r["observed_at"])[0]
        old=seen.get(k)
        if old is not None:
            if old==raw:
                counts["idempotent_fx_claim_redelivery"]+=1
            else:
                for v in (old,raw):
                    if v["kind"]=="quote":
                        tainted_quotes.add(v["id"])
                    elif v["kind"]=="conversion_claim":
                        tainted.add(v["id"])
                    else:
                        tainted.add(v["conversion_id"])
                counts["conflicting_fx_claim_identity_unknown"]+=1
            continue
        seen[k]=raw
        if kind=="quote":
            quotes[k]={**r,"observed_ns":observed,"source_ns":source,"expiry_ns":clock(r["expires_at"])[0]}
            counts["explicit_oriented_quote_observed"]+=1
            continue
        if kind=="conversion_claim":
            q=quotes.get(r["quote_id"])
            if (q is None or r["quote_id"] in tainted_quotes or q["observed_ns"]>=source or source>=q["expiry_ns"]
                    or (q["from_currency"],q["to_currency"])!=(r["from_currency"],r["to_currency"])):
                tainted.add(k)
                counts["conversion_without_prior_fresh_oriented_quote_unknown"]+=1
                continue
            expected=expected_destination(r["source_principal_minor"],digits[r["from_currency"]],digits[r["to_currency"]],
                                          Fraction(q["rate_numerator"],q["rate_denominator"]))
            if expected.denominator!=1 or int(expected)!=r["destination_principal_minor"]:
                tainted.add(k)
                counts["fractional_or_mismatched_destination_minor_unknown"]+=1
                continue
            obligations[k]={"quote_id":r["quote_id"],"source_ns":source,"observed_ns":observed,
                            "from_currency":r["from_currency"],"to_currency":r["to_currency"],
                            "source_principal_minor":r["source_principal_minor"],"destination_principal_minor":r["destination_principal_minor"],
                            "source_fee_minor":r["source_fee_minor"],"legs":{"source_debit":"pending","destination_credit":"pending"},
                            "last_leg_source":{},"settled_leg_observed_ns":{}}
            counts["supplied_conversion_obligation_observed_no_transfer"]+=1
            continue
        cid=r["conversion_id"]
        o=obligations.get(cid)
        leg=r["leg"]
        if (o is None or cid in tainted or (o is not None and o["quote_id"] in tainted_quotes)
                or (o is not None and (source<=o["source_ns"] or observed<=o["observed_ns"]
                    or source<=o["last_leg_source"].get(leg,0)))):
            tainted.add(cid)
            counts["unmatched_or_regressed_settlement_claim_unknown"]+=1
            continue
        currency=o["from_currency"] if leg=="source_debit" else o["to_currency"]
        delta=-(o["source_principal_minor"]+o["source_fee_minor"]) if leg=="source_debit" else o["destination_principal_minor"]
        if o["legs"][leg]=="settled" or r["currency"]!=currency:
            tainted.add(cid)
            counts["repeated_distinct_or_wrong_currency_leg_unknown"]+=1
            continue
        if r["status"]=="failed":
            o["legs"][leg]="failed_pending"
            o["last_leg_source"][leg]=source
            counts["explicit_failed_leg_no_transfer"]+=1
            continue
        if r["signed_minor_delta"]!=delta:
            tainted.add(cid)
            counts["explicit_leg_amount_or_cash_feasibility_unknown"]+=1
            continue
        if o["legs"][leg]=="failed_pending":
            counts["explicit_late_recovery_after_failed_leg"]+=1
        o["legs"][leg]="settled"
        o["settled_leg_observed_ns"][leg]=observed
        o["last_leg_source"][leg]=source
        cash[currency]+=delta
        moved[currency]+=delta
        settled_legs.append((source,currency,delta))
        counts["explicit_matched_leg_transfer_observed"]+=1
    tainted.update(k for k,v in obligations.items() if v["quote_id"] in tainted_quotes)
    payable=Counter()
    receivable=Counter()
    contractual=Counter(data["opening_balances_minor"])
    fees_contractual=Counter()
    fees_observed=Counter()
    states=Counter()
    failed_pending=Counter()
    one_sided_ages=[]
    for v in obligations.values():
        source=v["from_currency"]
        dest=v["to_currency"]
        debit=v["source_principal_minor"]+v["source_fee_minor"]
        credit=v["destination_principal_minor"]
        contractual[source]-=debit
        contractual[dest]+=credit
        fees_contractual[source]+=v["source_fee_minor"]
        outgoing=v["legs"]["source_debit"]=="settled"
        incoming=v["legs"]["destination_credit"]=="settled"
        if outgoing:
            fees_observed[source]+=v["source_fee_minor"]
        else:
            payable[source]+=debit
        if not incoming:
            receivable[dest]+=credit
        label=("both_legs_observed" if outgoing and incoming else "source_debit_only_destination_pending" if outgoing else
               "destination_credit_only_source_pending" if incoming else "both_legs_pending")
        states[label]+=1
        for leg,state in v["legs"].items():
            if state=="failed_pending":
                failed_pending[leg]+=1
        if outgoing!=incoming:
            one_sided_ages.append(at-next(iter(v["settled_leg_observed_ns"].values())))
    if any(cash[c]!=data["opening_balances_minor"][c]+moved[c]
           or cash[c]-payable[c]+receivable[c]!=contractual[c] for c in digits):
        raise ArithmeticError("per-currency settled/contractual/pending conservation differs")
    source_cash,best,worst,source_status=source_cash_bounds(data["opening_balances_minor"],settled_legs)
    if source_cash!=cash:
        raise ArithmeticError("source-clock and observed-leg endpoint conservation differs")
    unsupported_currencies=sum(v!="nonnegative_for_all_supported_orders" for v in source_status.values())
    if unsupported_currencies:
        counts["explicit_leg_amount_or_cash_feasibility_unknown"]+=unsupported_currencies
    complete=(w["coverage"]=="complete_generated_scope" and not tainted and not tainted_quotes
              and not unsupported_currencies)
    def ordered(v):
        return {k:v[k] for k in sorted(digits)}
    return {"review_id":w["id"],"review_at":clock(w["at"])[1],"coverage":w["coverage"],
            "observed_prefix_sha256":sha(rows),"outcome_counts":dict(sorted(counts.items())),
            "conversion_leg_state_counts":dict(sorted(states.items())),"failed_pending_leg_counts":dict(sorted(failed_pending.items())),
            "max_one_sided_observation_age_ns":str(max(one_sided_ages,default=0)),
            "quarantined_conversion_count":len(tainted),
            "quarantined_quote_count":len(tainted_quotes),"settled_cash_diagnostic_minor_by_currency":ordered(cash),
            "gross_pending_debit_minor_by_currency":ordered(payable),"gross_pending_credit_minor_by_currency":ordered(receivable),
            "contractual_cash_if_all_obligations_settle_minor_by_currency":ordered(contractual),
            "contractual_source_fee_minor_by_currency":ordered(fees_contractual),"observed_source_fee_minor_by_currency":ordered(fees_observed),
            "source_clock_best_case_minimum_minor_by_currency":ordered(best),
            "source_clock_worst_case_minimum_minor_by_currency":ordered(worst),
            "source_clock_feasibility_status_by_currency":{k:source_status[k] for k in sorted(digits)},
            "conditional_generated_settled_cash_ledger_minor_by_currency":ordered(cash) if complete else None,
            "exact_local_currency_cash_conservation":True,"cross_currency_netting_or_value_sum_inferred":False,
            "payment_versus_payment_assurance_inferred":False,"cash_availability_inferred":False,"actual_fx_conversion_performed":False}


def study(data,fixture_pin):
    parse_fixture(data)
    if hashlib.sha256(canonical(data)+b"\n").hexdigest()!=fixture_pin:
        raise ValueError("independent generated FX fixture differs")
    body={"schema":"quantai.generated-fx-cash-settlement.receipt.v2","scope":"generated supplied FX obligation and explicit independent legs only",
          "fixture_file_sha256":fixture_pin,"currency_minor_digits":data["currency_minor_digits"],
          "windows":[evaluate(data,w) for w in data["reviews"]],"actual_account_access":False,
          "actual_fx_order_authorized":False,"actual_fx_conversion_performed":False,"cross_currency_valuation_or_settlement_guarantee":False}
    return {**body,"receipt_sha256":sha(body)}
