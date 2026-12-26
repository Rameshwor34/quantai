"""Compare separately captured snapshots without mutating prior evidence or inferring reversals."""
from __future__ import annotations

import hashlib
from collections import Counter
from datetime import date

from quantai.forward_paper.model import pin
from quantai.paper_activity_readonly.model import CORRECTIONS, PIN_FIELDS, parse_fixture
from quantai.paper_statement_windows.review import study as prior_study
from quantai.quote_stream.model import canonical, choice, clock, exact_fields, sha

COVERAGE_KEYS=("fill_coverage","fee_coverage","account_coverage")


def file_pin(value):
    return hashlib.sha256(canonical(value)+b"\n").hexdigest()


def day(value):
    if type(value) is not str:
        raise ValueError("canonical statement UTC date required")
    d=date.fromisoformat(value)
    if d.isoformat()!=value:
        raise ValueError("canonical statement UTC date required")
    return d


def validate_plan(plan):
    exact_fields(plan,{"schema","mode","statement_start_date","statement_end_date","prior_capture_at","revision_capture_at",
                       "prior_activity_file_sha256","revision_activity_file_sha256","prior_window_plan_file_sha256",
                       "prior_status_file_sha256","prior_window_receipt_sha256"})
    choice(plan["schema"],{"quantai.generated-statement-revision-plan.v1"},"schema")
    choice(plan["mode"],{"generated-only-same-statement-scope"},"mode")
    start,end=day(plan["statement_start_date"]),day(plan["statement_end_date"])
    if not 0<=(end-start).days<=31:
        raise ValueError("bounded statement period required")
    old,new=(clock(plan[k]) for k in ("prior_capture_at","revision_capture_at"))
    if old[0]>=new[0] or day(old[1][:10])<end:
        raise ValueError("revision chronology or statement capture invalid")
    for key in plan:
        if key.endswith("_sha256"):
            pin(plan[key])
    return plan


def index_snapshot(data,plan,is_revision):
    # Statement dates are declared local-fixture scope, not a broker settlement guarantee.
    start,end=(day(plan[k]) for k in ("statement_start_date","statement_end_date"))
    entries={}
    duplicates=0
    late_notices=0
    for item in data["activities"]:
        row=item["record"]
        kind=row["activity_type"]
        event_day=day(clock(row["transaction_time"])[1][:10] if kind=="FILL" else row["date"])
        if not start<=event_day<=end:
            if is_revision and kind in CORRECTIONS and end<event_day<=day(clock(data["as_of"])[1][:10]):
                late_notices+=1
            else:
                raise ValueError("record outside declared statement scope")
        versions=entries.setdefault(row["id"],{})
        key=sha(row)
        if key in versions:
            duplicates+=1
        else:
            versions[key]=row
    return entries,duplicates,late_notices


def categories(before,after,complete):
    counts=Counter()
    kinds=Counter()
    changes=Counter()
    details=[]
    for identity in sorted(set(before)|set(after)):
        b,a=before.get(identity,{}),after.get(identity,{})
        if len(b)>1 or len(a)>1:
            result="identity_conflict_unknown"
        elif not b:
            result="added_explicit_claim"
        elif not a:
            result=("absent_from_complete_revision_not_proof_of_reversal" if complete else
                    "missing_in_partial_revision_unknown")
        elif b==a:
            result="unchanged_explicit_claim"
        else:
            result="same_identity_changed_claim"
        old=next(iter(b.values())) if len(b)==1 else None
        new=next(iter(a.values())) if len(a)==1 else None
        fields=[]
        if result=="same_identity_changed_claim":
            fields=sorted(k for k in set(old)|set(new) if k not in old or k not in new or old[k]!=new[k])
            changes.update(fields)
        if result!="unchanged_explicit_claim":
            kinds.update({r["activity_type"] for r in list(b.values())+list(a.values())})
        counts[result]+=1
        details.append({"identity_commitment":sha(identity),"prior_versions":sorted(b),
                        "revision_versions":sorted(a),"category":result,"changed_fields":fields})
    return counts,kinds,changes,sha(details)


def study(plan,revision,plan_pin,revision_pin,prior_inputs):
    validate_plan(plan)
    parse_fixture(revision)
    prior_plan,status,prior,prior_plan_pin,status_pin,prior_pin=prior_inputs
    parse_fixture(prior)
    if file_pin(plan)!=plan_pin or file_pin(revision)!=revision_pin:
        raise ValueError("independent revision plan or source pin differs")
    if (plan["prior_window_plan_file_sha256"],plan["prior_status_file_sha256"],
        plan["prior_activity_file_sha256"],plan["revision_activity_file_sha256"])!=(prior_plan_pin,status_pin,prior_pin,revision_pin):
        raise ValueError("revision plan independent source binding differs")
    if any(prior[k]!=revision[k] for k in PIN_FIELDS):
        raise ValueError("revision source identity differs from prior scope")
    if (clock(prior["as_of"])[0]!=clock(plan["prior_capture_at"])[0]
            or clock(revision["as_of"])[0]!=clock(plan["revision_capture_at"])[0]):
        raise ValueError("capture clock differs from independent snapshot declaration")
    if any(clock(item["observed_at"])[0]<=clock(prior["as_of"])[0] for item in revision["activities"]):
        raise ValueError("new capture must explicitly observe records after prior capture")
    original=prior_study(*prior_inputs)
    if original["receipt_sha256"]!=plan["prior_window_receipt_sha256"]:
        raise ValueError("independently recomputed prior review differs")
    final=original["windows"][-1]
    if clock(final["review_at"])[0]!=clock(prior["as_of"])[0]:
        raise ValueError("prior final review must align with earlier snapshot")
    b,bd,bl=index_snapshot(prior,plan,False)
    a,ad,al=index_snapshot(revision,plan,True)
    complete=all(revision[k]=="complete_generated_scope" for k in COVERAGE_KEYS)
    counts,kinds,fields,comparison_pin=categories(b,a,complete)
    correction_kinds=Counter()
    unsupported_kinds=Counter()
    for versions in a.values():
        for row in versions.values():
            if row["activity_type"] in CORRECTIONS:
                correction_kinds[row["activity_type"]]+=1
            elif row["activity_type"] not in {"FEE","FILL"}:
                unsupported_kinds[row["activity_type"]]+=1
    changed=sum(v for k,v in counts.items() if k!="unchanged_explicit_claim")
    downgrade=[k for k in COVERAGE_KEYS if prior[k]=="complete_generated_scope" and revision[k]!="complete_generated_scope"]
    requires=bool(changed or downgrade or not complete or correction_kinds or unsupported_kinds
                  or final["conditional_generated_ledger"] is None)
    body={"schema":"quantai.statement-revision.receipt.v1","scope":"generated-only offline same declared statement period",
          "plan_file_sha256":plan_pin,"prior_activity_file_sha256":prior_pin,"revision_activity_file_sha256":revision_pin,
          "prior_window_receipt_sha256":original["receipt_sha256"],"historical_prior_window_sha256":sha(final),
          "historical_prior_conditional_ledger_sha256":None if final["conditional_generated_ledger"] is None else sha(final["conditional_generated_ledger"]),
          "historical_prior_review_retained_not_current_assertion":True,
          "prior_capture_at":clock(prior["as_of"])[1],"revision_capture_at":clock(revision["as_of"])[1],
          "statement_start_date":plan["statement_start_date"],"statement_end_date":plan["statement_end_date"],
          "prior_unique_identities":len(b),"revision_unique_identities":len(a),"prior_identical_redelivery_rows":bd,
          "revision_identical_redelivery_rows":ad,"prior_late_notice_rows":bl,"revision_late_notice_rows":al,
          "identity_comparison_counts":dict(sorted(counts.items())),"changed_or_affected_activity_type_counts":dict(sorted(kinds.items())),
          "changed_field_counts":dict(sorted(fields.items())),"identity_comparison_commitment_sha256":comparison_pin,
          "revision_coverage":{k:revision[k] for k in COVERAGE_KEYS},"coverage_downgraded_fields":downgrade,
          "unsupported_correction_or_bust_notice_counts":dict(sorted(correction_kinds.items())),
          "unsupported_activity_type_counts":dict(sorted(unsupported_kinds.items())),
          "review_status":"re_review_required" if requires else "same_explicit_claims_observed_no_new_ledger",
          "reconciled_revision_ledger":None,"reversal_or_cash_effect_inferred":False,
          "historical_evidence_rewritten":False,"actual_order_authorized":False,"actual_account_access":False}
    return {**body,"receipt_sha256":sha(body)}
