"""Corrected registered H3 report separated from historical JSON."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "apps/web/src"


def test_corrected_report_and_historical_surfaces():
    for route in ("method", "btcx", "evidence"):
        assert "<CorrectedGraphEvidence/>" in (ROOT / f"app/{route}/page.tsx").read_text(encoding="utf-8")
    component = (ROOT / "components/CorrectedGraphEvidence.tsx").read_text(encoding="utf-8")
    model = (ROOT / "lib/correctedGraphEvidence.ts").read_text(encoding="utf-8")
    assert "Both registered windows: H3 not rejected" in component
    assert "Unreported" in component
    assert "not a causal effect" in component
    assert "own scale" in component
    assert "not equivalence" in model
    assert "no prospective holdout" in model.lower()
    assert "ec4935e4669810d223c974dbe6b530d330e93031" in model
    assert "historical M280 checkpoint was pending" in (
        ROOT / "components/CommandPlanBuilder.tsx"
    ).read_text(encoding="utf-8")
