"""Targeted no-install local remediation review for drift and historical advisory evidence."""
from __future__ import annotations

import importlib.metadata as metadata
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path

from packaging.markers import default_environment
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from quantai.paper.model import canonical, strict_json
from quantai.research import current_return_trial_bundle as bundle
from quantai.research import dependency_advisory_review as advisory
from quantai.research import dependency_audit as dep
from quantai.research import dependency_candidate_review as candidate
from quantai.research import npm_lock_audit as npm
from quantai.research import private_validation_project as paths
from quantai.research import product_scope_readiness as scope
from quantai.research.external_strategy_validation import write_receipt

TARGETS=("fastapi","torch","lightgbm","pillow")
JSON="remediation-decisions.json"
GUIDE="remediation-actions.md"
CAP=128*1024
AUTH=dict.fromkeys(("lock_change_authorized","installation_authorized","upgrade_authorized","security_clearance",
                    "production_approval","commercial_release","external_sharing","actual_customer_evidence"),False)


@dataclass(frozen=True)
class Historical:
    scope_file:Path
    scope_pin:str
    bom:Path
    bom_pin:str
    capture:Path
    capture_pin:str
    details:Path
    details_pin:str
    report_dir:Path
    report_pin:str
    candidate_capture:Path
    candidate_capture_pin:str


def must(ok,message):
    if not ok:
        raise ValueError(message)


def metadata_targets(repo,revision):
    project=npm.git_blob(repo,revision,"pyproject.toml")
    lock=npm.git_blob(repo,revision,"requirements.lock")
    declared={canonicalize_name(Requirement(x).name):Requirement(x)
              for x in tomllib.loads(project.decode())["project"]["dependencies"]}
    pins,_=dep.parse_exact_lock(lock.decode("utf-8-sig"),default_environment())
    rows={}
    for name in TARGETS:
        must(name in pins,"target absent from active exact lock; review scope")
        expected=next(iter(pins[name].specifier)).version
        try:
            installed=metadata.version(name)
        except metadata.PackageNotFoundError:
            installed=None
        rows[name]={"locked_version":expected,"installed_metadata_version":installed,
                    "lock_status":dep.compare_pin(pins[name],installed),
                    "declared_role":"direct_runtime" if name in declared else "transitive_lock_only",
                    "project_range_met":(installed is not None and declared[name].specifier.contains(installed,prereleases=True))
                    if name in declared else None}
    return rows,project,lock


def api_source_digest(repo,revision):
    # Reconstruct exactly the committed files previously used by the generated API factory probe.
    files={n:v for n,v in bundle.sources(repo,revision).items() if n.startswith("src/")}
    for n in (*scope.API_FILES,*("tests/fixtures/"+x for x in scope.FIXTURE_NAMES)):
        files[n]=npm.git_blob(repo,revision,n)
    return paths._sha(canonical({n:paths._sha(v) for n,v in sorted(files.items())})),len(files)


def prior_scope(repo,revision,h,current_rows,project,lock):
    raw=paths._read_pin(h.scope_file,h.scope_pin,scope.CAP)
    doc=strict_json(raw)
    must(doc["schema"]=="quantai-private-product-feature-readiness-v1" and not any(doc["authorization"].values())
         and doc["archived_core_is_current_full_stack"] is False,"prior generated scope receipt mismatch")
    old_rev=doc["current_source_revision"]
    old_project=npm.git_blob(repo,old_rev,"pyproject.toml")
    old_lock=npm.git_blob(repo,old_rev,"requirements.lock")
    must(doc["committed_python"]=={"project_sha256":paths._sha(old_project),"lock_sha256":paths._sha(old_lock)},
         "historical scope source declaration mismatch")
    old_source,count=api_source_digest(repo,old_rev)
    must(doc["generated_api_exact_source_probe"]["exact_source_inventory_sha256"]==old_source
         and doc["generated_api_exact_source_probe"]["source_files_and_generated_fixtures"]==count,
         "historical API source inventory mismatch")
    now_source,now_count=api_source_digest(repo,revision)
    matching={}
    for n in ("fastapi","torch","lightgbm"):
        old=doc["direct_package_metadata"][n]
        row=current_rows[n]
        matching[n]=(old["declared_exact"]==row["locked_version"] and
                     old["installed_metadata_version"]==row["installed_metadata_version"])
    return {"historical_source_revision":old_rev,"historical_scope_bytes_pinned":True,
            "historical_observation_reexecuted":False,"historical_declarations_recomputed":True,
            "project_and_lock_bytes_unchanged":old_project==project and old_lock==lock,
            "historical_api_source_inventory_recomputed":True,"current_api_source_inventory_matches":old_source==now_source,
            "current_api_source_file_count":now_count,"metadata_exact_identity_matches_historical_scope":matching,
            "historical_generated_api_probe_pass":doc["feature_lanes"]["generated_api_factory"]["probe_status"]=="fixed_generated_probe_pass",
            "historical_torch_graph_lane_not_probed":doc["feature_lanes"]["unprobed_ml_graph_rendering"]["probe_status"]=="not_probed",
            "current_api_runtime_reexecuted":False,"current_torch_runtime_reexecuted":False,
            "full_feature_readiness_verified":False}


def advisory_rows(repo,h):
    original=strict_json(paths._read_pin(h.report_dir/advisory.JSON,h.report_pin,advisory.MAX_BYTES))
    rev=original["revision"]
    plan=advisory.source_plan(repo,rev,h.bom,h.bom_pin)
    result=advisory.verify(h.report_dir,h.report_pin,plan,h.capture,h.capture_pin,original["review_as_of_utc"],
                           h.details,h.details_pin,advisory.source_roles(repo,rev))
    must(result["verified"],"historical advisory receipt verification required")
    captured=strict_json(paths._read_pin(h.capture,h.capture_pin,advisory.MAX_BYTES))
    summary=advisory.summarize(plan,captured,original["review_as_of_utc"])
    must(summary["mode"]=="live_public_query_observation" and not any(summary["authorization"].values()),
         "historical public capture required, never generated capture")
    return {(x["ecosystem"],x["name"],x["version"]):x for x in summary["package_results"]},{
        "historical_capture_completed_utc":summary["capture_completed_utc"],
        "historical_review_as_of_utc":summary["review_as_of_utc"],
        "historical_declared_revision":rev,"historical_receipt_recomputed":True,
        "network_refresh_attempted":False,"current_security_status_verified":False}


def exact_advisory(rows,name,version):
    if version is None:
        return {"status":"no_installed_version_declared","captured_match_count":None,"historical_version_identity":None}
    row=rows.get(("PyPI",name,version))
    if row is None:
        return {"status":"exact_version_not_in_historical_declared_queries","captured_match_count":None,
                "historical_version_identity":None}
    state=row["captured_result"]
    status={"matches_returned":"historical_matches_returned","no_matches_returned":"historical_no_matches_returned"}.get(
        state,"historical_response_withheld_or_unknown")
    count=len(row["advisories"]) if state in ("matches_returned","no_matches_returned") else None
    return {"status":status,"captured_match_count":count,"historical_version_identity":version}


def registry_candidate(h,project,lock):
    # Read only prior official-response bytes. Re-materialize exact current declaration
    # blobs privately; a changed lock/role may refuse the old reviewed candidate scope.
    with tempfile.TemporaryDirectory(prefix="quantai-remediation-declarations-") as tmp:
        root=Path(tmp)
        write_receipt(root/"pyproject.toml",project)
        write_receipt(root/"requirements.lock",lock)
        try:
            result=candidate.review(root,paths._sha(project),paths._sha(lock),h.candidate_capture,h.candidate_capture_pin)
        except (ValueError,OSError,KeyError):
            return {"status":"historical_candidate_scope_unverified","downloaded":False,"installed":False}
    return {"status":"historical_registry_capture_recomputed_for_current_declared_scope",
            "pillow_candidate_status_at_capture":result["pillow"]["status"],
            "pillow_vendor_candidate":result["pillow"]["vendor_candidate"],
            "pillow_candidate_runtime_tested":False,
            "lightgbm_vendor_patch_established":result["lightgbm"]["vendor_patched_release_established"],
            "downloaded":False,"installed":False,"current_registry_availability_verified":False}


def route(name,row,prior,locked,installed,registry):
    drift=row["lock_status"]!="exact"
    has_historical_match=any(x["status"]=="historical_matches_returned" for x in (locked,installed))
    if name=="fastapi":
        plan="Preserve current environment and lock. Validate the exact locked FastAPI candidate in a separately authorized isolated runtime with pinned schema, generated response parity, middleware/error and transport regressions. Do not refresh the lock merely to match the installed version."
        impact="Archived standard-library trial unaffected; optional generated API smoke is historical only, not full server/candidate proof."
    elif name=="torch":
        plan="Keep CPU local environment unchanged. Decide the intended CPU/GPU wheel variant, confirm exact compatible candidate and artifact hashes, then separately test CPU/graph and GPU only if explicitly required and supported."
        impact="Torch/graph/GPU optional research not verified; no model weights or GPU work needed for the narrow generated trial."
    elif name=="lightgbm":
        plan="Do not import untrusted model artifacts or claim a patch. Recheck vendor fixed-release status and exact affected version under separate authorization; candidate testing follows only once a supported fix and compatible local artifact are established."
        impact="Historical advisory match is version evidence, not proof of reachability or exploitation; optional LightGBM remains separately withheld."
    else:
        plan="Retain baseline package and do not load untrusted image/font artifacts. Confirm current vendor-designated Pillow fix and compatible wheel availability before a separately authorized isolated regression review."
        impact="Pillow is a transitive visualization dependency; no image/font runtime probe or historical advisory clearance is established."
    return {"runtime_drift_requires_resolution":drift,"historical_advisory_match_requires_review":has_historical_match,
            "historical_installed_coverage_missing":installed["captured_match_count"] is None,
            "current_advisory_review_required":True,
            "installed_version_security_currently_established":False,"lock_version_security_currently_established":False,
            "impact":impact,"required_next_action":plan,"automatic_pin_refresh":False,"candidate_install_ready":False}


def compose(repo,revision,h):
    rows,project,lock=metadata_targets(repo,revision)
    prior=prior_scope(repo,revision,h,rows,project,lock)
    captured,advisory_meta=advisory_rows(repo,h)
    registry=registry_candidate(h,project,lock)
    result={}
    for name,row in rows.items():
        locked=exact_advisory(captured,name,row["locked_version"])
        installed=exact_advisory(captured,name,row["installed_metadata_version"])
        result[name]={**row,"locked_historical_advisory":locked,"installed_historical_advisory":installed,
                      "remediation":route(name,row,prior,locked,installed,registry)}
    return {"schema":"quantai-private-runtime-remediation-review-v1","current_source_revision":revision,
            "current_project_sha256":paths._sha(project),"current_lock_sha256":paths._sha(lock),
            "historical_scope_integrity":prior,"historical_advisory_capture":advisory_meta,
            "historical_registry_candidate":registry,"targets":result,"authorization":dict(AUTH),
            "decision":"retain_existing_environment_and_lock_until_separate_candidate_and_security_review",
            "limits":"Historical exact-version matches and no-matches are not current security or exploitability claims. Installed metadata is not wheel authenticity, ABI or full dependency graph verification; no package imported, changed, fetched or tested here."}


def actions(doc):
    out=["# Private no-install remediation decision\n\n",
         "Keep the existing environment and lock unchanged. Targeted source and metadata checks are not security clearance.\n\n"]
    for n,row in doc["targets"].items():
        out.extend([f'## {n}\n- Locked: {row["locked_version"]}; installed metadata: {row["installed_metadata_version"]}; {row["lock_status"]}.\n',
                    f'- Historical locked-version advisory: {row["locked_historical_advisory"]["status"]}.\n',
                    f'- Historical installed-version advisory: {row["installed_historical_advisory"]["status"]}.\n',
                    f'- Impact: {row["remediation"]["impact"]}\n',
                    f'- Next gate: {row["remediation"]["required_next_action"]}\n\n'])
    out.append("No present-time advisory refresh, install, lock edit, customer or production clearance was attempted.\n")
    return "".join(out).encode()


def create(repo,revision,h,output):
    output=paths._output_path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError("fresh remediation review required")
    doc=compose(repo,revision,h)
    files={JSON:canonical(doc)+b"\n",GUIDE:actions(doc)}
    output.mkdir()
    write_receipt(output/GUIDE,files[GUIDE])
    write_receipt(output/JSON,files[JSON])
    paths._readback(output,files)
    return {"remediation_sha256":paths._sha(files[JSON]),"installation_authorized":False,"security_clearance":False}


def verify(repo,revision,h,output,expected):
    output=paths._output_path(output)
    raw=paths._read_pin(output/JSON,expected,CAP)
    doc=compose(repo,revision,h)
    files={JSON:canonical(doc)+b"\n",GUIDE:actions(doc)}
    must(raw==files[JSON],"current remediation evidence changed; create a separate review")
    paths._readback(output,files)
    return {"remediation_sha256":expected,"verified":True,"installation_authorized":False,"security_clearance":False}
