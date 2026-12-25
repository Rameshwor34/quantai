"""Acceptance checks for the web evidence and accessibility contracts."""

from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "apps" / "web" / "src"


def read(name: str) -> str:
    return (SRC / name).read_text(encoding="utf-8")


def test_request_identity_and_timeout_guards_are_wired():
    data = read("lib/data.ts")
    assert "AbortController" in data and "Request timed out" in data
    assert data.count("return validateRunResponse(") == 2
    assert data.count("return validateRiskResponse(") == 2


def test_dates_and_graph_drift_marker_use_identical_categories():
    assert "data: dates" in read("lib/charts.ts")
    btcx = read("app/btcx/page.tsx")
    assert "xAxis: `t=${driftStep}`" in btcx and "driftVisible" in btcx
    assert "steps.map((s) => `t=${s}`)" in btcx


def test_graph_has_keyboard_selection_and_no_webgl_path():
    assert "Inspect node (keyboard and mouse)" in read("app/btcx/page.tsx")
    assert "visibleNodes.map" in read("app/btcx/page.tsx")
    assert "without WebGL" in read("components/GraphView.tsx")


def test_charts_have_numeric_alternative_tables():
    ui = read("components/Ui.tsx")
    assert "function EvidenceTable" in ui
    assert "<caption" in ui and 'scope="col"' in ui and "overflow-x-auto" in ui
    assert "equity curve observations" in read("app/page.tsx")
    assert "portfolio weight values" in read("app/risk/page.tsx")


def test_pending_and_failed_results_are_identified():
    assert "Showing previous result" in read("app/risk/page.tsx")
    assert "The latest request failed" in read("app/page.tsx")
    assert "aria-pressed={active}" in read("components/Ui.tsx")
    assert "prefers-reduced-motion: reduce" in read("app/globals.css")


def test_not_run_is_not_misrepresented_as_a_failed_decision():
    assert "does not establish equivalence" in read("app/evidence/page.tsx")
    assert "verdict gate: not run" in read("app/page.tsx")
    assert "fmtProbability(h4.p_value" in read("app/mine/page.tsx")


def test_historical_snapshot_provenance_is_visible():
    for page in ("page.tsx", "evidence/page.tsx", "btcx/page.tsx", "mine/page.tsx"):
        source = read("app/" + page)
        assert "<SnapshotNotice>" in source and "predate milestones M01-M40" in source
        assert "not been rerun" in source
    assert "Static Risk Studio results use synthetic" in read("app/risk/page.tsx")
