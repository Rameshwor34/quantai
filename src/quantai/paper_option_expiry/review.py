"""Exact supplied expiry disposition and settlement obligation review."""
from __future__ import annotations

from quantai.quote_stream.model import clock, sha

from .model import parse_fixture


def _identity(r):
    return {k:v for k,v in r.items() if k not in {"ordinal","observed_at"}}


def _index(rows,kind):
    unique={}
    conflicts=set()
    duplicates=0
    for r in rows:
        if r["kind"]!=kind:
            continue
        k=r["id"]
        if k not in unique:
            unique[k]=r
        elif _identity(unique[k])==_identity(r):
            duplicates+=1
        else:
            conflicts.add(k)
    return unique,conflicts,duplicates


def _expected(c,r,reference):
    if r["action"]=="expire_unexercised":
        return (0,0)
    side=1 if c["signed_contracts"]>0 else -1
    direction=1 if c["type"]=="call" else -1
    units=r["contracts"]*c["units_per_contract"]
    strike=c["strike_minor_per_unit"]
    if c["settlement_mode"]=="physical":
        underlying=side*direction*units
        return (-underlying*strike,underlying)
    if reference is None:
        return None
    return (side*units*max(0,direction*(reference-strike)),0)


def _review(c,rows,w,coverage):
    ds,dc,dd=_index(rows,"disposition")
    refs,rc,rd=_index(rows,"reference")
    ss,sc,sd=_index(rows,"settlement")
    ref=(next(iter(refs.values()))["price_minor_per_unit"] if len(refs)==1 and not rc else None)
    settled={}
    conflicting_targets=set()
    for r in rows:
        if r["kind"]!="settlement":
            continue
        target=r["disposition_id"]
        if r["id"] in sc:
            conflicting_targets.add(target)
    for r in ss.values():
        target=r["disposition_id"]
        if target in settled:
            conflicting_targets.add(target)
        else:
            settled[target]=r
    orphan=sorted(set(settled)-set(ds))
    count=sum(r["contracts"] for r in ds.values())
    declared=abs(c["signed_contracts"])
    valid=coverage=="complete_generated_scope" and not dc and count<=declared
    due=clock(c["due_at"])[0]
    at=clock(w["at"])[0]
    rows=[]
    for id,r in ds.items():
        expected=_expected(c,r,ref) if valid else None
        settlement=settled.get(id)
        observed=None if id in conflicting_targets or settlement is None else (settlement["signed_cash_minor"],settlement["signed_underlying_units"])
        if id in conflicting_targets:
            status="conflicting_settlement"
        elif expected is None:
            status="obligation_unknown"
        elif r["action"]=="expire_unexercised":
            status="explicit_expiry_no_delivery" if settlement is None else "unexpected_settlement_for_expiry"
        elif observed is None:
            status="due_unobserved" if at>=due else "pending_unobserved"
        elif observed!=expected:
            status="settlement_mismatch"
        else:
            status="matched"
        rows.append({"disposition_id":id,"action":r["action"],"contracts":r["contracts"] if id not in dc else None,
                     "expected_signed_cash_minor":None if expected is None else expected[0],
                     "expected_signed_underlying_units":None if expected is None else expected[1],
                     "observed_signed_cash_minor":None if observed is None else observed[0],
                     "observed_signed_underlying_units":None if observed is None else observed[1],
                     "status":status,"settlement_source_late":None if observed is None else clock(settlement["source_at"])[0]>due})
    complete=valid and count==declared and all(r["expected_signed_cash_minor"] is not None for r in rows)
    matched=[r for r in rows if r["status"]=="matched"]
    pending=[r for r in rows if r["status"] in {"pending_unobserved","due_unobserved"}]
    adverse=bool(orphan or conflicting_targets or any(r["status"] in {"settlement_mismatch","unexpected_settlement_for_expiry"} for r in rows))
    result={"contract":c["id"],"currency":c["currency"],"underlying":c["underlying"],"coverage":coverage,
            "fixed_signed_contracts":c["signed_contracts"],"minor_units":c["minor_units"],"settlement_mode":c["settlement_mode"],
            "reference_minor_per_unit":ref,"unallocated_contracts":declared-count if valid else None,
            "disposition_count_supported":count if valid else None,
            "duplicate_dispositions":dd,"duplicate_references":rd,"duplicate_settlements":sd,
            "orphan_settlement_targets":len(orphan),"conflicting_disposition_identities":len(dc),
            "overallocated":count>declared and not dc,"complete_disposition_obligations":complete,"dispositions":rows}
    for field in ("signed_cash_minor","signed_underlying_units"):
        k="expected_"+field
        e=sum(r[k] for r in rows) if complete else None
        m=sum(r[k] for r in matched)
        p=sum(r[k] for r in pending) if complete and not adverse else None
        result.update({"expected_"+field:e,"matched_"+field:m,"pending_"+field:p,
                       field+"_bridge":None if p is None else e==m+p})
        if p is not None and e!=m+p:
            raise ArithmeticError("exact supplied expiry bridge failed")
    result["all_dispositions_reconciled"]=complete and not adverse and not pending
    return result


def study(d,pin):
    parse_fixture(d)
    windows=[]
    for w in d["reviews"]:
        rows=d["events"][:w["through_ordinal"]]
        windows.append({"id":w["id"],"at":w["at"],"prefix_sha256":sha(rows),
                        "contracts":[_review(c,[r for r in rows if r["contract"]==c["id"]],w,w["coverage"][c["id"]]) for c in d["contracts"]]})
    body={"schema":"quantai.generated-option-expiry.receipt.v1","mode":"offline-generated-static-expiry-only",
          "actual_exercise_performed":False,"cash_or_underlying_transferred":False,"margin_or_risk_model":False,
          "fixture_sha256":pin,"reviews":windows}
    return {**body,"receipt_sha256":sha(body)}
