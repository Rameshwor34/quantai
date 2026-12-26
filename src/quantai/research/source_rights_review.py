"""Offline source-rights routing over exact committed locks and local license metadata.

Labels are evidence to review, never license grants, obligations determinations,
legal advice, artifact authenticity or release approval.
"""
from __future__ import annotations

import importlib.metadata
import re
import tomllib
from collections import Counter
from html import escape
from pathlib import Path

from packaging.version import InvalidVersion, Version

from quantai.paper.model import canonical, strict_json
from quantai.research import commercial_sources as policy
from quantai.research import dependency_inventory as inventory
from quantai.research import private_validation_project as paths
from quantai.research import release_preflight as release
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.npm_lock_audit import git_blob

SCHEMA = "quantai-source-rights-routing-v1"
PROOF = "PRIVATE-review-proof.json"
DETAIL = "PRIVATE-dependency-details.json"
SUMMARY = "rights-preview.json"
HTML = "rights-preview.html"
MAX_FILE = 2 * 1024 * 1024
ROOT_LICENSE = re.compile(r"(?:LICENSE|LICENCE|COPYING)(?:[.-][A-Za-z0-9_-]+){0,3}\Z", re.I)
ROOT_NOTICE = re.compile(r"(?:NOTICE|COPYRIGHT)(?:[.-][A-Za-z0-9_-]+){0,3}\Z", re.I)
AUTH = dict.fromkeys(("commercial_release","external_sharing","source_rights_verified","software_license_granted",
                      "third_party_license_clearance","security_clearance","legal_advice","actual_orders"),False)
CLASSES = {
    "permissive_label_only": "MIT BSD-2-Clause BSD-3-Clause Apache-2.0 ISC 0BSD Zlib BSL-1.0 PSF-2.0 Python-2.0 MIT-0 MIT-CMU BlueOak-1.0.0",
    "weak_copyleft_label_only": "MPL-2.0 LGPL-2.0-only LGPL-2.0-or-later LGPL-2.1-only LGPL-2.1-or-later LGPL-3.0-only LGPL-3.0-or-later LGPL-2.0 LGPL-2.0+ LGPL-2.1 LGPL-2.1+ LGPL-3.0 LGPL-3.0+ EPL-1.0 EPL-2.0 CDDL-1.0 CDDL-1.1",
    "strong_copyleft_label_only": "GPL-1.0-only GPL-1.0-or-later GPL-2.0-only GPL-2.0-or-later GPL-3.0-only GPL-3.0-or-later GPL-1.0 GPL-1.0+ GPL-2.0 GPL-2.0+ GPL-3.0 GPL-3.0+",
    "network_copyleft_label_only": "AGPL-1.0-only AGPL-1.0-or-later AGPL-3.0-only AGPL-3.0-or-later AGPL-1.0 AGPL-1.0+ AGPL-3.0 AGPL-3.0+",
    "public_domain_or_dedication_label_review": "CC0-1.0 Unlicense",
    "attribution_content_license_review": "CC-BY-3.0 CC-BY-4.0 CC-BY-SA-3.0 CC-BY-SA-4.0",
    "noncommercial_label_review": "CC-BY-NC-3.0 CC-BY-NC-4.0 CC-BY-NC-SA-4.0 CC-BY-NC-ND-4.0",
    "proprietary_or_restricted_label_review": "LicenseRef-Proprietary LicenseRef-Commercial Proprietary Commercial",
    "explicit_no_license_label_review": "UNLICENSED",
}
LABELS={token:kind for kind,tokens in CLASSES.items() for token in tokens.split()}
ALIASES={
    "apache 2.0":"Apache-2.0","apache software license":"Apache-2.0",
    "mit license":"MIT","all rights reserved":"Proprietary","python software foundation license":"PSF-2.0",
    "mozilla public license 2.0 (mpl 2.0)":"MPL-2.0",
    "bsd license":"BSD-family-unspecified","bsd":"BSD-family-unspecified",
    "gplv3":"GPL-family-unspecified","gpl":"GPL-family-unspecified",
    "lgpl":"LGPL-family-unspecified","agpl":"AGPL-family-unspecified",
    "proprietary":"Proprietary","commercial":"Commercial","unlicensed":"UNLICENSED",
    "gnu general public license (gpl)":"GPL-family-unspecified",
    "gnu general public license v3 (gplv3)":"GPL-family-unspecified",
    "gnu general public license v2 (gplv2)":"GPL-family-unspecified",
    "gnu lesser general public license (lgpl)":"LGPL-family-unspecified",
    "gnu lesser general public license v3 (lgplv3)":"LGPL-family-unspecified",
    "gnu affero general public license v3":"AGPL-family-unspecified",
}
FAMILIES={"BSD-family-unspecified":"family_unspecified_review","GPL-family-unspecified":"strong_copyleft_label_only",
          "LGPL-family-unspecified":"weak_copyleft_label_only","AGPL-family-unspecified":"network_copyleft_label_only"}
EXCEPTIONS={"LLVM-exception","Classpath-exception-2.0"}
LIMITS=[
    "Exact committed tree and declared lock inventory only; installed Python metadata is read solely for declared dependency names.",
    "Python installed labels are used only when installed version equals the declared pin; missing or mismatched versions remain unresolved.",
    "npm license fields are lock metadata only, not inspected installed package or tarball license text.",
    "Recognized labels and flags are exact conservative review routing, not a legal interpretation; compound/unknown labels require separate review.",
    "No raw arbitrary license text, author or contact metadata, installed paths, host identity, credentials or environment inventory exported.",
    "Root license filename presence, project metadata label, copyright ownership and applicable grant are distinct; none proves commercial clearance.",
    "Committed conservative source policy is verified independently; data permissions, distribution and deployment require separate review.",
    "No external package downloads, dependency install, vulnerability scan, legal advice, or authorization to publish or sell.",
]


def _must(condition,message):
    if not condition:
        raise ValueError(message)


def _token(value):
    if value in LABELS:
        return value
    return ALIASES.get(value.casefold())


def _evidence(raw):
    """Never copy unrecognized raw strings into an artifact."""
    if raw is None or (type(raw) is str and raw.strip().casefold() in ("","none","unknown","unreported","n/a")):
        return {"state":"missing_label","recognized_labels":[],"flags":[]}
    if type(raw) is not str or len(raw)>256 or any(ord(c)<32 for c in raw):
        return {"state":"unstructured_label_review","recognized_labels":[],"flags":[]}
    value=raw.strip()
    tok=_token(value)
    if tok:
        flag=LABELS[tok] if tok in LABELS else FAMILIES[tok]
        return {"state":"recognized_label","recognized_labels":[tok],"flags":[flag]}
    # Token recognition only: no interpretation of AND/OR/WITH, exceptions or precedence.
    if re.fullmatch(r"[A-Za-z0-9.() +_-]+",value) and re.search(r"\b(?:AND|OR|WITH)\b",value):
        atoms=[x for x in re.split(r"[() ]+",value) if x and x not in ("AND","OR","WITH")]
        known=sorted({x for x in atoms if x in LABELS})
        flags=sorted({LABELS[x] for x in known})
        unknown=any(x not in LABELS and x not in EXCEPTIONS for x in atoms)
        return {"state":"compound_or_exception_review" if not unknown else "compound_unknown_atom_review",
                "recognized_labels":known,"flags":flags}
    return {"state":"unrecognized_label_review","recognized_labels":[],"flags":[]}


def _classifier(raw):
    prefix="License :: OSI Approved :: "
    if type(raw) is str and raw.startswith(prefix):
        return _evidence(raw[len(prefix):])
    if raw == "License :: Other/Proprietary License":
        return _evidence("Proprietary")
    return {"state":"unrecognized_classifier_review","recognized_labels":[],"flags":[]}


def _summarize_evidence(evidence):
    flags=sorted({flag for row in evidence for flag in row["flags"]})
    labels=sorted({label for row in evidence for label in row["recognized_labels"]})
    states={row["state"] for row in evidence}
    if not flags:
        state="missing_license_metadata" if states<= {"missing_label"} else "unrecognized_or_unstructured_metadata_review"
    elif states & {"compound_or_exception_review","compound_unknown_atom_review"}:
        state="compound_or_exception_review"
    elif len(flags)>1 or len(labels)>1:
        state="multiple_label_metadata_review"
    elif states-{"recognized_label","missing_label"}:
        state="mixed_recognized_unresolved_metadata_review"
    else:
        state=flags[0]
    return state,flags,labels


def _metadata(dist):
    m=dist.metadata
    results=[]
    for key in ("License-Expression","License"):
        values=m.get_all(key) or []
        if len(values)>8:
            results.append({"field":key,"state":"unstructured_label_review","recognized_labels":[],"flags":[]})
        else:
            results.extend({"field":key,**_evidence(v)} for v in values)
    classifiers=[v for v in (m.get_all("Classifier") or []) if isinstance(v,str) and v.startswith("License ::")]
    if len(classifiers)>32:
        results.append({"field":"Classifier","state":"unstructured_label_review","recognized_labels":[],"flags":[]})
    else:
        results.extend({"field":"Classifier",**_classifier(v)} for v in classifiers)
    return sorted(results,key=canonical)


def _dependency_rows(bom,get_distribution=importlib.metadata.distribution):
    rows=[]
    for comp in bom["components"]:
        ref=comp["bom-ref"]
        if ref.startswith("quantai:pypi:"):
            name,version=comp["name"],comp["version"]
            actual=None
            evidence=[]
            try:
                dist=get_distribution(name)
            except importlib.metadata.PackageNotFoundError:
                status="installed_distribution_missing"
            else:
                try:
                    actual=str(Version(dist.version))
                    pinned=Version(version)
                except (InvalidVersion,TypeError):
                    status="installed_version_unrecognized"
                else:
                    if Version(actual)==pinned:
                        status="installed_exact_version_metadata"
                        evidence=_metadata(dist)
                    elif Version(actual).base_version==pinned.base_version:
                        status="installed_nonexact_build_metadata_not_used"
                    else:
                        status="installed_version_mismatch_metadata_not_used"
            ecosystem="python"
        elif ref.startswith("quantai:npm:"):
            name=comp.get("group","")+"/"+comp["name"] if comp.get("group") else comp["name"]
            version=comp["version"]
            actual=None
            props=inventory.property_dict(comp["properties"])
            evidence=[{"field":"npm_lock_license",**_evidence(props["quantai:declared_license_metadata"])}]
            status="declared_lock_license_metadata_only"
            ecosystem="npm"
        else:
            continue
        state,flags,labels=_summarize_evidence(evidence)
        if status not in ("installed_exact_version_metadata","declared_lock_license_metadata_only"):
            state="exact_version_license_metadata_unavailable"
        rows.append({"ecosystem":ecosystem,"name":name,"declared_version":version,"installed_version":actual,
                     "component_ref":ref,"metadata_source_status":status,"routing_state":state,
                     "recognized_label_flags":flags,"recognized_labels":labels,"metadata_evidence":evidence})
    return sorted(rows,key=lambda r:r["component_ref"])


def _root(repo,revision,tree):
    license_files=sorted(p for p in tree if "/" not in p and ROOT_LICENSE.fullmatch(p))
    notice_files=sorted(p for p in tree if "/" not in p and ROOT_NOTICE.fullmatch(p))
    root_meta=tomllib.loads(git_blob(repo,revision,"pyproject.toml").decode("utf-8-sig"))["project"]
    py=root_meta.get("license")
    if isinstance(py,dict):
        py_kind="declared_legacy_text" if "text" in py else "declared_file_reference" if "file" in py else "unrecognized_declaration"
        py_label=_evidence(py.get("text")) if "text" in py else _evidence(None)
    else:
        py_kind="declared_string" if isinstance(py,str) else "not_declared" if py is None else "unrecognized_declaration"
        py_label=_evidence(py)
    npm=strict_json(git_blob(repo,revision,"apps/web/package.json"))
    records={name:{"bytes":len(blob),"sha256":inventory.sha(blob)} for name,blob in
             release._batch_blobs(repo,{p:tree[p] for p in license_files+notice_files}).items()}
    return {"root_license_filename_status":"present_unreviewed" if license_files else "missing_root_license_file",
            "root_license_files":license_files,"root_notice_files":notice_files,"root_file_commitments":records,
            "python_project_license_declaration":py_kind,"python_project_label":py_label,
            "npm_project_label":_evidence(npm.get("license")),
            "npm_private_flag_declared":npm.get("private") is True}


def _public(root,rows,source_policy):
    counts={}
    for ecosystem in ("python","npm"):
        selected=[x for x in rows if x["ecosystem"]==ecosystem]
        counts[ecosystem]={"declared_component_count":len(selected),
                           "metadata_source_counts":dict(sorted(Counter(x["metadata_source_status"] for x in selected).items())),
                           "routing_state_counts":dict(sorted(Counter(x["routing_state"] for x in selected).items())),
                           "recognized_label_flag_counts_nonexclusive":dict(sorted(Counter(
                               flag for x in selected for flag in x["recognized_label_flags"]).items()))}
    return {"schema":SCHEMA,"scope":"local_metadata_review_only","release_authorization":"withheld",
            "root_rights":{"root_license_filename_status":root["root_license_filename_status"],
                           "root_notice_file_count":len(root["root_notice_files"]),
                           "python_project_license_declaration":root["python_project_license_declaration"],
                           "python_project_recognized_labels":root["python_project_label"]["recognized_labels"],
                           "python_project_recognized_label_flags":root["python_project_label"]["flags"],
                           "npm_project_recognized_labels":root["npm_project_label"]["recognized_labels"],
                           "npm_project_recognized_label_flags":root["npm_project_label"]["flags"],
                           "npm_private_flag_declared":root["npm_private_flag_declared"],
                           "scope":"Root metadata label and root file presence are separate; neither verifies a grant."},
            "dependency_summary":counts,
            "source_policy":{"status":"exact_committed_registered_policy_checked","class_counts":dict(sorted(Counter(
                row["class"] for row in source_policy["sources"]).items())),"actual_data_rights":"unverified"},
            "authorization":dict(AUTH),"limitations":LIMITS}


def _html(body):
    parts=['<!doctype html><html lang="en"><head><meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width,initial-scale=1">',
           """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">""",
           '<title>QuantAI local rights review</title><style>body{font:16px/1.5 system-ui,sans-serif;color:#183345;background:#f0f4f6}',
           'main{max-width:900px;margin:auto;padding:20px}section,header{background:white;padding:16px;margin:12px 0;border:1px solid #cbd7df;border-radius:8px}',
           '.warning{background:#fff0d7;padding:10px}td,th{text-align:left;border-bottom:1px solid #d1dce3;padding:6px}table{width:100%}</style>',
           '</head><body><main><header><h1>Local source rights and dependency review</h1>',
           '<p class="warning">Internal routing only. External sharing, commercial release and legal clearance are not established.</p></header>',
           '<section><h2>Root rights and policy</h2><p>'+escape(body["root_rights"]["root_license_filename_status"].replace("_"," ")),
           '</p><p>Declared Python metadata: '+escape(body["root_rights"]["python_project_license_declaration"].replace("_"," ")),
           '; recognized labels: '+escape(", ".join(body["root_rights"]["python_project_recognized_labels"]) or "none"),
           '; recognized flags: '+escape(", ".join(body["root_rights"]["python_project_recognized_label_flags"]) or "none"),
           '. Metadata label is distinct from verified grant. Fixed source-policy checked; actual rights unverified.</p></section>']
    for ecosystem,item in body["dependency_summary"].items():
        parts.append('<section><h2>'+escape(ecosystem)+'</h2><p>Declared components: '+str(item["declared_component_count"])+'</p>')
        for key in ("metadata_source_counts","routing_state_counts","recognized_label_flag_counts_nonexclusive"):
            parts.append('<h3>'+escape(key.replace("_"," "))+'</h3><table><tbody>')
            parts.extend('<tr><th scope="row">'+escape(k.replace("_"," "))+'</th><td>'+str(v)+'</td></tr>'
                         for k,v in item[key].items())
            parts.append('</tbody></table>')
        parts.append('</section>')
    parts.extend(['<section><h2>Review limits</h2><ul>',*('<li>'+escape(s)+'</li>' for s in body["limitations"]),
                  '</ul></section></main></body></html>\n'])
    return ''.join(parts).encode("utf-8")


def compose(repo: Path,revision: str,bom: Path,bom_pin: str,*,include_private: bool=False):
    _must(type(include_private) is bool,"explicit detail mode required")
    tree=release.inspect_tree(repo,revision)
    blob=paths._read_pin(bom,bom_pin,inventory.MAX_BOM)
    declared=inventory.build_inventory(repo,revision)
    _must(blob==inventory.encode(declared),"dependency inventory differs from exact committed locks")
    source_policy_raw=git_blob(repo,revision,"reports/commercial_source_policy.json")
    _must(inventory.sha(source_policy_raw)==policy.POLICY_SHA256,"committed source policy digest mismatch")
    source_policy=strict_json(source_policy_raw)
    root=_root(repo,revision,tree)
    rows=_dependency_rows(declared)
    public=_public(root,rows,source_policy)
    summary=canonical(public)+b"\n"
    files={SUMMARY:summary,HTML:_html(public)}
    private={"root_rights":root,"dependencies":rows,
             "scope":"recognized labels and metadata routing only; do not externally share"}
    metadata_sha=inventory.sha(canonical(private))
    if include_private:
        files[DETAIL]=canonical(private)+b"\n"
    _must(paths._read_pin(bom,bom_pin,inventory.MAX_BOM)==blob and release.inspect_tree(repo,revision)==tree,
          "committed tree or dependency inventory changed")
    body={"schema":"quantai-private-rights-review-proof-v1","revision":revision,
          "source_tree_inventory_sha256":inventory.sha(canonical(tree)),"source_tree_file_count":len(tree),
          "dependency_inventory_sha256":bom_pin,"registered_source_policy_sha256":policy.POLICY_SHA256,
          "sanitized_dependency_metadata_sha256":metadata_sha,"private_detail_included":include_private,
          "files":{k:{"bytes":len(v),"sha256":inventory.sha(v)} for k,v in files.items()},"authorization":dict(AUTH)}
    raw=canonical({**body,"content_sha256":inventory.sha(canonical(body))})+b"\n"
    _must(all(0<len(v)<=MAX_FILE for v in [*files.values(),raw]),"review exceeds bounded output")
    return files,raw


def _check(directory,files,proof=None):
    paths._directory(directory)
    paths._inventory(directory,set(files) if proof is None else set(files)|{PROOF})
    for name,blob in files.items():
        _must(paths.read_bounded(directory/name,MAX_FILE)==blob,"review file mismatch")
    if proof is not None:
        _must(paths.read_bounded(directory/PROOF,MAX_FILE)==proof,"private proof mismatch")


def _result(proof):
    return {"verified":True,"private_proof_sha256":inventory.sha(proof),"commercial_release_cleared":False,
            "external_sharing_cleared":False,"legal_clearance":False}


def create(directory: Path,*args,include_private=False):
    directory=paths._output_path(directory)
    if directory.exists() or directory.is_symlink():
        raise FileExistsError("fresh rights review directory required")
    files,proof=compose(*args,include_private=include_private)
    directory.mkdir()
    for name,blob in files.items():
        write_receipt(directory/name,blob)
    _check(directory,files)
    write_receipt(directory/PROOF,proof)
    _check(directory,files,proof)
    return _result(proof)


def verify(directory: Path,expected: str,*args,include_private=False):
    directory=paths._output_path(directory)
    paths._directory(directory)
    observed=paths._read_pin(directory/PROOF,expected,MAX_FILE)
    files,proof=compose(*args,include_private=include_private)
    _must(observed==proof,"rights review differs from exact recomposition")
    _check(directory,files,proof)
    return _result(proof)
