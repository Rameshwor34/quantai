"""Conditional exact rectangular arithmetic, not an asserted joint market scenario."""
from __future__ import annotations

import hashlib
from collections import Counter
from fractions import Fraction
from itertools import product

from quantai.paper_post_outflow_valuation.review import study as valuation_study
from quantai.quote_stream.model import NS, canonical, clock, sha

from .model import parse_fixture


def rational(v):
    return {"numerator":v.numerator,"denominator":v.denominator}


def bracket_evidence(data,at):
    rows=[r for r in data["brackets"] if clock(r["observed_at"])[0]<=at]
    latest={}
    seen={}
    tainted=set()
    counts=Counter()
    for r in rows:
        k=r["symbol"]
        content={f:v for f,v in r.items() if f!="observed_at"}
        old=seen.get(r["id"])
        if old is not None:
            if old==content:
                counts["idempotent_bracket_redelivery"]+=1
            else:
                tainted.update((k,old["symbol"]))
                counts["conflicting_bracket_identity"]+=1
            continue
        seen[r["id"]]=content
        previous=latest.get(k)
        if previous is not None and clock(r["source_at"])[0]<=clock(previous["source_at"])[0]:
            tainted.add(k)
            counts["regressed_bracket_source_clock"]+=1
        else:
            latest[k]=r
            counts["explicit_bracket_observation"]+=1
    return rows,latest,tainted,counts


def linear_interval(cash,units,bounds):
    """Exact affine rectangle extrema, respecting coefficient signs."""
    if any(n and bounds.get(k) is None for k,n in units.items()):
        return None
    lo=hi=cash
    for k,n in units.items():
        if not n:
            continue
        a,b=bounds[k]
        lo+=min(n*a,n*b)
        hi+=max(n*a,n*b)
    return (lo,hi)


def concentration(cash,units,bounds,limit_cash,limit_pos):
    if cash<0 or any(n<0 for n in units.values()) or any(n and bounds.get(k) is None for k,n in units.items()):
        return None
    active=[k for k,n in units.items() if n]
    rows=[]
    for prices in product(*(sorted(set(bounds[k])) for k in active)):
        values={k:units[k]*p for k,p in zip(active,prices,strict=True)}
        nav=cash+sum(values.values())
        if nav<=0:
            return None
        ratios={"cash":Fraction(cash,nav)}
        pos={k:Fraction(values.get(k,0),nav) for k in units}
        if ratios["cash"]+sum(pos.values())!=1:
            raise ArithmeticError("concentration corner mass differs")
        rows.append((ratios["cash"],pos))
    def interval(vals,limit):
        lo,hi=min(vals),max(vals)
        state=("all_rectangular_values_at_or_below_fictional_limit" if hi*10000<=limit else
               "all_rectangular_values_above_fictional_limit" if lo*10000>limit else "fictional_limit_straddled")
        return {"lower":rational(lo),"upper":rational(hi),"fictional_limit_bps":limit,"conditional_interval_status":state}
    return {"cash":interval([r[0] for r in rows],limit_cash),
            "positions":{k:interval([r[1][k] for r in rows],limit_pos) for k in sorted(units)},
            "evaluated_rectangle_corners":len(rows)}


def evaluate_window(data,w,source):
    at=clock(w["at"])[0]
    if clock(source["review_at"])[0]!=at or source["review_id"]!=w["valuation_review_id"]:
        raise ValueError("exact predecessor valuation review clock/identity required")
    evidence={r["symbol"]:r for r in source["instrument_evidence"]}
    if set(evidence)!=set(data["instruments"]):
        raise ValueError("exact predecessor instrument universe differs")
    econ={k:r["economic_units"] for k,r in evidence.items()}
    settled={k:r["settled_units"] for k,r in evidence.items()}
    pending={k:r["pending_net_units"] for k,r in evidence.items()}
    if any(econ[k]!=settled[k]+pending[k] or econ[k]<0 or settled[k]<0 for k in econ):
        raise ArithmeticError("predecessor unit bridge differs")
    en_cash=source["post_debit_economic_cash_diagnostic_cents"]
    st_cash=source["post_debit_settled_cash_diagnostic_cents"]
    cash_bridge=-source["pending_gross_payable_cents"]+source["pending_gross_receivable_cents"]
    if en_cash!=st_cash+cash_bridge:
        raise ArithmeticError("predecessor cash bridge differs")
    complete=source["accounting_and_declared_mark_scope_complete"] and w["bracket_scope"]=="complete_generated_scope"
    rows,latest,tainted,counts=bracket_evidence(data,at)
    bounds={}
    details=[]
    for k,r in evidence.items():
        active=any(v[k]!=0 for v in (econ,settled,pending))
        bracket=latest.get(k)
        point=None
        reason="not_required_zero_units"
        if active:
            if not complete:
                reason="unknown_accounting_or_bracket_scope"
            elif r["mark_status"]!="observed_supported_mark":
                reason="predecessor_"+r["mark_status"]
            else:
                # Derive unit price solely from previously observed marked
                # value and nonzero quantity. Verify agreement, no price imputation.
                pairs=[(r[field],qty) for field,qty in (("economic_marked_cents",econ[k]),
                       ("settled_marked_cents",settled[k]),("pending_signed_marked_cents",pending[k])) if qty]
                if any(v is None or v%qty for v,qty in pairs) or len({v//qty for v,qty in pairs})!=1:
                    raise ArithmeticError("predecessor exact active unit price differs")
                point=pairs[0][0]//pairs[0][1]
                if k in tainted:
                    reason="conflicting_bracket_evidence"
                elif bracket is None:
                    reason="missing_bracket_evidence"
                elif not 0<=at-clock(bracket["source_at"])[0]<=data["max_bracket_age_seconds"]*NS:
                    reason="stale_bracket_evidence"
                elif not bracket["low_unit_cents"]<=point<=bracket["high_unit_cents"]:
                    reason="observed_point_outside_declared_bracket"
                else:
                    reason="observed_point_inside_fresh_declared_bracket"
                    bounds[k]=(bracket["low_unit_cents"],bracket["high_unit_cents"])
        details.append({"symbol":k,"observed_point_unit_cents":point,"bracket_status":reason,
                        "conditional_bracket_unit_cents":None if k not in bounds else list(bounds[k]),
                        "economic_units":econ[k],"settled_units":settled[k],"pending_signed_units":pending[k]})
    en=linear_interval(en_cash,econ,bounds) if complete else None
    st=linear_interval(st_cash,settled,bounds) if complete else None
    pd=linear_interval(cash_bridge,pending,bounds) if complete else None
    corners=[]
    active=[k for k in econ if econ[k] or settled[k] or pending[k]]
    if complete and all(k in bounds for k in active):
        for prices in product(*(sorted(set(bounds[k])) for k in active)):
            mapping=dict(zip(active,prices,strict=True))
            e=en_cash+sum(econ[k]*mapping[k] for k in active)
            s=st_cash+sum(settled[k]*mapping[k] for k in active)
            b=cash_bridge+sum(pending[k]*mapping[k] for k in active)
            if e-s!=b:
                raise ArithmeticError("paired same-mark corner bridge differs")
            corners.append((e,s,b))
        if any((min(c[i] for c in corners),max(c[i] for c in corners))!=v for i,v in enumerate((en,st,pd))):
            raise ArithmeticError("independent affine and corner extrema differ")
    for v,point in ((en,source["economic_valuation_proxy_cents"]),(st,source["settled_only_valuation_proxy_cents"]),
                    (pd,source["exact_pending_cash_and_position_bridge_cents"])):
        if v is not None and point is not None and not v[0]<=point<=v[1]:
            raise ArithmeticError("predecessor point outside computed interval")
    return {"review_id":w["id"],"review_at":clock(w["at"])[1],"valuation_review_sha256":sha(source),
            "observed_bracket_prefix_sha256":sha(rows),"bracket_outcome_counts":dict(sorted(counts.items())),
            "instrument_bracket_evidence":details,"economic_proxy_interval_cents":None if en is None else list(en),
            "settled_only_proxy_interval_cents":None if st is None else list(st),
            "signed_pending_bridge_interval_cents":None if pd is None else list(pd),
            "paired_same_mark_corner_count":len(corners),"paired_corner_bridge_verified":bool(corners),
            "concentration_interval_review":None if en is None else concentration(en_cash,econ,bounds,
                     data["fictional_cash_limit_bps"],data["fictional_position_limit_bps"]),
            "funding_operational_review_status_separate":source["funding_operational_review_status_separate"],
            "independent_nav_extrema_subtracted":False,"joint_market_worst_case_or_liquidation_inferred":False,
            "actual_order_authorized":False}


def study(data,fixture_pin,valuation_inputs):
    parse_fixture(data)
    if hashlib.sha256(canonical(data)+b"\n").hexdigest()!=fixture_pin:
        raise ValueError("independently pinned bracket fixture differs")
    _,vp,_,fp,_,sp,_,ep,_,ap=valuation_inputs
    if data["source_files"]!={"valuation":vp,"funding":fp,"settlement":sp,"fee":ep,"action":ap}:
        raise ValueError("independent predecessor file pins differ")
    source=valuation_study(*valuation_inputs)
    if source["receipt_sha256"]!=data["valuation_receipt_sha256"]:
        raise ValueError("independently rederived valuation receipt differs")
    by={w["review_id"]:w for w in source["windows"]}
    windows=[]
    for w in data["reviews"]:
        if w["valuation_review_id"] not in by:
            raise ValueError("missing exact valuation review")
        windows.append(evaluate_window(data,w,by[w["valuation_review_id"]]))
    body={"schema":"quantai.generated-pending-mark-brackets.receipt.v1","scope":"generated conditional rectangular mark arithmetic, not a joint market forecast",
          "fixture_file_sha256":fixture_pin,"valuation_receipt_sha256":source["receipt_sha256"],"windows":windows,
          "actual_account_access":False,"actual_order_authorized":False,"actual_liquidation_or_risk_guarantee":False}
    return {**body,"receipt_sha256":sha(body)}
