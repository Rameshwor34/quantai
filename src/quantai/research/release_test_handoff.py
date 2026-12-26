"""Strict local source-package and full-ci reported test-chain handoff, never release authority."""
from __future__ import annotations

from pathlib import Path

from quantai.paper.journal import _checked_local_path, read_bounded
from quantai.paper.model import canonical
from quantai.research import test_selection as selection
from quantai.research import test_skip_policy as skips
from quantai.research import test_validation_receipt as validation
from quantai.research.evidence_bundle import REVISION
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.private_validation_project import _directory
from quantai.research.public_source_package import _open_verified, source_manifest
from quantai.research.release_preflight import _batch_blobs, _git, inspect_tree
from quantai.research.validation_change_control import bounded_json, digest, pin, pinned_read, require

SCHEMA = "quantai-exact-source-reported-test-handoff-v1"
MAX_REPORT = 32768
ROLES = {
    "unit_xml": ("unit.xml", validation.MAX_XML),
    "leakage_xml": ("leakage.xml", validation.MAX_XML),
    "unit_selection": ("unit-selection.json", 16384),
    "leakage_selection": ("leakage-selection.json", 16384),
    "validation": ("validation.json", 1024*1024),
    "reconciliation": ("selection-reconciliation.json", 16384),
    "skip_policy": ("skip-policy.json", 16384),
}
CHECKERS = {
    "src/quantai/research/test_validation_receipt.py": validation,
    "src/quantai/research/test_selection.py": selection,
    "src/quantai/research/test_skip_policy.py": skips,
}
ASSERTIONS = {"test_execution_cryptographically_authenticated":False, "runner_platform_attested":False,
              "full_test_collection_proven_independently":False, "source_package_execution_replayed":False,
              "full_hosted_workflow_passed":False, "web_build_verified":False,
              "dependency_install_verified":False, "source_publisher_authenticated":False,
              "actual_independent_validation":False, "release_authorized":False,
              "commercial_clearance":False, "trade_authorized":False}


def _committed_archive(repo, revision, archive, archive_pin, inventory_pin):
    require(type(revision) is str and REVISION.fullmatch(revision), "exact full tested Git revision required")
    pin(archive_pin)
    pin(inventory_pin)
    path = _checked_local_path(archive, exists=True)
    manifest, archive_files = _open_verified(path, archive_pin)
    require(manifest["revision"] == revision and manifest["source_inventory_sha256"] == inventory_pin,
            "archive declared revision/inventory mismatch")
    tree = inspect_tree(repo, revision)
    require(set(tree) == set(archive_files), "archive does not cover exact committed tree")
    committed = _batch_blobs(repo, tree)
    modes = {}
    for record in _git(repo, "ls-tree", "-rz", revision).split(b"\0"):
        if record:
            desc, path = record.split(b"\t", 1)
            mode, kind, oid = desc.decode("ascii").split()
            name = path.decode("utf8")
            require(name in tree and name not in modes and kind == "blob" and oid == tree[name]["oid"],
                    "committed archive mode identity mismatch")
            modes[name] = int(mode, 8)
    require(archive_files == committed and source_manifest(revision, committed, modes) == manifest,
            "archive bytes or modes differ from exact committed source")
    return manifest, committed


def _checker_source_pins(committed):
    result = {}
    for path, module in CHECKERS.items():
        require(path in committed, "historical selected checker absent")
        expected = committed[path].replace(b"\r\n", b"\n")
        actual = read_bounded(Path(module.__file__), 128*1024).replace(b"\r\n", b"\n")
        require(actual == expected and b"\r" not in actual,
                "selected current test-chain checker differs from tested revision; explicit review required")
        result[path] = digest(expected)
    return result


def _pinned_roles(evidence_dir, pins):
    evidence_dir = Path(evidence_dir).absolute()
    _directory(evidence_dir)
    require(type(pins) is dict and set(pins) == set(ROLES), "all seven independent evidence role pins required")
    paths = {}
    for role, (name, limit) in ROLES.items():
        path = evidence_dir/name
        # Each fixed role is independently read/pinned, including original
        # selection and XML inputs, not only receipt hashes inferred from them.
        pinned_read(path, pins[role], limit)
        paths[role] = path
    return paths


def _read_json(role, paths, pins):
    return bounded_json(pinned_read(paths[role], pins[role], ROLES[role][1]))


def _same(actual, expected, message):
    # Canonical byte equality distinguishes JSON bools from integers, while
    # original file formatting remains independently committed by input pin.
    require(canonical(actual) == canonical(expected), message)


def review(repo: Path, revision: str, archive: Path, archive_pin: str, inventory_pin: str,
           evidence_dir: Path, evidence_pins: dict, platform: str):
    """Recompute the prior reported-test chain and bind to exact committed archive."""
    require(type(platform) is str and platform in skips.PLATFORMS, "explicit declared runner platform required")
    manifest, committed = _committed_archive(repo, revision, archive, archive_pin, inventory_pin)
    checker_pins = _checker_source_pins(committed)
    paths = _pinned_roles(evidence_dir, evidence_pins)
    v = _read_json("validation", paths, evidence_pins)
    sel = _read_json("reconciliation", paths, evidence_pins)
    skip = _read_json("skip_policy", paths, evidence_pins)
    require(v["revision"] == sel["revision"] == skip["revision"] == revision
            and v["declared_profile"] == "full-ci" and skip["declared_platform"] == platform,
            "test evidence revision/profile/platform differs from exact package scope")
    computed_v = validation.produce_receipt(repo, revision, paths["unit_xml"], paths["leakage_xml"],
                                            profile="full-ci")
    _same(computed_v, v, "prior validation receipt differs from exact JUnit and tested source recomputation")
    require(v["source_lock_blob_sha256"] == manifest["source_entries"]["requirements.lock"]["sha256"]
            and v["public_artifact_snapshot_sha256"] == manifest["public_snapshot"]["snapshot_sha256"]
            and v["public_artifact_file_count"] == manifest["public_snapshot"]["file_count"],
            "tested lock/public evidence different from source package")
    computed_sel = selection.reconcile_selection(
        paths["validation"], paths["unit_selection"], paths["leakage_selection"],
        paths["unit_xml"], paths["leakage_xml"], expected_validation_sha256=evidence_pins["validation"])
    _same(computed_sel, sel, "prior selection reconciliation differs from exact collected/JUnit identities")
    computed_skip = skips.admit_skips(
        paths["validation"], paths["reconciliation"], paths["unit_xml"], paths["leakage_xml"], platform=platform,
        expected_validation_sha256=evidence_pins["validation"], expected_selection_sha256=evidence_pins["reconciliation"])
    _same(computed_skip, skip, "prior skip policy differs from exact declared-platform policy recomputation")
    # Detect ordinary input changes during multi-step local read/replay.
    _pinned_roles(evidence_dir, evidence_pins)
    require(_checker_source_pins(committed) == checker_pins, "selected checker changed during replay")
    # Recheck archive pin and complete manifest; original committed revision
    # remains immutable, not a checkout or current-HEAD equivalence assertion.
    end_manifest, _ = _open_verified(_checked_local_path(archive, exists=True), archive_pin)
    require(end_manifest == manifest, "archive changed during test-chain handoff")
    totals = {scope: {k:v["suites"][scope][k] for k in ("tests","passed","skipped","failures","errors")}
              for scope in ("unit","leakage")}
    result = {"schema": SCHEMA, "scope": "exact_committed_package_and_prior_reported_test_chain_review_only",
              "status": "exact_source_and_reported_test_chain_bound_review_required",
              "tested_revision": revision, "archive_sha256": archive_pin, "source_inventory_sha256": inventory_pin,
              "source_file_count": manifest["source_file_count"], "source_total_bytes": manifest["source_total_bytes"],
              "source_license_file_present": manifest["license_file_present"],
              "source_lock_blob_sha256": v["source_lock_blob_sha256"],
              "public_artifact_snapshot_sha256": v["public_artifact_snapshot_sha256"],
              "public_artifact_file_count": v["public_artifact_file_count"],
              "selected_checker_source_pins": checker_pins,
              "checker_pin_semantics": "selected checker Python bytes after CRLF-to-LF only; not dependency closure",
              "independent_evidence_role_pins": evidence_pins,
              "declared_test_profile": "full-ci", "declared_runner_platform": platform,
              "reported_suites": totals, "reported_tests": v["total_tests"], "reported_passed": v["total_passed"],
              "admitted_skips_not_passes": skip["admitted_skips"], "mandatory_leakage_skips": skip["mandatory_leakage_skips"],
              "skip_category_counts":skip["skip_category_counts"], "skip_policy_sha256":skip["policy_sha256"],
              "collection_matches_junit_recomputed": True,
              "remaining_checks": ["full_release_workflow_and_web_artifacts", "package_execution_separate_evidence",
                                   "runtime_and_dependency_review", "licensing_and_release_authority"],
              "full_release_validation_required": True, "assertions": ASSERTIONS}
    data = canonical({**result, "content_sha256": digest(canonical(result))})+b"\n"
    require(len(data) <= MAX_REPORT, "handoff receipt exceeds bound")
    return data


def verify(repo, revision, archive, archive_pin, inventory_pin, evidence_dir, evidence_pins, platform, path, review_pin):
    raw = pinned_read(path, review_pin, MAX_REPORT)
    require(raw == review(repo,revision,archive,archive_pin,inventory_pin,evidence_dir,evidence_pins,platform),
            "source test-chain handoff replay differs")
    return {"verified":True,"review_sha256":digest(raw),"full_release_validation_required":True,
            "release_authorized":False}


def persist(path,raw):
    write_receipt(_checked_local_path(path,exists=False),raw)
