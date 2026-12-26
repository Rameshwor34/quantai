"""Independently rederive four receipts and emit a redacted, scoped evidence chain."""
from __future__ import annotations

import hashlib

from quantai.forward_paper.model import pin
from quantai.paper_activity_readonly.compare import study as activity_study
from quantai.paper_provider_readonly.compare import study as status_study
from quantai.paper_statement_revision.review import study as revision_study
from quantai.paper_statement_windows.review import study as window_study
from quantai.quote_stream.model import canonical, choice, clock, exact_fields, sha

FILE_KEYS={"status","activity","neutral","signals","quotes","windows_plan","revision_plan","revision_capture"}
RECEIPT_KEYS={"native_paper","neutral","status","activity","windows","revision"}


def file_pin(value):
    return hashlib.sha256(canonical(value)+b"\n").hexdigest()


def validate_plan(p):
    exact_fields(p,{"schema","mode","files","receipts"})
    choice(p["schema"],{"quantai.generated-execution-evidence-chain-plan.v1"},"schema")
    choice(p["mode"],{"generated-offline-review-only"},"mode")
    exact_fields(p["files"],FILE_KEYS)
    exact_fields(p["receipts"],RECEIPT_KEYS)
    for value in (*p["files"].values(),*p["receipts"].values()):
        pin(value)
    return p


def stage(kind,receipt,at,scope,dependencies,known,negative,unknown):
    return {"kind":kind,"capture_or_review_at":clock(at)[1],"scope":scope,
            "receipt_schema":receipt["schema"],"receipt_sha256":receipt["receipt_sha256"],
            "dependency_receipt_sha256":dependencies,"known_evidence":known,"negative_evidence":negative,
            "unknown_evidence":unknown,"actual_execution_authorized":False}


def classify(status,activity,windows,revision,status_source,activity_source,revision_source):
    sc,ac=status["comparison"],activity["comparison"]
    w=windows["windows"][-1]
    # A status snapshot is not the fill history; rely on the distinct,
    # independently matched explicit activity stage and final window.
    if (clock(status_source["as_of"])[0]>clock(activity_source["as_of"])[0]
            or clock(w["status_cut"])[0]!=clock(status_source["as_of"])[0]
            or clock(w["activity_cut"])[0]!=clock(activity_source["as_of"])[0]
            or clock(w["review_at"])[0]!=clock(activity_source["as_of"])[0]
            or clock(revision["prior_capture_at"])[0]!=clock(activity_source["as_of"])[0]
            or clock(revision["revision_capture_at"])[0]!=clock(revision_source["as_of"])[0]
            or clock(revision_source["as_of"])[0]<=clock(activity_source["as_of"])[0]):
        raise ValueError("cross-receipt source/capture chronology differs")
    if (revision["prior_window_receipt_sha256"]!=windows["receipt_sha256"]
            or revision["historical_prior_window_sha256"]!=sha(w)):
        raise ValueError("revision does not preserve the exact prior window")
    orders_exact=(sc["comparison_status"]=="exact_generated_snapshot_match"
                  and sc["complete_generated_order_set_declared"] and sc["unknown_expected_order_count"]==0
                  and sc["known_discrepancy_order_count"]==0 and sc["extra_snapshot_client_id_count"]==0
                  and sc["status_quantity_match_average_not_exact_count"]==0
                  and sc["comparison_counts"].get("reported_status_quantity_average_match")==sc["expected_neutral_orders"]
                  and status["adapter"]["quarantined_provider_identity_count"]==0)
    activity_exact=(ac["exact_complete_generated_fill_match"] and ac["generated_account_scope_complete"]
                    and ac["unknown_expected_explicit_fill_rows"]==0
                    and not ac["known_discrepancy_field_counts"]
                    and ac["fee_comparison"]=="exact_explicit_aggregate_fee_match"
                    and activity["adapter"]["quarantined_order_identity_count"]==0
                    and activity["adapter"]["unsupported_activity_count"]==0
                    and not activity["adapter"]["fee_identity_conflict"])
    qty_exact=(sc["expected_explicit_filled_shares"]==ac["expected_explicit_filled_shares"]
               ==ac["explicit_matched_fill_aggregates"]["explicit_delta_shares"]==w["matched_explicit_shares"]
               and w["unquarantined_status_orders"]==sc["expected_neutral_orders"]
               and w["quantity_comparison_counts"]=={"matched_observed_quantity_and_average":sc["expected_neutral_orders"]})
    wl=w["conditional_generated_ledger"]
    al=ac["conditionally_reconciled_generated_account_ledger"]
    same_ledger=(wl is not None and al is not None and wl["cash_cents"]==al["cash_cents"]
                 and wl["positions_shares"]==al["holdings_lots"] and wl["aggregate_fee_cents"]==al["aggregate_fees_cents"]
                 and revision["historical_prior_conditional_ledger_sha256"]==sha(wl))
    window_exact=(all(v=="complete" for v in w["declared_coverage"].values())
                  and w["fee_status"]=="exact_explicit_aggregate_fee_match"
                  and w["quarantined_status_count"]==w["quarantined_activity_order_count"]==w["unsupported_activity_count"]==0
                  and w["explicit_fee_debit_observed_cents"]==activity["adapter"]["explicit_fee_debit_observed_cents"])
    historical=bool(orders_exact and activity_exact and qty_exact and same_ledger and window_exact)
    gates={"exact_order_identity_scope":bool(orders_exact),"exact_explicit_fill_and_fee_scope":bool(activity_exact),
           "exact_cross_source_quantity_and_order_coverage":bool(qty_exact),
           "exact_prior_window_ledger_commitment_agreement":bool(same_ledger),"exact_final_window_coverage":bool(window_exact)}
    return gates,historical


def study(plan,plan_pin,activity_inputs,window_inputs,revision_inputs):
    validate_plan(plan)
    if file_pin(plan)!=plan_pin:
        raise ValueError("independent chain plan pin differs")
    a,s,n,signals,quotes,ap,sp,np,sigp,qp,paperp,neutralp,statusp=activity_inputs
    wp,ws,wa,wpp,wsp,wap=window_inputs
    rp,revised,rpp,rep,prior_inputs=revision_inputs
    F,R=plan["files"],plan["receipts"]
    if (F["activity"],F["status"],F["neutral"],F["signals"],F["quotes"],F["windows_plan"],
            F["revision_plan"],F["revision_capture"])!=(ap,sp,np,sigp,qp,wpp,rpp,rep):
        raise ValueError("independently declared chain source pins differ")
    if (paperp,neutralp,statusp)!=(R["native_paper"],R["neutral"],R["status"]):
        raise ValueError("independently declared predecessor receipt pins differ")
    if (wsp,wap)!=(sp,ap) or ws!=s or wa!=a or prior_inputs!=window_inputs:
        raise ValueError("cross-stage shared source or prior window binding differs")
    for value,expected in ((wp,wpp),(rp,rpp),(revised,rep)):
        if file_pin(value)!=expected:
            raise ValueError("plan or capture content differs")
    status=status_study(s,n,signals,quotes,sp,np,sigp,qp,paperp,neutralp)
    activity=activity_study(*activity_inputs)
    windows=window_study(*window_inputs)
    revision=revision_study(*revision_inputs)
    for k,value in (("status",status),("activity",activity),("windows",windows),("revision",revision)):
        if value["receipt_sha256"]!=R[k]:
            raise ValueError("independently expected stage receipt differs")
    if (activity["provider_status_receipt_sha256"]!=R["status"]
            or activity["neutral_receipt_sha256"]!=R["neutral"]
            or revision["prior_activity_file_sha256"]!=ap
            or revision["revision_activity_file_sha256"]!=rep
            or windows["status_file_sha256"]!=sp or windows["activity_file_sha256"]!=ap):
        raise ValueError("cross-stage source/receipt identity links differ")
    gates,historical=classify(status,activity,windows,revision,s,a,revised)
    sc,ac=status["comparison"],activity["comparison"]
    stages=[
        stage("order_status",status,s["as_of"],"generated order snapshot; no explicit fill event",
              {"neutral":R["neutral"],"native_paper":R["native_paper"]},
              {"status_quantity_average_match_orders":sc["comparison_counts"].get("reported_status_quantity_average_match",0)},
              {"known_discrepancy_orders":sc["known_discrepancy_order_count"],"extra_snapshot_orders":sc["extra_snapshot_client_id_count"]},
              {"expected_orders_unknown":sc["unknown_expected_order_count"],"nonexact_reported_average":sc["status_quantity_match_average_not_exact_count"]}),
        stage("account_activity",activity,a["as_of"],"generated explicit activity deltas and aggregate fee scope",
              {"order_status":R["status"],"neutral":R["neutral"]},
              {"matched_explicit_fill_rows":ac["explicit_matched_fill_aggregates"]["explicit_delta_rows"],
               "matched_explicit_shares":ac["explicit_matched_fill_aggregates"]["explicit_delta_shares"],
               "aggregate_fee_match":ac["fee_comparison"]=="exact_explicit_aggregate_fee_match"},
              {"known_discrepancy_fields":ac["known_discrepancy_field_counts"],
               "aggregate_fee_discrepancy":ac["fee_comparison"]=="explicit_aggregate_fee_discrepancy"},
              {"unknown_expected_explicit_fill_rows":ac["unknown_expected_explicit_fill_rows"],"fee_scope_unknown":ac["fee_comparison"]=="unknown_incomplete_or_unsupported_fee_scope"}),
        stage("statement_windows",windows,windows["windows"][-1]["review_at"],"generated as-of captures; historical only",
              {"order_status":R["status"],"account_activity":R["activity"]},
              {"complete_historical_generated_reconciliation":historical},
              {"failed_historical_gates":[k for k,v in gates.items() if not v]},
              {"window_evidence":[{"window_id":w["window_id"],"review_at":w["review_at"],"status_cut":w["status_cut"],
                                   "activity_cut":w["activity_cut"],"quantity_comparison_counts":w["quantity_comparison_counts"],
                                   "fee_status":w["fee_status"],"ledger_available_at_window":w["conditional_generated_ledger"] is not None}
                                  for w in windows["windows"]]}),
        stage("statement_revision",revision,revised["as_of"],"generated re-export review; no new ledger",
              {"statement_windows":R["windows"],"account_activity":R["activity"]},
              {"prior_evidence_preserved":revision["historical_prior_review_retained_not_current_assertion"],
               "identity_comparison_counts":revision["identity_comparison_counts"]},
              {"review_status":revision["review_status"],"coverage_downgraded_fields":revision["coverage_downgraded_fields"],
               "changed_claims":revision["identity_comparison_counts"].get("same_identity_changed_claim",0)},
              {"unsupported_correction_or_bust":revision["unsupported_correction_or_bust_notice_counts"],
               "unsupported_activity_types":revision["unsupported_activity_type_counts"],"revision_ledger_available":False})]
    body={"schema":"quantai.generated-execution-evidence-chain.receipt.v1","scope":"offline generated only; no account/venue data",
          "plan_file_sha256":plan_pin,"source_file_sha256":dict(sorted(F.items())),"predecessor_receipt_sha256":dict(sorted(R.items())),
          "scope_commitment_sha256":sha({"source_pins":F,"predecessor_pins":R,"quantity_unit":"whole generated shares",
                                        "price_and_cash_unit":"USD cents","clocks":"UTC explicit observation/source cut"}),
          "historical_reconciliation_gates":gates,
          "historical_label":"exact_generated_historical_reconciliation_only" if historical else "historical_reconciliation_withheld",
          "current_label":"revision_requires_review_no_current_reconciliation" if revision["review_status"]=="re_review_required"
                          else "same_claims_observed_no_current_reconciliation",
          "stages":stages,"current_account_reconciliation_available":False,"pooled_safety_score":None,
          "recomputed_financial_quantities_in_pack":False,"actual_account_access":False,"actual_execution_authorized":False}
    return {**body,"receipt_sha256":sha(body)}
