"""Exact gross/deduction/net reconciliation and separate supplied refund claims."""
from __future__ import annotations

from fractions import Fraction

from quantai.quote_stream.model import clock, rational, sha

from .model import V2, parse_fixture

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


def _one(rows,kind):
    unique,conflicts,dups=_index(rows,kind)
    if conflicts or len(unique)>1:
        return None,"conflicting_"+kind,dups
    if not unique:
        return None,"missing_"+kind,dups
    return next(iter(unique.values())),None,dups


def _review(a,rows,w,c):
    h,he,hd=_one(rows,"holding")
    n,ne,nd=_one(rows,"notice")
    s,se,sd=_one(rows,"statement")
    f,fe,fd=_one(rows,"fx")
    p,pe,pd=_one(rows,"payment")
    refunds,refund_conflicts,refund_dup=_index(rows,"refund")
    gross=None
    gross_reason=he or ne
    if c["entitlement"]!=COMPLETE:
        gross_reason="partial_entitlement_scope"
    if gross_reason is None:
        gross=h["record_units"]*n["gross_minor_per_unit"]
    statement_status=se
    if c["statement"]!=COMPLETE:
        statement_status="partial_statement_scope"
    elif statement_status is None:
        if gross is None:
            statement_status="gross_entitlement_unknown"
        elif s["gross_minor"]!=gross:
            statement_status="gross_mismatch"
        elif gross!=s["withheld_minor"]+s["fee_minor"]+s["net_minor"]:
            statement_status="statement_arithmetic_mismatch"
        else:
            statement_status="reconciled"
    net=s["net_minor"] if statement_status=="reconciled" else None
    expected=None
    expected_exact=None
    payout_reason=None
    due=clock(a["scheduled_pay_at"])[0]
    at=clock(w["at"])[0]
    if c["payout"]!=COMPLETE:
        payout_reason="partial_payout_scope"
    elif net is None:
        payout_reason="source_net_unknown"
    elif pe and pe!="missing_payment":
        payout_reason=pe
    elif p is not None and clock(p["source_at"])[0]<=clock(s["source_at"])[0]:
        payout_reason="payment_clock_not_after_statement"
    elif a["payout_currency"]==a["entitlement_currency"]:
        expected=net
    elif p is None:
        payout_reason="payment_clock_needed_for_conversion"
    elif fe:
        payout_reason=fe
    elif not clock(f["source_at"])[0]<clock(p["source_at"])[0]<=clock(f["expires_at"])[0]:
        payout_reason="conversion_clock_unsupported"
    else:
        expected_exact=Fraction(net*f["numerator"]*10**a["payout_minor_units"],
                                f["denominator"]*10**a["entitlement_minor_units"])
        if expected_exact.denominator!=1:
            payout_reason="fractional_destination_minor_unsupported"
        else:
            expected=expected_exact.numerator
    observed=p["credit_minor"] if p is not None else None
    if payout_reason:
        payout_status=payout_reason
    elif observed is None:
        payout_status="due_unobserved" if at>=due else "pending_unobserved"
    elif expected!=observed:
        payout_status="payout_mismatch"
    else:
        payout_status="matched"
    refund_total=None
    if c["refund"]!=COMPLETE:
        refund_status="partial_refund_scope"
    elif refund_conflicts:
        refund_status="conflicting_refund_identity"
    elif statement_status!="reconciled" or payout_status!="matched":
        refund_status="original_distribution_unresolved"
    elif any(clock(r["source_at"])[0]<=clock(p["source_at"])[0] for r in refunds.values()):
        refund_status="refund_clock_not_after_payment"
    elif sum(r["credit_minor"] for r in refunds.values())>s["withheld_minor"]:
        refund_status="refund_exceeds_stated_withholding"
    else:
        refund_total=sum(r["credit_minor"] for r in refunds.values())
        refund_status="recorded_refunds_only"
    classification_result={}
    if "ex_at" in a:
        classification,ce,cd=_one(rows,"classification")
        basis,be,bd=_one(rows,"basis_statement")
        class_status=ce or "declared_classification"
        if c["classification"]!=COMPLETE:
            class_status="partial_classification_scope"
        if class_status=="declared_classification" and classification["distribution_type"]=="unclassified":
            class_status="classification_unknown"
        kind=classification["distribution_type"] if class_status=="declared_classification" else None
        basis_status=be or "reconciled"
        if c["basis"]!=COMPLETE:
            basis_status="partial_basis_scope"
        elif kind is None:
            basis_status="classification_unknown"
        elif statement_status!="reconciled" or payout_status!="matched":
            basis_status="distribution_not_reconciled"
        elif basis is not None:
            if (clock(basis["source_at"])[0]<=clock(p["source_at"])[0]
                    or clock(basis["source_at"])[0]<clock(classification["source_at"])[0]):
                basis_status="basis_clock_unsupported"
            elif basis["basis_before_minor"]-basis["basis_reduction_minor"]!=basis["basis_after_minor"]:
                basis_status="basis_arithmetic_mismatch"
            elif basis["basis_reduction_minor"]>gross or (kind!="return_of_capital" and basis["basis_reduction_minor"]!=0):
                basis_status="basis_classification_or_amount_mismatch"
        admitted=basis_status=="reconciled"
        classification_result={"ex_at":a["ex_at"],"record_at":a["record_at"],"scheduled_pay_at":a["scheduled_pay_at"],
                               "declared_distribution_type":kind,"classification_status":class_status,
                               "basis_status":basis_status,"reconciled_basis_before_minor":basis["basis_before_minor"] if admitted else None,
                               "reconciled_basis_reduction_minor":basis["basis_reduction_minor"] if admitted else None,
                               "reconciled_basis_after_minor":basis["basis_after_minor"] if admitted else None,
                               "unallocated_stated_capital_distribution_minor":gross-basis["basis_reduction_minor"] if admitted and kind=="return_of_capital" else None,
                               "classification_and_basis_duplicates":{"classification":cd,"basis_statement":bd},
                               "ex_date_eligibility_inferred":False,"tax_treatment_inferred":False}
    return {"action":a["id"],"symbol":a["symbol"],"entitlement_currency":a["entitlement_currency"],
            "payout_currency":a["payout_currency"],"coverage":c,"gross_entitlement_minor":gross,
            "gross_unknown_reason":gross_reason,"statement_status":statement_status,
            "stated_gross_minor":None if s is None else s["gross_minor"],
            "stated_withheld_minor":None if s is None else s["withheld_minor"],
            "stated_fee_minor":None if s is None else s["fee_minor"],
            "reconciled_net_source_minor":net,"payout_status":payout_status,"expected_payout_minor":expected,
            "exact_converted_minor":None if expected_exact is None else rational(expected_exact),
            "observed_payout_claim_minor":observed,"due_payout_unobserved":None if c["payout"]!=COMPLETE or (pe and pe!="missing_payment") else p is None and at>=due,
            "payout_source_late":None if p is None else clock(p["source_at"])[0]>due,
            "refund_status":refund_status,"reconciled_recorded_refund_source_minor":refund_total,
            "withheld_less_recorded_refunds_source_minor":None if refund_total is None else s["withheld_minor"]-refund_total,
            "duplicate_deliveries":{"holding":hd,"notice":nd,"statement":sd,"fx":fd,"payment":pd,"refund":refund_dup},
            **classification_result}


def study(d,pin):
    parse_fixture(d)
    windows=[]
    for w in d["reviews"]:
        rows=d["events"][:w["through_ordinal"]]
        windows.append({"id":w["id"],"at":w["at"],"prefix_sha256":sha(rows),"actions":[
            _review(a,[r for r in rows if r["action"]==a["id"]],w,w["coverage"][a["id"]]) for a in d["actions"]]})
    body={"schema":"quantai.generated-dividend-distribution.receipt.v2" if d["schema"]==V2 else "quantai.generated-dividend-distribution.receipt.v1","mode":"offline-stated-claims-only",
          "fixture_sha256":pin,"tax_rule_inferred":False,"cash_transferred":False,"refund_entitlement_inferred":False,
          "reviews":windows}
    return {**body,"receipt_sha256":sha(body)}
