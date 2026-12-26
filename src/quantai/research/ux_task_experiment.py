"""Offline prospective UX trial protocol and manual observation aggregation.

No customer contact, tracking, collection, execution, or causal benefit claim.
Only declared pseudonymous task outcomes and bounded optional elapsed times.
"""
from __future__ import annotations

import re
from fractions import Fraction
from pathlib import Path

from quantai.paper.model import canonical
from quantai.research import private_validation_project as paths
from quantai.research.external_strategy_validation import write_receipt

PROTOCOL = "quantai-ux-task-protocol-v1"
OBSERVATIONS = "quantai-ux-task-observations-v1"
RECEIPT = "quantai-ux-task-receipt-v1"
MAX_PROTOCOL = 32 * 1024
MAX_OBSERVATIONS = 256 * 1024
MAX_RECEIPT = 64 * 1024
MAX_PARTICIPANTS = 64
MAX_DURATION_MS = 14_400_000
MIN_LOCAL_GROUP = 5
ARMS = ("baseline","quantai")
ORDERS = ("baseline_first","quantai_first")
TASKS = {
    "paired_nav": ("matched_dates_checked","flow_basis_checked","blocked_gap_recognized"),
    "executed_ledger": ("cash_identity_checked","inventory_match_checked","mismatch_recognized"),
    "portfolio_stress": ("mark_fx_completeness_checked","scenario_units_checked","withheld_amounts_recognized"),
    "buyer_readiness": ("engineering_gate_checked","rights_gates_recognized","sharing_withheld_recognized"),
}
MODES = {
    "generated_exercise": {
        "consent_mode":"synthetic_no_human_participant",
        "baseline_definition":"synthetic_hypothetical_control",
        "observation_mode":"generated_simulated_not_observed",
        "duration_basis":"synthetic_assigned_ms_not_measured",
    },
    "authorized_local_design_partner": {
        "consent_mode":"declared_explicit_voluntary_local_consent_unverified",
        "baseline_definition":"existing_local_workflow_manually_observed",
        "observation_mode":"manual_authorized_observation_unverified",
        "duration_basis":"manual_elapsed_ms_unverified",
    },
}
LIMITS = [
    "Protocol and observation file pins establish byte identity only; prospective timing, consent and actual task execution are not independently authenticated.",
    "Generated exercises have assigned synthetic values, not observed humans, task performance or measured elapsed time.",
    "For local trials a participant code is pseudonymous, not a guarantee of anonymity; retain original files locally.",
    "The same declared task packet is used for both arms; packet identity, distinct workflow specification pins and equivalent task instances are asserted and not independently checked here.",
    "Completion requires all prespecified task checks true; recovered operational errors remain separately counted.",
    "Missing rows, explicitly not attempted, aborted and failed criteria are distinct; no imputation.",
    "Time differences are computed only on paired successful trials with both durations present; this conditional subset can be biased.",
    "Paired success differences include only pairs with both attempts, with aborted counted unsuccessful.",
    "Order is prespecified, not proof of randomization, washout, comparable learning or absence of carryover.",
    "Local aggregate groups below five attempted or paired observations are withheld; no participant IDs or task packet hashes exported.",
    "No causal inference, customer time savings, productivity, pricing, valuation, adoption or commercial clearance.",
]


def _sha(blob: bytes) -> str:
    return paths._sha(blob)


def _must(condition, message):
    if not condition:
        raise ValueError(message)


def _bounded_int(value, lo, hi):
    return paths._integer(value,lo,hi)


def _decode(raw: bytes, maximum: int):
    _must(type(raw) is bytes and 0 < len(raw) <= maximum,"bounded JSON required")
    # Existing generic manifest scanner caps 8192 nodes. A maximum of 512
    # rows with 3 check fields and fixed scalar values remains below that cap.
    return paths._checked_json(raw)


def _participant(value):
    _must(type(value) is str and re.fullmatch(r"P[0-9]{3}",value) is not None,"pseudonymous participant code required")
    return value


def parse_protocol(raw: bytes):
    body=paths._fields(_decode(raw,MAX_PROTOCOL),{
        "schema","mode","consent_mode","baseline_definition","candidate_definition",
        "duration_basis","task_packets","participants","baseline_workflow_sha256","candidate_workflow_sha256",
    })
    mode=body["mode"]
    _must(body["schema"]==PROTOCOL and type(mode) is str and mode in MODES,"explicit protocol mode required")
    expected=MODES[mode]
    for f in ("consent_mode","baseline_definition","duration_basis"):
        _must(body[f]==expected[f],"protocol mode declaration mismatch")
    _must(body["candidate_definition"]=="quantai_offline_acceptance_workflow","fixed candidate required")
    baseline_pin=paths._pin(body["baseline_workflow_sha256"])
    candidate_pin=paths._pin(body["candidate_workflow_sha256"])
    _must(baseline_pin!=candidate_pin,"separate workflow specification pins required")
    packets=paths._fields(body["task_packets"],set(TASKS))
    pins=[paths._pin(p) for p in packets.values()]
    _must(len(set(pins))==len(TASKS),"distinct task packet pins required")
    participants=body["participants"]
    _must(type(participants) is list and 2 <= len(participants) <= MAX_PARTICIPANTS,"bounded participant plan required")
    assignments={}
    for item in participants:
        row=paths._fields(item,{"participant","order","consent"})
        _must(row["consent"]==expected["consent_mode"],"participant consent declaration mismatches mode")
        code=_participant(row["participant"])
        _must(code not in assignments and row["order"] in ORDERS,"duplicate participant or invalid order")
        assignments[code]=row["order"]
    return body,assignments


def parse_observations(raw: bytes, protocol_raw: bytes):
    p,assignments=parse_protocol(protocol_raw)
    body=paths._fields(_decode(raw,MAX_OBSERVATIONS),{"schema","protocol_sha256","mode","observation_mode","rows"})
    mode=p["mode"]
    rows=body["rows"]
    _must(body["schema"]==OBSERVATIONS and body["protocol_sha256"]==_sha(protocol_raw)
          and body["mode"]==mode and body["observation_mode"]==MODES[mode]["observation_mode"]
          and type(rows) is list and len(rows)<=len(assignments)*len(TASKS)*len(ARMS),"observation declaration mismatch")
    trials={}
    for value in rows:
        row=paths._fields(value,{"participant","task","arm","status","checks","error_count","elapsed_ms"})
        code=_participant(row["participant"])
        task,arm,status=row["task"],row["arm"],row["status"]
        _must(code in assignments and type(task) is str and task in TASKS and arm in ARMS
              and status in ("completed","aborted","not_attempted"),"unknown trial identity or status")
        key=(code,task,arm)
        _must(key not in trials,"duplicate planned trial")
        checks=paths._fields(row["checks"],set(TASKS[task]))
        elapsed,errors=row["elapsed_ms"],row["error_count"]
        if status=="not_attempted":
            _must(elapsed is None and errors is None and all(v is None for v in checks.values()),
                  "not attempted must not contain measured or assessed values")
        else:
            _bounded_int(errors,0,1000)
            if elapsed is not None:
                _bounded_int(elapsed,1,MAX_DURATION_MS)
            if status=="completed":
                _must(all(type(v) is bool for v in checks.values()),"completed requires every criterion assessed")
            else:
                _must(all(type(v) is bool or v is None for v in checks.values()),"aborted checks must be bool or null")
        trials[key]=row
    return p,assignments,trials


def _success(row):
    return row is not None and row["status"]=="completed" and all(v is True for v in row["checks"].values())


def _attempt(row):
    return row is not None and row["status"]!="not_attempted"


def _exact(number: Fraction) -> str:
    return str(number)


def _median(values):
    sorted_values=sorted(values)
    n=len(sorted_values)
    return Fraction(sorted_values[n//2]) if n%2 else Fraction(sorted_values[n//2-1]+sorted_values[n//2],2)


def _arm_summary(rows,local):
    n=len(rows)
    attempted=sum(_attempt(r) for r in rows)
    if local and attempted<MIN_LOCAL_GROUP:
        return {"status":"withheld_small_attempt_group","planned_slots":n,"counts":None,
                "successful_fraction_of_attempted":None,"error_count_sum":None}
    successes=sum(_success(r) for r in rows)
    counts={"missing_row":sum(r is None for r in rows),
            "not_attempted":sum(r is not None and r["status"]=="not_attempted" for r in rows),
            "attempted":attempted,
            "aborted":sum(r is not None and r["status"]=="aborted" for r in rows),
            "completed_failed_criteria":sum(r is not None and r["status"]=="completed" and not _success(r) for r in rows),
            "successful":successes,
            "attempted_duration_missing":sum(_attempt(r) and r["elapsed_ms"] is None for r in rows)}
    return {"status":"descriptive_only" if attempted else "no_attempts","planned_slots":n,"counts":counts,
            "successful_fraction_of_attempted":_exact(Fraction(successes,attempted)) if attempted else None,
            "error_count_sum":sum(r["error_count"] for r in rows if _attempt(r))}


def _pairs(pairs,local):
    attempted=[(a,b) for a,b in pairs if _attempt(a) and _attempt(b)]
    timed=[a["elapsed_ms"]-b["elapsed_ms"] for a,b in attempted
           if _success(a) and _success(b) and a["elapsed_ms"] is not None and b["elapsed_ms"] is not None]
    paired_count=len(attempted)
    if local and paired_count<MIN_LOCAL_GROUP:
        success={"status":"withheld_small_pair_group","joint_attempts":None,
                 "baseline_only_success":None,"quantai_only_success":None,"both_success":None,
                 "neither_success":None,"quantai_minus_baseline_success_fraction":None}
    else:
        bo=sum(_success(a) and not _success(b) for a,b in attempted)
        qo=sum(_success(b) and not _success(a) for a,b in attempted)
        both=sum(_success(a) and _success(b) for a,b in attempted)
        success={"status":"descriptive_only" if paired_count else "no_joint_attempts","joint_attempts":paired_count,
                 "baseline_only_success":bo,"quantai_only_success":qo,"both_success":both,
                 "neither_success":paired_count-bo-qo-both,
                 "quantai_minus_baseline_success_fraction":_exact(Fraction(qo-bo,paired_count)) if paired_count else None}
    if local and len(timed)<MIN_LOCAL_GROUP:
        timing={"status":"withheld_small_successful_timed_pair_group","pair_count":None,
                "median_baseline_minus_quantai_ms":None,"mean_baseline_minus_quantai_ms":None}
    else:
        timing={"status":"conditional_descriptive_only" if timed else "no_joint_successful_timed_pairs",
                "pair_count":len(timed),"median_baseline_minus_quantai_ms":_exact(_median(timed)) if timed else None,
                "mean_baseline_minus_quantai_ms":_exact(Fraction(sum(timed),len(timed))) if timed else None}
    return success,timing


def receipt_bytes(protocol_raw: bytes, observation_raw: bytes):
    p,assignments,trials=parse_observations(observation_raw,protocol_raw)
    local=p["mode"]=="authorized_local_design_partner"
    tasks={}
    for task in TASKS:
        pairs=[tuple(trials.get((code,task,arm)) for arm in ARMS) for code in sorted(assignments)]
        success,timing=_pairs(pairs,local)
        if not local:
            timing["measurement_scope"]="generated_assigned_not_observed"
        else:
            timing["measurement_scope"]="self_reported_manual_elapsed_unverified"
        tasks[task]={"arms":{arm:_arm_summary([pair[i] for pair in pairs],local) for i,arm in enumerate(ARMS)},
                     "paired_success":success,"paired_conditional_timing":timing}
    order_counts={order:sum(v==order for v in assignments.values()) for order in ORDERS}
    if local and any(n<MIN_LOCAL_GROUP for n in order_counts.values()):
        order_counts=None
    body={"schema":RECEIPT,"mode":p["mode"],"protocol_sha256":_sha(protocol_raw),
          "observations_sha256":_sha(observation_raw),"planned_participants":len(assignments),
          "planned_order_counts":order_counts,"task_results":tasks,
          "baseline_definition":p["baseline_definition"],"candidate_definition":p["candidate_definition"],
          "consent_mode":p["consent_mode"],"duration_basis":p["duration_basis"],
          "authorization":dict.fromkeys(("consent_independently_verified","customer_savings_established",
                                        "customer_adoption","commercial_release","external_sharing",
                                        "pricing_or_valuation","causal_effect","actual_orders"),False),
          "limitations":LIMITS}
    raw=canonical({**body,"content_sha256":_sha(canonical(body))})+b"\n"
    _must(len(raw)<=MAX_RECEIPT,"aggregate receipt exceeds bound")
    return raw


def compose(protocol: Path, protocol_pin: str, observations: Path, observation_pin: str):
    p=paths._manifest_path(protocol)
    o=paths._manifest_path(observations)
    _must(p!=o,"distinct protocol and observation files required")
    p_raw=paths._read_pin(p,protocol_pin,MAX_PROTOCOL)
    o_raw=paths._read_pin(o,observation_pin,MAX_OBSERVATIONS)
    raw=receipt_bytes(p_raw,o_raw)
    _must(paths._read_pin(p,protocol_pin,MAX_PROTOCOL)==p_raw
          and paths._read_pin(o,observation_pin,MAX_OBSERVATIONS)==o_raw,"source changed during aggregation")
    return raw


def create(output: Path,*args):
    output=paths._checked_local_path(output,exists=False)
    paths._filename(output.name,{"json"})
    if output.is_relative_to(paths.ROOT):
        _must(output.relative_to(paths.ROOT).parts[0]=="artifacts","receipt must remain in ignored artifact tree")
    raw=compose(*args)
    write_receipt(output,raw)
    _must(paths.read_bounded(output,MAX_RECEIPT)==raw,"receipt readback mismatch")
    return {"verified":True,"receipt_sha256":_sha(raw),"commercial_release_cleared":False,"external_sharing_cleared":False}


def verify(output: Path,expected: str,*args):
    raw=paths._read_pin(output,expected,MAX_RECEIPT)
    _must(raw==compose(*args),"UX receipt differs from exact recomputation")
    return {"verified":True,"receipt_sha256":expected,"commercial_release_cleared":False,"external_sharing_cleared":False}
