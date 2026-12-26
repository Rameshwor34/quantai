"""Cross-witness generated incident evidence and fail-closed review decisions."""
from __future__ import annotations

import hashlib

from quantai.multi_paper.schedule import schedule
from quantai.multi_paper_stress.study import prefix_pair
from quantai.paper_risk_audit.audit import audit as risk_audit
from quantai.paper_risk_audit.audit import run_audit
from quantai.paper_transport_sandbox.replay import replay
from quantai.paper_transport_sandbox.replay import study as transport_study
from quantai.quote_stream.model import canonical, clock, sha

from .model import parse_plan

REQUIRED=("prefix_exact","source_horizon_complete","no_pending_or_ambiguous_intent",
          "no_known_open_or_unacknowledged_lots","native_reservations_zero","ledger_reconciles_at_point",
          "complete_source_aware_nav","shadow_gate_allows")
ACTION_STEPS={
    "timeout_ambiguous":("retain_idempotency_identity","verify_explicit_source_resolution","reconcile_no_remaining_unknown_intent"),
    "stale_or_unavailable_mark":("retain_missing_mark_status","require_complete_comparable_source_nav","check_shadow_risk_gate"),
    "unresolved_reservation":("retain_known_reservation_without_assuming_trapped_funds",
                              "verify_explicit_terminal_or_release_evidence","reconcile_native_and_neutral_residuals"),
    "delayed_source_event":("preserve_arrival_sequence","require_explicit_contiguous_recovery",
                            "verify_source_horizon_and_ledger"),
}


def evaluate(conditions):
    if set(conditions)!=set(REQUIRED) or any(type(v) is not bool for v in conditions.values()):
        raise ValueError("all explicit Boolean release-review prerequisites required")
    missing=[k for k in REQUIRED if not conditions[k]]
    return {"status":"hold_freeze_new_simulated_submissions" if missing else "eligible_for_manual_review_only",
            "unmet_conditions":missing,"new_submission_authorized":False,
            "automatic_repair_performed":False,"actual_action_performed":False}


def _file_pin(value):
    return hashlib.sha256(canonical(value)+b"\n").hexdigest()


def _native_ledger(witness,signals,neutral):
    """Compare only matching as-of native and observed neutral prefix totals."""
    n=witness.receipt["paper_summary_at_last_engine_event"]
    if neutral is None:
        return False
    mapping={"requested_lots":"requested_lots","executed_lots":"filled_lots","rejected_lots":"rejected_lots",
             "closed_unfilled_lots":"closed_unfilled_lots","open_accepted_unfilled_lots":"open_unfilled_lots",
             "cash_cents":"ending_cash_cents","principal_buy_cents":"principal_buy_cents",
             "principal_sell_cents":"principal_sell_cents","fees_cents":"fees_cents"}
    holdings={m.paper_symbol:next(v["ending_lots"] for v in witness.receipt["mapped_instruments"]
                                 if v["stream_id"]==m.stream_id) for m in signals.mappings}
    return (all(neutral[k]==n[v] for k,v in mapping.items()) and neutral["holdings_lots"]==holdings
            and neutral["accepted_lots"]==n["requested_lots"]-n["rejected_lots"]
            and neutral["unacknowledged_lots"]==0)


def _point(point,transport_plan,export,signals,quotes,limits,full_transport,full_risk):
    i=point["wire_sequence"]
    asof=clock(point["as_of"])[0]
    frames=transport_plan["frames"]
    if i>len(frames) or clock(frames[i-1]["delivery_at"])[0]>asof:
        raise ValueError("wire review includes future frame")
    # An omitted later frame strictly before the point would be misleading.
    # Equal-time frame ties are resolved by the explicit wire ordinal.
    if i<len(frames) and clock(frames[i]["delivery_at"])[0]<asof:
        raise ValueError("review point omitted earlier available frame")
    local=replay(export,frames[:i])
    summary=local.summary()
    if local.trace!=full_transport.trace[:i]:
        raise ArithmeticError("transport prefix differs from uninterrupted witness")
    ps,pq=prefix_pair(signals,quotes,asof)
    native=schedule(ps,pq)
    _,risk=risk_audit(ps,pq,limits,native)
    if risk!=full_risk[:len(risk)] or any(int(v["at_ns"])>asof for v in risk):
        raise ArithmeticError("risk as-of prefix differs from independent full witness")
    if not risk or int(risk[-1]["at_ns"])>asof:
        raise ValueError("risk observation unavailable at assessment")
    mark=risk[-1]
    n=native.receipt["paper_summary_at_last_engine_event"]
    sell_reserved=sum(v["reserved_sell_lots"] for v in native.receipt["mapped_instruments"])
    cash_reserved=n["reserved_cash_cents"]
    neutral=summary["known_prefix_ledger"]
    states=summary["command_state_counts"]
    pending=states.get("pending_source_evidence",0)
    ambiguous=summary["ambiguous_command_count"]
    open_lots=None if neutral is None else neutral["open_accepted_unfilled_lots"]
    unack=None if neutral is None else neutral["unacknowledged_lots"]
    conditions={"prefix_exact":True,"source_horizon_complete":summary["source_complete"],
                "no_pending_or_ambiguous_intent":pending==0 and ambiguous==0,
                "no_known_open_or_unacknowledged_lots":open_lots==0 and unack==0,
                "native_reservations_zero":cash_reserved==0 and sell_reserved==0,
                "ledger_reconciles_at_point":_native_ledger(native,signals,neutral),
                "complete_source_aware_nav":mark["nav_cents"] is not None and not mark["missing_after"],
                "shadow_gate_allows":mark["allow_next_baseline_intent"]}
    # This source mark is accepted only at the actual as-of input boundary;
    # do not extend a risk permission into unobserved time after last sample.
    # A subsecond wire event between actual whole-second market observations
    # is evidence of ledger status but cannot manufacture a new risk mark.
    if int(mark["at_ns"])!=asof:
        conditions["complete_source_aware_nav"]=False
        conditions["shadow_gate_allows"]=False
    evidence={"wire_sequence":i,"assessment_ns":str(asof),"transport_state_sha256":summary["state_sha256"],
              "transport_trace_sha256":summary["wire_trace_sha256"],"native_receipt_sha256":native.receipt["receipt_sha256"],
              "risk_prefix_trace_sha256":sha(risk),"risk_last_observation_ns":mark["at_ns"],
              "risk_last_flags":mark["flags"],"risk_missing_held_mark_count":len(mark["missing_after"]),
              "risk_sample_at_assessment":int(mark["at_ns"])==asof,
              "source_known_rows":summary["source_rows_known"],"source_complete":summary["source_complete"],
              "pending_intent_count":pending,"ambiguous_intent_count":ambiguous,
              "observed_terminal_cause_unknown_count":states.get("terminal_observed_cause_unknown",0),
              "contiguous_recovery_batch_count":summary["outcome_counts"].get("contiguous_recovery_applied",0),
              "known_open_accepted_residual_lots":open_lots,"known_unacknowledged_lots":unack,
              "native_reserved_cash_cents":cash_reserved,"native_reserved_sell_lots":sell_reserved,
              "last_wire_outcome":local.trace[-1]["outcome"],"conditions":conditions,
              **evaluate(conditions)}
    return evidence


def _trigger(kind,detected):
    if kind=="timeout_ambiguous":
        return detected["ambiguous_intent_count"]>0 and detected["last_wire_outcome"]=="timeout_ambiguous_no_state_inference"
    if kind=="stale_or_unavailable_mark":
        return detected["risk_sample_at_assessment"] and detected["risk_missing_held_mark_count"]>0
    if kind=="unresolved_reservation":
        # An observed reservation and ambiguous command are not proof that
        # funds were actually trapped; this is a hypothetical incident class.
        return (detected["ambiguous_intent_count"]>0 and
                (detected["native_reserved_sell_lots"]>0 or detected["native_reserved_cash_cents"]>0))
    if kind=="delayed_source_event":
        return detected["last_wire_outcome"]=="out_of_order_source_refused_recovery_required"
    raise ValueError("unknown incident class")


def _specific(kind,detected,review):
    if kind=="timeout_ambiguous":
        required={"ambiguous_intent_resolved":review["ambiguous_intent_count"]==0,
                  "explicit_terminal_seen":review["observed_terminal_cause_unknown_count"]>detected["observed_terminal_cause_unknown_count"]}
    elif kind=="unresolved_reservation":
        required={"native_reservations_released":review["conditions"]["native_reservations_zero"],
                  "known_accepted_residual_closed":review["conditions"]["no_known_open_or_unacknowledged_lots"],
                  "native_and_neutral_quantity_reconciled":review["conditions"]["ledger_reconciles_at_point"]}
    elif kind=="delayed_source_event":
        required={"contiguous_recovery_batch_observed":review["contiguous_recovery_batch_count"]>detected["contiguous_recovery_batch_count"],
                  "known_source_prefix_advanced":review["source_known_rows"]>detected["source_known_rows"],
                  "declared_source_horizon_complete":review["source_complete"]}
    else:
        required={"complete_comparable_nav_at_assessment":review["conditions"]["complete_source_aware_nav"],
                  "shadow_gate_allows":review["conditions"]["shadow_gate_allows"]}
    return {"required_evidence_observed":required,"all_incident_specific_conditions_met":all(required.values())}

def study(plan,transport_plan,risk_plan,export,signals,quotes,signal_pin,quote_pin,export_pin,paper_pin,
          transport_pin,risk_pin):
    parse_plan(plan)
    supplied=(signal_pin,quote_pin,export_pin,paper_pin,transport_pin,risk_pin)
    named=("signal_file_sha256","quote_file_sha256","export_file_sha256","expected_paper_receipt_sha256",
           "transport_plan_file_sha256","risk_plan_file_sha256")
    if tuple(plan[k] for k in named)!=supplied:
        raise ValueError("independent source/policy pins differ")
    if (_file_pin(transport_plan),_file_pin(risk_plan.document()),_file_pin(export))!=(transport_pin,risk_pin,export_pin):
        raise ValueError("in-memory incident inputs differ from independent file pins")
    tr=transport_study(transport_plan,export,signals,quotes,signal_pin,quote_pin,paper_pin,export_pin)
    rr=run_audit(risk_plan,signals,quotes,signal_pin,quote_pin)
    if (tr["receipt_sha256"]!=plan["transport_receipt_sha256"] or rr["receipt_sha256"]!=plan["risk_receipt_sha256"]
            or tr["checkpoint"]["state_sha256"]!=plan["checkpoint_state_sha256"]
            or tr["checkpoint"]["wire_trace_sha256"]!=plan["checkpoint_trace_sha256"]
            or rr["full"]["shadow_trace_sha256"]!=plan["risk_trace_sha256"]):
        raise ValueError("independently pinned checkpoint or control trace differs")
    full_transport=replay(export,transport_plan["frames"])
    _,full_risk=risk_audit(signals,quotes,risk_plan.limits,schedule(signals,quotes))
    if sha(full_risk)!=plan["risk_trace_sha256"]:
        raise ArithmeticError("risk replay digest mismatch")
    if plan["final"]["wire_sequence"]!=len(transport_plan["frames"]) or clock(plan["final"]["as_of"])[0]!=int(full_risk[-1]["at_ns"]):
        raise ValueError("final assessment must match declared complete generated horizons")
    interim=_point(plan["interim"],transport_plan,export,signals,quotes,risk_plan.limits,full_transport,full_risk)
    final=_point(plan["final"],transport_plan,export,signals,quotes,risk_plan.limits,full_transport,full_risk)
    results=[]
    for c in plan["cases"]:
        detected=_point(c["detected"],transport_plan,export,signals,quotes,risk_plan.limits,full_transport,full_risk)
        if not _trigger(c["class"],detected):
            raise ValueError("hypothetical incident class lacks declared detection evidence")
        results.append({"incident_id":c["incident_id"],"class":c["class"],"detection_supported":True,
                        "detection":detected,"interim":interim,"final":final,
                        "interim_incident_specific":_specific(c["class"],detected,interim),
                        "final_incident_specific":_specific(c["class"],detected,final),
                        "offline_review_steps":list(ACTION_STEPS[c["class"]]),
                        "observed_incident_resolution_not_authorization":True})
    # Pure decision-state oracle only; not substituted for missing observed
    # risk evidence in any of the cases above.
    control=evaluate({k:True for k in REQUIRED})
    body={"schema":"quantai.paper-incident-recovery.receipt.v1",
          "scope":"Generated hypothetical incident recovery review only; baseline unchanged, no broker, active order, P&L or actual action.",
          "plan_sha256":sha(plan),"transport_receipt_sha256":tr["receipt_sha256"],"risk_receipt_sha256":rr["receipt_sha256"],
          "checkpoint_sha256":plan["checkpoint_state_sha256"],"checkpoint_trace_sha256":plan["checkpoint_trace_sha256"],
          "risk_trace_sha256":plan["risk_trace_sha256"],"required_conditions":list(REQUIRED),
          "case_count":len(results),"incidents":results,
          "all_conditions_true_logic_oracle":control,"manual_review_is_not_submission_authorization":True,
          "baseline_mutated":False,"actual_broker_command_performed":False}
    return {**body,"receipt_sha256":sha(body)}
