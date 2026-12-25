"""Methodology witness explorer distinguishes exact source scope and avoids pooling."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "apps/web/src"


def test_methodology_explorer_controls_and_scope():
    model = (ROOT / "lib/methodologyEvidence.ts").read_text(encoding="utf-8")
    component = (ROOT / "components/MethodologyEvidence.tsx").read_text(encoding="utf-8")
    page = (ROOT / "app/method/page.tsx").read_text(encoding="utf-8")
    assert "<MethodologyEvidence/>" in page
    assert "2110c761b18f64cc2f819cd7f550f167c342684f" in model
    assert "actual local metadata audit" in model and "generated controlled fixture" in model
    assert "do not pool rows or rank methods across studies" in component
    assert 'scope="row"' in component and 'scope="col"' in component
    assert 'role="status" aria-live="polite"' in component
    assert "Interpretation conditions and limits" in component
    assert "not independently rehashed" in component
    assert "No studies run in the browser" in component
    assert "Download selected study excerpt" in component
    assert "setId(studiesFor(value)[0].id)" in component
