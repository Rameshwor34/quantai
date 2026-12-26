"""Local generated-only cross-evidence preview; never a sharing authorization."""
from __future__ import annotations

from dataclasses import dataclass
from html import escape
from pathlib import Path

from quantai.paper.model import canonical, strict_json
from quantai.research import buyer_capability_benchmark as capability
from quantai.research import buyer_evaluation_kit as buyer
from quantai.research import buyer_readiness_review as readiness
from quantai.research import commercial_sources as policy
from quantai.research import private_validation_project as paths
from quantai.research import ux_task_experiment as ux
from quantai.research.external_strategy_validation import write_receipt

INPUT = "quantai-local-buyer-preview-input-v1"
SCHEMA = "quantai-local-buyer-preview-v1"
PROOF = "PRIVATE-local-proof.json"
PREVIEW = "preview"
JSON = "buyer-preview.json"
HTML = "buyer-preview.html"
MAX_FILE = 128 * 1024
PIN_KEYS = {"readiness","acceptance","archive","rehearsal","capability","ux_receipt","ux_protocol",
            "ux_observations","source_policy"}
AUTH = dict.fromkeys(("external_shipment","external_sharing","commercial_release","software_license_grant",
                      "customer_adoption","actual_human_evidence","pricing_or_valuation","customer_benefit",
                      "production_approval","actual_orders"),False)
LIMITS = [
    "Local preview only; do not send, publish or upload. Neither preview nor local proof is cleared for external sharing.",
    "All included engineering and UX evidence is checked-in or manually generated synthetic material; no customer data or actual human exercise.",
    "Readiness is a categorical engineering checklist, not a score, commercial approval or independent buyer evaluation.",
    "Capability contains exact generated repeat evidence and logical byte counts only; no noisy durations or host/resource observations exported.",
    "UX exercises use assigned hypothetical observations; no observed human success, savings, causal effect or buyer adoption.",
    "Conservative source policy is a routing declaration, not proof of source rights or software licensing.",
    "The portable preview omits private commitments, source paths, revision, native metrics, participant codes, data-source names and external links.",
]


@dataclass(frozen=True)
class Evidence:
    manifest: Path
    manifest_sha256: str
    readiness_dir: Path
    acceptance_dir: Path
    archive: Path
    repo: Path
    rehearsal_dir: Path
    capability_dir: Path
    ux_receipt: Path
    ux_protocol: Path
    ux_observations: Path
    source_policy: Path


def _must(condition,message):
    if not condition:
        raise ValueError(message)


def _load(e):
    path=paths._manifest_path(e.manifest)
    raw=paths._read_pin(path,e.manifest_sha256,8192)
    body=paths._fields(paths._checked_json(raw),{"schema","scope","revision","pins"})
    _must(body["schema"]==INPUT and body["scope"]=="generated_only_local_preview_no_external_shipment",
          "explicit generated-only local preview scope required")
    buyer._revision(body["revision"])
    pins=paths._fields(body["pins"],PIN_KEYS)
    for value in pins.values():
        paths._pin(value)
    _must(len(set(pins.values()))==len(pins),"distinct evidence commitments required")
    _must(pins["source_policy"]==policy.POLICY_SHA256,"fixed source policy pin required")
    return path,raw,body["revision"],pins


def _native(e,revision,pins):
    rr=paths._read_pin(e.readiness_dir/readiness.MANIFEST,pins["readiness"],readiness.MAX_OUTPUT)
    cr=paths._read_pin(e.capability_dir/capability.COMPLETE,pins["capability"],capability.MAX_FILE)
    ur=paths._read_pin(e.ux_receipt,pins["ux_receipt"],ux.MAX_RECEIPT)
    p=paths._read_pin(e.ux_protocol,pins["ux_protocol"],ux.MAX_PROTOCOL)
    o=paths._read_pin(e.ux_observations,pins["ux_observations"],ux.MAX_OBSERVATIONS)
    policy_raw=paths._read_pin(e.source_policy,pins["source_policy"],65536)
    r,c,u=map(strict_json,(rr,cr,ur))
    # Reject non-generated scope before native recomputation of any supplied UX sources.
    _must(r["acceptance_source_mode"]=="generated_fixture_rehearsal" and u["mode"]=="generated_exercise"
          and ux.parse_protocol(p)[0]["mode"]=="generated_exercise","generated-only evidence required")
    rv=readiness.verify(e.readiness_dir,pins["readiness"],e.acceptance_dir,pins["acceptance"],
                        e.archive,pins["archive"],e.repo,revision,e.rehearsal_dir,pins["rehearsal"])
    cv=capability.verify(e.archive,pins["archive"],e.repo,revision,e.capability_dir,pins["capability"])
    uv=ux.verify(e.ux_receipt,pins["ux_receipt"],e.ux_protocol,pins["ux_protocol"],e.ux_observations,pins["ux_observations"])
    for result,field,expected in ((rv,"review_sha256",pins["readiness"]),
                                  (cv,"capability_receipt_sha256",pins["capability"]),
                                  (uv,"receipt_sha256",pins["ux_receipt"])):
        _must(result.get("verified") is True and result.get(field)==expected
              and result.get("commercial_release_cleared") is False
              and result.get("external_sharing_cleared") is False,"native exact verification failed")
    _must(cv.get("operational_observation_authenticity_verified") is False
          and cv.get("observation_structure_and_summary_verified") is True,"unexpected observation scope")
    source_policy=policy.load_policy(e.source_policy,pins["source_policy"])
    for path,expected,limit,old in (
        (e.readiness_dir/readiness.MANIFEST,pins["readiness"],readiness.MAX_OUTPUT,rr),
        (e.capability_dir/capability.COMPLETE,pins["capability"],capability.MAX_FILE,cr),
        (e.ux_receipt,pins["ux_receipt"],ux.MAX_RECEIPT,ur),
        (e.ux_protocol,pins["ux_protocol"],ux.MAX_PROTOCOL,p),
        (e.ux_observations,pins["ux_observations"],ux.MAX_OBSERVATIONS,o),
        (e.source_policy,pins["source_policy"],65536,policy_raw),
    ):
        _must(paths._read_pin(path,expected,limit)==old,"evidence changed during preview construction")
    return r,c,u,source_policy


def _rows(r,c,u,source_policy,revision,pins):
    # Native reverification proves exact source semantics. These additional
    # cross-evidence gates prevent a valid but unrelated generated kit being combined.
    _must(r["schema"]==readiness.SCHEMA and r["buyer_readiness"]=="not_established"
          and r["technical_acceptance"]=="supported_arithmetic_pass"
          and r["authorization"]==readiness.AUTHORIZATION,"unexpected readiness scope")
    _must(r["evidence_commitments"]=={"acceptance_sha256":pins["acceptance"],"archive_sha256":pins["archive"],
                                      "rehearsal_sha256":pins["rehearsal"],"kit_revision":revision},
          "readiness evidence linkage mismatch")
    _must(c["schema"]==capability.SCHEMA and c["scope"]=="generated_offline_capability_evidence_only"
          and c["archive_sha256"]==pins["archive"] and c["revision"]==revision
          and c["all_trials_independently_verified_equal"] is True and c["authorization"]==capability.AUTHORIZATION
          and c["measurement_scope"]=="separate_nonreproducible_observations_not_hashed_here",
          "unexpected capability scope")
    proof=c["exact_trial_evidence"]
    _must(proof["generated_completion_sha256"]==pins["acceptance"]
          and proof["rehearsal_sha256"]==pins["rehearsal"],"capability and readiness link mismatch")
    _must(u["schema"]==ux.RECEIPT and u["mode"]=="generated_exercise"
          and u["protocol_sha256"]==pins["ux_protocol"] and u["observations_sha256"]==pins["ux_observations"]
          and u["consent_mode"]==ux.MODES["generated_exercise"]["consent_mode"]
          and u["duration_basis"]==ux.MODES["generated_exercise"]["duration_basis"]
          and not any(u["authorization"].values()),"unexpected UX scope")
    _must(source_policy["schema"]=="quantai-commercial-source-policy-v1","unexpected source policy scope")
    criteria=[]
    expected_keys={"native_recompute","native_inventory","paired_nav","executed_ledger","valuation","stress",
                   "stress_reviewer","kit_source_parity","kit_repeat",*(row[0] for row in readiness.FIXED_GATES)}
    _must({row["criterion"] for row in r["criteria"]}==expected_keys and len(r["criteria"])==len(expected_keys),
          "readiness criteria inventory differs")
    for row in r["criteria"]:
        key=row["criterion"]
        expected_status=("generated_rehearsal_evidenced" if key in ("kit_source_parity","kit_repeat") else
                         "missing_external_evidence" if key in {x[0] for x in readiness.FIXED_GATES} else
                         "engineering_check_pass")
        _must(row["status"]==expected_status,"readiness criterion scope differs")
        # Only fixed native checklist text; no source commitments or raw metrics.
        criteria.append({k:row[k] for k in ("criterion","label","status","separate_evidence_required")})
    repetition=capability._repeat(c["repetitions"])
    footprint=c["logical_retained_bytes"]
    _must(footprint["each_trial_tree"]==footprint["each_extracted_source_tree"]+
          2*footprint["each_native_receipt_set"]+footprint["each_rehearsal_manifest"]
          and footprint["all_trial_trees"]==repetition*footprint["each_trial_tree"],"logical byte accounting differs")
    task={}
    _must(set(u["task_results"])==set(ux.TASKS),"unexpected UX task inventory")
    for name,task_result in u["task_results"].items():
        timing=task_result["paired_conditional_timing"]
        _must(timing["measurement_scope"]=="generated_assigned_not_observed","actual human timing rejected")
        attempted=any(task_result["arms"][arm]["status"]=="descriptive_only" for arm in ux.ARMS)
        task[name]={"synthetic_exercise_scope":"generated_exercise_rows_present" if attempted else "no_exercise_attempts",
                    "actual_human_evidence":"not_established"}
    return {"schema":SCHEMA,"scope":"generated_only_local_share_preview_not_authorized",
            "buyer_readiness":"not_established","technical_acceptance":"supported_arithmetic_pass",
            "readiness_criteria":criteria,
            "capability":{"scope":"generated_exact_repeats_only","repetitions":repetition,
                          "logical_bytes_per_trial_tree":footprint["each_trial_tree"],
                          "logical_bytes_all_trial_trees":footprint["all_trial_trees"],
                          "actual_production_capacity":"not_established","operational_timings":"not_exported"},
            "ux":{"scope":"synthetic_assigned_exercises_only","tasks":task,"actual_human_evidence":"not_established",
                  "participant_metrics":"not_exported"},
            "source_policy":{"status":"conservative_routing_policy_exactly_reverified",
                             "source_rights":"not_established","software_license":"not_granted"},
            "authorization":dict(AUTH),"limitations":LIMITS}


def _html(body):
    out=['<!doctype html><html lang="en"><head><meta charset="utf-8">',
         '<meta name="viewport" content="width=device-width,initial-scale=1">',
         """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">""",
         '<title>QuantAI local buyer preview</title><style>',
         'body{font:16px/1.5 system-ui,sans-serif;color:#193046;background:#eef3f6;margin:0}main{max-width:1000px;margin:auto;padding:20px}',
         'section,header{background:white;border:1px solid #c7d3df;border-radius:10px;padding:16px;margin-bottom:16px}',
         '.warn{background:#fff0d7;padding:12px}table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:8px;border-bottom:1px solid #ccd6df;vertical-align:top}',
         '</style></head><body><main><header><h1>QuantAI local buyer evidence preview</h1>',
         '<p class="warn"><strong>INTERNAL PREVIEW ONLY. No external shipment, sharing or commercial clearance.</strong></p>',
         '<p>Generated technical acceptance passed; actual buyer readiness is not established.</p></header>',
         '<section><h2>Engineering and release evidence</h2><table><thead><tr><th>Criterion</th><th>Status</th><th>Required separate evidence</th></tr></thead><tbody>']
    for row in body["readiness_criteria"]:
        out.append('<tr><th scope="row">'+escape(row["label"])+'</th><td>'+escape(readiness.STATUS[row["status"]])+
                   '</td><td>'+escape(row["separate_evidence_required"])+'</td></tr>')
    cap=body["capability"]
    out.extend(['</tbody></table></section><section><h2>Generated package capability</h2>',
                '<p>Exact independently verified generated trials: '+str(cap["repetitions"])+'</p>',
                '<p>Logical retained bytes per trial tree: '+str(cap["logical_bytes_per_trial_tree"])+
                '; all retained trial trees: '+str(cap["logical_bytes_all_trial_trees"])+'</p>',
                '<p>Not production capacity, allocated disk space, peak memory or measured customer benefit. Operational timings omitted.</p>',
                '</section><section><h2>Generated UX exercise design</h2><ul>'])
    out.extend('<li>'+escape(name.replace("_"," "))+': '+escape(row["synthetic_exercise_scope"].replace("_"," "))+
               '; actual human evidence not established.</li>' for name,row in sorted(body["ux"]["tasks"].items()))
    out.extend(['</ul><p>No individual outcomes, participant counts or assigned durations exported.</p></section>',
                '<section><h2>Rights and production boundary</h2><p>Conservative source policy reverified; source rights, software licensing, external sharing and production authorization remain unresolved.</p><ul>'])
    out.extend('<li>'+escape(x)+'</li>' for x in body["limitations"])
    out.extend(['</ul></section></main></body></html>\n'])
    return ''.join(out).encode("utf-8")


def compose(e: Evidence):
    manifest_path,manifest_raw,revision,pins=_load(e)
    r,c,u,source_policy=_native(e,revision,pins)
    body=_rows(r,c,u,source_policy,revision,pins)
    _must(paths._read_pin(manifest_path,e.manifest_sha256,8192)==manifest_raw,"input preview manifest changed")
    preview={JSON:canonical(body)+b"\n",HTML:_html(body)}
    proof={"schema":"quantai-private-buyer-preview-proof-v1","scope":"local_only_never_ship",
           "input_manifest_sha256":e.manifest_sha256,"evidence_pins":pins,"kit_revision":revision,
           "preview_files":{k:{"bytes":len(v),"sha256":buyer.sha(v)} for k,v in preview.items()},
           "exact_native_source_reverification":True,"external_sharing_cleared":False,"commercial_release_cleared":False}
    raw=canonical({**proof,"content_sha256":buyer.sha(canonical(proof))})+b"\n"
    _must(all(0<len(v)<=MAX_FILE for v in [*preview.values(),raw]),"preview exceeds bound")
    return preview,raw


def _check(directory,preview,proof=None):
    paths._directory(directory)
    expected={PREVIEW} if proof is None else {PREVIEW,PROOF}
    actual=set()
    for p in directory.iterdir():
        _must(p.name in expected and len(actual)<len(expected),"unexpected preview output entry")
        actual.add(p.name)
    _must(actual==expected,"preview inventory incomplete")
    paths._directory(directory/PREVIEW)
    paths._inventory(directory/PREVIEW,set(preview))
    for name,blob in preview.items():
        _must(paths.read_bounded(directory/PREVIEW/name,MAX_FILE)==blob,"preview output mismatch")
    if proof is not None:
        _must(paths.read_bounded(directory/PROOF,MAX_FILE)==proof,"private proof mismatch")


def _result(proof):
    return {"verified":True,"private_proof_sha256":buyer.sha(proof),"external_sharing_cleared":False,
            "external_shipment_cleared":False,"commercial_release_cleared":False}


def create(directory: Path,e: Evidence):
    directory=paths._output_path(directory)
    if directory.exists() or directory.is_symlink():
        raise FileExistsError("fresh preview directory required")
    preview,proof=compose(e)
    directory.mkdir()
    (directory/PREVIEW).mkdir()
    for name,blob in preview.items():
        write_receipt(directory/PREVIEW/name,blob)
    _check(directory,preview)
    write_receipt(directory/PROOF,proof)
    _check(directory,preview,proof)
    return _result(proof)


def verify(directory: Path,expected: str,e: Evidence):
    directory=paths._output_path(directory)
    paths._directory(directory)
    observed=paths._read_pin(directory/PROOF,expected,MAX_FILE)
    preview,proof=compose(e)
    _must(observed==proof,"private proof differs from exact recomposition")
    _check(directory,preview,proof)
    return _result(proof)
