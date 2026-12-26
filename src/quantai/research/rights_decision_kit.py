"""Local rights-remediation decision packet, not legal clearance or a license."""
from __future__ import annotations

import re
from html import escape

from quantai.paper.model import canonical
from quantai.research import private_validation_project as paths
from quantai.research import source_rights_review as rights
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.release_preflight import inspect_tree

SCHEMA = "quantai-rights-decision-checklist-v1"
REPORT = "quantai-rights-decision-summary-v1"
JSON = "rights-decision-summary.json"
HTML = "rights-decision-summary.html"
PROOF = "PRIVATE-decision-proof.json"
MAX_BYTES = 64 * 1024
PLANS = ("undecided", "permissive_if_authorized", "service_if_authorized", "transfer_if_authorized", "defer")
MODES = ("generated_example", "owner_declared_review")
STATES = ("unknown", "unresolved", "owner_declaration", "external_review_declared")
GATES = {
    "title": "Establish contribution provenance, title and agreements",
    "root_license": "Resolve applicable root grant, notices and metadata consistency",
    "dependency_obligations": "Review exact shipped artifact and transitive obligations",
    "third_party_materials": "Review nondependency texts, images, code, model weights and AI-generated inputs",
    "data_and_derived_rights": "Resolve raw, transformed, trained and redistributed data rights by intended use",
    "customer_data": "Establish source authorization, permitted processing and retention or documented exclusion",
    "distribution_scope": "Freeze exact intended artifact or service boundary and excluded materials",
    "owner_decision": "Obtain explicit owner authorization for the proposed transaction or distribution",
    "external_legal_review": "Obtain separate qualified legal review of intended scope and unresolved conflicts",
}
AUTH = dict.fromkeys(("license_granted", "title_verified", "legal_clearance", "commercial_release", "external_sharing",
                      "actual_transaction", "customer_data_permission"), False)
LIMITS = (
    "Exact Git root file presence and declared metadata labels are independently recomputed; a filename, label or commit history is not an applicable copyright grant.",
    "Checklist entries and supporting-document digest commitments are declarations only, not evidence contents, authenticity, legal conclusions or independently verified authorizations.",
    "No private document is opened, copied, linked or disclosed. The local private proof binds checklist bytes, revision and summary bytes; it does not bind legal conclusions.",
    "A generated example is never real authorization. Even all affirmative declarations cannot establish release approval.",
    "No license, notice, repository visibility, agreement, transaction or external communication is changed by this tool.",
)


def _must(ok, message):
    if not ok:
        raise ValueError(message)


def parse(raw, revision):
    _must(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES, "bounded checklist required")
    _must(type(revision) is str and re.fullmatch(r"[0-9a-f]{40}", revision) is not None, "exact revision required")
    body = paths._fields(paths._checked_json(raw), {"schema", "mode", "revision", "proposed_path", "gates"})
    _must(body["schema"] == SCHEMA and body["revision"] == revision
          and type(body["mode"]) is str and body["mode"] in MODES
          and type(body["proposed_path"]) is str and body["proposed_path"] in PLANS, "checklist scope mismatch")
    gates = paths._fields(body["gates"], set(GATES))
    for name, entry in gates.items():
        row = paths._fields(entry, {"state", "private_evidence_sha256"})
        state = row["state"]
        _must(type(state) is str and state in STATES, "unsupported declaration")
        affirmative = state in ("owner_declaration", "external_review_declared")
        if affirmative:
            paths._pin(row["private_evidence_sha256"])
        else:
            _must(row["private_evidence_sha256"] is None, "unresolved declaration cannot claim evidence pointer")
        if name == "owner_decision":
            _must(state != "external_review_declared", "legal reviewer is not owner authorization")
        if name == "external_legal_review":
            _must(state != "owner_declaration", "owner is not independent legal review")
        if body["proposed_path"] in ("undecided", "defer") and name in ("owner_decision", "external_legal_review"):
            _must(not affirmative, "no affirmative decision on unspecified or deferred scope")
    return body


def summarize(body, root):
    states = {k: v["state"] for k, v in body["gates"].items()}
    absent = root["root_license_filename_status"] == "missing_root_license_file"
    route = {}
    for k, state in states.items():
        if k == "root_license" and absent:
            status = "missing_root_file_requires_resolution"
        elif state in ("unknown", "unresolved"):
            status = "evidence_missing_or_issue_unresolved"
        elif body["mode"] == "generated_example":
            status = "generated_assertion_only"
        else:
            status = "declaration_pending_external_verification"
        route[k] = {"required_action": GATES[k], "reported_state": state, "decision_status": status}
    return {
        "schema": REPORT, "mode": body["mode"], "proposed_path": body["proposed_path"],
        "independently_recomputed_git_facts": {
            "root_license_filename_status": root["root_license_filename_status"],
            "root_notice_file_count": len(root["root_notice_files"]),
            "python_project_license_declaration": root["python_project_license_declaration"],
            "python_recognized_license_labels": root["python_project_label"]["recognized_labels"],
            "npm_private_flag_declared": root["npm_private_flag_declared"],
        },
        "review_routes": route, "decision": "withheld_pending_independent_rights_and_owner_review",
        "authorization": dict(AUTH), "limitations": list(LIMITS),
    }


def html(body):
    items = ['<!doctype html><html lang="en"><meta charset="utf-8"><title>Rights decision packet</title>',
             '<style>body{font:1rem system-ui;color:#172737;max-width:54rem;margin:2rem auto;padding:1rem}'
             'h1{color:#17495e}li{margin:.5rem 0}section{border-bottom:1px solid #ccc;padding:1rem 0}</style>',
             '<h1>Rights decision packet</h1><p>No commercial release or legal clearance.</p>',
             '<p>Mode: '+escape(body["mode"].replace("_", " "))+'</p>',
             '<p>Proposed path: '+escape(body["proposed_path"].replace("_", " "))+'</p>',
             '<h2>Independent Git observations (not legal conclusions)</h2><ul>']
    items.extend('<li>'+escape(k.replace("_", " "))+': '+escape(str(v))+'</li>'
                 for k, v in body["independently_recomputed_git_facts"].items())
    items.append("</ul><h2>Required decisions</h2>")
    for row in body["review_routes"].values():
        items.append('<section><h3>'+escape(row["required_action"])+'</h3><p>'
                     +escape(row["decision_status"].replace("_", " "))+'</p></section>')
    items.extend(["<h2>Limitations</h2><ul>", *("<li>"+escape(x)+"</li>" for x in LIMITS), "</ul></html>\n"])
    return "".join(items).encode("utf-8")


def compose(repo, revision, source, pin):
    source = paths._manifest_path(source)
    raw = paths._read_pin(source, pin, MAX_BYTES)
    body = parse(raw, revision)
    tree = inspect_tree(repo, revision)
    root = rights._root(repo, revision, tree)
    report = summarize(body, root)
    files = {JSON: canonical(report)+b"\n", HTML: html(report)}
    _must(inspect_tree(repo, revision) == tree and paths._read_pin(source, pin, MAX_BYTES) == raw,
          "source inputs changed")
    proof = {"schema": "quantai-private-rights-decision-proof-v1", "revision": revision,
             "checklist_sha256": pin, "tree_sha256": paths._sha(canonical(tree)),
             "files": {name: paths._sha(blob) for name, blob in files.items()},
             "authorization": dict(AUTH)}
    files[PROOF] = canonical(proof)+b"\n"
    return files


def _check(directory, files):
    paths._directory(directory)
    paths._inventory(directory, set(files))
    for name, blob in files.items():
        _must(paths.read_bounded(directory/name, MAX_BYTES) == blob, "exact readback mismatch")


def _result(files):
    return {"verified": True, "private_proof_sha256": paths._sha(files[PROOF]),
            "summary_sha256": paths._sha(files[JSON]), "html_sha256": paths._sha(files[HTML]),
            "commercial_release_cleared": False, "legal_clearance": False}


def create(directory, repo, revision, source, pin):
    directory = paths._output_path(directory)
    _must(not directory.exists() and not directory.is_symlink(), "fresh output required")
    files = compose(repo, revision, source, pin)
    directory.mkdir()
    for name in (JSON, HTML):
        write_receipt(directory/name, files[name])
    _check(directory, {k: v for k, v in files.items() if k != PROOF})
    write_receipt(directory/PROOF, files[PROOF])
    _check(directory, files)
    return _result(files)


def verify(directory, expected, repo, revision, source, pin):
    directory = paths._output_path(directory)
    paths._directory(directory)
    observed = paths._read_pin(directory/PROOF, expected, MAX_BYTES)
    files = compose(repo, revision, source, pin)
    _must(observed == files[PROOF], "proof differs from exact recomposition")
    _check(directory, files)
    return _result(files)
