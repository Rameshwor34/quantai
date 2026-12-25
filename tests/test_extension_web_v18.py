"""Generated common-label paired-policy reference and web controls."""
from pathlib import Path

import pytest

from quantai.btcx.paired_threshold_bounds import exhaustive_synthetic_witness

ROOT = Path(__file__).resolve().parents[1] / "apps/web/src"


def test_paired_policy_python_reference():
    report = exhaustive_synthetic_witness()["aggregate_receipt"]
    assert report["pooled"]["feasible_assignments"] == 182
    assert report["pooled"]["feasible_count_configurations"] == 51
    f1 = report["pooled"]["paired_delta_b_minus_a"]["f1"]
    assert f1["min"] == pytest.approx(-.4475524475524475, abs=1e-12, rel=0)
    assert f1["max"] == pytest.approx(.2517482517482518, abs=1e-12, rel=0)
    assert report["decision_valid"] is False


def test_paired_policy_ui_uses_only_generated_fixed_counts():
    model = (ROOT / "lib/pairedPolicyWitness.ts").read_text(encoding="utf-8")
    component = (ROOT / "components/PairedPolicyWorkbench.tsx").read_text(encoding="utf-8")
    page = (ROOT / "app/btcx/page.tsx").read_text(encoding="utf-8")
    assert "<PairedPolicyWorkbench/>" in page and "<CorrectedGraphEvidence/>" in page
    assert "mask<256" in model and "configurations.add" in model
    assert "decision_valid:false" in model
    assert "undefined_assignments" in model and "naive_independent_difference" in model
    assert "disabled={stale}" in component and "disabled={lo>hi}" in component
    assert "Results and export withheld until applied" in component
    assert "not a real graph" in component
    assert "not confidence intervals" in component.lower()
