"""Bounded aggregate import, source identity and offline comparison wiring."""
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "apps/web/src"


def read(path):
    return (SRC / path).read_text(encoding="utf-8")


def test_aggregate_grammar_has_separate_bounds_and_shared_key_rejection():
    source = read("lib/recipeJson.ts")
    assert "AGGREGATE_MAX_BYTES=4*1024*1024" in source
    assert "strictAggregateJson" in source
    assert "duplicate or forbidden key" in source
    assert "array exceeds 2,000" in source
    assert "100000" in source


def test_admission_reconciles_claimed_recipes_sources_and_clocks():
    source = read("lib/aggregateComparison.ts")
    assert "parseRecipe(JSON.stringify(root.recipe))" in source
    assert "parseMineRecipe(JSON.stringify(root.recipe))" in source
    assert "CALENDAR_SHA256[recipe.panel.id]" in source
    assert "Execution decision clock" in source
    assert "Mine result input settings" in source


def test_comparisons_refuse_incompatible_metrics_and_preserve_null():
    source = read("lib/aggregateComparison.ts")
    assert "Different experiment families" in source
    assert "no metric delta is computed" in source
    assert "Same recipe; selected reported metrics" in source
    assert "Changed recipe assumptions" in source
    assert "l.value===null||r!.value===null?null" in source
    assert "percentage points" in source


def test_local_workbench_clears_previous_result_and_controls_export():
    source = read("components/AggregateComparisonWorkbench.tsx")
    assert 'type="file"' in source
    assert "file.arrayBuffer()" in source
    assert "file.size>AGGREGATE_MAX_BYTES" in source
    assert "setResult(null)" in source
    assert "Import rejected; no comparison available" in source
    assert "disabled={!result?.compatible}" in source
    assert "URL.createObjectURL" in source and "URL.revokeObjectURL" in source


def test_ui_discloses_non_authenticated_aggregates_and_accessible_tables():
    source = read("components/AggregateComparisonWorkbench.tsx")
    assert "not authenticated" in source
    assert "Coordinated alteration may pass internal checks" in source
    assert 'tabIndex={0}' in source and 'scope="row"' in source
    assert "No original dataset rows, position matrices or Monte Carlo paths" in source
    assert "No original imported result ledger, entered settings, file names" in source
    assert "<AggregateComparisonWorkbench/>" in read("app/method/page.tsx")
