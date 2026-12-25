"""Independent graph-summary verifier controls and scope."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "apps/web/src"


def test_summary_local_verification_and_export():
    model = (ROOT / "lib/registeredGraphSummary.ts").read_text(encoding="utf-8")
    component = (ROOT / "components/RegisteredGraphSummaryVerifier.tsx").read_text(encoding="utf-8")
    parent = (ROOT / "components/CorrectedGraphEvidence.tsx").read_text(encoding="utf-8")
    assert "<RegisteredGraphSummaryVerifier/>" in parent
    assert "dffd798471450d062b3f47c39b30758ead9b1b08" in model
    assert "strictAggregateJson" in model and "SUMMARY_BYTES=5790" in model
    assert "T_CRITICAL=2.7764451051977987" in model
    assert "gaps.length-1" in model and "H3 arithmetic mismatch" in model
    assert "Ranked model arithmetic mismatch" in model
    assert "ticket!==generation.current" in component and "setResult(null)" in component
    assert "not independently regenerated here" in component
    assert "no filename or raw inputs" in component
    assert "No operational AML or equivalence claim" in component
