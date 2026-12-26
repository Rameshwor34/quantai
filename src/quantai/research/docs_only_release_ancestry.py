"""Strict linear docs-only ancestry bridge; never attributes prior tests to successor."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from quantai.paper.journal import _checked_local_path
from quantai.paper.model import canonical
from quantai.research import release_diff_impact as impact
from quantai.research import release_test_handoff as handoff
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.release_preflight import _batch_blobs, _git
from quantai.research.validation_change_control import bounded_json, digest, pinned_read, require

SCHEMA = "quantai-linear-docs-only-source-ancestry-v1"
MAX_COMMITS = 32
MAX_DOC_BYTES = 1024*1024
MAX_DOC_CHANGES = 128
MAX_REPORT = 128*1024
MILESTONE_DOC = re.compile(r"reports/extension_[1-9][0-9]{0,5}_milestones\.md\Z")
ASSERTIONS = {"candidate_test_execution_established":False, "candidate_test_outcomes_proven":False,
              "docs_semantic_non_effect_proven":False, "source_publisher_authenticated":False,
              "candidate_package_execution_replayed":False, "full_hosted_workflow_passed":False,
              "release_authorized":False, "commercial_clearance":False, "trade_authorized":False}


def _allowed(path):
    return path == "README.md" or MILESTONE_DOC.fullmatch(path) is not None


def _non_doc(entries):
    return {name: row for name,row in entries.items() if not _allowed(name)}


def _text(raw):
    require(0 <= len(raw) <= MAX_DOC_BYTES, "docs-only change exceeds bounded text size")
    value = raw.decode("utf-8", errors="strict")
    require(all(ord(ch) >= 32 or ch in "\r\n\t" for ch in value)
            and "\x7f" not in value, "non-text/control bytes in permitted documentation path")


def _step(repo, previous, current, old, new):
    require(_non_doc(old) == _non_doc(new), "non-document source identity changed along ancestry")
    changed = [name for name in sorted(set(old)|set(new)) if old.get(name)!=new.get(name)]
    require(0 < len(changed) <= MAX_DOC_CHANGES, "empty or oversized docs-only ancestry step")
    for name in changed:
        require(_allowed(name) and name in new and (name!="README.md" or name in old)
                and new[name]["mode"]=="100644" and (name not in old or old[name]["mode"]=="100644"),
                "docs-only path deletion/addition/mode policy refused")
        if name in old:
            require(old[name]["oid"] != new[name]["oid"], "mode-only or non-content documentation change")
    old_rows = {name:old[name] for name in changed if name in old}
    new_rows = {name:new[name] for name in changed}
    require(all(row["bytes"] <= MAX_DOC_BYTES for row in [*old_rows.values(),*new_rows.values()])
            and sum(row["bytes"] for row in [*old_rows.values(),*new_rows.values()]) <= 8*MAX_DOC_BYTES,
            "documentation text review byte bound")
    before = _batch_blobs(repo, old_rows) if old_rows else {}
    after = _batch_blobs(repo, new_rows)
    rows = []
    for name in changed:
        _text(after[name])
        if name in before:
            _text(before[name])
        rows.append({"path":name,"change":"modified" if name in before else "added",
                     "before_sha256":digest(before[name]) if name in before else None,
                     "after_sha256":digest(after[name]),"before_bytes":len(before[name]) if name in before else None,
                     "after_bytes":len(after[name]),"mode":"100644"})
    return {"parent_revision":previous,"revision":current,"documentation_changes":rows}


def _lineage(repo, tested, candidate):
    require(tested != candidate, "distinct tested and later candidate revisions required")
    try:
        _git(repo,"merge-base","--is-ancestor",tested,candidate)
    except subprocess.CalledProcessError as exc:
        raise ValueError("candidate must descend from tested revision") from exc
    lines = _git(repo,"rev-list","--parents","--reverse",f"{tested}..{candidate}").decode("ascii").splitlines()
    require(0 < len(lines) <= MAX_COMMITS, "bounded nonempty linear ancestry required")
    previous = tested
    current_tree = impact._tree(repo,tested)
    steps = []
    for line in lines:
        pieces = line.split()
        require(len(pieces)==2 and pieces[1]==previous, "nonlinear or merged intervening ancestry refused")
        current = pieces[0]
        new = impact._tree(repo,current)
        steps.append(_step(repo,previous,current,current_tree,new))
        previous,current_tree = current,new
    require(previous==candidate, "ancestry terminal revision differs")
    return steps


def _inventory_group(entries, prefixes):
    selected = {name:row for name,row in entries.items() if name.startswith(prefixes)}
    return {"file_count":len(selected),"inventory_sha256":digest(canonical(selected))}


def review(repo: Path, tested: str, tested_archive: Path, tested_pin: str, tested_inventory: str,
           candidate: str, candidate_archive: Path, candidate_pin: str, candidate_inventory: str,
           evidence_dir: Path, evidence_pins: dict, platform: str, handoff_path: Path, handoff_pin: str):
    """Bind exact reported prior test scope to exact docs-only ancestry, never candidate testing."""
    # Check separately supplied archive identity/modes against each committed
    # tree. A self-consistent package repeating another revision cannot pass.
    old_manifest, _ = handoff._committed_archive(repo,tested,tested_archive,tested_pin,tested_inventory)
    new_manifest, _ = handoff._committed_archive(repo,candidate,candidate_archive,candidate_pin,candidate_inventory)
    require(tested!=candidate and tested_pin!=candidate_pin and tested_inventory!=candidate_inventory,
            "distinct historical and docs successor package identities required")
    old_entries,new_entries = old_manifest["source_entries"],new_manifest["source_entries"]
    previous_non_doc = _non_doc(old_entries)
    require(previous_non_doc==_non_doc(new_entries), "candidate non-document package bytes or modes differ")
    steps = _lineage(repo,tested,candidate)
    # Even matching endpoints are insufficient if an intervening source
    # change was reverted. The strict _lineage verifies every commit.
    verified = handoff.verify(repo,tested,tested_archive,tested_pin,tested_inventory,
                              evidence_dir,evidence_pins,platform,handoff_path,handoff_pin)
    require(verified["verified"] is True and verified["release_authorized"] is False,
            "prior exact test-chain handoff not verified")
    prior = bounded_json(pinned_read(handoff_path,handoff_pin,handoff.MAX_REPORT))
    require(prior["tested_revision"]==tested and prior["archive_sha256"]==tested_pin
            and prior["source_inventory_sha256"]==tested_inventory
            and prior["status"]=="exact_source_and_reported_test_chain_bound_review_required",
            "prior historical source-test handoff scope mismatch")
    require(old_manifest["public_snapshot"]==new_manifest["public_snapshot"]
            and old_entries["requirements.lock"]==new_entries["requirements.lock"],
            "lock/public evidence identity differs")
    result = {"schema":SCHEMA,"scope":"exact_linear_documentation_only_ancestry_prior_test_scope_preserved",
              "status":"docs_only_ancestry_verified_candidate_tests_not_evidenced",
              "tested_revision":tested,"tested_archive_sha256":tested_pin,"tested_inventory_sha256":tested_inventory,
              "candidate_revision":candidate,"candidate_archive_sha256":candidate_pin,
              "candidate_inventory_sha256":candidate_inventory,
              "prior_test_handoff_sha256":handoff_pin,
              "prior_reported_tests_only":{"revision":tested,"reported_tests":prior["reported_tests"],
                                           "reported_passed":prior["reported_passed"],
                                           "admitted_skips_not_passes":prior["admitted_skips_not_passes"],
                                           "declared_runner_platform":platform},
              "linear_docs_only_steps":steps,
              "unchanged_non_document_package_identity":{"file_count":len(previous_non_doc),
                                                        "inventory_sha256":digest(canonical(previous_non_doc))},
              "unchanged_test_tree":_inventory_group(previous_non_doc,("tests/",)),
              "unchanged_source_scripts_apps":_inventory_group(previous_non_doc,("src/","scripts/","apps/")),
              "unchanged_requirements_lock_sha256":old_entries["requirements.lock"]["sha256"],
              "unchanged_public_snapshot":old_manifest["public_snapshot"],
              "candidate_source_file_count":new_manifest["source_file_count"],
              "candidate_source_total_bytes":new_manifest["source_total_bytes"],
              "candidate_package_identity_differs":True,
              "prior_tests_not_attributed_to_candidate":True,
              "full_release_validation_required":True,"assertions":ASSERTIONS,
              "limitations":["Only regular UTF-8 README modifications and milestone-report additions/modifications in linear history.",
                             "Non-document file content and mode identity, not documentation semantic or test-execution equivalence.",
                             "README and milestone text may be consumed by validation; unchanged tests can behave differently.",
                             "Prior evidence is bound only to tested revision, not later candidate; no release authority."]}
    raw = canonical({**result,"content_sha256":digest(canonical(result))})+b"\n"
    require(len(raw)<=MAX_REPORT,"docs ancestry receipt bound")
    return raw


def verify(repo,tested,tested_archive,tested_pin,tested_inventory,candidate,candidate_archive,candidate_pin,
           candidate_inventory,evidence_dir,evidence_pins,platform,handoff_path,handoff_pin,receipt,receipt_pin):
    raw=pinned_read(receipt,receipt_pin,MAX_REPORT)
    require(raw==review(repo,tested,tested_archive,tested_pin,tested_inventory,candidate,candidate_archive,
                        candidate_pin,candidate_inventory,evidence_dir,evidence_pins,platform,handoff_path,handoff_pin),
            "docs ancestry receipt replay differs")
    return {"verified":True,"review_sha256":digest(raw),"candidate_test_execution_established":False,
            "full_release_validation_required":True,"release_authorized":False}


def persist(path,raw):
    write_receipt(_checked_local_path(path,exists=False),raw)
