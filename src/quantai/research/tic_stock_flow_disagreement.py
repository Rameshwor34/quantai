"""TIC stock-as-flow proxy failure audit: fixed dates, exact signs and block sensitivity."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path

from quantai.research import tic_prior_context as prior
from quantai.research import tic_treasury_holdings as tic

WINDOWS=prior.WINDOWS
CODES=prior.CODES
SIGNS=("negative","zero","positive")
CELLS=tuple(f"{a}|{b}" for a in SIGNS for b in SIGNS)


def sign(v:int)->str:
    return "positive" if v>0 else "negative" if v<0 else "zero"


def quarter(m:str)->str:
    if m not in tic.axis():
        raise ValueError("native month")
    return f"{m[:4]}Q{(int(m[5:])-1)//3+1}"


def observation(panel:dict,m:str,start:str)->tuple[int,int,int,int]|None:
    prev=prior.shift(m,-1)
    if prev<start or prev not in panel or m not in panel:
        return None
    p=panel[prev][0]
    t,n,_,_,v,_,_=panel[m]
    if p is None or None in (t,n,v):
        return None
    return t-p,n,v,t-p-n-v


def rat(n:int,d:int)->list[int]|None:
    if d==0:
        return None
    x=Fraction(n,d)
    return [x.numerator,x.denominator]


def direction(rows:list[tuple[int,int,int,int]])->dict:
    cn=Counter()
    cv=Counter()
    net_agree=adjusted_agree=both_agree=improved=worse=stable=0
    strict_rows=[]
    for d,n,v,residual in rows:
        if d!=n+v+residual:
            raise ValueError("decomposition")
        sd,sn,sa=sign(d),sign(n),sign(n+v)
        cn[f"{sd}|{sn}"]+=1
        cv[f"{sd}|{sa}"]+=1
        a=sd==sn
        b=sd==sa
        net_agree+=a
        adjusted_agree+=b
        both_agree+=a and b
        improved+=(not a) and b
        worse+=a and not b
        stable+=a==b
        # Illustration only: each displayed stock/flow/valuation field ±0.5 million.
        # With differences/sums of two fields, abs(integer)>1 guarantees sign;
        # a single nonzero integer is robust to ±0.5. Not an assured vendor error bound.
        if abs(d)>1 and abs(n)>=1 and abs(n+v)>1:
            strict_rows.append((d,n,v,residual))
    k=len(rows)
    support=len(strict_rows)
    return {"n":k,"delta_vs_net_sign_matrix":{c:cn[c] for c in CELLS},
            "delta_vs_net_plus_valuation_sign_matrix":{c:cv[c] for c in CELLS},
            "net_sign_agree":net_agree,"net_plus_valuation_sign_agree":adjusted_agree,
            "net_sign_agreement_fraction":rat(net_agree,k),"net_plus_valuation_agreement_fraction":rat(adjusted_agree,k),
            "both_agree":both_agree,"valuation_representation_improves_agreement":improved,
            "valuation_representation_worsens_agreement":worse,"agreement_status_unchanged":stable,
            "paired_agreement_difference":rat(adjusted_agree-net_agree,k),
            "illustrative_half_display_tick_robust_common_support":support,
            "robust_common_net_agree":sum(sign(d)==sign(n) for d,n,_,_ in strict_rows),
            "robust_common_net_plus_valuation_agree":sum(sign(d)==sign(n+v) for d,n,v,_ in strict_rows)}


def leave_quarter_out(items:dict[str,tuple[int,int,int,int]])->dict:
    quarters=sorted({quarter(m) for m in items})
    blocks=[]
    vals=[]
    for q in quarters:
        kept=[o for m,o in items.items() if quarter(m)!=q]
        stats=direction(kept)
        d=stats["paired_agreement_difference"]
        supported=len(kept)>=6
        blocks.append({"omitted_quarter":q,"remaining_n":len(kept),"paired_agreement_difference":d,"descriptive_support_at_least_six":supported})
        if supported and d is not None:
            vals.append(Fraction(*d))
    return {"blocks":blocks,"supported_leave_one_quarter_out":len(vals),
            "paired_difference_min":rat(min(vals).numerator,min(vals).denominator) if vals else None,
            "paired_difference_max":rat(max(vals).numerator,max(vals).denominator) if vals else None,
            "not_inferential_interval":True}


def window(panel:dict,start:str,end:str)->dict:
    if (start,end) not in WINDOWS:
        raise ValueError("fixed window")
    months=[m for m in tic.axis() if start<=m<=end]
    items={m:o for m in months if (o:=observation(panel,m,start)) is not None}
    return {"start":start,"end":end,"native_months":len(months),"eligible_adjacent":len(items),
            "ineligible_nonboundary":len(months)-1-len(items),
            "sign_agreement":direction(list(items.values())),"quarter_leave_out":leave_quarter_out(items)}


def subgroup_bridge(panels:dict,start:str,end:str)->dict:
    if (start,end) not in WINDOWS:
        raise ValueError("fixed window")
    gp,op,np=(panels[c][1] for c in ("99996","99990","99991"))
    months=[m for m in tic.axis() if start<=m<=end]
    native={k:[] for k in tic.COLS[3:]}
    obs={k:[] for k in ("stock_delta","net","valuation","other")}
    residual_sign_opposes=[]
    for m in months:
        for i,k in enumerate(tic.COLS[3:]):
            g,o,n=(p[m][i] for p in (gp,op,np))
            if None not in (g,o,n):
                native[k].append(g-o-n)
        trio=[observation(p,m,start) for p in (gp,op,np)]
        if all(x is not None for x in trio):
            for i,k in enumerate(obs):
                g,o,n=(x[i] for x in trio)
                obs[k].append(g-o-n)
            _,o,n=(x[3] for x in trio)
            residual_sign_opposes.append(o*n<0)
    return {"start":start,"end":end,"grand_minus_official_nonofficial_native":{k:tic.residual(v) for k,v in native.items()},
            "grand_minus_official_nonofficial_adjacent":{k:tic.residual(v) for k,v in obs.items()},
            "other_residual_opposing_subgroup_signs":{"complete":len(residual_sign_opposes),"count":sum(residual_sign_opposes)},
            "overlapping_decompositions_not_independent_evidence":True}


def receipt_bytes(root:Path)->bytes:
    panels,capture=tic.load(root)
    result={"schema":"quantai-tic-stock-flow-disagreement-v1",
            "classification":"actual retrospective native accounting proxy audit, previously examined captures",
            "source":{"capture":capture,"receipt_sha256":tic.RECEIPT_SHA,"payload_sha256":tic.DATA_SHA,"rights":"official public no-key access; local research only, terms conditional, no raw redistribution"},
            "method":{"windows":"fixed Feb2023-Dec2024 and Jan2025-Oct2026; no cross-window adjacent change, no imputation",
                      "metric":"displayed sign agreement (negative/zero/positive) of stock delta vs reported net and net+long price valuation, paired same native complete rows; this is accounting not prediction",
                      "comparison":"net-only versus net-plus-price-valuation on identical eligible rows; disagreement remains if other changes shift sign; no causal explanation",
                      "blocks":"calendar-quarter delete-one descriptive range, min six retained; not a confidence interval or inference",
                      "rounding":"illustrative half-million perturbation each native field; common robust sign support reported, not certified source precision",
                      "subgroups":"grand versus official+nonofficial rows, reported code identities; no independent pooling",
                      "vintage":"current revised capture on Dec26 2026; no historical as-issued evidence; expanded SLT after Feb2023, valuation first released April2024"},
            "panels":{c:{"name":panels[c][0],"windows":[window(panels[c][1],a,b) for a,b in WINDOWS]} for c in CODES},
            "official_nonofficial_bridge":[subgroup_bridge(panels,a,b) for a,b in WINDOWS],
            "claims":{"historical_as_issued":False,"prediction":False,"causality":False,"investment_signal":False,
                      "actual_orders":False,"commercial_clearance":False,"raw_rows_exported":False}}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
