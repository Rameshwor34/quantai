"""Exact fixed-position settlement cash evidence; not margin or valuation advice."""
from __future__ import annotations

from quantai.quote_stream.model import clock, sha

from .model import parse_fixture


def _identity(r):
    return {k:v for k,v in r.items() if k not in {"ordinal","observed_at"}}


def _index(rows,kind):
    unique={}
    duplicate=0
    conflicts=set()
    for r in rows:
        if r["kind"]!=kind:
            continue
        k=r["id"]
        if k not in unique:
            unique[k]=r
        elif _identity(unique[k])==_identity(r):
            duplicate+=1
        else:
            conflicts.update({r["period"],unique[k]["period"]})
    periods={}
    for r in unique.values():
        p=r["period"]
        if p in periods:
            conflicts.add(p)
        else:
            periods[p]=r
    return periods,conflicts,duplicate


def _review(c,rows,w,coverage):
    marks,mark_conflicts,mark_dups=_index(rows,"mark")
    cash,cash_conflicts,cash_dups=_index(rows,"cash")
    at=clock(w["at"])[0]
    detail=[]
    for p in c["periods"][1:]:
        idx=p["index"]
        if clock(p["mark_at"])[0]>at:
            continue
        expected=None
        reason=None
        if coverage!="complete_generated_scope":
            reason="partial_scope"
        elif idx in mark_conflicts or idx-1 in mark_conflicts:
            reason="conflicting_adjacent_marks"
        elif idx not in marks or idx-1 not in marks:
            reason="missing_adjacent_marks"
        else:
            delta=marks[idx]["price_ticks"]-marks[idx-1]["price_ticks"]
            expected=delta*c["signed_contracts"]*c["minor_per_tick_per_contract"]
        observed=None if idx in cash_conflicts or idx not in cash else cash[idx]["signed_minor"]
        due=clock(p["due_at"])[0]
        if idx in cash_conflicts:
            status="conflicting_cash_claim"
        elif expected is None:
            status="expected_unknown"
        elif observed is None:
            status="due_unobserved" if at>=due else "pending_unobserved"
        elif observed!=expected:
            status="cash_amount_mismatch"
        else:
            status="matched"
        detail.append({"period":idx,"previous_price_ticks":None if idx-1 in mark_conflicts or idx-1 not in marks else marks[idx-1]["price_ticks"],
                       "current_price_ticks":None if idx in mark_conflicts or idx not in marks else marks[idx]["price_ticks"],
                       "expected_signed_minor":expected,"expected_unknown_reason":reason,
                       "observed_claim_signed_minor":observed,"status":status,
                       "observed_cash_source_late":None if observed is None else clock(cash[idx]["source_at"])[0]>due})
    all_expected=all(r["expected_signed_minor"] is not None for r in detail) and coverage=="complete_generated_scope"
    expected_total=sum(r["expected_signed_minor"] for r in detail) if all_expected else None
    matched=sum(r["expected_signed_minor"] for r in detail if r["status"]=="matched")
    pending_amounts=[r["expected_signed_minor"] for r in detail if r["status"] in {"pending_unobserved","due_unobserved"}]
    pending=sum(pending_amounts)
    discrepancy=any(r["status"] in {"cash_amount_mismatch","conflicting_cash_claim"} for r in detail)
    bridge=(expected_total==matched+pending) if all_expected and not discrepancy else None
    if bridge is False:
        raise ArithmeticError("exact variation cash bridge failed")
    return {"contract":c["id"],"currency":c["currency"],"minor_units":c["minor_units"],
            "signed_contracts":c["signed_contracts"],"minor_per_tick_per_contract":c["minor_per_tick_per_contract"],
            "coverage":coverage,"duplicate_mark_deliveries":mark_dups,"duplicate_cash_deliveries":cash_dups,
            "expected_signed_minor":expected_total,"matched_signed_minor":matched,
            "pending_signed_minor":pending if all_expected and not discrepancy else None,
            "gross_pending_payable_minor":sum(-x for x in pending_amounts if x<0) if all_expected and not discrepancy else None,
            "gross_pending_receivable_minor":sum(x for x in pending_amounts if x>0) if all_expected and not discrepancy else None,
            "expected_equals_matched_plus_pending":bridge,
            "all_elapsed_mark_periods_reconciled":all_expected and all(r["status"]=="matched" for r in detail),
            "periods":detail}


def study(d,pin):
    parse_fixture(d)
    result=[]
    for w in d["reviews"]:
        rows=d["events"][:w["through_ordinal"]]
        reviews=[_review(c,[r for r in rows if r["contract"]==c["id"]],w,w["coverage"][c["id"]])
                 for c in d["contracts"]]
        result.append({"id":w["id"],"at":w["at"],"prefix_sha256":sha(rows),"contracts":reviews})
    body={"schema":"quantai.generated-futures-variation.receipt.v1","mode":"offline-fixed-signed-positions-only",
          "fixture_sha256":pin,"cash_transfer_performed":False,"margin_computed":False,
          "cross_currency_netting_performed":False,"reviews":result}
    return {**body,"receipt_sha256":sha(body)}
