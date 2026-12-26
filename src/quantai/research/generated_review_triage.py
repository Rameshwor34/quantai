"""Private engineering triage of declared generated reviewer checks, not customer support."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from quantai.paper.model import canonical, strict_json
from quantai.research import generated_validation_lab as lab
from quantai.research import private_validation_project as paths
from quantai.research import reviewer_handoff_record as handoff
from quantai.research.external_strategy_validation import write_receipt

PLAN="triage-plan.json"
GUIDE="triage-runbook.md"
PROOF="PRIVATE-triage-binding.json"
WITNESS="reproduction-witness.json"
RECOVERY="reproduction-next-action.md"
WITNESS_PROOF="PRIVATE-reproduction-binding.json"
CAP=64*1024
AUTH=dict.fromkeys(("actual_customer_issue","actual_customer_acceptance","human_observation_verified",
                    "issue_resolution_claimed","security_certification","commercial_release","external_sharing",
                    "production_approval","actual_orders"),False)
# Specific developer lanes, not a new customer ticket or inferred defect.
ROUTES={
    "original_journey":("pin", "baseline_native_and_source_replay","Check exact archive and source identity before native processing; new extraction only."),
    "overview":("presentation","overview_exact_replay","Compare the complete generated overview to fresh trusted recomposition."),
    "hand_oracle":("numeric","generated_native_hand_oracle","Check exact generated support and the existing independent rational hand-oracle control."),
    "wrong_source_pin":("pin","wrong_pin_refusal","Wrong pin must fail closed; use original independently recorded pin, never re-pin a change as authentic."),
    "ledger_mismatch":("ledger","ledger_mismatch_refusal","Review caller expected-date ledger and reject any mismatch; do not impute or drop returns."),
    "status_mismatch":("status","categorical_contract_refusal","Check both stale contract and fully re-pinned contradictory status; do not infer execution."),
    "archive_and_restore":("archive","archive_refusal_and_native_restore_replay","Preserve original backup, reject noncanonical container, independently re-run clean restore with original generated source."),
    "overview_tamper":("presentation","changed_presentation_refusal","Reject re-pinned changed HTML versus fresh recomposition; preserve original report."),
}


@dataclass(frozen=True)
class Evidence:
    basis:handoff.Basis
    template_dir:Path
    template_pin:str
    copied_record:Path
    copied_record_pin:str
    handoff_dir:Path
    handoff_proof_pin:str
    lab_dir:Path
    lab_pin:str


def must(ok,message):
    if not ok:
        raise ValueError(message)


def evidence(e):
    b=e.basis
    reviewed=handoff.verify_record(b,e.template_dir,e.template_pin,e.copied_record,e.copied_record_pin,
                                   e.handoff_dir,e.handoff_proof_pin)
    must(reviewed["verified"] and reviewed["actual_buyer_evidence"] is False,"handoff evidence scope")
    binding=strict_json(paths._read_pin(e.template_dir/handoff.BINDING,e.template_pin,handoff.CAP))
    raw=paths._read_pin(e.copied_record,e.copied_record_pin,handoff.CAP)
    doc=handoff.parse_record(raw,binding["template_id"])
    original_summary=paths._read_pin(e.handoff_dir/handoff.RECEIPT,reviewed["summary_sha256"],handoff.CAP)
    must(original_summary==canonical(handoff.summarize(doc))+b"\n","declared record summary mismatch")
    verified=lab.verify(b.repo,b.revision,b.archive,b.archive_pin,b.extraction,b.completion_pin,b.support_dir,b.support_pin,
                        e.lab_dir,e.lab_pin)
    must(verified["verified"] and verified["generated_only"] and not verified["external_sharing_cleared"],"lab evidence scope")
    report=strict_json(paths._read_pin(e.lab_dir/lab.JSON,e.lab_pin,lab.CAP))
    must(report["schema"]==lab.SCHEMA and report["scope"]=="private_generated_only_failure_lab"
         and report["source_revision"]==b.revision and report["observed_human_evaluations"]==0
         and report["existing_generated_trial_support_reverified"] is True and not any(report["authorization"].values()),
         "lab revision or generated scope mismatch")
    controls=report["controls"]
    must(type(controls) is list and len(controls)==6 and {v["id"] for v in controls}=={x[0] for x in lab.CASES}
         and all(v["outcome"]=="observed_expected_refusal" for v in controls),"lab control scope mismatch")
    return doc,report


def classify(answer,reason):
    if answer=="yes":
        return "no_open_declaration"
    if answer=="no" and reason in ("unexpected_outcome","could_not_reproduce"):
        return "blocking_declared_reproduction_issue"
    if answer=="no" and reason=="scope_question":
        return "advisory_scope_clarification"
    if answer=="unobserved":
        return "advisory_missing_observation"
    raise ValueError("unknown declaration")


def build_plan(doc,report):
    by_id={v["id"]:v for v in report["controls"]}
    records=[]
    for issue,(control,lane,action) in ROUTES.items():
        row=doc["observations"][issue]
        priority=classify(row["answer"],row["reason"])
        if priority=="no_open_declaration":
            continue
        proof=by_id[control]
        records.append({"criterion":issue,"priority":priority,"declared_answer":row["answer"],
                        "declared_reason":row["reason"],"reproduction_lane":lane,
                        "generated_lab_control":control,"generated_expected_gate":proof["observed_refusal"],
                        "source_reference":proof["code_reference"],"recovery_gate":action,
                        "generated_reproduction_available":True,"actual_issue_confirmed":False})
    records.sort(key=lambda x:(0 if x["priority"].startswith("blocking") else 1,x["criterion"]))
    counts={k:sum(x["priority"]==k for x in records) for k in (
        "blocking_declared_reproduction_issue","advisory_scope_clarification","advisory_missing_observation")}
    return {"schema":"quantai-private-generated-review-triage-v1","scope":"generated_baseline_declared_review_only",
            "record_mode":doc["mode"],"generated_replay_controls":6,"priorities":counts,"issues":records,
            "actual_customer_issues_confirmed":0,"authorization":dict(AUTH),
            "interpretation":"A blocker is an unresolved declaration, not a confirmed software defect. Missing observations are advisory missing evidence, not failed tests. An exact generated replay never closes a human declaration."}


def runbook(plan):
    lines=["# Local generated engineering reproduction runbook\n\n",
           "No actual customer issue or resolution claim. Only declared unresolved checks are listed, blockers first.\n\n",
           "For each issue use the following executable pattern (retain the same original evidence flags as the plan command):\n\n",
           "```text\npython scripts/triage_generated_review.py replay [same original evidence flags] --plan-dir LOCAL_PLAN_DIR --plan-proof-sha256 PLAN_PROOF_PIN --issue CRITERION_ID --output-dir FRESH_REPRO_DIR\n```\n\n",
           "The replay re-verifies the complete local generated baseline/lab and returns the matched lane evidence; it is not an isolated one-function rerun and does not close the declaration.\n\n"]
    for x in plan["issues"]:
        lines.extend([f'## {x["criterion"]} — {x["priority"]}\n',
                      f'- Declared: {x["declared_answer"]} / {x["declared_reason"]}.\n',
                      f'- Select: `--issue {x["criterion"]}`; route: {x["reproduction_lane"]}.\n',
                      f'- Actual generated refusal: {x["generated_expected_gate"]}.\n',
                      f'- Recovery gate: {x["recovery_gate"]}\n\n'])
    if not plan["issues"]:
        lines.append("No unresolved declaration. This does not independently authenticate a human reviewer.\n")
    return "".join(lines).encode()


def plan_files(e,doc,report):
    plan=build_plan(doc,report)
    files={PLAN:canonical(plan)+b"\n",GUIDE:runbook(plan)}
    files[PROOF]=canonical({"schema":"quantai-private-generated-triage-binding-v1",
                           "template_proof":e.template_pin,"copied_record_pin":e.copied_record_pin,
                           "handoff_proof":e.handoff_proof_pin,"lab_pin":e.lab_pin,
                           "plan_pin":paths._sha(files[PLAN]),"external_sharing_cleared":False})+b"\n"
    return files,plan


def _output(e,output,other=()):
    output=paths._output_path(output)
    must(not any(output.is_relative_to(paths._output_path(p)) for p in
                 (e.basis.extraction,e.basis.support_dir,e.template_dir,e.handoff_dir,e.lab_dir,*other)),
         "output inside original evidence")
    if output.exists() or output.is_symlink():
        raise FileExistsError("fresh reproduction output required")
    return output


def _publish(output,files,last):
    output.mkdir()
    for n in sorted(set(files)-{last}):
        write_receipt(output/n,files[n])
    write_receipt(output/last,files[last])
    paths._readback(output,files)


def create(e,output):
    output=_output(e,output)
    doc,report=evidence(e)
    files,_=plan_files(e,doc,report)
    _publish(output,files,PROOF)
    return {"plan_proof_sha256":paths._sha(files[PROOF]),"plan_sha256":paths._sha(files[PLAN]),"actual_customer_issue":False}


def checked_plan(e,directory,expected):
    directory=paths._output_path(directory)
    raw=paths._read_pin(directory/PROOF,expected,CAP)
    doc,report=evidence(e)
    files,plan=plan_files(e,doc,report)
    must(raw==files[PROOF],"triage source or state differs")
    paths._readback(directory,files)
    return files,plan,report


def verify(e,directory,expected):
    files,_,_=checked_plan(e,directory,expected)
    return {"plan_proof_sha256":expected,"plan_sha256":paths._sha(files[PLAN]),"verified":True,"actual_customer_issue":False}


def witness_files(e,plan_dir,plan_pin,issue):
    _,plan,report=checked_plan(e,plan_dir,plan_pin)
    matches=[v for v in plan["issues"] if v["criterion"]==issue]
    must(type(issue) is str and len(matches)==1,"select an actual unresolved declaration")
    row=matches[0]
    by_id={v["id"]:v for v in report["controls"]}
    observed=by_id[row["generated_lab_control"]]
    must(observed["outcome"]=="observed_expected_refusal" and report["baseline"]["native_same_receipt_reverified"],
         "fresh generated reproduction evidence failed")
    result={"schema":"quantai-private-generated-reproduction-witness-v1","criterion":issue,
            "priority":row["priority"],"declared_answer":row["declared_answer"],"declared_reason":row["declared_reason"],
            "reproduction_lane":row["reproduction_lane"],"actual_replay_scope":"complete_generated_baseline_and_six_lab_controls",
            "matched_generated_control":row["generated_lab_control"],"matched_generated_outcome":observed["outcome"],
            "matched_generated_expected_refusal":observed["observed_refusal"],
            "generated_native_baseline_reverified":True,"source_reference":observed["code_reference"],
            "recovery_gate":row["recovery_gate"],"declaration_resolution":"still_unresolved_pending_independent_review",
            "authorization":dict(AUTH)}
    files={WITNESS:canonical(result)+b"\n",
           RECOVERY:(f'# Generated reproduction witness: {issue}\n\nFresh complete generated lab replay passed its expected controls. '
                     f'This is not a reproduction of an actual customer or a confirmed defect. The manual declaration remains unresolved.\n\n'
                     f'Priority: {row["priority"]}.\n\nRecovery: {row["recovery_gate"]}\n').encode()}
    files[WITNESS_PROOF]=canonical({"schema":"quantai-private-generated-reproduction-binding-v1",
                                   "plan_proof_pin":plan_pin,"lab_pin":e.lab_pin,"criterion":issue,
                                   "witness_pin":paths._sha(files[WITNESS]),"actual_customer_issue":False})+b"\n"
    return files


def replay(e,plan_dir,plan_pin,issue,output):
    output=_output(e,output,(plan_dir,))
    files=witness_files(e,plan_dir,plan_pin,issue)
    _publish(output,files,WITNESS_PROOF)
    return {"reproduction_proof_sha256":paths._sha(files[WITNESS_PROOF]),"witness_sha256":paths._sha(files[WITNESS]),
            "actual_customer_issue":False,"declaration_resolved":False}


def verify_replay(e,plan_dir,plan_pin,issue,output,expected):
    output=paths._output_path(output)
    raw=paths._read_pin(output/WITNESS_PROOF,expected,CAP)
    files=witness_files(e,plan_dir,plan_pin,issue)
    must(raw==files[WITNESS_PROOF],"reproduction witness differs from exact replay")
    paths._readback(output,files)
    return {"reproduction_proof_sha256":expected,"witness_sha256":paths._sha(files[WITNESS]),
            "actual_customer_issue":False,"declaration_resolved":False,"verified":True}
