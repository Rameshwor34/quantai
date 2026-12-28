"""Release evidence, accessible fallback and bounded table presentation."""
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "apps/web/src"


def read(path):
    return (SRC / path).read_text(encoding="utf-8")


def test_both_replays_are_reported_as_synthetic_with_separate_heuristic_class():
    audit = read("lib/evidenceAudit.ts")
    component = read("components/ResearchAudit.tsx")
    assert "CRYPTO_REPLAY_RECEIPT" in audit
    assert "CRYPTO_REPLAY_ROWS" in audit
    assert 'category:"real_heuristic"' in audit
    assert "--markets crypto --prior-trials 648" in audit
    assert "520 milestone registers" in component
    assert "Crypto corrected" in component
    assert "Neither is a new untouched or real-market validation" in component


def test_evidence_tables_are_lazy_paged_and_keyboard_scrollable():
    source = read("components/Ui.tsx")
    assert "onToggle={e=>setExpanded(e.currentTarget.open)}" in source
    assert "{expanded ? <>" in source
    assert "rows.slice(start,end)" in source
    assert "Previous rows" in source and "Next rows" in source
    assert 'tabIndex={0} role="region"' in source


def test_canvas_renderer_failure_keeps_native_numeric_fallback():
    source = read("components/EChart.tsx")
    assert "chartValueRows(option)" in source
    assert "Chart renderer is unavailable" in source
    assert "aria-hidden={renderError||undefined}" in source
    assert "<EvidenceTable" in source
    assert "prefers-reduced-motion: reduce" in source


def test_mobile_navigation_closes_on_escape_and_restores_focus():
    source = read("components/SiteHeader.tsx")
    assert 'aria-controls="mobile-navigation"' in source
    assert 'e.key==="Escape"' in source
    assert "menuButton.current?.focus({preventScroll:true})" in source
    assert "if(directoryOpen.current)return;" in source
    assert 'document.getElementById("content")?.focus({preventScroll:true})' in source


def test_malformed_catalog_retry_and_fail_closed_error_view():
    source = read("lib/data.ts")
    assert "validateIndex(await fetchJson" in source
    assert "validateExampleGraph(await fetchJson" in source
    assert "validateBtcxMetrics(await fetchJson" in source
    evidence = read("app/evidence/page.tsx")
    assert "controller.abort()" in evidence and "onRetry={()=>setAttempt" in evidence
    assert "No result from this failed view should be interpreted as evidence" in read("app/error.tsx")
