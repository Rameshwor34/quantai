"""Exact fixed-rate-per-period simple interest, principal and debit review."""
from __future__ import annotations

from fractions import Fraction

from quantai.quote_stream.model import clock, rational, sha

from .model import DAY_NS, parse_fixture

COMPLETE="complete_generated_scope"


def _identity(r):
    return {k:v for k,v in r.items() if k not in {"ordinal","observed_at"}}


def _index(rows,kind):
    unique={}
    conflicts=set()
    duplicate=0
    for r in rows:
        if r["kind"]!=kind:
            continue
        k=r["id"]
        if k not in unique:
            unique[k]=r
        elif _identity(r)==_identity(unique[k]):
            duplicate+=1
        else:
            conflicts.add(k)
    return unique,conflicts,duplicate


def _period_index(rows,kind):
    unique,conflicts,duplicates=_index(rows,kind)
    bad={r["period"] for r in rows if r["kind"]==kind and r["id"] in conflicts}
    periods={}
    for r in unique.values():
        p=r["period"]
        if p in periods:
            bad.add(p)
        else:
            periods[p]=r
    return periods,bad,duplicates


def _principal_timeline(loan,rows,coverage):
    unique,conflicts,dups=_index(rows,"principal")
    if coverage!=COMPLETE:
        return None,dups,"partial_principal_scope"
    if conflicts:
        return None,dups,"conflicting_principal_identity"
    ordered=sorted((clock(r["source_at"])[0],r["signed_minor"]) for r in unique.values())
    if len({at for at,_ in ordered})!=len(ordered):
        return None,dups,"ambiguous_principal_source_clock"
    principal=loan["opening_principal_minor"]
    for _,change in ordered:
        principal+=change
        if principal<0 or principal>10**12:
            return None,dups,"principal_outside_supported_balance"
    return ordered,dups,None


def _integral(opening,timeline,start,end):
    current=opening+sum(change for at,change in timeline if at<start)
    prev=start
    exposure=0
    for at,change in timeline:
        if start<=at<end:
            exposure+=current*(at-prev)
            current+=change
            prev=at
    exposure+=current*(end-prev)
    return exposure


def _review(loan,rows,w,coverage):
    timeline,pdups,perror=_principal_timeline(loan,rows,coverage["principal"])
    rate,rate_bad,rdups=_period_index(rows,"rate")
    debits,debit_bad,ddups=_period_index(rows,"debit")
    at=clock(w["at"])[0]
    details=[]
    principal=None if timeline is None else loan["opening_principal_minor"]+sum(change for _,change in timeline)
    if at<clock(loan["periods"][0]["starts_at"])[0]:
        principal=None
    for p in loan["periods"]:
        i=p["index"]
        start,end,due=(clock(p[k])[0] for k in ("starts_at","ends_at","due_at"))
        if end>at:
            continue
        expected=raw=None
        reason=perror
        if reason is None:
            if coverage["rate"]!=COMPLETE:
                reason="partial_rate_scope"
            elif i in rate_bad:
                reason="conflicting_rate"
            elif i not in rate:
                reason="missing_rate"
            else:
                exposure=_integral(loan["opening_principal_minor"],timeline,start,end)
                raw=Fraction(exposure*rate[i]["annual_bps"],10000*365*DAY_NS)
                expected=-(-raw.numerator//raw.denominator)
        observed=None if i in debit_bad or i not in debits else debits[i]["debit_minor"]
        if i in debit_bad:
            status="conflicting_debit"
        elif expected is None:
            status="accrual_unknown"
        elif coverage["debit"]!=COMPLETE:
            status="partial_debit_scope"
        elif observed is None:
            status="due_unobserved" if at>=due else "pending_unobserved"
        elif observed!=expected:
            status="debit_mismatch"
        else:
            status="matched"
        details.append({"period":i,"annual_bps":None if i in rate_bad or i not in rate else rate[i]["annual_bps"],
                        "raw_interest_minor":None if raw is None else rational(raw),
                        "rounded_interest_minor":expected,"accrual_unknown_reason":reason,"observed_debit_minor":observed,
                        "status":status,"debit_source_late":None if observed is None else clock(debits[i]["source_at"])[0]>due})
    accrual_complete=(timeline is not None and coverage["rate"]==COMPLETE
                      and all(r["rounded_interest_minor"] is not None for r in details))
    accrued=sum(r["rounded_interest_minor"] for r in details) if accrual_complete else None
    matched=sum(r["rounded_interest_minor"] for r in details if r["status"]=="matched")
    adverse=any(r["status"] in {"conflicting_debit","debit_mismatch","partial_debit_scope"} for r in details)
    pending=sum(r["rounded_interest_minor"] for r in details if r["status"] in {"pending_unobserved","due_unobserved"}) if accrual_complete and not adverse and coverage["debit"]==COMPLETE else None
    bridge=None if pending is None else accrued==matched+pending
    if bridge is False:
        raise ArithmeticError("exact interest debit bridge failed")
    draws=None if timeline is None else sum(change for _,change in timeline if change>0)
    repayments=None if timeline is None else sum(-change for _,change in timeline if change<0)
    if principal is not None and principal!=loan["opening_principal_minor"]+draws-repayments:
        raise ArithmeticError("exact principal bridge failed")
    return {"loan":loan["id"],"currency":loan["currency"],"minor_units":loan["minor_units"],"coverage":coverage,
            "opening_principal_minor":loan["opening_principal_minor"],"observed_draw_minor":draws,
            "observed_principal_repayment_minor":repayments,"conditional_principal_minor":principal,
            "principal_unknown_reason":perror,"duplicate_principal":pdups,"duplicate_rate":rdups,"duplicate_debit":ddups,
            "rounded_accrued_interest_minor":accrued,"matched_debit_minor":matched,"pending_interest_minor":pending,
            "accrual_equals_matched_plus_pending":bridge,"completed_periods":details}


def study(d,pin):
    parse_fixture(d)
    windows=[]
    for w in d["reviews"]:
        rows=d["events"][:w["through_ordinal"]]
        windows.append({"id":w["id"],"at":w["at"],"prefix_sha256":sha(rows),"loans":[
            _review(loan,[r for r in rows if r["loan"]==loan["id"]],w,w["coverage"][loan["id"]]) for loan in d["loans"]]})
    body={"schema":"quantai.generated-cash-loan-accrual.receipt.v1","mode":"offline-simple-interest-claims-only",
          "fixture_sha256":pin,"actual_funds_transferred":False,"interest_capitalized":False,
          "margin_or_liquidation_computed":False,"reviews":windows}
    return {**body,"receipt_sha256":sha(body)}
