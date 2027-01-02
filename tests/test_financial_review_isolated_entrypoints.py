"""Every added review CLI runs from a checkout in isolated Python."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = (
    "audit_bls_archive_vintage_crosswalk",
    "audit_bls_document_clock_review",
    "audit_bls_release_gap_surprise",
    "audit_counterparty_recovery_review",
    "audit_filing_text_admission",
    "audit_garch_conditional_review",
    "audit_h10_methodology_vintages",
    "audit_h10_weight_rounding_sensitivity",
    "audit_historical_curve_scenario_review",
    "audit_historical_joint_factor_review",
    "audit_paired_metric_intervals",
    "audit_pretrained_forecast_boundary",
    "audit_reference_era_stability",
    "audit_reference_model_interpretation",
    "audit_sdk_archive_lifecycle",
    "audit_shared_volume_horizon",
    "benchmark_reference_compute_tradeoff",
    "plan_bls_proxy_precision",
    "review_asset_class_benchmark_plan",
    "review_bls_prospective_proxy",
)


@pytest.mark.parametrize("name", SCRIPTS)
def test_isolated_checkout_help(name, tmp_path):
    result = subprocess.run(
        [sys.executable, "-I", "-B", str(ROOT / "scripts" / f"{name}.py"), "--help"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert "usage:" in result.stdout.lower()
    assert list(tmp_path.iterdir()) == []
