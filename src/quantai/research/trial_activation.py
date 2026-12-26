"""Offline activation routing: old trial evidence cannot clear current optional dependencies."""
from __future__ import annotations

import tempfile
from collections import Counter
from html import escape
from pathlib import Path

from quantai.paper.model import canonical, strict_json
from quantai.research import dependency_advisory_review as advisory
from quantai.research import dependency_candidate_review as python_candidate
from quantai.research import dependency_inventory as inventory
from quantai.research import npm_lock_audit as npm
from quantai.research import private_validation_project as paths
from quantai.research import release_preflight as release
from quantai.research import source_rights_review as rights
from quantai.research import trial_evaluation_summary as trial
from quantai.research.external_strategy_validation import write_receipt

SCHEMA = "quantai-local-trial-activation-input-v1"
REPORT = "quantai-local-trial-activation-v1"
JSON = "activation-summary.json"
HTML = "activation-summary.html"
PROOF = "PRIVATE-activation-proof.json"
MAX_INPUT = 64*1024
MAX_OUTPUT = 128*1024
AUTH = dict.fromkeys(("actual_customer_input", "actual_customer_acceptance", "commercial_release",
                      "security_clearance", "legal_clearance", "upgrade_authorized", "deployment",
                      "external_sharing", "actual_orders"), False)
LIMITS = (
    "This local activation plan is an evidence routing decision, not authorization to execute, distribute, sell or deploy.",
    "Historic trial packet identity is verified, not an authenticated current host, technical execution or new runtime replay.",
    "Advisory captures apply only to the same exact declared package/version within the stated freshness window; no installed, reachability or zero-vulnerability claim.",
    "Candidate package evidence cannot replace current npm lock evidence until the candidate declaration and lock parse exactly equal the committed current source.",
    "An unavailable or untested Python replacement remains unresolved; training-only mitigations and existing baseline tests are not a patch.",
    "The generated fixed standard-library trial differs from optional Python ML and web runtimes, and does not establish authority for actual customer data.",
    "Root license filename/metadata and recorded rights routes are not ownership, applicable license or external legal determination.",
)


def _must(ok,message):
    if not ok:
        raise ValueError(message)


def _path(value, directory=False):
    _must(type(value) is str and 0 < len(value) <= 1024, "bounded local reference")
    p = Path(value)
    _must(p.is_absolute(), "explicit absolute local reference required")
    if directory:
        p=paths._checked_local_path(p,exists=False)
        paths._directory(p)
        return p
    return paths._checked_local_path(p, exists=True)


def _pair(row, name):
    return _path(row[name],directory=name=="report"),paths._pin(row[name+"_sha256"])


def _key(row):
    return row["ecosystem"],row["name"],row["version"]


def parse(raw):
    _must(type(raw) is bytes and 0<len(raw)<=MAX_INPUT,"bounded activation manifest")
    m=paths._fields(paths._checked_json(raw),{"schema","current_revision","as_of_utc","trial","advisory",
                                               "python_candidate","web_candidate"})
    _must(m["schema"]==SCHEMA,"unexpected activation schema")
    inventory.require(type(m["current_revision"]) is str and inventory.REVISION.fullmatch(m["current_revision"]) is not None,"exact current revision")
    advisory._utc(m["as_of_utc"])
    return m


def _historical_advisory(repo,row,as_of):
    if row is None:
        return [],None
    row=paths._fields(row,{"revision","bom","bom_sha256","capture","capture_sha256","detail","detail_sha256",
                           "report","report_sha256","review_as_of_utc"})
    bom, bp = _pair(row,"bom")
    capture,cp = _pair(row,"capture")
    detail,dp = _pair(row,"detail")
    report,rp = _pair(row,"report")
    plan=advisory.source_plan(repo,row["revision"],bom,bp)
    advisory.verify(report,rp,plan,capture,cp,row["review_as_of_utc"],detail,dp,
                    advisory.source_roles(repo,row["revision"]))
    cap=strict_json(paths._read_pin(capture,cp,advisory.MAX_BYTES))
    at=advisory.summarize(plan,cap,as_of)
    fresh=at["mode"]=="live_public_query_observation" and at["freshness"]=="within_declared_window"
    return at["package_results"] if fresh else [],{"revision":row["revision"],"report_sha256":rp,
            "capture_sha256":cp,"fresh":fresh,"captured_complete_queries":at["captured_complete_queries"]}


def _web_candidate(repo,current,row,as_of):
    if row is None:
        return [],None
    row=paths._fields(row,{"project","project_sha256","lock","lock_sha256","metadata","metadata_sha256",
                           "plan","plan_sha256","capture","capture_sha256"})
    project,pp=_pair(row,"project")
    lock,lp=_pair(row,"lock")
    metadata,mp=_pair(row,"metadata")
    plan_path,plan_pin=_pair(row,"plan")
    cap_path,cp=_pair(row,"capture")
    project_raw=paths._read_pin(project,pp,npm.MAX_BYTES)
    lock_raw=paths._read_pin(lock,lp,npm.MAX_BYTES)
    metadata_raw=paths._read_pin(metadata,mp,MAX_INPUT)
    meta=paths._fields(strict_json(metadata_raw),{"source","label","base_revision","lock_sha256","project_sha256",
                                                 "declared_unique_versions","declared_positions","edge_counts"})
    _must(meta["label"]=="candidate" and meta["lock_sha256"]==lp and meta["project_sha256"]==pp,
          "candidate metadata does not bind exact package and lock")
    lock_info=npm.audit_npm_lock(lock_raw,project_raw,revision=meta["base_revision"])
    counts=Counter((x["name"],x["version"]) for x in lock_info["packages"])
    _must(meta["declared_unique_versions"]==len(counts) and meta["declared_positions"]==sum(counts.values())
          and meta["edge_counts"]==lock_info["edge_counts"],"candidate metadata differs from native audit")
    planned={"schema":advisory.PLAN,"revision":meta["base_revision"],"inventory_sha256":mp,
             "queries":[{"ecosystem":"npm","name":n,"version":v,"declared_positions":c}
                        for (n,v),c in sorted(counts.items())]}
    _must(paths._read_pin(plan_path,plan_pin,MAX_OUTPUT)==canonical(planned)+b"\n","candidate query plan mismatch")
    cap=strict_json(paths._read_pin(cap_path,cp,advisory.MAX_BYTES))
    body=advisory.summarize(planned,cap,as_of)
    fresh=body["mode"]=="live_public_query_observation" and body["freshness"]=="within_declared_window"
    # Exact parsed equality permits platform-specific newline normalization only.
    same=(strict_json(npm.git_blob(repo,current,"apps/web/package.json"))==strict_json(project_raw)
          and strict_json(npm.git_blob(repo,current,"apps/web/package-lock.json"))==strict_json(lock_raw))
    evidence={"lock_matches_current_committed":same,"fresh":fresh,
              "capture_sha256":cp,"candidate_lock_sha256":lp,"candidate_project_sha256":pp,
              "captured_match_count":body["captured_advisory_matches_nonunique"],
              "captured_complete_queries":body["captured_complete_queries"],
              "declared_unique_queries":body["declared_unique_query_count"]}
    return body["package_results"] if same and fresh else [],evidence


def _python_candidate(repo,current,row,as_of):
    if row is None:
        return None
    row=paths._fields(row,{"review","review_sha256","capture","capture_sha256",
                           "project","project_sha256","lock","lock_sha256"})
    review,rp=_pair(row,"review")
    capture,cp=_pair(row,"capture")
    project_file,pp=_pair(row,"project")
    lock_file,lp=_pair(row,"lock")
    original=paths._read_pin(review,rp,MAX_INPUT)
    recorded=strict_json(original)
    _must(recorded["capture_sha256"]==cp and recorded["pyproject_sha256"]==pp
          and recorded["requirements_lock_sha256"]==lp,"Python candidate evidence pin mismatch")
    project=paths._read_pin(project_file,pp,65536)
    lock=paths._read_pin(lock_file,lp,512*1024)
    committed_project=npm.git_blob(repo,current,"pyproject.toml")
    committed_lock=npm.git_blob(repo,current,"requirements.lock")
    def normalize(blob):
        return blob.replace(b"\r\n",b"\n")
    # Recorded Windows inputs may have mixed newline conventions; compare
    # only newline-normalized bytes to Git, retain exact receipt input pins.
    if normalize(project)!=normalize(committed_project) or normalize(lock)!=normalize(committed_lock):
        return {"status":"current_python_declarations_changed_candidate_not_reused","review_sha256":rp}
    # Native Python candidate verifier reads working files. Use exact committed blobs in fresh scratch instead.
    with tempfile.TemporaryDirectory(prefix="quantai-activation-python-") as tmp:
        path=Path(tmp)
        write_receipt(path/"pyproject.toml",project)
        write_receipt(path/"requirements.lock",lock)
        expected=python_candidate.review(path,recorded["pyproject_sha256"],recorded["requirements_lock_sha256"],
                                         capture,cp)
    _must(original==canonical(expected)+b"\n","Python candidate review differs from native recomposition")
    capture_times=[advisory._utc(x["observed_utc"].removesuffix("+00:00")+"Z"
                   if x["observed_utc"].endswith("+00:00") else x["observed_utc"])
                   for x in expected["registry_observations"].values()]
    now=advisory._utc(as_of)
    _must(all(t<=now for t in capture_times),"Python candidate evidence from future")
    fresh=all((now-t).total_seconds()<=advisory.MAX_AGE_DAYS*86400 for t in capture_times)
    return {"status":"current_declarations_match_recorded_candidate_review" if fresh else
                     "candidate_review_stale","review_sha256":rp,"fresh":fresh,
            "pillow":expected["pillow"]["status"],"pillow_runtime_tested":expected["pillow"]["candidate_runtime_tested"],
            "lightgbm_vendor_patched_release_established":expected["lightgbm"]["vendor_patched_release_established"]}


def _trial(row):
    if row is None:
        return None
    row=paths._fields(row,{"directory","proof_sha256"})
    packet=trial._saved(_path(row["directory"],directory=True),paths._pin(row["proof_sha256"]))
    return {"archive_sha256":packet["archive_sha256"],"revision":packet["revision"],
            "proof_sha256":row["proof_sha256"],"recorded_technical_verified":True,
            "recorded_installation":packet["summary"]["recorded_installation"]}


def project_coverage(current,old,web):
    """Map only exact queried identities onto the exact current component universe."""
    before={_key(x):x for x in old}
    candidate={_key(x):x for x in web}
    rows=[]
    for q in current["queries"]:
        key=_key(q)
        prior=before.get(key)
        newer=candidate.get(key)
        evidence=newer or prior
        # A later no-match or incomplete query on the *same version* does not
        # erase a prior positive observation without independent resolution.
        if prior is not None and prior["captured_result"]=="matches_returned":
            state="matches_returned"
        else:
            state=evidence["captured_result"] if evidence is not None else "current_identity_unreviewed"
        if state not in ("matches_returned","no_matches_returned"):
            state="current_identity_unreviewed"
        rows.append((key[0],state))
    return {eco:dict(sorted(Counter(state for e,state in rows if e==eco).items())) for eco in ("PyPI","npm")}


def routes(coverage,recorded,web,py,root):
    def optional(eco):
        counters=coverage[eco]
        if counters.get("matches_returned",0):
            return "blocked_declared_advisory_matches"
        if counters.get("current_identity_unreviewed",0) or not counters:
            return "withheld_current_identity_coverage"
        return "eligible_for_separate_local_qa_not_security_clearance"
    web_status=optional("npm")
    py_status=optional("PyPI")
    # Candidate ambiguity never downgrades an actual match to a clean result.
    if recorded is None:
        core="withheld_no_recorded_generated_trial"
    elif recorded["recorded_installation"]!="heuristic_gates_met_not_execution":
        core="withheld_recorded_installation_blockers"
    else:
        core="eligible_for_fresh_local_generated_preflight_only"
    web_next="Validate exact committed lock with complete fresh advisory query and independent UI QA."
    if web is not None and not web["lock_matches_current_committed"]:
        web_next="Candidate capture is not current: reconcile the separately tested lock to committed source and repeat local QA."
    elif web_status=="eligible_for_separate_local_qa_not_security_clearance":
        web_next="Exact current declared query coverage supports separate local QA only; verify installed runtime and do not deploy."
    py_next="Resolve Python candidate availability/testing and re-query exact declared versions; no untrusted model or image imports."
    if py is not None and py.get("status")=="current_declarations_match_recorded_candidate_review":
        if py.get("pillow")=="candidate_not_found_at_official_registry_capture":
            py_next="Pillow fixed candidate was unavailable: recheck official release availability before isolated testing; preserve baseline."
        if py.get("lightgbm_vendor_patched_release_established") is False:
            py_next+=" LightGBM patch unestablished: preserve the narrow training-only boundary and exclude untrusted artifacts."
    return {
        "generated_standard_library":{"status":core,"next":"Use exact archived trial only after fresh install probe; do not pass customer data."},
        "optional_web":{"status":web_status,"next":web_next},
        "optional_python_ml":{"status":py_status,"next":py_next},
        "private_customer_input":{"status":"withheld_data_permission_and_scope","next":"Obtain separately verified customer/data rights, consent, intended processing scope and compatible dependency review; generated launcher is not customer intake."},
        "external_release":{"status":"withheld_owner_legal_and_security_review","next":"Resolve current root rights and independent legal review, full intended release dependency/security scope; no deployment or shipment."},
    }


def compose(repo, manifest, manifest_pin):
    raw=paths._read_pin(manifest,manifest_pin,MAX_INPUT)
    m=parse(raw)
    rev=m["current_revision"]
    current=inventory.build_inventory(repo,rev)
    current_plan=advisory.plan_from_bom(current,rev,paths._sha(inventory.encode(current)))
    tree=release.inspect_tree(repo,rev)
    root=rights._root(repo,rev,tree)
    old,observation=_historical_advisory(repo,m["advisory"],m["as_of_utc"])
    web_rows,web=_web_candidate(repo,rev,m["web_candidate"],m["as_of_utc"])
    py=_python_candidate(repo,rev,m["python_candidate"],m["as_of_utc"])
    recorded=_trial(m["trial"])
    coverage=project_coverage(current_plan,old,web_rows)
    body={"schema":REPORT,"as_of_utc":m["as_of_utc"],"current_declared_version_coverage":coverage,
          "old_advisory_fresh":None if observation is None else observation["fresh"],
          "candidate_web_scope":None if web is None else {k:web[k] for k in
              ("lock_matches_current_committed","fresh","captured_match_count","captured_complete_queries","declared_unique_queries")},
          "python_candidate_scope":None if py is None else {k:v for k,v in py.items() if k!="review_sha256"},
          "recorded_trial_scope":None if recorded is None else {"same_current_revision":recorded["revision"]==rev,
              "recorded_technical_verified":recorded["recorded_technical_verified"],
              "recorded_installation":recorded["recorded_installation"],"current_host_verified":False},
          "root_license_filename_status":root["root_license_filename_status"],
          "activation_routes":routes(coverage,recorded,web,py,root),
          "authorization":dict(AUTH),"limitations":list(LIMITS)}
    public={JSON:canonical(body)+b"\n",HTML:render(body)}
    proof={"schema":"quantai-private-activation-proof-v1","current_revision":rev,"manifest_sha256":manifest_pin,
           "current_inventory_sha256":current_plan["inventory_sha256"],"historical_advisory":observation,
           "web_candidate":web,"python_candidate":py,"recorded_trial":recorded,
           "files":{k:paths._sha(v) for k,v in public.items()},"authorization":dict(AUTH)}
    _must(paths._read_pin(manifest,manifest_pin,MAX_INPUT)==raw,"activation manifest changed")
    return {**public,PROOF:canonical(proof)+b"\n"}


def render(body):
    items=['<!doctype html><html lang="en"><meta charset="utf-8"><title>Local trial activation</title>',
           '<style>body{font:1rem system-ui;max-width:55rem;margin:2rem auto;color:#182f44;padding:1rem}'
           'section{border-bottom:1px solid #ccc;padding:.6rem}</style><h1>Local trial activation routes</h1>',
           '<p>No execution, product release or external shipment authorized.</p>',
           '<h2>Current exact declared version review coverage</h2><p>'
           +escape(canonical(body["current_declared_version_coverage"]).decode())+'</p>']
    for name,row in body["activation_routes"].items():
        items.append('<section><h3>'+escape(name.replace("_"," "))+'</h3><p>'
                     +escape(row["status"].replace("_"," "))+'</p><p>'+escape(row["next"])+'</p></section>')
    items.extend(["<h2>Boundaries</h2><ul>",*("<li>"+escape(x)+"</li>" for x in LIMITS),"</ul></html>\n"])
    return "".join(items).encode()


def _check(directory,files):
    paths._directory(directory)
    paths._inventory(directory,set(files))
    for name,raw in files.items():
        _must(paths.read_bounded(directory/name,MAX_OUTPUT)==raw,"activation readback mismatch")


def _result(files):
    return {"verified":True,"summary_sha256":paths._sha(files[JSON]),
            "private_proof_sha256":paths._sha(files[PROOF]),"commercial_release_cleared":False}


def create(directory,*args):
    directory=paths._output_path(directory)
    _must(not directory.exists() and not directory.is_symlink(),"fresh activation output required")
    files=compose(*args)
    directory.mkdir()
    for name in (JSON,HTML,PROOF):
        write_receipt(directory/name,files[name])
    _check(directory,files)
    return _result(files)


def verify(directory,expected,*args):
    directory=paths._output_path(directory)
    paths._directory(directory)
    raw=paths._read_pin(directory/PROOF,expected,MAX_OUTPUT)
    files=compose(*args)
    _must(raw==files[PROOF],"activation proof differs from exact recomposition")
    _check(directory,files)
    return _result(files)
