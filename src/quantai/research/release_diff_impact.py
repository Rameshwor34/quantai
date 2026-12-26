"""Conservative commit-diff impact review; never authorizes a reduced release suite."""
from __future__ import annotations

import subprocess
from pathlib import Path

from quantai.paper.journal import _checked_local_path
from quantai.paper.model import canonical
from quantai.research.evidence_bundle import REVISION
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.public_source_package import safe_source_path
from quantai.research.release_preflight import _batch_blobs, _git, inspect_tree
from quantai.research.validation_change_control import digest, pinned_read, require

SCHEMA = "quantai-committed-source-impact-review-v1"
MAX_ENTRIES = 5000
MAX_CHANGES = 512
MAX_CHANGED_BYTES = 32*1024*1024
MAX_REPORT = 256*1024

GROUPS = {
    "forecast_numerics": (
        "tests/test_external_forecast_validation.py", "tests/test_external_forecast_validation_web_parity.py",
        "tests/test_forecast_log_loss_portability.py", "tests/test_forecast_numerical_portability.py"),
    "native_sdk_api": (
        "tests/test_local_validation_sdk.py", "tests/test_cross_family_preflight.py",
        "tests/test_runtime_equivalence.py", "tests/test_generated_validation_api.py",
        "tests/test_generated_validation_wire_interoperability.py"),
    "generated_ci": (
        "tests/test_sdk_local_jobs.py", "tests/test_sdk_resource_budget.py", "tests/test_sdk_guarded_generated_run.py",
        "tests/test_sdk_generated_ci_acceptance.py", "tests/test_sdk_offline_ci_runner.py"),
    "source_package": (
        "tests/test_extension_public_source_package_v25.py", "tests/test_extension_public_source_extraction_v26.py",
        "tests/test_sdk_extracted_source_ci.py"),
    "producer_evidence": (
        "tests/test_local_evidence_dossier.py", "tests/test_local_evidence_dossier_v2.py",
        "tests/test_validation_change_control.py", "tests/test_intake_validation_handoff.py"),
}
FORECAST = {
    "src/quantai/research/external_forecast_validation.py", "src/quantai/research/forecast_numerical_portability.py",
    "scripts/validate_external_forecasts.py", "scripts/review_forecast_numerical_portability.py",
    "tests/test_forecast_log_loss_portability.py", "tests/test_forecast_numerical_portability.py",
    "tests/test_external_forecast_validation.py", "tests/test_external_forecast_validation_web_parity.py",
}
EVIDENCE = {"src/quantai/research/local_evidence_dossier_v2.py",
            "src/quantai/research/local_evidence_dossier.py", "src/quantai/research/dossier_v2_receipt_checks.py"}
FIXTURES = {"tests/fixtures/generated_sdk_acceptance_recipe_v1.json",
            "tests/fixtures/generated_validation_openapi_v1.json",
            "tests/fixtures/external_forecasts_synthetic.txt",
            "tests/fixtures/private_portfolio_table_native_synthetic.json",
            "tests/fixtures/executed_fill_ledger_synthetic.json",
            "tests/fixtures/import_preflight_strategy_synthetic.txt"}
SOURCE = {"src/quantai/research/public_source_package.py", "src/quantai/research/public_source_extraction.py",
          "src/quantai/research/release_preflight.py", "src/quantai/sdk_extracted_source_ci.py",
          "scripts/build_public_source_package.py", "scripts/run_sdk_extracted_source_ci.py"}
DEPENDENCIES = {"requirements.lock", "pyproject.toml", "apps/web/package-lock.json", "apps/web/package.json"}
RELATIONS = {
    "src/quantai/research/external_forecast_validation.py": (
        ("src/quantai/research/local_evidence_dossier_v2.py", "current_producer_source_gate"),
        ("src/quantai/research/forecast_numerical_portability.py", "frozen_numerical_producer_gate")),
    "tests/fixtures/generated_sdk_acceptance_recipe_v1.json": (
        ("scripts/prepare_sdk_generated_acceptance.py", "frozen_recipe_gate"),
        ("src/quantai/sdk_offline_ci_runner.py", "frozen_ci_gate")),
    "src/quantai/sdk_offline_ci_runner.py": (
        ("src/quantai/sdk_extracted_source_ci.py", "historical_source_replay_not_automatically_updated"),),
    "requirements.lock": (
        ("reports/dependency_inventory_cdx.json", "dependency_inventory_review"),
        ("src/quantai/sdk_extracted_source_ci.py", "historical_source_replay_not_automatically_updated")),
    "reports/public_artifact_receipt.json": (
        ("src/quantai/research/public_source_package.py", "public_snapshot_package_review"),),
}


def _tree(repo, revision):
    require(type(revision) is str and REVISION.fullmatch(revision), "exact full revision required")
    base = inspect_tree(repo, revision)
    require(0 < len(base) <= MAX_ENTRIES, "source tree exceeds impact bound")
    rows = {}
    for record in _git(repo, "ls-tree", "-rz", revision).split(b"\0"):
        if not record:
            continue
        desc, raw_name = record.split(b"\t", 1)
        mode, kind, oid = desc.decode("ascii").split()
        name = raw_name.decode("utf-8")
        safe_source_path(name)
        require(name in base and name not in rows and kind == "blob" and mode in ("100644", "100755")
                and oid == base[name]["oid"], "source mode or blob identity mismatch")
        rows[name] = {**base[name], "mode": mode}
    require(set(rows) == set(base), "source inventory incomplete")
    return rows


def _classification(path):
    categories, groups = set(), set()
    if path in FORECAST:
        categories.add("forecast_numerics_or_portability")
        groups.update(("forecast_numerics", "native_sdk_api", "generated_ci", "producer_evidence"))
    if path in EVIDENCE:
        categories.add("producer_evidence_gate")
        groups.add("producer_evidence")
    if path in FIXTURES or path.startswith("tests/fixtures/import_preflight_"):
        categories.add("frozen_generated_inputs_or_expectations")
        groups.update(("forecast_numerics", "native_sdk_api", "generated_ci", "producer_evidence"))
    if (path.startswith(("src/quantai/sdk_", "scripts/run_sdk_", "scripts/review_sdk_",
                         "scripts/prepare_sdk_", "tests/test_sdk_", "apps/api/quantai_api/generated_"))
            or path in {"src/quantai/local_validation_sdk.py", "src/quantai/research/cross_family_preflight.py",
                        "scripts/capture_generated_validation_wire.py", "scripts/verify_generated_validation_wire.cjs"}):
        categories.add("sdk_generated_ci_interface")
        groups.update(("native_sdk_api", "generated_ci"))
    if path in SOURCE:
        categories.add("source_package_or_release")
        groups.update(("source_package", "generated_ci"))
    if path in DEPENDENCIES:
        categories.add("dependency_or_runtime")
        groups.update(GROUPS)
    if path.startswith(".github/workflows/") or path in {".gitattributes", ".gitignore"}:
        categories.add("ci_or_checkout_policy")
        groups.update(GROUPS)
    if path.startswith("apps/web/") or path.startswith("apps/api/"):
        categories.add("web_or_api_surface")
    if path.startswith("apps/web/public/data/") or path.startswith("reports/") and path.endswith(".json"):
        categories.add("public_evidence_bytes")
        groups.add("source_package")
    if path.startswith("tests/") and path.endswith(".py"):
        categories.add("test_source")
        if path.startswith("tests/leakage/"):
            categories.add("leakage_test_source")
    if path.endswith(".md"):
        categories.add("documentation_claim_review")
    if not categories:
        if path.startswith("src/"):
            categories.add("unmapped_source_review")
        elif path.startswith("scripts/"):
            categories.add("unmapped_cli_review")
        else:
            categories.add("unclassified_review")
    return sorted(categories), sorted(groups)


def _safe_test(path):
    return path.startswith("tests/") and path.endswith(".py") and path.split("/")[-1].startswith("test_")


def _committed_delta(repo, base, head):
    old, new = _tree(repo, base), _tree(repo, head)
    try:
        _git(repo, "merge-base", "--is-ancestor", base, head)
    except subprocess.CalledProcessError as exc:
        raise ValueError("base must be an ancestor of candidate revision") from exc
    changed = [name for name in sorted(set(old)|set(new)) if old.get(name) != new.get(name)]
    require(len(changed) <= MAX_CHANGES, "change count exceeds focused review bound; full suite required")
    old_changed = {n: old[n] for n in changed if n in old}
    new_changed = {n: new[n] for n in changed if n in new}
    total = sum(row["bytes"] for tree in (old_changed, new_changed) for row in tree.values())
    require(total <= MAX_CHANGED_BYTES, "changed payload exceeds review bound; full suite required")
    old_bytes = _batch_blobs(repo, old_changed) if old_changed else {}
    new_bytes = _batch_blobs(repo, new_changed) if new_changed else {}
    return old, new, changed, old_bytes, new_bytes, total


def _entry(row, raw):
    return {"git_blob": row["oid"], "bytes": row["bytes"], "mode": row["mode"], "sha256": digest(raw)}


def review(repo: Path, base: str, head: str):
    """Read committed blobs only; no checkout/test execution or subset release authority."""
    old, new, changed, old_bytes, new_bytes, total = _committed_delta(repo, base, head)
    list_rows, all_groups, all_categories, directly_changed = [], set(), set(), set()
    for path in changed:
        before = _entry(old[path], old_bytes[path]) if path in old else None
        after = _entry(new[path], new_bytes[path]) if path in new else None
        kind = ("added" if before is None else "deleted" if after is None else
                "mode_only" if before["sha256"] == after["sha256"] else "content_and_mode"
                if before["mode"] != after["mode"] else "content_modified")
        categories, groups = _classification(path)
        all_groups.update(groups)
        all_categories.update(categories)
        if _safe_test(path) and path in new:
            directly_changed.add(path)
        list_rows.append({"path": path, "kind": kind, "before": before, "after": after,
                          "categories": categories, "suggested_groups": groups})
    target_paths = set(directly_changed)
    for group in all_groups:
        target_paths.update(GROUPS[group])
    present = sorted(target_paths & new.keys())
    absent = sorted(target_paths - new.keys())
    relations = []
    for source, dependencies in sorted(RELATIONS.items()):
        if source not in changed:
            continue
        for dependent, relation in dependencies:
            relations.append({"trigger": source, "dependent": dependent, "relationship": relation,
                              "dependent_present_in_candidate": dependent in new,
                              "dependent_changed": dependent in changed,
                              "explicit_review_required": True})
    categories = sorted(all_categories)
    # A docs-only/no-change result does not authorize release or omit full tests.
    status = ("no_committed_changes" if not changed else "documentation_claim_review_only"
              if categories == ["documentation_claim_review"] else "developer_impact_review_required")
    result = {
        "schema": SCHEMA, "scope": "two_exact_local_committed_git_trees_developer_triage_only",
        "base_revision": base, "candidate_revision": head,
        "base_tree_identity_sha256": digest(canonical(old)), "candidate_tree_identity_sha256": digest(canonical(new)),
        "status": status, "changed_path_count": len(changed), "changed_logical_bytes_old_plus_new": total,
        "changes": list_rows, "categories": categories, "priority_test_groups": sorted(all_groups),
        "priority_python_test_paths_present": present, "priority_test_paths_absent_in_candidate": absent,
        "pin_relationship_reviews": relations,
        "deleted_test_paths": sorted(row["path"] for row in list_rows if row["kind"] == "deleted" and _safe_test(row["path"])),
        "full_release_validation_required": True,
        "assertions": {"test_execution_performed": False, "dependency_graph_complete": False,
                       "impacted_test_coverage_complete": False, "working_tree_validated": False,
                       "baseline_refresh_authorized": False, "release_authorized": False},
        "limitations": [
            "Public committed paths only; Git blob identifiers and exact changed byte SHA-256, not worktree bytes or signatures.",
            "Rename inference disabled; moves are delete plus add. Mode-only changes preserved.",
            "Priority paths are conservative static hints, not a complete dependency graph or pytest collection.",
            "Unknown/unmapped files, deletion, frozen pin changes or missing targeted tests require review, never test omission.",
            "Full release unit, leakage, web, public evidence and other existing checks remain required irrespective of triage.",
        ],
    }
    raw = canonical({**result, "content_sha256": digest(canonical(result))})+b"\n"
    require(len(raw) <= MAX_REPORT, "impact review receipt exceeds bound")
    return raw


def verify(repo, base, head, path, receipt_pin):
    observed = pinned_read(path, receipt_pin, MAX_REPORT)
    require(observed == review(repo, base, head), "committed source impact replay differs")
    return {"verified": True, "review_sha256": digest(observed), "full_release_validation_required": True}


def persist(path, raw):
    write_receipt(_checked_local_path(path, exists=False), raw)
