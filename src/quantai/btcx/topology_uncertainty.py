"""Exact bounded generated topology perturbation witness; no H3 inputs."""
from __future__ import annotations

import hashlib
import itertools
import json
from fractions import Fraction
from pathlib import Path

VERSION = "generated-topology-uncertainty-v1"
SEEDS = (3, 11, 41)


def _nodes(history,test):
    h,t=tuple(history),tuple(test)
    if (not 1<=len(h)<=20 or not 1<=len(t)<=20 or any(type(x) is not int for x in h+t)
            or len(set(h+t))!=len(h+t)):
        raise ValueError("bounded disjoint unique integer nodes required")
    return h,t


def _edges(history,test,edges):
    h,t=_nodes(history,test)
    e=tuple(tuple(x) for x in edges)
    if any(len(x)!=2 or any(type(i) is not int for i in x) or x[0] not in h or x[1] not in t for x in e) or len(set(e))!=len(e):
        raise ValueError("invalid repeated or non-historical bipartite edge")
    return frozenset(e)


def degree(history,test,edges):
    h,t=_nodes(history,test)
    e=_edges(h,t,edges)
    return {i:sum(i in x for x in e) for i in h+t}


def swap_set(history,test,edges,swap):
    """Candidate specifies two existing edges, crossed endpoints become additions."""
    e=_edges(history,test,edges)
    try:
        (a,b),(c,d)=tuple(tuple(x) for x in swap)
    except (ValueError,TypeError) as exc:
        raise ValueError("two existing edges required") from exc
    removed=frozenset(((a,b),(c,d)))
    added=frozenset(((a,d),(c,b)))
    if any(type(x) is not int for x in (a,b,c,d)) or a==c or b==d or not removed<=e or added&e:
        raise ValueError("swap must cross distinct base edges into absent edges")
    return removed,added


def enumerate_graphs(history,test,edges,candidates,budget):
    """Simultaneous edge-disjoint subset of predeclared base swaps (not all rewires)."""
    base=_edges(history,test,edges)
    candidates=tuple(candidates)
    if len(candidates)>8 or type(budget) is not int or not 0<=budget<=3:
        raise ValueError("bounded stress set required")
    swaps=[swap_set(history,test,base,s) for s in candidates]
    if len(set(swaps))!=len(swaps):
        raise ValueError("duplicate swap candidates")
    graphs={base}
    admissible=1
    attempts=1
    for size in range(1,min(len(swaps),budget)+1):
        for indices in itertools.combinations(range(len(swaps)),size):
            attempts+=1
            rm,ad=set(),set()
            for i in indices:
                a,b=swaps[i]
                if rm&a or ad&b:
                    break
                rm.update(a)
                ad.update(b)
            else:
                graph=frozenset((base-rm)|ad)
                if degree(history,test,graph)!=degree(history,test,base):
                    raise AssertionError("degree preservation failed")
                graphs.add(graph)
                admissible+=1
    return sorted(graphs,key=lambda g:tuple(sorted(g))), attempts,admissible


def predict(history,test,edges,labels,local):
    """Only fixed historical labels and local test scores enter the predictor."""
    h,t=_nodes(history,test)
    e=_edges(h,t,edges)
    if (set(labels)!=set(h) or any(type(v) is not int or v not in (0,1) for v in labels.values())
            or set(local)!=set(t) or any(not isinstance(v,Fraction) or not 0<=v<=1 for v in local.values())):
        raise ValueError("invalid historical labels or exact test local scores")
    out={}
    for i in sorted(t):
        vals=[labels[a] for a,b in e if b==i]
        neighbor=Fraction(1+sum(vals),2+len(vals))
        out[i]=(local[i]+neighbor)/2
    return out


def membership(scores,k):
    if type(k) is not int or not 1<=k<=len(scores):
        raise ValueError("review budget outside score support")
    boundary=sorted(scores.values(),reverse=True)[k-1]
    above=sum(p>boundary for p in scores.values())
    tied=sum(p==boundary for p in scores.values())
    return {i:Fraction(1) if p>boundary else Fraction(k-above,tied) if p==boundary else Fraction(0)
            for i,p in scores.items()}


def _order(a,b):
    return int(a>b)-int(a<b)


def audit(history,test,edges,candidates,budget,historical_labels,local,test_labels,k):
    t=tuple(sorted(test))
    if set(test_labels)!=set(t) or any(type(x) is not int or x not in (0,1) for x in test_labels.values()):
        raise ValueError("complete generated binary evaluation labels required")
    graphs,attempts,admissible=enumerate_graphs(history,t,edges,candidates,budget)
    base=predict(history,t,edges,historical_labels,local)
    base_m=membership(base,k)
    all_p=[predict(history,t,g,historical_labels,local) for g in graphs]
    all_m=[membership(p,k) for p in all_p]
    def bounds(xs):
        xs=list(xs)
        return min(xs),max(xs)
    def brier(p):
        return sum((p[i]-test_labels[i])**2 for i in t)/len(t)
    def yield_at(m):
        return sum(m[i]*test_labels[i] for i in t)
    score_bounds={i:bounds(p[i] for p in all_p) for i in t}
    member_bounds={i:bounds(m[i] for m in all_m) for i in t}
    rank_bounds={}
    for i in t:
        rank_bounds[i]=(min(1+sum(p[j]>p[i] for j in t) for p in all_p),
                        max(sum(p[j]>=p[i] for j in t) for p in all_p))
    pairs=0
    invariant=0
    possible_tie=0
    reversible=0
    for a,b in itertools.combinations(t,2):
        orders={_order(p[a],p[b]) for p in all_p}
        pairs+=1
        invariant+=len(orders)==1
        possible_tie+=0 in orders
        reversible+=(-1 in orders and 1 in orders)
    exact_brier=bounds(brier(p) for p in all_p)
    exact_yield=bounds(yield_at(m) for m in all_m)
    independent_brier=(
        sum(min((x-test_labels[i])**2 for x in score_bounds[i]) for i in t)/len(t),
        sum(max((x-test_labels[i])**2 for x in score_bounds[i]) for i in t)/len(t))
    pos=[i for i in t if test_labels[i]]
    neg=[i for i in t if not test_labels[i]]
    independent_yield=(
        max(sum((member_bounds[i][0] for i in pos),Fraction(0)),
            k-sum((member_bounds[i][1] for i in neg),Fraction(0))),
        min(sum((member_bounds[i][1] for i in pos),Fraction(0)),
            k-sum((member_bounds[i][0] for i in neg),Fraction(0))))
    for exact,relax in ((exact_brier,independent_brier),(exact_yield,independent_yield)):
        if not relax[0]<=exact[0]<=exact[1]<=relax[1]:
            raise AssertionError("coupled extrema escaped independent relaxation")
    # Half-L1 distance of expected selection vectors, not realized overlap.
    turnover=bounds(sum(abs(m[i]-base_m[i]) for i in t)/2 for m in all_m)
    return {"budget":budget,"subset_attempts":attempts,"admissible_subsets":admissible,"unique_graphs":len(graphs),
            "node_count":len(t),"review_budget":k,"baseline_brier":brier(base),"local_brier":brier(local),
            "baseline_expected_positive_yield":yield_at(base_m),
            "exact_brier_bounds":exact_brier,"independent_brier_relaxation":independent_brier,
            "exact_yield_bounds":exact_yield,"independent_yield_relaxation":independent_yield,
            "expected_membership_half_l1_bounds":turnover,
            "invariant_score_nodes":sum(lo==hi for lo,hi in score_bounds.values()),
            "score_width_max":max(hi-lo for lo,hi in score_bounds.values()),
            "rank_width_max":max(hi-lo for lo,hi in rank_bounds.values()),
            "pair_count":pairs,"invariant_order_pairs":invariant,
            "possible_tie_pairs":possible_tie,"strict_reversal_pairs":reversible,
            "membership_interval_width_max":max(hi-lo for lo,hi in member_bounds.values()),
            "exact_node_bounds_internal":{"score":score_bounds,"membership":member_bounds,"rank":rank_bounds}}


def generated_fixture(seed):
    """Fixed candidate swaps, generated rational local features (no actual data)."""
    h=tuple(range(8))
    t=tuple(range(10,18))
    e=tuple((a,t[j]) for j in range(8) for a in (j,(j+1)%8))
    # Cross links between separated tests; overlapping candidate resources create coupling.
    pairs=((0,3),(0,4),(1,5),(2,6),(3,7),(4,7),(5,2),(6,1))
    swaps=tuple(((a,t[a]),(b,t[b])) for a,b in pairs)
    historical={i:int(i in (0,1,4,6)) for i in h}
    labels={i:int((j+seed)%5<2) for j,i in enumerate(t)}
    local={i:Fraction(2+(j*seed)%7,10) for j,i in enumerate(t)}
    return h,t,e,swaps,historical,local,labels


def _encode(x):
    if isinstance(x,Fraction):
        return {"exact":str(x),"value":float(x)}
    if isinstance(x,dict):
        return {str(k):_encode(v) for k,v in x.items()}
    if isinstance(x,(tuple,list)):
        return [_encode(v) for v in x]
    return x


def run_generated_campaign():
    records=[]
    for seed in SEEDS:
        h,t,e,c,hist,local,labels=generated_fixture(seed)
        rows=[]
        for budget in range(4):
            row=audit(h,t,e,c,budget,hist,local,labels,3)
            # No node-level score or rank data in the exported aggregate receipt.
            row.pop("exact_node_bounds_internal")
            if rows:
                for key in ("exact_brier_bounds","exact_yield_bounds"):
                    old,new=rows[-1][key],row[key]
                    if not new[0]<=old[0]<=old[1]<=new[1]:
                        raise AssertionError("nested budget monotonicity failed")
            rows.append(row)
        records.append({"seed":seed,"fixture_sha256":hashlib.sha256(json.dumps(_encode(
            [h,t,e,c,hist,local,labels]),sort_keys=True,separators=(",",":")).encode()).hexdigest(),
                        "budgets":rows})
    config={"seeds":SEEDS,"budgets":[0,1,2,3],"review_budget":3,
            "smoothing":[1,1],"blend_weight":"1/2","stress":"simultaneous edge-disjoint base swaps"}
    return _encode({"protocol":VERSION,"source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    "config_sha256":hashlib.sha256(json.dumps(config,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
                    "scope":"generated bounded predeclared swap subsets, not all possible graph perturbations",
                    "caveat":"evaluation labels never enter scores; generated extrema do not establish real adversarial robustness",
                    "tie_policy":"uniform expected membership at kth boundary; half-L1 expected vector change not realized turnover",
                    "records":records})
