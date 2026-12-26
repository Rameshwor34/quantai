"""Bind wheel metadata/notice observations to exact source without granting rights."""
from __future__ import annotations

import io
import tomllib
import zipfile
from email.parser import BytesParser
from pathlib import Path

from quantai.paper.model import canonical
from quantai.research import commercial_sources, package_witness, source_rights_review
from quantai.research.evidence_bundle import REVISION
from quantai.research.release_preflight import _batch_blobs, _git, inspect_tree
from quantai.research.release_test_handoff import persist  # noqa: F401
from quantai.research.validation_change_control import bounded_json, digest, pinned_read, require

SCHEMA = "quantai-wheel-rights-boundary-v1"
POLICY_PATH = "reports/commercial_source_policy.json"
MAX_REPORT = 65536
MAX_RECEIPT = 1024 * 1024
ASSERTIONS = {"license_granted": False, "copyright_title_established": False, "third_party_obligations_cleared": False,
              "data_rights_established": False, "customer_data_permission": False, "commercial_release_authorized": False,
              "external_distribution_authorized": False, "candidate_wheel_verified": False, "legal_clearance": False,
              "actual_dependency_license_texts_verified": False, "security_certification": False}


def _source(repo, revision):
    require(type(revision) is str and REVISION.fullmatch(revision), "exact source revision required")
    tree=inspect_tree(repo,revision)
    root=source_rights_review._root(repo,revision,tree)
    relevant={p:tree[p] for p in ("pyproject.toml","apps/web/package.json",POLICY_PATH) if p in tree}
    blobs=_batch_blobs(repo,relevant)
    project=tomllib.loads(blobs["pyproject.toml"].decode("utf-8"))["project"]
    policy=blobs.get(POLICY_PATH)
    policy_status=("absent_at_exact_revision" if policy is None else
                   "matches_current_registered_policy_bytes_not_rights_clearance"
                   if digest(policy)==commercial_sources.POLICY_SHA256 else "present_not_exact_reviewed_policy")
    profile={"revision":revision,"root_license_filename_status":root["root_license_filename_status"],
             "root_license_files":root["root_license_files"],"root_notice_files":root["root_notice_files"],
             "root_file_commitments":root["root_file_commitments"],
             "python_project_license_declaration":root["python_project_license_declaration"],
             "python_project_label":root["python_project_label"],"npm_project_label":root["npm_project_label"],
             "npm_private_flag_declared":root["npm_private_flag_declared"],
             "python_project_source_sha256":digest(blobs["pyproject.toml"]),
             "npm_project_source_sha256":digest(blobs["apps/web/package.json"]),
             "data_rights_policy_status":policy_status,"data_rights_policy_source_sha256":digest(policy) if policy is not None else None,
             "actual_data_rights_verified":False}
    return tree,project,profile


def _single(meta,key):
    values=meta.get_all(key) or []
    require(len(values)<=1,"duplicated wheel metadata header")
    return values[0] if values else None


def _metadata(raw,project,profile):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names=archive.namelist()
        metas=[n for n in names if n.endswith(".dist-info/METADATA")]
        require(len(metas)==1,"exactly one wheel metadata file required")
        name=metas[0]
        prefix=name.removesuffix("METADATA")
        data=archive.read(name)
        require(0 < len(data)<=MAX_RECEIPT,"bounded wheel metadata required")
        meta=BytesParser().parsebytes(data)
        require(not meta.defects,"defective wheel metadata")
        for key in ("Metadata-Version","Name","Version","Requires-Python"):
            require(_single(meta,key) is not None,"mandatory unique wheel metadata header required")
        require(_single(meta,"Name")==project["name"] and _single(meta,"Version")==project["version"]
                and _single(meta,"Requires-Python")==project["requires-python"],"wheel project identity mismatch")
        legacy=_single(meta,"License")
        expression=_single(meta,"License-Expression")
        # Both legacy and SPDX expression fields may represent an ambiguity,
        # not an implicit grant. Exact metadata text is not exported.
        grant_field=("multiple_license_fields_review" if legacy is not None and expression is not None else
                     "legacy_license_label_only" if legacy is not None else
                     "license_expression_label_only" if expression is not None else "license_metadata_absent")
        label=source_rights_review._evidence(expression if expression is not None else legacy)
        declared=project.get("license")
        if type(declared) is dict and set(declared)=={"text"} and type(declared["text"]) is str:
            consistency=("exact_legacy_text_label_match" if legacy==declared["text"] and expression is None
                         else "license_metadata_declaration_mismatch_review")
        elif type(declared) is str:
            consistency=("exact_expression_label_match" if expression==declared and legacy is None
                         else "license_metadata_declaration_mismatch_review")
        elif declared is None:
            consistency=("both_absent" if legacy is None and expression is None else "wheel_label_without_source_declaration_review")
        else:
            consistency="source_license_reference_or_unrecognized_form_requires_review"
        root_files=profile["root_file_commitments"]
        found={}
        for n in names:
            if not n.startswith(prefix):
                continue
            relative=n[len(prefix):]
            basename=relative.removeprefix("licenses/")
            if "/" not in basename and (source_rights_review.ROOT_LICENSE.fullmatch(basename)
                                        or source_rights_review.ROOT_NOTICE.fullmatch(basename)):
                require(basename not in found,"ambiguous duplicate packaged license/notice basename")
                blob=archive.read(n)
                found[basename]={"bytes":len(blob),"sha256":digest(blob)}
        pointers=meta.get_all("License-File") or []
        require(len(pointers)<=64 and len(set(pointers))==len(pointers),"duplicate/oversized License-File declarations")
        # Only root basename pointers are supported by this restricted wheel
        # witness. Unknown paths are counted, not copied into the report.
        unresolved=sum(p not in found for p in pointers)
        matched=sorted(k for k in found if k in root_files and found[k]==root_files[k])
        different=sorted(k for k in found if k in root_files and found[k]!=root_files[k])
        return {"metadata_sha256":digest(data),"license_field_status":grant_field,"recognized_label":label,
                "source_declaration_consistency":consistency,"packaged_notice_commitments":found,
                "root_license_notice_exact_matches":matched,"root_license_notice_byte_mismatches":different,
                "root_files_not_packaged":sorted(set(root_files)-set(found)),
                "packaged_files_without_root_match":sorted(set(found)-set(root_files)),
                "license_file_header_count":len(pointers),"unresolved_license_file_header_count":unresolved,
                "wheel_contains_raw_data_files_by_native_file_allowlist":False,
                "embedded_data_rights_or_dependency_licenses_not_evaluated":True}


def review(repo: Path, revision: str, wheel: Path, wheel_pin: str, package_receipt: Path, package_receipt_pin: str,
           *, candidate_revision: str | None = None):
    # Independently retained pins for wheel bytes and the historical build
    # receipt. Receipt assertions alone cannot establish source/module parity.
    raw=pinned_read(wheel,wheel_pin,package_witness.MAX_WHEEL)
    receipt_raw=pinned_read(package_receipt,package_receipt_pin,MAX_RECEIPT)
    prior=bounded_json(receipt_raw)
    require(prior["schema"]=="quantai-local-package-witness-v2" and prior["revision"]==revision
            and prior["wheel"]["wheel_sha256"]==wheel_pin,"historical wheel receipt scope mismatch")
    tree,project,profile=_source(repo,revision)
    native=package_witness.verify_wheel(wheel)
    require(canonical(native)==canonical(prior["wheel"]),"wheel RECORD review differs from historical receipt")
    parity=package_witness.verify_wheel_source(repo,tree,wheel)
    require(canonical(parity)==canonical(prior["source_module_parity"]),"source module parity differs from receipt")
    epoch=int(_git(repo,"show","-s","--format=%ct",revision))
    source_archive=package_witness.canonical_source_archive(repo,tree,epoch)
    require(prior["source_date_epoch"]==epoch and prior["tracked_source_files"]==len(tree)
            and prior["source_archive_sha256"]==digest(source_archive)
            and prior["dependency_lock_sha256"]==digest(_git(repo,"show",f"{revision}:requirements.lock")),
            "historical canonical source/lock binding mismatch")
    meta=_metadata(raw,project,profile)
    candidate=None
    if candidate_revision is not None:
        require(candidate_revision!=revision,"distinct source-only candidate required")
        _,_,candidate=_source(repo,candidate_revision)
        candidate={**candidate,"candidate_wheel_status":"not_supplied_not_verified"}
    require(pinned_read(wheel,wheel_pin,package_witness.MAX_WHEEL)==raw
            and pinned_read(package_receipt,package_receipt_pin,MAX_RECEIPT)==receipt_raw,
            "historical artifacts changed during review")
    result={"schema":SCHEMA,"scope":"exact_historical_wheel_and_source_rights_observations_only",
            "status":"rights_and_external_distribution_withheld",
            "historical_source":profile,"historical_wheel":{"sha256":wheel_pin,"bytes":len(raw),
              "historical_receipt_sha256":package_receipt_pin,"canonical_source_archive_sha256":prior["source_archive_sha256"],
              "record_recomputed":True,"exact_source_module_parity":parity,"rights_metadata":meta},
            "separate_source_only_candidate":candidate,"assertions":ASSERTIONS,
            "limitations":["Project metadata labels, exact license/notice file bytes and wheel RECORD do not establish copyright title or a legal grant.",
                           "Wheel file allowlist excludes standalone raw data files, not embedded material or dependency rights.",
                           "Data source terms and generated/derived/aggregate output permissions remain separate and unverified.",
                           "Historical source/wheel identity does not imply current release readiness; no installs or legal determinations."]}
    output=canonical({**result,"content_sha256":digest(canonical(result))})+b"\n"
    require(len(output)<=MAX_REPORT,"rights-boundary receipt exceeds bound")
    return output


def verify(repo,revision,wheel,wheel_pin,package_receipt,package_receipt_pin,receipt,receipt_pin,*,candidate_revision=None):
    raw=pinned_read(receipt,receipt_pin,MAX_REPORT)
    require(raw==review(repo,revision,wheel,wheel_pin,package_receipt,package_receipt_pin,
                        candidate_revision=candidate_revision),"wheel rights-boundary exact replay differs")
    return {"verified":True,"receipt_sha256":digest(raw),"commercial_release_authorized":False,
            "external_distribution_authorized":False,"legal_clearance":False}
