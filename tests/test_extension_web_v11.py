"""Pinned 400-milestone research readiness presentation."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "apps/web/src"


def test_pinned_matrix_and_reproducible_state_disclosure():
    model = (ROOT / "lib/evidenceAudit.ts").read_text(encoding="utf-8")
    page = (ROOT / "components/ResearchAudit.tsx").read_text(encoding="utf-8")
    assert "31526050dd2643fe6780f1ef384964464991fe47" in model
    assert "400 milestone registers" in page
    assert "DOCS.slice(0,REGISTER_COUNT)" in page
    assert "ZERO strict verified-declared adjusted-basis" in model
    assert "20/30 pairs" in model and "No verdict" in model
    assert "Primary H4 unchanged" in model
    assert "strict-prior arcs 0" in model
    assert "81 exact, 12 drift" in model
    assert 'label="Readiness state"' in page
    assert "data-readiness-state={row.state}" in page
    assert "Next prerequisite" in page
    assert "not a live readiness score" in page
    assert "READINESS.flatMap" in model
