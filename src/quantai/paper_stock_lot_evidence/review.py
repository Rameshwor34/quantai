"""Exact supplied lot consumption, explicit allocation, no lot selection."""
from __future__ import annotations

from fractions import Fraction

from quantai.quote_stream.model import clock, rational, sha

from .model import parse_fixture

COMPLETE="complete_generated_scope"


def _identity(r):
    return {k:v for k,v in r.items() if k not in {"ordinal","observed_at"}}


def _index(rows,kind):
    unique={}
    conflicts=set()
    dup=0
    for r in rows:
        if r["kind"]!=kind:
            continue
        k=r["id"]
        if k not in unique:
            unique[k]=r
        elif _identity(r)==_identity(unique[k]):
            dup+=1
        else:
            conflicts.add(k)
    return unique,conflicts,dup


def _review(s,rows,coverage):
    acquisitions,acq_bad,adup=_index(rows,"acquisition")
    disposals,disp_bad,ddup=_index(rows,"disposal")
    allocations,alloc_bad,ldup=_index(rows,"allocation")
    links={}
    target_conflicts={r["disposal_id"] for r in rows if r["kind"]=="allocation" and r["id"] in alloc_bad}
    for r in allocations.values():
        target=r["disposal_id"]
        if target in links:
            target_conflicts.add(target)
        else:
            links[target]=r
    orphans=set(links)-set(disposals)
    remaining={k:r["units"] for k,r in acquisitions.items()}
    unit_cost={k:Fraction(r["gross_minor"]+r["fee_minor"],r["units"]) for k,r in acquisitions.items()}
    reason=None
    if coverage!=COMPLETE:
        reason="partial_scope"
    elif acq_bad or disp_bad:
        reason="conflicting_acquisition_or_disposal"
    elif len({clock(r["source_at"])[0] for r in disposals.values()})!=len(disposals):
        reason="ambiguous_disposal_source_clock"
    elif orphans:
        reason="orphan_allocation_target"
    detail=[]
    for k,r in sorted(disposals.items(),key=lambda x:clock(x[1]["source_at"])[0]):
        link=links.get(k)
        local_reason=reason
        if local_reason is None:
            if k in target_conflicts:
                local_reason="conflicting_allocation"
            elif link is None:
                local_reason="missing_explicit_allocation"
            elif clock(link["source_at"])[0]<clock(r["source_at"])[0]:
                local_reason="allocation_source_precedes_disposal"
            elif sum(a["units"] for a in link["lots"])!=r["units"]:
                local_reason="allocation_quantity_mismatch"
            elif any(a["lot_id"] not in acquisitions for a in link["lots"]):
                local_reason="unknown_acquisition_lot"
            elif any(clock(acquisitions[a["lot_id"]]["source_at"])[0]>=clock(r["source_at"])[0] for a in link["lots"]):
                local_reason="lot_not_strictly_prior_to_disposal"
            elif any(a["units"]>remaining[a["lot_id"]] for a in link["lots"]):
                local_reason="allocation_exceeds_remaining_units"
        net=r["gross_minor"]-r["fee_minor"] if k not in disp_bad else None
        if local_reason is not None:
            detail.append({"disposal_id":k,"units":None if k in disp_bad else r["units"],"net_proceeds_minor":net,
                           "status":local_reason,"allocated_cost_minor":None,"net_less_cost_minor":None})
            if reason is None:
                reason="prior_unresolved_disposal"
            continue
        cost=Fraction(0)
        for a in link["lots"]:
            lot=a["lot_id"]
            units=a["units"]
            remaining[lot]-=units
            cost+=unit_cost[lot]*units
        detail.append({"disposal_id":k,"units":r["units"],"net_proceeds_minor":net,"status":"reconciled_explicit_allocation",
                       "allocated_cost_minor":rational(cost),"net_less_cost_minor":rational(Fraction(net)-cost)})
    complete=reason is None
    totals=None
    if complete:
        initial_units=sum(r["units"] for r in acquisitions.values())
        disposed=sum(r["units"] for r in disposals.values())
        original=sum(r["gross_minor"]+r["fee_minor"] for r in acquisitions.values())
        kept=sum((unit_cost[k]*v for k,v in remaining.items()),Fraction())
        consumed=Fraction(original)-kept
        cost_check=sum((unit_cost[k]*(acquisitions[k]["units"]-v) for k,v in remaining.items()),Fraction())
        detail_cost=sum((Fraction(int(r["allocated_cost_minor"]["numerator"]),int(r["allocated_cost_minor"]["denominator"])) for r in detail),Fraction())
        if initial_units!=disposed+sum(remaining.values()) or consumed!=cost_check or consumed!=detail_cost:
            raise ArithmeticError("exact quantity or acquisition cost conservation failed")
        net=sum(r["net_proceeds_minor"] for r in detail)
        totals={"acquired_units":initial_units,"disposed_units":disposed,"remaining_units":sum(remaining.values()),
                "original_acquisition_cost_minor":original,"remaining_cost_minor":rational(kept),
                "disposed_cost_minor":rational(consumed),"net_proceeds_minor":net,"net_less_disposed_cost_minor":rational(net-consumed),
                "lot_remaining":[{"lot_id":k,"units":v,"cost_minor":rational(unit_cost[k]*v)} for k,v in remaining.items()]}
    return {"scope":s["id"],"symbol":s["symbol"],"currency":s["currency"],"minor_units":s["minor_units"],
            "coverage":coverage,"complete_lot_reconciliation":complete,"totals":totals,"disposals":detail,
            "duplicate_deliveries":{"acquisition":adup,"disposal":ddup,"allocation":ldup},
            "orphan_allocation_targets":len(orphans),"conflicting_acquisitions":len(acq_bad),
            "conflicting_disposals":len(disp_bad),"conflicting_allocation_targets":len(target_conflicts)}


def study(d,pin):
    parse_fixture(d)
    windows=[]
    for w in d["reviews"]:
        rows=d["events"][:w["through_ordinal"]]
        windows.append({"id":w["id"],"at":w["at"],"prefix_sha256":sha(rows),
                        "scopes":[_review(s,[r for r in rows if r["scope"]==s["id"]],w["coverage"][s["id"]]) for s in d["scopes"]]})
    body={"schema":"quantai.generated-stock-lot.receipt.v1","mode":"offline-explicit-lot-claims-only",
          "fixture_sha256":pin,"lot_selection_performed":False,"tax_basis_certified":False,"actual_trades_performed":False,"reviews":windows}
    return {**body,"receipt_sha256":sha(body)}
