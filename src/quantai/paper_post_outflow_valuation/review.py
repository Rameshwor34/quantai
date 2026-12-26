"""Exact as-of matched accounting and separate valuation support evidence."""
from __future__ import annotations

import hashlib
from collections import Counter
from fractions import Fraction

from quantai.paper_cash_funding_review.review import study as funding_study
from quantai.paper_settlement_boundary.review import study as settlement_study
from quantai.quote_stream.model import NS, canonical, clock, sha

from .model import parse_fixture


def rational(v):
    return {"numerator":v.numerator,"denominator":v.denominator}


def observations(data,at):
    rows=[r for r in data["observations"] if clock(r["observed_at"])[0]<=at]
    seen={}
    latest={}
    tainted=set()
    counts=Counter()
    for r in rows:
        k=(r["kind"],r["symbol"])
        content={f:v for f,v in r.items() if f!="observed_at"}
        prior=seen.get(r["id"])
        if prior is not None:
            if prior==content:
                counts["idempotent_observation_redelivery"]+=1
            else:
                tainted.update((k,(prior["kind"],prior["symbol"])))
                counts["conflicting_observation_identity"]+=1
            continue
        seen[r["id"]]=content
        old=latest.get(k)
        if old is not None and clock(r["source_at"])[0]<=clock(old["source_at"])[0]:
            tainted.add(k)
            counts["regressed_or_conflicting_source_clock"]+=1
        else:
            latest[k]=r
            counts["explicit_observation_admitted"]+=1
    return rows,latest,tainted,counts


def lookup(k,at,latest,tainted,max_age):
    if k in tainted:
        return None,"conflicting_evidence"
    r=latest.get(k)
    if r is None:
        return None,"missing_evidence"
    if not 0<=at-clock(r["source_at"])[0]<=max_age*NS:
        return None,"stale_evidence"
    return r,None


def evaluate_window(data,w,settlement,funding):
    at=clock(w["at"])[0]
    if (clock(settlement["review_at"])[0]!=at or clock(funding["review_at"])[0]!=at
            or settlement["review_id"]!=w["settlement_review_id"] or funding["review_id"]!=w["funding_review_id"]
            or funding["settlement_review_sha256"]!=sha(settlement)):
        raise ValueError("exact settlement/funding review clock, identity or commitment differs")
    econ=settlement["trade_economic_units"]
    settled=settlement["settled_units_diagnostic"]
    pending=settlement["pending_net_units"]
    expected=set(data["instruments"])
    if any(set(v)!=expected for v in (econ,settled,pending)):
        raise ValueError("exact instrument universe differs")
    if any(type(econ[k]) is not int or type(settled[k]) is not int or type(pending[k]) is not int
           or econ[k]<0 or settled[k]<0 or settled[k]+pending[k]!=econ[k] for k in expected):
        raise ArithmeticError("signed pending unit bridge does not reconcile")
    payable=settlement["pending_gross_payable_cents"]
    receivable=settlement["pending_gross_receivable_cents"]
    debited=funding["explicit_debited_cents"]
    settled_cash=settlement["settled_cash_diagnostic_cents"]-debited
    econ_cash=settlement["trade_economic_cash_cents"]-debited
    if (funding["source_settled_cash_diagnostic_cents"]!=settlement["settled_cash_diagnostic_cents"]
            or funding["source_gross_pending_payable_cents"]!=payable
            or funding["source_gross_pending_receivable_excluded_cents"]!=receivable
            or funding["mechanical_cash_after_explicit_debits_cents"]!=settled_cash
            or settled_cash-payable+receivable!=econ_cash):
        raise ArithmeticError("exact post-debit cash bridge differs")
    complete=(settlement["conditional_generated_settled_ledger"] is not None
              and funding["conditional_residual_review_cents"] is not None
              and w["mark_scope"]=="complete_generated_scope")
    rows,latest,tainted,counts=observations(data,at)
    evalues={}
    svalues={}
    pvalues={}
    statuses=[]
    for k in data["instruments"]:
        status,reason=lookup(("status",k),at,latest,tainted,data["max_status_age_seconds"])
        if status is None:
            price=None
            label="status_"+reason
        elif status["valuation_status"]!="supported_mark_basis":
            price=None
            label="status_"+status["valuation_status"]
        else:
            mark,reason=lookup(("mark",k),at,latest,tainted,data["max_mark_age_seconds"])
            price=None if mark is None else mark["bid_unit_cents"]
            label="mark_"+reason if mark is None else "observed_supported_mark"
        evalues[k]=0 if econ[k]==0 else None if price is None else econ[k]*price
        svalues[k]=0 if settled[k]==0 else None if price is None else settled[k]*price
        pvalues[k]=0 if pending[k]==0 else None if price is None else pending[k]*price
        statuses.append({"symbol":k,"mark_status":label,"economic_units":econ[k],"settled_units":settled[k],
                         "pending_net_units":pending[k],"economic_marked_cents":evalues[k] if complete else None,
                         "settled_marked_cents":svalues[k] if complete else None,
                         "pending_signed_marked_cents":pvalues[k] if complete else None})
    def total(cash,values):
        return cash+sum(values.values()) if complete and all(v is not None for v in values.values()) else None
    enav=total(econ_cash,evalues)
    snav=total(settled_cash,svalues)
    pending_mark=total(0,pvalues)
    bridge=None
    if enav is not None and snav is not None and pending_mark is not None:
        bridge=-payable+receivable+pending_mark
        if enav!=snav+bridge:
            raise ArithmeticError("marked economic/settled pending bridge differs")
    concentration=None
    if enav is not None and enav>0 and econ_cash>=0:
        cash_ratio=Fraction(econ_cash,enav)
        ratios={k:Fraction(v,enav) for k,v in evalues.items()}
        if cash_ratio+sum(ratios.values())!=1:
            raise ArithmeticError("exact concentration mass differs")
        cash_pass=cash_ratio*10000<=data["fictional_cash_concentration_limit_bps"]
        pos_pass=all(ratios[k]*10000<=data["fictional_single_position_limit_bps"] for k in evalues)
        concentration={"cash_fraction":rational(cash_ratio),
                       "instrument_fractions":{k:rational(ratios[k]) for k in sorted(evalues)},
                       "fictional_cash_limit_met":cash_pass,"fictional_single_position_limit_met":pos_pass,
                       "review_status":"fictional_concentration_constraints_met_only" if cash_pass and pos_pass else "fictional_concentration_limit_exceeded"}
    return {"review_id":w["id"],"review_at":clock(w["at"])[1],"settlement_review_sha256":sha(settlement),
            "funding_review_sha256":sha(funding),"observed_valuation_prefix_sha256":sha(rows),
            "valuation_observation_counts":dict(sorted(counts.items())),"accounting_and_declared_mark_scope_complete":complete,
            "instrument_evidence":statuses,"post_debit_economic_cash_diagnostic_cents":econ_cash,
            "post_debit_settled_cash_diagnostic_cents":settled_cash,"pending_gross_payable_cents":payable,
            "pending_gross_receivable_cents":receivable,"observed_explicit_debit_cents":debited,
            "held_commitments_not_nav_debits_cents":funding["held_commitment_cents"],
            "economic_valuation_proxy_cents":enav,"settled_only_valuation_proxy_cents":snav,
            "pending_signed_mark_value_cents":pending_mark,"exact_pending_cash_and_position_bridge_cents":bridge,
            "concentration_review":concentration,"funding_operational_review_status_separate":funding["operational_review_status"],
            "incompatible_corporate_action_ledger_merged":False,
            "actual_nav_or_buying_power_inferred":False,"actual_order_authorized":False}


def study(data,fixture_pin,funding_data,funding_pin,settle_data,settle_pin,fee_data,fee_pin,action_data,action_pin):
    parse_fixture(data)
    if hashlib.sha256(canonical(data)+b"\n").hexdigest()!=fixture_pin:
        raise ValueError("independent generated valuation fixture differs")
    if data["source_files"]!={"funding":funding_pin,"settlement":settle_pin,"fee":fee_pin,"action":action_pin}:
        raise ValueError("independent predecessor file pins differ")
    settlement=settlement_study(settle_data,settle_pin,fee_data,fee_pin,action_data,action_pin)
    funding=funding_study(funding_data,funding_pin,settle_data,settle_pin,fee_data,fee_pin,action_data,action_pin)
    if data["expected_receipts"]!={"settlement":settlement["receipt_sha256"],"funding":funding["receipt_sha256"]}:
        raise ValueError("independently recomputed predecessor receipts differ")
    sm={w["review_id"]:w for w in settlement["windows"]}
    fm={w["review_id"]:w for w in funding["windows"]}
    windows=[]
    for w in data["reviews"]:
        if w["settlement_review_id"] not in sm or w["funding_review_id"] not in fm:
            raise ValueError("exact predecessor review absent")
        windows.append(evaluate_window(data,w,sm[w["settlement_review_id"]],fm[w["funding_review_id"]]))
    body={"schema":"quantai.generated-post-outflow-valuation.receipt.v1","scope":"generated matched trade/settlement/outflow valuation only",
          "fixture_file_sha256":fixture_pin,"source_receipts":data["expected_receipts"],"price_basis":data["price_basis"],
          "windows":windows,"actual_nav_or_execution_inferred":False,"actual_account_access":False,"actual_order_authorized":False}
    return {**body,"receipt_sha256":sha(body)}
