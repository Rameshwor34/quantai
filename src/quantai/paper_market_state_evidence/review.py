"""Separate historical decision-clock and later observed state compatibility."""
from __future__ import annotations

from collections import Counter

from quantai.quote_stream.model import NS, clock, sha

from .model import parse_fixture


def _identity(row):
    return {k:v for k,v in row.items() if k not in {"ordinal","observed_at"}}


def _unique(rows):
    accepted={}
    conflicts=set()
    repeats=0
    for row in rows:
        key=row["id"]
        if key in accepted:
            if _identity(accepted[key])==_identity(row):
                repeats+=1
            else:
                conflicts.add(key)
        else:
            accepted[key]=row
    return accepted,conflicts,repeats


def _timeline(rows):
    by_id,conflicts,_=_unique(rows)
    if conflicts:
        return None,"conflicting_status_identity"
    by_seq={}
    for r in by_id.values():
        seq=r["sequence"]
        if seq in by_seq:
            return None,"conflicting_status_sequence"
        by_seq[seq]=r
    if not by_seq:
        return None,"no_status_observed"
    if set(by_seq)!=set(range(1,max(by_seq)+1)):
        return None,"incomplete_status_sequence"
    timeline=[by_seq[i] for i in sorted(by_seq)]
    at=[clock(r["source_at"])[0] for r in timeline]
    if any(a>=b for a,b in zip(at,at[1:])):
        return None,"nonmonotonic_status_clock"
    return timeline,None


def _classify(rows,claim,scope):
    timeline,error=_timeline(rows)
    if error:
        return {"state":"unknown","reason":error,"status_sequence":None}
    fill_at=clock(claim["source_at"])[0]
    if any(clock(r["source_at"])[0]==fill_at for r in timeline):
        return {"state":"unknown","reason":"same_source_clock_ambiguous","status_sequence":None}
    eligible=[r for r in timeline if clock(r["source_at"])[0]<fill_at]
    if not eligible:
        return {"state":"unknown","reason":"no_strict_prior_status","status_sequence":None}
    r=eligible[-1]
    result={"status_sequence":r["sequence"]}
    if fill_at-clock(r["source_at"])[0]>scope["status_max_age_seconds"]*NS:
        return {**result,"state":"unknown","reason":"stale_prior_status"}
    if r["state"]=="unsupported":
        return {**result,"state":"unknown","reason":"unsupported_prior_status"}
    if r["state"]=="continuous_open":
        return {**result,"state":"compatible","reason":"fresh_open_status"}
    return {**result,"state":"incompatible","reason":r["state"]}


def _review(scope,rows,coverage):
    status=[r for r in rows if r["kind"]=="status"]
    claims=[r for r in rows if r["kind"]=="claim"]
    by_id,conflicts,repeats=_unique(claims)
    _,status_conflicts,status_repeats=_unique(status)
    details=[]
    units=Counter({"compatible":0,"incompatible":0,"unknown":0})
    for key,claim in by_id.items():
        if key in conflicts:
            details.append({"claim_id":key,"units":None,"decision_clock":None,
                            "review_clock":{"state":"unknown","reason":"conflicting_claim_identity"}})
            continue
        causal=[r for r in status if clock(r["observed_at"])[0]<clock(claim["source_at"])[0]]
        decision=_classify(causal,claim,scope)
        later=_classify(status,claim,scope)
        if coverage!="complete_generated_scope":
            later={"state":"unknown","reason":"partial_as_of_scope","status_sequence":None}
        details.append({"claim_id":key,"units":claim["units"],"decision_clock":decision,
                        "review_clock":later,"classification_changed":decision!=later})
        units[later["state"]]+=claim["units"]
    total=sum(units.values())
    return {"scope":scope["id"],"coverage":coverage,"claim_rows":len(claims),
            "status_rows":len(status),"duplicate_claim_deliveries":repeats,
            "duplicate_status_deliveries":status_repeats,
            "conflicting_claim_identities":len(conflicts),"conflicting_status_identities":len(status_conflicts),
            "uncontested_claim_units":total,"classified_uncontested_units":dict(units),
            "complete_claim_units":total if coverage=="complete_generated_scope" and not conflicts else None,
            "claims":details}


def study(d,pin):
    parse_fixture(d)
    windows=[]
    for w in d["reviews"]:
        rows=d["events"][:w["through_ordinal"]]
        result={"id":w["id"],"at":w["at"],"through_ordinal":w["through_ordinal"],
                "prefix_sha256":sha(rows),"scopes":[_review(s,[r for r in rows if r["scope"]==s["id"]],
                                                         w["coverage"][s["id"]]) for s in d["scopes"]]}
        windows.append(result)
    body={"schema":"quantai.generated-market-state-evidence.receipt.v1",
          "mode":"offline-fictional-status-compatibility-only","fixture_sha256":pin,
          "execution_authority":False,"cancellation_inferred":False,"fill_validity_certified":False,
          "reviews":windows}
    return {**body,"receipt_sha256":sha(body)}
