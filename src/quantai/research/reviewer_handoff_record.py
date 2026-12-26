"""Bounded private reviewer handoff record; human declarations are never buyer evidence."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from quantai.paper.model import canonical, strict_json
from quantai.research import generated_evaluator_challenges as challenges
from quantai.research import private_validation_project as paths
from quantai.research import return_trial_support as support
from quantai.research.external_strategy_validation import write_receipt

TEMPLATE="REVIEW_RECORD_TEMPLATE.json"
INSTRUCTIONS="REVIEW_INSTRUCTIONS.md"
BINDING="PRIVATE-template-binding.json"
RECEIPT="review-handoff.json"
FOLLOWUP="review-followup.md"
SCHEMA="quantai-private-generated-reviewer-record-v1"
CAP=32*1024
MODES={"blank_template":"not_declared","generated_example":"synthetic_no_human",
       "authorized_local_review_declared":"owner_authorization_and_voluntary_consent_declared_unverified"}
REASONS={
    "yes":{"check_as_expected"},
    "no":{"unexpected_outcome","could_not_reproduce","scope_question"},
    "unobserved":{"not_attempted","not_available","needs_clarification"},
}
ACTIONS={
    "original_journey":"Check independently saved archive/trial pin, exact generated source tree and current support diagnosis.",
    "overview":"Regenerate the generated standalone overview from the trusted trial; inspect any mismatched receipt.",
    "hand_oracle":"Compare the four generated fractions, compounded returns, drawdown and matched support; do not interpret as market performance.",
    "wrong_source_pin":"Verify an incorrect independent pin is rejected; preserve unchanged original evidence.",
    "ledger_mismatch":"Review expected-date declaration and repeat the altered-ledger control in disposable scratch.",
    "status_mismatch":"Check categorical status contract and stale/re-pinned contradictory control; never treat a status file as source proof.",
    "archive_and_restore":"Rehearse the redacted backup restoration and original generated source replay; distinguish an archive from the original exports.",
    "overview_tamper":"Verify a re-pinned modified presentation is rejected against independent source recomposition.",
}
AUTH=dict.fromkeys(("actual_buyer_evidence","actual_customer_acceptance","human_observation_independently_verified",
                    "consent_independently_verified","commercial_release","external_sharing","customer_savings",
                    "production_approval","legal_clearance","actual_orders"),False)


@dataclass(frozen=True)
class Basis:
    repo:Path
    revision:str
    archive:Path
    archive_pin:str
    extraction:Path
    completion_pin:str
    support_dir:Path
    support_pin:str


def must(ok,message):
    if not ok:
        raise ValueError(message)


def baseline(b):
    v=support.verify(b.repo,b.revision,b.archive,b.archive_pin,b.extraction,b.completion_pin,b.support_dir,b.support_pin)
    must(v["verified"] and v["status"]=="completed_reverified","completed generated support required")
    marker=strict_json(paths._read_pin(b.extraction/"artifacts"/"trial-complete.json",b.completion_pin,CAP))
    must(marker["scope"]=="generated_only_no_buyer" and marker["actual_buyer_acceptance"] is False
         and marker["commercial_release"] is False and marker["verified"] is True,"generated completion scope")
    child=marker["challenge_sha256"]
    result=strict_json(paths._read_pin(b.extraction/"artifacts"/"challenges"/challenges.JSON,child,CAP))
    must(result["schema"]==challenges.SCHEMA and result["scope"]=="generated_exercise_no_actual_buyer"
         and result["technical_gates_completed"]==8 and result["observed_human_evaluations"]==0
         and result["actual_buyer_acceptance"]=="not_established" and not any(result["authorization"].values())
         and result["gates"]==[{"id":k,"criterion":v,"outcome":"passed_generated_technical_control"}
                                for k,v in challenges.GATES],"generated control evidence mismatch")
    private={"revision":b.revision,"archive_pin":b.archive_pin,"completion_pin":b.completion_pin,
             "support_pin":b.support_pin,"challenge_pin":child}
    return private,paths._sha(canonical(private))


def template(identifier):
    return {"schema":SCHEMA,"template_id":identifier,"mode":"blank_template","permission_declaration":"not_declared",
            "observations":{k:{"answer":"unobserved","reason":"not_attempted"} for k,_ in challenges.GATES}}


def instructions():
    rows="".join(f"| {k} | {v} | unobserved / not_attempted |\n" for k,v in challenges.GATES)
    return ("# Private reviewer handoff: copy the blank record first\n\n"
            "The generated eight-control baseline was independently source-replayed. This is NOT a human evaluation. "
            "The original template and binding stay unchanged. Copy REVIEW_RECORD_TEMPLATE.json to a new local file. "
            "Do not include names, emails, dates, paths, raw evidence, financial values, notes, timestamps or measured time.\n\n"
            "Use the blank form as-is, or for a deliberately synthetic walkthrough select generated_example with "
            "synthetic_no_human. Only after separate authorization and voluntary consent may a local reviewer declare "
            "authorized_local_review_declared with owner_authorization_and_voluntary_consent_declared_unverified. "
            "This declaration is not verified actual customer or consent evidence.\n\n"
            "| Criterion ID | Objective check | Blank answer / reason |\n|---|---|---|\n"+rows+
            "\nAllowed answer/reason pairs:\n"
            "- yes: check_as_expected\n- no: unexpected_outcome, could_not_reproduce, scope_question\n"
            "- unobserved: not_attempted, not_available, needs_clarification\n\n"
            "Retain the original record locally; obtain its independent SHA-256 and submit only to the local verify/record command. "
            "Unobserved is not no or yes. A manual yes is a declaration only and never approval for an external pilot, release, "
            "investment use or actual buyer evidence.\n").encode()


def compose_template(b):
    private,identifier=baseline(b)
    files={TEMPLATE:canonical(template(identifier))+b"\n",INSTRUCTIONS:instructions()}
    proof={"schema":"quantai-private-review-template-binding-v1","template_id":identifier,
           "baseline_commitments":private,"template_sha256":paths._sha(files[TEMPLATE]),
           "instructions_sha256":paths._sha(files[INSTRUCTIONS]),"external_sharing_cleared":False}
    files[BINDING]=canonical(proof)+b"\n"
    return files


def _publish(output,files,last):
    output.mkdir()
    for k in sorted(set(files)-{last}):
        write_receipt(output/k,files[k])
    write_receipt(output/last,files[last])
    paths._readback(output,files)


def _output(b,output,other=()):
    output=paths._output_path(output)
    must(not any(output.is_relative_to(paths._output_path(p)) for p in (b.extraction,b.support_dir,*other)),
         "output inside source evidence")
    if output.exists() or output.is_symlink():
        raise FileExistsError("fresh handoff destination")
    return output


def prepare(b,output):
    output=_output(b,output)
    files=compose_template(b)
    _publish(output,files,BINDING)
    return {"template_proof_sha256":paths._sha(files[BINDING]),"template_record_sha256":paths._sha(files[TEMPLATE]),
            "actual_buyer_evidence":False}


def verify_template(b,directory,expected):
    directory=paths._output_path(directory)
    raw=paths._read_pin(directory/BINDING,expected,CAP)
    files=compose_template(b)
    must(raw==files[BINDING],"template differs from independently replayed generated baseline")
    paths._readback(directory,files)
    return {"template_proof_sha256":expected,"template_record_sha256":paths._sha(files[TEMPLATE]),
            "actual_buyer_evidence":False,"verified":True}


def parse_record(raw,identifier):
    must(type(raw) is bytes and 0<len(raw)<=CAP,"bounded copied record required")
    doc=paths._fields(paths._checked_json(raw),{"schema","template_id","mode","permission_declaration","observations"})
    must(doc["schema"]==SCHEMA and doc["template_id"]==identifier,"record bound to different generated template")
    mode=doc["mode"]
    must(type(mode) is str and mode in MODES and doc["permission_declaration"]==MODES[mode],
         "explicit review mode and declaration required")
    observations=paths._fields(doc["observations"],set(ACTIONS))
    for row in observations.values():
        item=paths._fields(row,{"answer","reason"})
        answer=item["answer"]
        must(type(answer) is str and answer in REASONS and type(item["reason"]) is str
             and item["reason"] in REASONS[answer],"unsupported answer or reason")
        if mode=="blank_template":
            must(item=={"answer":"unobserved","reason":"not_attempted"},"blank form cannot claim observations")
    return doc


def summarize(doc):
    items=doc["observations"]
    counts={k:sum(v["answer"]==k for v in items.values()) for k in REASONS}
    mode=doc["mode"]
    state={"blank_template":"not_reviewed","generated_example":"synthetic_assigned_example_only",
           "authorized_local_review_declared":"manual_declarations_pending_independent_review"}[mode]
    followups=[{"criterion":k,"answer":items[k]["answer"],"reason":items[k]["reason"],"next_action":ACTIONS[k]}
               for k,_ in challenges.GATES if items[k]["answer"]!="yes"]
    return {"schema":"quantai-private-review-handoff-v1","mode":mode,"record_state":state,
            "generated_baseline_verified":True,"generated_baseline_controls":8,
            "declared_counts":counts,"declared_all_yes":counts["yes"]==8,
            "verified_human_evidence_count":0,"actual_buyer_evidence":"not_established",
            "unresolved_followups":followups,"authorization":dict(AUTH)}


def followup(doc):
    rows="".join(f'- **{x["criterion"]}** ({x["answer"]}, {x["reason"]}): {x["next_action"]}\n'
                 for x in doc["unresolved_followups"])
    rows=rows or "- No unresolved declaration; independent human evidence remains unestablished.\n"
    return (f'# Private reviewer follow-up\n\nRecord state: {doc["record_state"]}. '
            f'Generated controls verified: {doc["generated_baseline_controls"]}. '
            f'Declared yes/no/unobserved: {doc["declared_counts"]["yes"]}/'
            f'{doc["declared_counts"]["no"]}/{doc["declared_counts"]["unobserved"]}.\n\n'
            f'## Only unresolved checks\n{rows}'
            f'\nNo actual buyer observation, rights grant, external sharing, sale, savings, valuation or trading authority is established.\n').encode()


def compose_record(b,template_dir,template_pin,record,record_pin):
    must(verify_template(b,template_dir,template_pin)["verified"],"template verification required")
    # Binding was already exactly reverified. Read again using its independently bound template digest.
    binding=strict_json(paths._read_pin(template_dir/BINDING,template_pin,CAP))
    original=strict_json(paths._read_pin(template_dir/TEMPLATE,binding["template_sha256"],CAP))
    path=paths._manifest_path(record)
    must(path!=paths._manifest_path(template_dir/TEMPLATE),"copy template to separate editable record")
    raw=paths._read_pin(path,record_pin,CAP)
    doc=parse_record(raw,original["template_id"])
    summary=summarize(doc)
    files={RECEIPT:canonical(summary)+b"\n",FOLLOWUP:followup(summary)}
    # Record binding stays private; summary does not expose source or record digests.
    proof={"schema":"quantai-private-review-record-binding-v1","template_proof_sha256":template_pin,
           "record_sha256":record_pin,"summary_sha256":paths._sha(files[RECEIPT]),"external_sharing_cleared":False}
    files["PRIVATE-record-binding.json"]=canonical(proof)+b"\n"
    must(paths._read_pin(path,record_pin,CAP)==raw,"record changed")
    return files


def create_record(b,template_dir,template_pin,record,record_pin,output):
    output=_output(b,output,(template_dir,))
    files=compose_record(b,template_dir,template_pin,record,record_pin)
    _publish(output,files,"PRIVATE-record-binding.json")
    return {"record_proof_sha256":paths._sha(files["PRIVATE-record-binding.json"]),
            "summary_sha256":paths._sha(files[RECEIPT]),"actual_buyer_evidence":False}


def verify_record(b,template_dir,template_pin,record,record_pin,output,expected):
    output=paths._output_path(output)
    raw=paths._read_pin(output/"PRIVATE-record-binding.json",expected,CAP)
    files=compose_record(b,template_dir,template_pin,record,record_pin)
    must(raw==files["PRIVATE-record-binding.json"],"record differs from exact original declaration replay")
    paths._readback(output,files)
    return {"record_proof_sha256":expected,"summary_sha256":paths._sha(files[RECEIPT]),
            "actual_buyer_evidence":False,"verified":True}
