"""Generated ambiguous identity linkage, not actual AML record linkage."""
from __future__ import annotations

import hashlib
import itertools
import json
from fractions import Fraction
from pathlib import Path

VERSION = "generated-linkage-uncertainty-v1"


def validate(slots,records,candidates):
    """Mappings slot -> clock/group and record -> (clock/group, binary label)."""
    if (not 1<=len(slots)<=8 or len(records)!=len(slots) or set(slots)&set(records)
            or any(type(i) is not int for i in (*slots,*records)) or set(candidates)!=set(slots)):
        raise ValueError("bounded disjoint equal-size identifiers and candidate keys required")
    if any(type(g) is not int or g<0 for g in slots.values()):
        raise ValueError("invalid group")
    if any(not isinstance(v,tuple) or len(v)!=2 or type(v[0]) is not int or v[0]<0
           or type(v[1]) is not int or v[1] not in (0,1) for v in records.values()):
        raise ValueError("invalid grouped binary label records")
    result={}
    for i,links in candidates.items():
        opts=tuple(links)
        if (not opts or any(type(j) is not int or j not in records or records[j][0]!=slots[i] for j in opts)
                or len(set(opts))!=len(opts)):
            raise ValueError("empty duplicate unknown or cross-group linkage candidate")
        result[i]=tuple(sorted(opts))
    return result


def enumerate_matchings(slots,records,candidates):
    options=validate(slots,records,candidates)
    # Most constrained first, stable identity order; output canonical slot order.
    order=sorted(slots,key=lambda i:(len(options[i]),i))
    keys=sorted(slots)
    results=[]
    def visit(k,available,current):
        if k==len(order):
            results.append(tuple(current[i] for i in keys))
            return
        i=order[k]
        for j in options[i]:
            if j in available:
                current[i]=j
                visit(k+1,available-{j},current)
                del current[i]
    visit(0,set(records),{})
    if not results:
        raise ValueError("no feasible perfect matching; identity linkage infeasible")
    return keys,sorted(results)


def _scores(keys,scores):
    if set(scores)!=set(keys) or any(not isinstance(x,Fraction) or not 0<=x<=1 for x in scores.values()):
        raise ValueError("exact aligned scores required")
    return tuple(scores[i] for i in keys)


def metrics(y,scores,k):
    if (not y or len(y)!=len(scores) or any(type(x) is not int or x not in (0,1) for x in y)
            or any(not isinstance(x,Fraction) or not 0<=x<=1 for x in scores)
            or type(k) is not int or not 1<=k<=len(y)):
        raise ValueError("invalid metric inputs")
    total=sum(y)
    brier=sum((p-v)**2 for v,p in zip(y,scores))/len(y)
    tp=sum(v==1 and p>=Fraction(1,2) for v,p in zip(y,scores))
    fp=sum(v==0 and p>=Fraction(1,2) for v,p in zip(y,scores))
    ap=Fraction(0)
    pos=0
    seen=0
    for score in sorted(set(scores),reverse=True):
        labels=[v for v,p in zip(y,scores) if p==score]
        pos+=sum(labels)
        seen+=len(labels)
        if total:
            ap+=Fraction(sum(labels),total)*Fraction(pos,seen)
    boundary=sorted(scores,reverse=True)[k-1]
    over=sum(p>boundary for p in scores)
    ties=sum(p==boundary for p in scores)
    yield_=sum(v*(Fraction(1) if p>boundary else Fraction(k-over,ties) if p==boundary else 0)
               for v,p in zip(y,scores))
    return {"brier":brier,"tp":Fraction(tp),"fp":Fraction(fp),
            "fn":Fraction(total-tp),"tn":Fraction(len(y)-total-fp),
            "ap":ap if total else None,"expected_yield":yield_,
            "expected_precision":yield_/k}


def _range(values):
    values=list(values)
    if not values or any(v is None for v in values):
        return None
    return min(values),max(values)


def _metric_bounds(assignments,a,b,k):
    aa=[metrics(y,a,k) for y in assignments]
    bb=[metrics(y,b,k) for y in assignments]
    am={m:_range(x[m] for x in aa) for m in aa[0]}
    bm={m:_range(x[m] for x in bb) for m in bb[0]}
    paired={m:_range(x[m]-z[m] if x[m] is not None and z[m] is not None else None
                     for x,z in zip(aa,bb)) for m in aa[0]}
    independent={m:(am[m][0]-bm[m][1],am[m][1]-bm[m][0])
                 if am[m] is not None and bm[m] is not None else None for m in aa[0]}
    return am,bm,paired,independent


def audit(slots,records,candidates,scores_a,scores_b,k):
    keys,matchings=enumerate_matchings(slots,records,candidates)
    a,b=_scores(keys,scores_a),_scores(keys,scores_b)
    if type(k) is not int or not 1<=k<=len(keys):
        raise ValueError("invalid review budget")
    labels=sorted({tuple(records[r][1] for r in match) for match in matchings})
    options=[{y[i] for y in labels} for i in range(len(keys))]
    groups=sorted(set(slots.values()))
    support={g:sum(v[1] for v in records.values() if v[0]==g) for g in groups}
    # Relax one-to-one links to independently possible labels, retaining group class totals.
    relaxed=[y for y in itertools.product(*(sorted(v) for v in options))
             if all(sum(y[i] for i,s in enumerate(keys) if slots[s]==g)==support[g] for g in groups)]
    if not set(labels)<=set(relaxed):
        raise AssertionError("linkage label assignments escaped relaxation")
    am,bm,paired,independent=_metric_bounds(labels,a,b,k)
    ra,rb,rpaired,_=_metric_bounds(relaxed,a,b,k)
    for m in paired:
        if paired[m] is None:
            continue
        if not independent[m][0]<=paired[m][0]<=paired[m][1]<=independent[m][1]:
            raise AssertionError("paired bounds escaped componentwise relaxation")
        if not rpaired[m][0]<=paired[m][0]<=paired[m][1]<=rpaired[m][1]:
            raise AssertionError("linkage bounds escaped group-support relaxation")
    possible=[{match[i] for match in matchings} for i in range(len(keys))]
    return {"slots":len(keys),"positive_records":sum(support.values()),
            "group_positive_support":sorted((sum(slots[s]==g for s in keys),support[g]) for g in groups),
            "review_budget":k,"feasible_matchings":len(matchings),"feasible_distinct_label_vectors":len(labels),
            "relaxed_distinct_label_vectors":len(relaxed),
            "possible_links":sum(len(x) for x in possible),"forced_links":sum(len(x)==1 for x in possible),
            "forced_labels":sum(len(x)==1 for x in options),
            "score_a_bounds":am,"score_b_bounds":bm,"paired_a_minus_b_bounds":paired,
            "independent_model_contrast_relaxation":independent,
            "group_support_relaxation":{"score_a":ra,"score_b":rb,"paired":rpaired},
            "brier_order_reversal_possible":paired["brier"][0]<0<paired["brier"][1],
            "ap_order_reversal_possible":paired["ap"] is not None and paired["ap"][0]<0<paired["ap"][1]}


def generated_fixture():
    slots={i:i//4 for i in range(8)}
    records={20+i:(i//4,int(i%2==0)) for i in range(8)}
    candidates={
        "unique":{i:(20+i,) for i in slots},
        "pair_ambiguity":{i:tuple(20+j for j in range((i//2)*2,(i//2)*2+2)) for i in slots},
        "group_ambiguity":{i:tuple(20+j for j in range((i//4)*4,(i//4)*4+4)) for i in slots},
        "hall_impossible":{i:(20+i,) for i in slots},
    }
    candidates["hall_impossible"].update({0:(20,),1:(20,),2:(21,22),3:(23,)})
    a={i:Fraction(8 if i%4<2 else 2,10) for i in slots}
    b={i:Fraction(9 if i%2==0 else 1,10) for i in slots}
    return slots,records,candidates,a,b


def _encode(x):
    if isinstance(x,Fraction):
        return {"exact":str(x),"value":float(x)}
    if isinstance(x,dict):
        return {str(k):_encode(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):
        return [_encode(v) for v in x]
    return x


def _digest(x):
    return hashlib.sha256(json.dumps(_encode(x),sort_keys=True,separators=(",",":")).encode()).hexdigest()


def run_generated_campaign():
    slots,records,candidates,a,b=generated_fixture()
    reports={}
    for name,links in candidates.items():
        if name=="hall_impossible":
            try:
                enumerate_matchings(slots,records,links)
            except ValueError as exc:
                reports[name]={"status":"infeasible","reason":str(exc),"candidate_sha256":_digest(links)}
                continue
            raise AssertionError("infeasible linkage unexpectedly accepted")
        result=audit(slots,records,links,a,b,3)
        keys,matches=enumerate_matchings(slots,records,links)
        brute=[p for p in itertools.permutations(sorted(records)) if all(r in links[i] for i,r in zip(keys,p))]
        if matches!=brute:
            raise AssertionError("brute permutation parity failed")
        reports[name]={"status":"feasible","candidate_sha256":_digest(links),
                       "brute_permutations_checked":40320,"matching_parity":True,**result}
    for old,new in (("unique","pair_ambiguity"),("pair_ambiguity","group_ambiguity")):
        for m,bounds in reports[old]["paired_a_minus_b_bounds"].items():
            nxt=reports[new]["paired_a_minus_b_bounds"][m]
            if not nxt[0]<=bounds[0]<=bounds[1]<=nxt[1]:
                raise AssertionError("candidate expansion violated nested extrema")
    return _encode({"protocol":VERSION,"source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    "fixture_config_sha256":_digest([slots,records,candidates,a,b,3]),
                    "scope":"generated identity linkage candidates and fixed binary labels; no H3 or actual identity records",
                    "caveat":"set identification, not probabilistic linkage; all feasible matchings equally admissible not equally likely",
                    "reports":reports})
