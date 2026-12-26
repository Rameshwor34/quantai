"""Local onboarding dossier from exact current generated trial, support and rights receipts."""
from __future__ import annotations

from dataclasses import dataclass
from html import escape
from pathlib import Path

from quantai.paper.model import canonical, strict_json
from quantai.research import generated_evaluator_challenges as challenges
from quantai.research import private_validation_project as paths
from quantai.research import return_trial_support as support
from quantai.research import rights_decision_kit as rights
from quantai.research.external_strategy_validation import write_receipt

SCHEMA="quantai-private-return-trial-onboarding-dossier-v1"
JSON="onboarding-checklist.json"
HTML="onboarding-checklist.html"
PROOF="PRIVATE-onboarding-commitments.json"
CAP=64*1024
AUTH=dict.fromkeys(("actual_customer_acceptance","external_sharing","commercial_release","legal_clearance",
                    "production_approval","security_certification","customer_data_permission","actual_orders",
                    "customer_savings","valuation"),False)


@dataclass(frozen=True)
class Evidence:
    repo:Path
    revision:str
    archive:Path
    archive_pin:str
    extraction:Path
    completion_pin:str
    support_dir:Path
    support_pin:str
    rights_checklist:Path
    rights_checklist_pin:str
    rights_dir:Path
    rights_proof_pin:str
    support_private_proof:bool=False


def must(ok,message):
    if not ok:
        raise ValueError(message)


def gate(identifier,state,action,evidence_needed):
    return {"id":identifier,"state":state,"action":action,"evidence_needed":evidence_needed}


def acceptance(e):
    verified=support.verify(e.repo,e.revision,e.archive,e.archive_pin,e.extraction,e.completion_pin,
                            e.support_dir,e.support_pin,e.support_private_proof)
    sup=strict_json(paths._read_pin(e.support_dir/support.JSON,e.support_pin,support.CAP))
    must(verified["verified"] and verified["status"]==sup["status"] and
         sup["schema"]==support.SCHEMA and not any(sup["authorization"].values()),"support evidence scope mismatch")
    if sup["status"]!="completed_reverified":
        return sup,None,None
    must(all(sup[k] is True for k in ("archive_exact_committed_verified","source_tree_exact",
                                     "trusted_fresh_replay_executed","retained_output_exact_reverified",
                                     "independent_completion_pin_supplied")),"incomplete support chain")
    root=paths._output_path(e.extraction)
    completion=strict_json(paths._read_pin(root/"artifacts"/"trial-complete.json",e.completion_pin,CAP))
    must(completion["schema"]=="quantai-generated-return-trial-completion-v1"
         and completion["scope"]=="generated_only_no_buyer" and completion["verified"] is True
         and completion["actual_buyer_acceptance"] is False and completion["commercial_release"] is False
         and type(completion["actual_orders"]) is int and completion["actual_orders"]==0,
         "unexpected trial completion scope")
    challenge_raw=paths._read_pin(root/"artifacts"/"challenges"/challenges.JSON,completion["challenge_sha256"],challenges.CAP)
    challenge=strict_json(challenge_raw)
    # Full retained challenge replay is already part of the independently verified
    # support receipt; this independently pinned child commitment establishes linkage.
    must(challenge["schema"]==challenges.SCHEMA and challenge["scope"]=="generated_exercise_no_actual_buyer"
         and challenge["technical_gates_completed"]==8 and challenge["observed_human_evaluations"]==0
         and challenge["actual_buyer_acceptance"]=="not_established" and challenge["measured_customer_time"] is None
         and challenge["gates"]==[{"id":k,"criterion":v,"outcome":"passed_generated_technical_control"}
                                  for k,v in challenges.GATES]
         and not any(challenge["authorization"].values()),"unexpected challenge evidence")
    return sup,completion,challenge


def rights_scope(e):
    verified=rights.verify(e.rights_dir,e.rights_proof_pin,e.repo,e.revision,e.rights_checklist,e.rights_checklist_pin)
    raw=paths._read_pin(e.rights_dir/rights.JSON,verified["summary_sha256"],rights.MAX_BYTES)
    proof=strict_json(paths._read_pin(e.rights_dir/rights.PROOF,e.rights_proof_pin,rights.MAX_BYTES))
    doc=strict_json(raw)
    must(verified["verified"] and verified["legal_clearance"] is False
         and proof["revision"]==e.revision and proof["checklist_sha256"]==e.rights_checklist_pin
         and doc["schema"]==rights.REPORT and not any(doc["authorization"].values())
         and doc["decision"]=="withheld_pending_independent_rights_and_owner_review"
         and set(doc["review_routes"])==set(rights.GATES),"rights evidence scope mismatch")
    return doc


def review(e):
    must(type(e.support_private_proof) is bool,"explicit support scope")
    sup,complete,challenge=acceptance(e)
    r=rights_scope(e)
    technical=complete is not None
    license_fact=r["independently_recomputed_git_facts"]["root_license_filename_status"]
    must(license_fact=="missing_root_license_file","current archived rights posture changed; separate review required")
    check=[
        gate("trusted_archive_and_source","verified_generated_technical" if sup["archive_exact_committed_verified"] and sup["source_tree_exact"] else "not_established",
             "Retain independently recorded archive pin and exact source provenance; resolve any support diagnosis.",
             "Trusted exact committed archive and unchanged ordinary extraction."),
        gate("local_runtime","verified_current_probe_only" if sup["runtime"]["isolated_stdlib_probe"]=="isolated_stdlib_probe_pass" else "not_established",
             "Use the existing compatible isolated Python runtime only; optional full-stack dependencies are a separate review.",
             "Current isolated stdlib import probe, not historical host authentication or production capacity."),
        gate("generated_acceptance","verified_generated_technical" if technical else "not_established",
             "Run or reverify the generated trial and inspect the eight objective technical controls.",
             "Exact independently replayed completion and child challenge receipt; no human testimony."),
    ]
    # Keep the rights checkpoints explicit, numbered and actionable. Even declared
    # external review is not treated as legal clearance or an owner decision.
    for name in rights.GATES:
        row=r["review_routes"][name]
        check.append(gate("rights_"+name,"blocked_rights_pending",row["required_action"],
                          "Separate authorized review of underlying evidence; checklist state: "+row["decision_status"].replace("_"," ")+"."))
    check.extend([
        gate("reviewer_and_scope","not_collected","After rights and owner authorization, define one bounded customer-local task with evaluator consent and precise permitted input/retention scope.",
             "Actual evaluator consent and task agreement; do not collect personal details in this dossier."),
        gate("actual_task_observation","not_collected","Ask the authorized evaluator to perform the prescribed paired-return validation and record completion, errors, and optional measured elapsed time separately.",
             "Observed task outcome, errors and independently scoped timing if consented; generated technical controls do not count as customer evidence."),
        gate("owner_release_decision","blocked_pending_rights_and_observation","Keep this package private. Review technical and actual evaluator evidence, intended distribution scope and separate legal/owner approval before any external handoff.",
             "Independent rights resolution, actual authorized observations and explicit final owner decision."),
    ])
    doc={
        "schema":SCHEMA,"scope":"private_founder_generated_onboarding_review",
        "internal_technical_readiness":"verified_generated_local_trial" if technical else "withheld_follow_support_action",
        "current_support_status":sup["status"],"support_next_action":sup["next_action"],
        "generated_gate_count_verified":8 if technical else 0,
        "actual_human_evaluations":0,"actual_buyer_acceptance":"not_established",
        "rights_review":{"same_archive_commit_recomputed":True,"root_license_status":license_fact,
                         "checklist_mode":r["mode"],"decision":"withheld_pending_independent_review"},
        "external_pilot_decision":"withheld_rights_and_actual_evaluator_evidence_pending",
        "checklist":check,"authorization":dict(AUTH),
    }
    # Do not retain any raw dates, finances, input documents, source paths or commitments in doc.
    return doc,(complete["challenge_sha256"] if complete else None)


def render(doc):
    rows="".join(f'<details><summary>{escape(x["id"].replace("_"," "))} — {escape(x["state"].replace("_"," "))}</summary>'
                 f'<p><strong>Action:</strong> {escape(x["action"])}</p><p><strong>Needed:</strong> {escape(x["evidence_needed"])}</p></details>'
                 for x in doc["checklist"])
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">'
            f'<title>QuantAI private onboarding checklist</title><style>body{{max-width:62rem;margin:2rem auto;padding:0 1rem;'
            f'font:1rem/1.6 system-ui;color:#172b3c;background:#f0f5f7}}h1{{color:#143a52}}details{{background:white;padding:.8rem;'
            f'margin:.6rem 0;border:1px solid #9ab0bc;border-radius:8px}}summary{{cursor:pointer;font-weight:700}}'
            f'summary:focus-visible{{outline:3px solid #0563bb;outline-offset:4px}}</style><body>'
            f'<header><h1>Private founder onboarding checklist</h1><p>Local generated evidence, not customer validation.</p></header>'
            f'<main><h2>Current decision</h2><p>{escape(doc["internal_technical_readiness"].replace("_"," "))}.</p>'
            f'<p><strong>External pilot withheld:</strong> unresolved rights and no observed authorized evaluator.</p>'
            f'<p>Generated technical controls verified: {doc["generated_gate_count_verified"]}. Actual human evaluations: 0.</p>'
            f'<p>{escape(doc["support_next_action"])}</p><h2>One ordered checklist</h2>{rows}'
            f'<p>No release, license, external sharing, financial performance, valuation or trading approval.</p></main></body></html>\n').encode()


def compose(e,private_proof=False):
    must(type(private_proof) is bool,"explicit private mode")
    doc,child=review(e)
    files={JSON:canonical(doc)+b"\n",HTML:render(doc)}
    if private_proof:
        files[PROOF]=canonical({"schema":"quantai-private-return-onboarding-proof-v1","revision":e.revision,
                               "archive_pin":e.archive_pin,"completion_pin":e.completion_pin,
                               "support_pin":e.support_pin,"challenge_pin":child,
                               "rights_checklist_pin":e.rights_checklist_pin,"rights_proof_pin":e.rights_proof_pin,
                               "summary_pin":paths._sha(files[JSON]),"external_sharing_cleared":False})+b"\n"
    return files


def create(e,output,private_proof=False):
    output=paths._output_path(output)
    must(not any(output.is_relative_to(paths._output_path(p)) for p in (e.extraction,e.support_dir,e.rights_dir)),
         "output inside source evidence")
    if output.exists() or output.is_symlink():
        raise FileExistsError("fresh onboarding dossier required")
    files=compose(e,private_proof)
    output.mkdir()
    for k in sorted(set(files)-{JSON}):
        write_receipt(output/k,files[k])
    write_receipt(output/JSON,files[JSON])
    paths._readback(output,files)
    return {"onboarding_sha256":paths._sha(files[JSON]),"external_sharing_cleared":False,
            "private_proof":private_proof}


def verify(e,output,expected,private_proof=False):
    output=paths._output_path(output)
    raw=paths._read_pin(output/JSON,expected,CAP)
    files=compose(e,private_proof)
    must(raw==files[JSON],"onboarding review differs; create a new current dossier")
    paths._readback(output,files)
    return {"onboarding_sha256":expected,"external_sharing_cleared":False,
            "private_proof":private_proof,"verified":True}
