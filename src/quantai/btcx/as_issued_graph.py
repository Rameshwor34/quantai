"""Generated bi-temporal graph witness: event time is not observation availability."""

from __future__ import annotations

import copy
import math

import numpy as np

from quantai.btcx.protocol import binary_metrics

VERSION="generated-as-issued-graph-v1"
MAX_TIME=10_000
MAX_EVENTS=1000


def _require(condition,message):
    if not condition:
        raise ValueError(message)


def _tick(x,name):
    _require(type(x) is int and 0<=x<=MAX_TIME,f"{name} must be bounded nonnegative integer")
    return x


def _id(x,name):
    _require(isinstance(x,str) and 0<len(x)<=40 and x.strip()==x,f"invalid {name}")
    return x


def validate_events(events):
    """Strict synthetic node/edge/revision/label event and availability clocks."""
    _require(isinstance(events,dict) and set(events)=={"nodes","edges","features","labels"},"event schema mismatch")
    _require(all(isinstance(v,list) for v in events.values()) and
             0<len(events["nodes"]) and sum(len(v) for v in events.values())<=MAX_EVENTS,"event resource limit")
    nodes={}
    edges={}
    revisions={}
    labels={}
    for n in events["nodes"]:
        _require(isinstance(n,dict) and set(n)=={"id","event","available"},"node schema mismatch")
        ident=_id(n["id"],"node id")
        _require(ident not in nodes,"duplicate node")
        event,available=_tick(n["event"],"node event"),_tick(n["available"],"node available")
        _require(event<=available,"node availability precedes event")
        nodes[ident]=n
    for e in events["edges"]:
        _require(isinstance(e,dict) and set(e)=={"id","src","dst","event","available"},"edge schema mismatch")
        ident=_id(e["id"],"edge id")
        _require(ident not in edges and e["src"] in nodes and e["dst"] in nodes and e["src"]!=e["dst"],"duplicate/invalid edge endpoint")
        event,available=_tick(e["event"],"edge event"),_tick(e["available"],"edge available")
        _require(max(nodes[e["src"]]["event"],nodes[e["dst"]]["event"])<=event<=available,"edge event/availability chronology invalid")
        edges[ident]=e
    for f in events["features"]:
        _require(isinstance(f,dict) and set(f)=={"node","effective","available","value"} and f["node"] in nodes,"feature schema/endpoint mismatch")
        effective,available=_tick(f["effective"],"feature effective"),_tick(f["available"],"feature available")
        _require(nodes[f["node"]]["event"]<=effective<=available,"feature revision chronology invalid")
        value=f["value"]
        _require(type(value) in (int,float) and math.isfinite(value) and 0<=value<=1,"synthetic feature outside [0,1]")
        key=(f["node"],effective,available)
        _require(key not in revisions,"duplicate feature revision clock")
        revisions[key]=f
    for y in events["labels"]:
        _require(isinstance(y,dict) and set(y)=={"node","event","available","value"} and y["node"] in nodes,"label schema/endpoint mismatch")
        ident=y["node"]
        _require(ident not in labels and type(y["value"]) is int and y["value"] in (0,1),"duplicate/invalid label")
        event,available=_tick(y["event"],"label event"),_tick(y["available"],"label available")
        _require(nodes[ident]["event"]<=event<=available,"label chronology invalid")
        labels[ident]=y
    return nodes,edges,revisions,labels


def _choose_revision(existing,new):
    return new if existing is None or (new["effective"],new["available"])>(existing["effective"],existing["available"]) else existing


def _snapshot(nodes,edges,revisions,degree=None):
    """Internal view; individual ids are never emitted by the public aggregate audit."""
    incoming={n:[] for n in nodes}
    for e in edges.values():
        incoming[e["dst"]].append(e["src"])
    if degree is None:
        degree={n:len(v) for n,v in incoming.items()}
    neighbor={}
    for n,src in incoming.items():
        values=[revisions[s]["value"] for s in sorted(src) if s in revisions]
        neighbor[n]=float(math.fsum(values)/len(values)) if values else None
    return {"nodes":set(nodes),"edges":set(edges),"degree":dict(degree),
            "revisions":{n:(f["effective"],f["available"],float(f["value"])) for n,f in revisions.items()},
            "incoming_neighbor_mean":neighbor}


def fresh_prefix(events,issue,*,mode="as_issued",step_width=10):
    """Independent filter-and-recompute prefix; event-only/snapshot are deliberate look-ahead contrasts."""
    nodes,edges,revisions,_=validate_events(events)
    issue=_tick(issue,"issue clock")
    _require(type(step_width) is int and 1<=step_width<=100,"invalid coarse step width")
    _require(mode in ("as_issued","event_only","coarse_snapshot"),"unknown view mode")
    limit=((issue//step_width)+1)*step_width-1 if mode=="coarse_snapshot" else issue
    observed={k for k,n in nodes.items() if n["event"]<=limit and (mode!="as_issued" or n["available"]<=issue)}
    admitted={k:e for k,e in edges.items() if e["event"]<=limit and e["src"] in observed and e["dst"] in observed
              and (mode!="as_issued" or e["available"]<=issue)}
    features={}
    for f in revisions.values():
        if f["node"] in observed and f["effective"]<=limit and (mode!="as_issued" or f["available"]<=issue):
            features[f["node"]]=_choose_revision(features.get(f["node"]),f)
    return _snapshot(observed,admitted,features)


def incremental_prefixes(events,issues):
    """Replay activation batches in availability-time order, then snapshot requested clocks."""
    nodes,edges,revisions,_=validate_events(events)
    clocks=list(issues)
    _require(bool(clocks) and len(clocks)<=100 and clocks==sorted(set(clocks)),"issue clocks must be ordered unique")
    for issue in clocks:
        _tick(issue,"issue clock")
    actions=[]
    for k,n in nodes.items():
        actions.append((n["available"],0,k,n))
    for key,f in revisions.items():
        activated=max(f["available"],nodes[f["node"]]["available"])
        actions.append((activated,1,key,f))
    for k,e in edges.items():
        activated=max(e["available"],nodes[e["src"]]["available"],nodes[e["dst"]]["available"])
        actions.append((activated,2,k,e))
    actions.sort(key=lambda a:(a[0],a[1],a[2]))
    observed=set()
    admitted={}
    features={}
    degree={}
    result={}
    i=0
    for issue in clocks:
        while i<len(actions) and actions[i][0]<=issue:
            _,kind,k,value=actions[i]
            if kind==0:
                observed.add(k)
                degree[k]=0
            elif kind==1:
                ident=value["node"]
                _require(ident in observed,"feature activation before node")
                features[ident]=_choose_revision(features.get(ident),value)
            else:
                _require(value["src"] in observed and value["dst"] in observed,"edge activation before endpoint")
                admitted[k]=value
                degree[value["dst"]]+=1
            i+=1
        result[issue]=_snapshot(observed,admitted,features,degree)
    return result


def _contamination(issued,alternative,events,issue):
    nodes,edges,_,_=validate_events(events)
    added_nodes=alternative["nodes"]-issued["nodes"]
    added_edges=alternative["edges"]-issued["edges"]
    changed=[n for n in issued["nodes"] if alternative["revisions"].get(n)!=issued["revisions"].get(n)]
    future_rev=delayed_rev=0
    for n in changed:
        alt=alternative["revisions"].get(n)
        if alt is not None:
            future_rev+=int(alt[0]>issue)
            delayed_rev+=int(alt[0]<=issue<alt[1])
    return {"extra_nodes":len(added_nodes),"extra_nodes_future_event":sum(nodes[n]["event"]>issue for n in added_nodes),
            "extra_nodes_delayed_availability":sum(nodes[n]["event"]<=issue<nodes[n]["available"] for n in added_nodes),
            "extra_edges":len(added_edges),"extra_edges_future_event":sum(edges[e]["event"]>issue for e in added_edges),
            "extra_edges_delayed_or_endpoint_unobserved":sum(edges[e]["event"]<=issue for e in added_edges),
            "issued_nodes_with_changed_degree":sum(alternative["degree"][n]!=issued["degree"][n] for n in issued["nodes"]),
            "issued_nodes_with_changed_revision":len(changed),
            "changed_revision_future_effective":future_rev,"changed_revision_delayed_available":delayed_rev,
            "issued_nodes_with_changed_neighbor_summary":sum(alternative["incoming_neighbor_mean"][n]!=issued["incoming_neighbor_mean"][n] for n in issued["nodes"])}


def _fixed_score(view,n):
    rev=view["revisions"].get(n)
    neighbor=view["incoming_neighbor_mean"][n]
    value=rev[2] if rev is not None else 0.
    score=.1+.25*view["degree"][n]+.4*value+.2*(neighbor if neighbor is not None else 0.)
    return min(1.,max(0.,score))


def _metrics(issued,view,labels,evaluate_at):
    # All alternative views evaluated on exactly issued target identities and
    # only labels available by the explicit evaluation clock.
    target=sorted(n for n in issued["nodes"] if n in labels and labels[n]["available"]<=evaluate_at)
    yy=np.asarray([labels[n]["value"] for n in target],dtype=int)
    p=np.asarray([_fixed_score(view,n) for n in target],dtype=float)
    return {"issued_targets":len(issued["nodes"]),"evaluated_known":len(target),
            "unknown_at_evaluation":len(issued["nodes"])-len(target),"known_positive":int(yy.sum()),
            "feature_missing_on_evaluated_targets":sum(n not in view["revisions"] for n in target),
            "neighbor_summary_missing_on_evaluated_targets":sum(view["incoming_neighbor_mean"][n] is None for n in target),
            "fixed_threshold_metrics":binary_metrics(yy,p) if len(yy) else None,
            "brier_score":float(np.mean((p-yy)**2)) if len(yy) else None}


def as_issued_audit(events,issues,*,evaluate_at,step_width=10):
    """Aggregate-only comparison; deterministic fixed rule, no training or tuning."""
    _,_,_,labels=validate_events(events)
    clocks=list(issues)
    evaluate_at=_tick(evaluate_at,"evaluation clock")
    _require(bool(clocks) and evaluate_at>=max(clocks),"evaluation must not precede issue clock")
    replay=incremental_prefixes(events,clocks)
    results=[]
    for issue in clocks:
        issued=fresh_prefix(events,issue,step_width=step_width)
        _require(replay[issue]==issued,"incremental/fresh prefix parity failure")
        event_only=fresh_prefix(events,issue,mode="event_only",step_width=step_width)
        coarse=fresh_prefix(events,issue,mode="coarse_snapshot",step_width=step_width)
        views={"as_issued":issued,"event_only":event_only,"coarse_snapshot":coarse}
        results.append({"issue":issue,"coarse_snapshot_end":((issue//step_width)+1)*step_width-1,
                        "prefix_parity":True,"issued_nodes":len(issued["nodes"]),"issued_edges":len(issued["edges"]),
                        "event_only_contamination":_contamination(issued,event_only,events,issue),
                        "coarse_snapshot_contamination":_contamination(issued,coarse,events,issue),
                        "fixed_rule_evaluation":{k:_metrics(issued,v,labels,evaluate_at) for k,v in views.items()}})
    return {"version":VERSION,"event_counts":{k:len(v) for k,v in events.items()},
            "issue_count":len(clocks),"evaluation_clock":evaluate_at,"step_width":step_width,
            "prefix_parity_count":len(clocks),"rows":results,"decision_valid":False,
            "fixed_score_rule":"clip(.1 + .25*incoming_degree + .4*available_node_value + .2*available_incoming_neighbor_mean, 0,1); missing values zero; threshold .5",
            "note":"Generated bi-temporal witness only. Coarse and event-only views deliberately expose unavailable information; retrospective labels gated by evaluation clock. No real graph provenance or operational claim."}


def synthetic_events():
    """Small exact clock fixture with delayed arrivals and obsolete late revisions."""
    def n(i,e,a):
        return {"id":i,"event":e,"available":a}
    def e(i,s,d,event,available):
        return {"id":i,"src":s,"dst":d,"event":event,"available":available}
    def f(n,e,a,v):
        return {"node":n,"effective":e,"available":a,"value":v}
    def y(n,e,a,v):
        return {"node":n,"event":e,"available":a,"value":v}
    return {"nodes":[n("a",0,0),n("b",1,1),n("c",2,7),n("d",6,6),n("e",8,10),n("f",11,11)],
            "edges":[e("ab","a","b",1,1),e("bc","b","c",2,8),e("ad","a","d",6,6),
                     e("cd","c","d",6,9),e("de","d","e",8,10),e("bf","b","f",11,11)],
            "features":[f("a",0,0,.1),f("a",4,7,.9),f("a",6,6,.7),
                        f("b",1,1,.2),f("b",3,9,.8),f("c",2,7,.8),f("d",6,6,.9),
                        f("e",8,10,.8),f("f",11,11,.3)],
            "labels":[y("a",4,11,1),y("b",4,9,0),y("c",8,12,1),y("d",8,13,1),y("e",10,12,0),y("f",12,20,1)]}


def synthetic_witness():
    events=synthetic_events()
    issues=[2,5,6,7,9,11]
    original=incremental_prefixes(events,issues)
    perturbed=copy.deepcopy(events)
    # New late-arriving edge/revision with old event clocks and an entirely
    # future node. They must not alter already-issued prefixes.
    perturbed["nodes"].append({"id":"later","event":20,"available":22})
    perturbed["edges"].extend([{"id":"late-old","src":"a","dst":"b","event":2,"available":20},
                                {"id":"later-edge","src":"a","dst":"later","event":20,"available":23}])
    perturbed["features"].extend([{"node":"b","effective":3,"available":21,"value":1.},
                                  {"node":"a","effective":21,"available":22,"value":1.}])
    changed=incremental_prefixes(perturbed,issues)
    # Input row ordering must not affect same-tick batches.
    reversed_events={k:list(reversed(v)) for k,v in events.items()}
    reverse=incremental_prefixes(reversed_events,issues)
    _require(original==changed==reverse,"as-issued future/late/reorder invariance failed")
    return {"version":"generated-bi-temporal-witness-v1","future_late_invariance_checks":len(issues),
            "input_order_invariance_checks":len(issues),"violations":0,
            "audit":as_issued_audit(events,issues,evaluate_at=12),"decision_valid":False}
