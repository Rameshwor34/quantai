"""Evaluate independent generated receipts, never alter sources or replay outcomes."""
from __future__ import annotations

import hashlib

from quantai.paper_cross_venue_exposure.review import study as exposure_study
from quantai.paper_status_reconciliation.replay import study as status_study
from quantai.quote_stream.model import canonical, sha

from .model import REQUIRED, parse_plan

REMEDIATION={
    "source_status_fresh":"Obtain independently verified source status through a fresh complete watermark.",
    "target_status_fresh":"Obtain independently verified target status and fresh complete watermark.",
    "confirmed_terminal_residual":"Require explicit source terminal evidence and known positive residual; unknown is not cancelled.",
    "logical_intent_unique":"Reconcile logical intent identity across all source venues and exposure ledgers; do not duplicate intent.",
    "target_status_resource_conditions":"Reconcile target unresolved status, instrument scope and isolated principal/inventory evidence.",
    "independent_ledger_evidence":"Provide aligned independently checked status and exposure ledger evidence at this exact wire ordinal.",
    "exposure_source_fresh":"Require each independently scoped exposure ledger to be fresh and complete.",
    "comparable_mark_coverage":"Obtain exact comparable fresh local marks; do not impute missing valuation or convert currencies.",
    "venue_gross_limits":"Review each declared venue gross exposure upper bound against its own cap.",
    "venue_obligation_limits":"Review each hypothetical venue obligation upper bound against its own cap.",
    "currency_gross_limits":"Review each separate currency gross upper bound against its own cap; no FX pooling.",
    "currency_obligation_limits":"Review each separate currency obligation upper bound against its own cap.",
    "isolated_cash_feasibility":"Reconcile isolated cash feasibility for each exposure venue without cross-venue funding.",
    "no_execution_authority":"Require explicit evidence that both generated reports withhold any execution authority.",
}


def _criterion(name,values):
    if not values or any(v is not None and type(v) is not bool for v in values.values()):
        raise ValueError("criterion evidence must be explicit Boolean or missing")
    state="hold" if any(v is False for v in values.values()) else "unknown" if any(v is None for v in values.values()) else "pass"
    return {"criterion":name,"state":state,"evidence":values,
            "required_review_evidence":None if state=="pass" else REMEDIATION[name]}


def _conditions(exposure,key):
    return None if exposure is None else exposure["conditions"].get(key)


def _all_bool(items):
    items=list(items)
    if not items or any(v is not None and type(v) is not bool for v in items):
        return None
    return False if any(v is False for v in items) else None if any(v is None for v in items) else True


def _limit_evidence(exposure,scope,field):
    if exposure is None:
        return None
    records=exposure[scope]
    states=[]
    for row in records:
        status=row[field]["status"]
        if status=="within_declared_bound":
            states.append(True)
        elif status in {"lower_bound_exceeds_declared_limit","possible_upper_bound_exceeds_declared_limit"}:
            states.append(False)
        elif status=="unknown_incomplete_exposure":
            states.append(None)
        else:
            raise ValueError("unexpected generated exposure limit status")
    return _all_bool(states)


def _negative_flag(record,key):
    if record is None or key not in record:
        return None
    if type(record[key]) is not bool:
        raise ValueError("authorization flag must be explicit Boolean")
    return not record[key]

def _status_summary(status,wire):
    for name in ("prefix","full"):
        stage=status[name]
        if stage["wire_rows"]==wire:
            return stage
    return None


def evaluate_case(case,status,exposure):
    wire=case["wire_sequence"]
    matches=[v for v in status["full"]["failover_reviews"] if v["wire_sequence"]==wire]
    if len(matches)!=1:
        raise ValueError("preregistered exact status review missing or ambiguous")
    s=matches[0]
    matches=[v for v in exposure["assessments"] if v["wire_sequence"]==wire]
    if len(matches)>1:
        raise ValueError("ambiguous exact exposure assessment")
    e=matches[0] if matches else None
    status_matches=s["decision"]==case["expected_status_review"]
    exposure_state=e["review_status"] if e is not None else "not_available"
    expectation_matches=exposure_state==case["expected_exposure_review"]
    # These expectation checks characterize the predeclared generated
    # interruption case; matching them is not an operational readiness pass.
    source=s["conditions"]
    residual=s["confirmed_requested_residual_lots"]
    status_summary=_status_summary(status,wire)
    aligned_status_audit=None if status_summary is None else _all_bool(
        v.get("independent_event_and_ledger_audit") for v in status_summary["venue_summaries"].values())
    aligned_exposure_audit=None if e is None else _all_bool(v.get("independent_ledger_audit") for v in e["venues"])
    mark=None if e is None else _all_bool(
        v.get("fresh_generated_mark_available") for r in e["venues"] for v in r["symbol_bounds"])
    terminal = (False if source["source_terminal_confirmed"] is False else
                (type(residual) is int and residual>0) if source["source_terminal_confirmed"] is True else None)
    status_unique=source.get("logical_intent_unique_across_venues")
    if status_unique is True and not (source.get("source_fresh_complete") and source.get("target_fresh_complete")):
        status_unique=None
    exposure_unique=_conditions(e,"no_cross_venue_duplicate_logical_intent")
    if exposure_unique is True and _conditions(e,"all_source_ledgers_fresh_complete") is not True:
        exposure_unique=None
    rows=[
        _criterion("source_status_fresh",{"status_source_fresh_complete":source.get("source_fresh_complete")}),
        _criterion("target_status_fresh",{"status_target_fresh_complete":source.get("target_fresh_complete")}),
        _criterion("confirmed_terminal_residual",{"status_confirmed_positive_residual":terminal}),
        _criterion("logical_intent_unique",{"status_logical_intent_unique":status_unique,
                    "exposure_logical_intents_unique":exposure_unique}),
        _criterion("target_status_resource_conditions",{"status_target_no_unresolved":source.get("target_no_unacknowledged_or_open_residual") if source.get("target_fresh_complete") is True else None,
                    "status_target_instrument":source.get("target_supports_instrument"),
                    "status_target_isolated_resources":source.get("target_isolated_principal_or_inventory_sufficient") if residual is not None and source.get("target_fresh_complete") is True else None}),
        _criterion("independent_ledger_evidence",{"status_exact_ordinal_ledger_audit":aligned_status_audit,
                    "exposure_exact_ordinal_ledger_audit":aligned_exposure_audit}),
        _criterion("exposure_source_fresh",{"exposure_all_source_ledgers_fresh":_conditions(e,"all_source_ledgers_fresh_complete")}),
        _criterion("comparable_mark_coverage",{"exposure_all_local_marks_fresh":mark}),
        _criterion("venue_gross_limits",{"exposure_venue_gross":_limit_evidence(e,"venues","gross_limit_status")}),
        _criterion("venue_obligation_limits",{"exposure_venue_obligation":_limit_evidence(e,"venues","reservation_limit_status")}),
        _criterion("currency_gross_limits",{"exposure_currency_gross":_limit_evidence(e,"currency_gross_buckets","gross_limit_status")}),
        _criterion("currency_obligation_limits",{"exposure_currency_obligation":_limit_evidence(e,"currency_gross_buckets","reservation_limit_status")}),
        _criterion("isolated_cash_feasibility",{"exposure_isolated_cash":None if e is None else _all_bool(v.get("isolated_cash_covers_possible_buy_obligation") for v in e["venues"])}),
        _criterion("no_execution_authority",{"status_actual_reroute_not_authorized":_negative_flag(s,"actual_reroute_authorized"),
                    "status_no_actual_order":_negative_flag(s,"actual_order_performed"),
                    "exposure_actual_execution_not_authorized":_negative_flag(e,"actual_execution_authorized")}),
    ]
    if tuple(r["criterion"] for r in rows)!=REQUIRED:
        raise ArithmeticError("evaluation criterion identity/order differs")
    held=[r["criterion"] for r in rows if r["state"]=="hold"]
    unknown=[r["criterion"] for r in rows if r["state"]=="unknown"]
    if not status_matches or not expectation_matches:
        outcome="withhold_scenario_contract_deviation"
    elif held:
        outcome="withhold_known_block"
    elif unknown:
        outcome="withhold_missing_evidence"
    else:
        outcome="eligible_for_manual_evidence_review_only"
    return {"case_id":case["case_id"],"interruption_mode":case["mode"],"wire_sequence":wire,
            "status_receipt_review_sha256":sha(s),"exposure_assessment_sha256":None if e is None else sha(e),
            "exact_status_summary_available":status_summary is not None,"exact_exposure_assessment_available":e is not None,
            "status_review":s["decision"],"exposure_review":exposure_state,
            "preregistered_status_expectation_matches":status_matches,"preregistered_exposure_expectation_matches":expectation_matches,
            "criteria":rows,"hold_criteria":held,"unknown_criteria":unknown,"review_disposition":outcome,
            "manual_review_is_not_authorization":True,"actual_execution_authorized":False}


def study(plan,status_fixture,exposure_plan,status_fixture_pin,exposure_plan_pin,status_receipt_pin,exposure_receipt_pin):
    parse_plan(plan)
    supplied=(status_fixture_pin,exposure_plan_pin,status_receipt_pin,exposure_receipt_pin)
    keys=("status_fixture_file_sha256","exposure_plan_file_sha256","status_receipt_sha256","exposure_receipt_sha256")
    if tuple(plan[k] for k in keys)!=supplied or (
            hashlib.sha256(canonical(status_fixture)+b"\n").hexdigest(),
            hashlib.sha256(canonical(exposure_plan)+b"\n").hexdigest())!=supplied[:2]:
        raise ValueError("independent acceptance input pins differ")
    status=status_study(status_fixture)
    exposure=exposure_study(exposure_plan,status_fixture,status_fixture_pin,status_receipt_pin)
    if (status["receipt_sha256"]!=status_receipt_pin or exposure["receipt_sha256"]!=exposure_receipt_pin
            or exposure["status_receipt_sha256"]!=status_receipt_pin
            or exposure["status_fixture_file_sha256"]!=status_fixture_pin):
        raise ValueError("independently rederived upstream receipt or lineage differs")
    cases=[evaluate_case(c,status,exposure) for c in plan["cases"]]
    body={"schema":"quantai.paper-operational-acceptance.receipt.v1",
          "scope":"Preregistered generated local evidence acceptance only; no real execution, brokerage, calibration, order, operational clearance or recommendation.",
          "plan_sha256":sha(plan),"status_fixture_file_sha256":status_fixture_pin,
          "exposure_plan_file_sha256":exposure_plan_pin,"status_receipt_sha256":status_receipt_pin,
          "exposure_receipt_sha256":exposure_receipt_pin,"criterion_contract":"pass=explicit evidence satisfied; hold=known failed prerequisite; unknown=missing exact aligned evidence; none implies permission",
          "alignment":"same wire ordinal only; no nearest assessment, interpolation or forward fill",
          "required_criteria":list(REQUIRED),"case_count":len(cases),"cases":cases,
          "pooled_safety_score_computed":False,"actual_execution_authorized":False}
    return {**body,"receipt_sha256":sha(body)}
