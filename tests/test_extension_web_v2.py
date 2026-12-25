"""User-facing wiring checks for the saved evidence workflow."""
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "apps" / "web" / "src"


def test_saved_compare_uses_manifest_validated_static_records():
    source = (SRC / "components" / "SavedComparison.tsx").read_text(encoding="utf-8")
    assert "Saved run comparison" in source
    assert "validateRunResponse(rec, summary.config, id)" in source
    assert "runs.find(r => r.run_id === id)" in source
    assert "AbortController" in source
    assert "result.a.run_id === selection?.a" in source


def test_comparison_exposes_chart_and_full_window_metric_limits():
    source = (SRC / "components" / "SavedComparison.tsx").read_text(encoding="utf-8")
    assert 'label="Saved net equity A and B over common sampled dates"' in source
    assert "Full-window B minus A metrics withheld" in source
    assert "never interpolated" in source
    assert "not a causal or significance estimate" in source
    assert 'scope="row"' in source and 'scope="col"' in source


def test_export_is_client_only_and_share_state_reloads():
    source = (SRC / "components" / "SavedComparison.tsx").read_text(encoding="utf-8")
    assert "URL.createObjectURL(new Blob" in source
    assert "comparisonExport(current.a, current.b, index)" in source
    assert "URL.revokeObjectURL" in source
    assert "savedSelection(window.location.search, runs)" in source
    assert "popstate" in source
    assert "window.history.replaceState" in source


def test_provenance_panel_rendered_from_catalog():
    for page in ["page.tsx", "method/page.tsx", "risk/page.tsx"]:
        assert "<EvidenceVersion index={index}" in (SRC / "app" / page).read_text(encoding="utf-8")
    source = (SRC / "components" / "EvidenceVersion.tsx").read_text(encoding="utf-8")
    assert "evidenceVersion(index, key)" in source
    assert "entry.note" in source
    assert "index.generated_at" in source


def test_seed_sensitivity_is_not_inferential():
    source = (SRC / "components" / "SavedComparison.tsx").read_text(encoding="utf-8")
    assert "seedSensitivity(runs, anchor)" in source
    assert "not a confidence interval" in source
    assert "seeds.points.map" in source
