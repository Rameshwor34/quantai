"""Read-only release preflight against the actual pinned Git tree, never raw data."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path, PurePosixPath

from quantai.research.evidence_bundle import FIXED_DOCS, REVISION, _strict_json, build_bundle, verify_bundle
from quantai.research.root_license_indicator import (
    MAX_ROOT_TEXT,
    conventional_root_names,
    review_root_license,
)

PUBLIC = "apps/web/public/data/"
RECEIPT = "reports/public_artifact_receipt.json"
MAX_FILE = 16 * 1024 * 1024
MAX_TREE = 100 * 1024 * 1024
RAW_SUFFIXES = {".parquet", ".csv", ".pkl", ".pickle", ".pt", ".pth", ".onnx", ".safetensors", ".zip", ".tar", ".gz"}
REQUIRED_CLI = (
    "scripts/audit_campaign_artifacts.py", "scripts/compare_campaign_market.py",
    "scripts/audit_crypto_admission.py", "scripts/run_execution_study.py",
    "scripts/audit_aggregate_risk.py", "scripts/audit_btcx_campaign.py",
    "scripts/replay_quantai.py", "scripts/build_evidence_bundle.py",
)


ADDITIONAL_CLI = (
    "scripts/audit_crypto_peg_proxy.py", "scripts/run_checkpoint_study.py",
    "scripts/audit_risk_family.py", "scripts/audit_btcx_baselines.py",
    "scripts/audit_btcx_policy.py", "scripts/verify_research_release.py",
    "scripts/audit_equity_reconstruction.py", "scripts/run_econometric_control.py",
    "scripts/audit_allocator_execution.py", "scripts/audit_btcx_controlled_drift.py",
    "scripts/audit_graph_aggregate.py", "scripts/build_local_package.py",
    "scripts/audit_equity_basis_sensitivity.py", "scripts/audit_posthoc_robustness.py",
    "scripts/audit_robust_allocation.py", "scripts/audit_btcx_feature_provenance.py",
    "scripts/audit_dependencies.py",
    "scripts/audit_provider_attestation.py", "scripts/recover_campaign_development.py",
    "scripts/audit_mine_economic_risk.py", "scripts/resume_btcx_registered.py",
    "apps/api/research_recipe.py",
    "scripts/build_attested_equity_panel.py", "scripts/materialize_development_artifact.py",
    "scripts/audit_h4_robustness.py", "scripts/audit_btcx_structural_drift.py",
    "scripts/audit_registered_checkpoint.py",
    "scripts/replay_equity_asof.py", "scripts/run_prospective_fixture.py",
    "scripts/audit_h4_intervals.py", "scripts/audit_btcx_calibration_receipt.py",
    "scripts/snapshot_observed_runtime.py",
    "scripts/verify_test_receipt.py",
    "scripts/build_equity_causal_dataset.py", "scripts/run_experiment_plan.py",
    "scripts/audit_robust_certificates.py", "scripts/audit_btcx_family_sensitivity.py",
    "scripts/verify_test_selection.py", "scripts/verify_test_skip_policy.py", "scripts/audit_equity_supervised_admission.py",
    "scripts/run_inference_calibration.py", "scripts/audit_mine_liquidity.py",
    "scripts/audit_btcx_aggregate_feasibility.py",
    "scripts/verify_registered_graph_summary.py", "scripts/audit_crypto_completion_sensitivity.py",
    "scripts/run_selection_optimism.py", "scripts/audit_dependence_bounds.py",
    "scripts/audit_btcx_unknown_calibration.py",
    "scripts/audit_npm_lock.py", "scripts/audit_equity_missingness_bounds.py",
    "scripts/run_panel_estimands.py", "scripts/audit_path_order_risk.py",
    "scripts/audit_btcx_paired_threshold_bounds.py",
    "scripts/export_dependency_inventory.py", "scripts/audit_equity_membership_vintage.py",
    "scripts/run_equivalence_calibration.py", "scripts/audit_turnover_budget.py",
    "scripts/audit_btcx_budget_robustness.py",
    "scripts/audit_equity_restatement_footprint.py", "scripts/run_anytime_monitoring.py",
    "scripts/audit_fillability_bounds.py", "scripts/audit_mine_breakeven_bounds.py",
    "scripts/verify_research_claims.py", "scripts/audit_crypto_source_identity_sensitivity.py",
    "scripts/run_probability_shift.py", "scripts/audit_target_distance_bounds.py",
    "scripts/audit_mine_availability_alignment.py",
    "scripts/build_reviewer_packet.py", "scripts/audit_crypto_volume_rank_robustness.py",
    "scripts/run_selective_abstention.py", "scripts/audit_multibar_execution.py",
    "scripts/audit_btcx_as_issued_graph.py",
    "scripts/audit_crypto_joint_rank_availability.py", "scripts/run_conformal_shift.py",
    "scripts/audit_covariance_stability.py", "scripts/audit_btcx_as_issued_conformal.py",
    "scripts/audit_btc_monthly_availability.py", "scripts/run_joint_forecast_dependence.py",
    "scripts/audit_h4_nested_inference.py", "scripts/audit_btcx_selection_weighting.py",
    "scripts/build_synthetic_annex.py", "scripts/compare_synthetic_annexes.py",
    "scripts/audit_equity_vendor_notional_compatibility.py", "scripts/run_rank_reliability.py",
    "scripts/audit_missing_tail_bounds.py", "scripts/audit_btcx_cluster_selection.py",
    "scripts/audit_equity_supervised_cohort_coverage.py", "scripts/run_conditional_forecast_ability.py",
    "scripts/audit_es_attribution.py", "scripts/audit_btcx_community_transfer.py",
    "scripts/audit_cli_startup.py",
    "scripts/audit_btc_minute_daily_observability.py", "scripts/run_rare_tail_verification.py",
    "scripts/audit_nested_tail_risk.py", "scripts/audit_btcx_ranking_prevalence.py",
    "scripts/verify_extension_claims.py",
    "scripts/audit_equity_spy_weight_observability.py", "scripts/run_missing_label_comparison.py",
    "scripts/audit_tv_tail_ambiguity.py", "scripts/audit_btcx_topology_uncertainty.py",
    "scripts/build_public_source_package.py",
    "scripts/audit_equity_delisted_archive_admission.py", "scripts/run_feature_attribution_controls.py",
    "scripts/audit_wasserstein_tail.py", "scripts/audit_btcx_linkage_uncertainty.py",
    "scripts/audit_treasury_macro.py", "scripts/validate_external_strategy.py",
    "scripts/paper_replay.py", "scripts/audit_ecb_reference_fx.py",
    "scripts/audit_commercial_sources.py",
    "scripts/audit_worldbank_commodity.py", "scripts/audit_multicurrency_valuation.py",
    "scripts/validate_external_forecasts.py", "scripts/build_local_evidence_dossier.py",
    "scripts/audit_global_factor_source.py", "scripts/audit_quote_stream.py",
    "scripts/build_local_evidence_dossier_v2.py", "scripts/validate_private_portfolio.py",
    "scripts/audit_bis_policy_rates.py", "scripts/audit_forward_paper.py",
    "scripts/audit_commodity_forecast.py", "scripts/run_generated_onboarding_pilot.py",
    "scripts/audit_macro_fx_alignment.py", "scripts/audit_forward_checkpoint.py",
    "scripts/audit_fx_reference_forecast.py", "scripts/run_private_validation_project.py",
    "scripts/intake_equity_curve.py", "scripts/audit_multi_paper.py",
    "scripts/validate_private_portfolio_stress.py", "scripts/render_private_project_review.py",
    "scripts/intake_executed_fills.py", "scripts/audit_multi_paper_stress.py",
    "scripts/review_private_portfolio_stress.py", "scripts/audit_global_macro_risk.py",
    "scripts/audit_multi_paper_tca.py", "scripts/run_design_partner_acceptance.py",
    "scripts/audit_regional_factor_risk.py",
    "scripts/audit_private_market_ohlcv.py", "scripts/audit_paper_risk.py",
    "scripts/build_buyer_evaluation_kit.py", "scripts/audit_treasury_curve_research.py",
    "scripts/audit_paper_export.py", "scripts/review_buyer_readiness.py",
    "scripts/audit_cftc_position_source.py",
    "scripts/audit_private_cftc_bridge.py", "scripts/review_paper_export.py",
    "scripts/collect_ux_task_experiment.py", "scripts/audit_cftc_position_panel.py",
    "scripts/audit_private_session_ledger.py", "scripts/audit_paper_transport.py",
    "scripts/benchmark_buyer_capability.py", "scripts/audit_cftc_current_bridge.py",
    "scripts/audit_paper_incident_recovery.py", "scripts/preview_buyer_evidence.py",
    "scripts/audit_bls_macro_source.py",
    "scripts/intake_private_portfolio_tables.py", "scripts/audit_paper_microstructure.py",
    "scripts/review_source_rights.py", "scripts/audit_cftc_oi_ridge.py",
    "scripts/audit_paper_queue_stress.py", "scripts/calculate_pilot_unit_economics.py",
    "scripts/audit_oil_reference_witness.py",
    "scripts/run_buyer_pilot_scorecard.py", "scripts/audit_asia_pacific_reference_quality.py",
    "scripts/audit_private_portfolio_snapshot_bridge.py", "scripts/audit_paper_status_reconciliation.py",
    "scripts/audit_static_package_acceptance.py", "scripts/audit_treasury_cftc_regime_coverage.py",
    "scripts/audit_paper_cross_venue_exposure.py",
    "scripts/run_founder_discovery_register.py", "scripts/audit_treasury_current_coverage.py",
    "scripts/preflight_private_import.py", "scripts/audit_paper_operational_acceptance.py",
    "scripts/audit_paper_provider_readonly.py", "scripts/audit_sovereign_cross_market.py",
    "scripts/review_rights_decision.py", "scripts/review_validation_change_control.py",
    "scripts/audit_canada_reference_coverage.py", "scripts/build_generated_trial_bundle.py",
    "scripts/review_intake_validation_handoff.py", "scripts/audit_paper_activity_readonly.py",
    "scripts/audit_cftc_macro_ridge_exploratory.py", "scripts/diagnose_trial_installation.py",
    "scripts/audit_paper_statement_windows.py",
    "scripts/cftc_prospective_registry.py", "scripts/review_trial_evaluation.py",
    "scripts/run_sdk_local_jobs.py", "scripts/audit_paper_statement_revision.py",
    "scripts/review_dependency_advisories.py", "scripts/audit_macro_evidence_calibration.py",
    "scripts/review_runtime_equivalence.py", "scripts/audit_paper_evidence_chain.py",
    "scripts/review_dependency_candidate.py", "scripts/audit_cftc_oi_interval.py",
    "scripts/audit_paper_admission_fence.py",
    "scripts/audit_nyfed_funding_reference.py", "scripts/audit_paper_admission_journal.py",
    "scripts/review_trial_activation.py", "scripts/archive_sdk_job_run.py",
    "scripts/audit_boe_monthly_spot_reference.py", "scripts/bridge_separate_returns.py",
    "scripts/onboard_separate_daily_returns.py", "scripts/audit_paper_tiered_fee_parity.py",
    "scripts/compare_return_workflows.py", "scripts/audit_singapore_monetary_survey.py",
    "scripts/exchange_sdk_job_status.py", "scripts/audit_paper_action_entitlement.py",
    "scripts/demo_generated_return_journey.py", "scripts/audit_fed_h10_broad_reference.py",
    "scripts/compare_sdk_status_snapshots.py", "scripts/audit_paper_settlement_boundary.py",
    "scripts/present_generated_product_overview.py", "scripts/audit_tic_treasury_holdings.py",
    "scripts/demo_generated_validation_api.py", "scripts/audit_paper_borrow_evidence.py",
    "scripts/run_generated_evaluator_challenges.py", "scripts/audit_tic_prior_context.py",
    "scripts/capture_generated_validation_wire.py", "scripts/audit_paper_collateral_haircut.py",
    "scripts/compare_openstatz_generated.py", "scripts/audit_tic_stock_flow_disagreement.py",
    "scripts/review_generated_api_schema.py", "scripts/audit_paper_cash_funding_review.py",
    "scripts/benchmark_native_strategy_capacity.py", "scripts/audit_btc_regional_factor_attribution.py",
    "scripts/review_sdk_resource_budget.py", "scripts/audit_paper_post_outflow_valuation.py",
    "scripts/audit_ff_industry_weighting_context.py", "scripts/build_current_return_trial_bundle.py",
    "scripts/run_sdk_guarded_generated.py", "scripts/audit_paper_pending_mark_brackets.py",
    "scripts/audit_ff_industry_prior_covariance.py", "scripts/diagnose_return_trial_support.py",
    "scripts/run_sdk_generated_acceptance.py", "scripts/prepare_sdk_generated_acceptance.py",
    "scripts/audit_paper_settlement_revisions.py",
    "scripts/audit_sec_fundamentals_admission.py", "scripts/build_return_trial_onboarding_dossier.py",
    "scripts/run_sdk_acceptance_ci.py", "scripts/audit_paper_replace_lineage.py",
    "scripts/audit_commodity_breadth_context.py", "scripts/build_generated_validation_lab.py",
    "scripts/run_sdk_extracted_source_ci.py", "scripts/audit_paper_session_tif_evidence.py",
    "scripts/audit_btc_factor_placebo.py", "scripts/manage_reviewer_handoff_record.py",
    "scripts/audit_paper_fx_cash_settlement.py", "scripts/review_forecast_numerical_portability.py",
    "scripts/audit_cpi_commodity_delay.py", "scripts/triage_generated_review.py",
    "scripts/audit_paper_market_state_evidence.py", "scripts/review_release_diff_impact.py",
    "scripts/audit_cpi_regime_negative_control.py", "scripts/probe_product_scope_readiness.py",
    "scripts/audit_paper_futures_variation.py", "scripts/review_stdlib_source_portability.py",
    "scripts/audit_btc_factor_residual_scale.py", "scripts/review_runtime_remediation.py",
    "scripts/audit_paper_option_expiry.py", "scripts/review_release_test_handoff.py",
    "scripts/audit_btc_tail_missingness.py", "scripts/select_private_pilot_scope.py",
    "scripts/audit_paper_cash_loan_accrual.py", "scripts/review_docs_only_release_ancestry.py",
    "scripts/audit_funding_basis_scale.py", "scripts/launch_selected_private_pilot.py",
    "scripts/audit_paper_dividend_distribution.py", "scripts/review_release_evidence_ledger.py",
    "scripts/audit_cross_session_alignment.py",
    "scripts/backup_private_pilot_outputs.py",
    "scripts/audit_paper_stock_lot_evidence.py",
    "scripts/review_ci_source_policy_drift.py",
    "scripts/audit_ecb_monthly_cross_aggregation.py",
    "scripts/build_private_pilot_navigation.py",
    "scripts/audit_paper_lot_ledger_bridge.py",
    "scripts/review_wheel_rights_boundary.py",
    "scripts/audit_ff_annual_rounding.py",
    "scripts/build_pilot_interpretation_exercise.py",
)


def _git(repo: Path, *args: str, stdin: bytes | None = None) -> bytes:
    return subprocess.run(["git", *args], cwd=repo, input=stdin, capture_output=True,
                          check=True, timeout=60).stdout


def inspect_tree(repo: Path, revision: str) -> dict:
    if not REVISION.fullmatch(revision) or _git(repo, "rev-parse", f"{revision}^{{commit}}").decode().strip() != revision:
        raise ValueError("exact full Git revision required")
    tree = {}
    seen_folded = set()
    for entry in _git(repo, "ls-tree", "-rlz", revision).split(b"\0"):
        if not entry:
            continue
        desc, name = entry.split(b"\t", 1)
        path = name.decode()
        mode, kind, oid, size = desc.decode().split()
        pure = PurePosixPath(path)
        if path.casefold() in seen_folded:
            raise ValueError("duplicate or case-colliding tracked path")
        seen_folded.add(path.casefold())
        if (kind != "blob" or mode not in {"100644", "100755"} or pure.is_absolute()
                or any(part in {"", ".", ".."} for part in path.split("/")) or "\\" in path):
            raise ValueError("unsafe tracked file type/path")
        if ((path.startswith("data/") and path != "data/manifest.yaml")
                or path.startswith(("artifacts/", ".venv/"))
                or any(part in {"node_modules", "__pycache__", ".next"} for part in pure.parts)
                or pure.suffix.lower() in RAW_SUFFIXES
                or (pure.name.startswith(".env") and pure.name != ".env.example")):
            raise ValueError(f"unexpected raw data, build, model or environment file: {path}")
        n = int(size)
        if not 0 <= n <= MAX_FILE:
            raise ValueError(f"tracked file exceeds release bound: {path}")
        tree[path] = {"oid": oid, "bytes": n}
    if not FIXED_DOCS <= tree.keys() or sum(row["bytes"] for row in tree.values()) > MAX_TREE:
        raise ValueError("release docs missing or tree too large")
    return tree


def _batch_blobs(repo: Path, paths: dict) -> dict[str, bytes]:
    """Read trusted Git blob IDs in one bounded subprocess, without checkout transformations."""
    stdin = b"".join(row["oid"].encode() + b"\n" for row in paths.values())
    raw = _git(repo, "cat-file", "--batch", stdin=stdin)
    offset = 0
    contents = {}
    for path, row in paths.items():
        end = raw.index(b"\n", offset)
        oid, kind, count = raw[offset:end].decode().split()
        n = int(count)
        if oid != row["oid"] or kind != "blob" or n != row["bytes"]:
            raise ValueError("Git batch blob identity mismatch")
        start = end+1
        if raw[start+n:start+n+1] != b"\n":
            raise ValueError("truncated Git blob")
        contents[path] = raw[start:start+n]
        offset = start+n+1
    if offset != len(raw):
        raise ValueError("unexpected Git batch data")
    return contents


def committed_public_receipt(repo: Path, tree: dict) -> dict:
    files = {p: row for p, row in tree.items() if p.startswith(PUBLIC)}
    if not files or RECEIPT not in tree:
        raise ValueError("public receipt files missing")
    contents = _batch_blobs(repo, {**files, RECEIPT: tree[RECEIPT]})
    receipt = _strict_json(contents.pop(RECEIPT))
    entries = {p.removeprefix(PUBLIC): {"bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()}
               for p, blob in sorted(contents.items())}
    if (entries != receipt["files"] or receipt["file_count"] != len(entries)
            or any(not p.endswith(".json") for p in entries)):
        raise ValueError("committed Git public artifact bytes do not match receipt")
    canonical = json.dumps(entries, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    if hashlib.sha256(canonical).hexdigest() != receipt["snapshot_sha256"]:
        raise ValueError("committed receipt snapshot digest mismatch")
    return {"file_count": len(entries), "snapshot_sha256": receipt["snapshot_sha256"]}


def offline_help_smoke(repo: Path, revision: str) -> dict:
    if (_git(repo, "status", "--porcelain") or
            _git(repo, "rev-parse", "HEAD").decode().strip() != revision):
        raise ValueError("CLI smoke requires clean matching checkout")
    allowed_env = {"PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "TMPDIR", "HOME",
                   "USERPROFILE", "LOCALAPPDATA", "APPDATA", "SYSTEMDRIVE", "PATHEXT", "LANG", "LC_ALL"}
    env = {k: v for k, v in os.environ.items() if k.upper() in allowed_env}
    env.update(PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    if len(set(REQUIRED_CLI + ADDITIONAL_CLI)) != len(REQUIRED_CLI + ADDITIONAL_CLI):
        raise ValueError("duplicate CLI smoke entry")
    completed = []
    for name in (*REQUIRED_CLI, *(n for n in ADDITIONAL_CLI if (repo / n).is_file())):
        result = subprocess.run([sys.executable, "-B", name, "--help"], cwd=repo, env=env,
                                capture_output=True, timeout=40, check=False)
        if result.returncode or b"usage:" not in result.stdout.lower():
            raise ValueError(f"offline CLI help failed: {name}")
        completed.append(name)
    if (repo / "src/quantai/cli.py").is_file():
        cli = subprocess.run([sys.executable, "-B", "-m", "quantai.cli", "--help"], cwd=repo,
                             env={**env, "PYTHONPATH": str(repo / "src")}, capture_output=True,
                             timeout=40, check=False)
        if cli.returncode or b"usage:" not in cli.stdout.lower():
            raise ValueError("packaged CLI help failed")
        completed.append("python -m quantai.cli")
    return {"passed": len(completed), "commands": completed, "scope": "entrypoint import/argument parser smoke only"}


def release_preflight(repo: Path, revision: str, *, smoke: bool = False) -> dict:
    tree = inspect_tree(repo, revision)
    receipt = committed_public_receipt(repo, tree)
    evidence = verify_bundle(build_bundle(repo, revision))
    if evidence["public_artifact_snapshot_sha256"] != receipt["snapshot_sha256"]:
        raise ValueError("bundle and committed receipt disagree")
    names = conventional_root_names(tree)
    small = {p: tree[p] for p in names if tree[p]["bytes"] <= MAX_ROOT_TEXT}
    candidates = _batch_blobs(repo, small) if small else {}
    license_review = review_root_license(tree, candidates.__getitem__)
    missing = [p for p in REQUIRED_CLI if p not in tree]
    if missing:
        raise ValueError("documented research CLI missing")
    return ({"scope": "pinned repository release preflight, not scientific or legal clearance",
            "revision": revision, "tracked_files": len(tree), "tracked_bytes": sum(v["bytes"] for v in tree.values()),
            "public_artifacts": receipt, "documentation_bundle_sha256": evidence["sha256"],
            "documented_milestones": evidence["documented_milestones"],
            "pending_milestones": evidence["pending_milestones"],
            "license_file_present": license_review["root_text_candidate_present"],
            "root_license_indicator": license_review,
            "commercial_distribution_authorized": False, "release_authorized": False, "legal_clearance": False,
            "release_warnings": license_review["warnings"],
            "offline_help_smoke": offline_help_smoke(repo, revision) if smoke else None} |
            ({"registered_graph_summary": evidence["registered_graph_summary"]}
             if "registered_graph_summary" in evidence else {}))
