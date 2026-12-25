"""Portable execution recipe integration and fail-closed UI contracts."""
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "apps/web/src"


def read(path):
    return (SRC / path).read_text(encoding="utf-8")


def test_recipe_is_allowlisted_and_binds_exact_static_bytes():
    source = read("lib/executionRecipe.ts")
    assert "quantai.execution-recipe.v1" in source
    assert "engine_sha256" in source
    assert 'crypto.subtle.digest("SHA-256"' in source
    assert 'credentials:"omit",redirect:"error"' in source
    assert "exceeds pinned byte count" in source
    assert "duplicate or forbidden key" in read("lib/recipeJson.ts")
    assert "canonicalSettings(root.settings)" in source
    assert "Unsupported research recipe schema" in source


def test_import_is_reviewed_then_applied_with_no_implicit_network_access():
    source = read("components/ExecutionRecipeControls.tsx")
    assert 'type="file"' in source and "file.arrayBuffer()" in source
    assert "RECIPE_MAX_BYTES" in source
    assert "requireMatchingPanel(parseRecipe(text),panelId)" in source
    assert "recipeDifferences(settings,reviewed.settings)" in source
    assert "current results are unchanged" in source
    assert "Recipe changed after review" in source
    assert "disabled={!ready}" in source
    assert "imports never make network requests" in source


def test_recipe_exports_and_existing_aggregate_export_are_bound():
    source = read("components/ExecutionRecipeControls.tsx")
    workbench = read("components/ExecutionCapacityWorkbench.tsx")
    assert "verified&&!stale?createRecipe" in source
    assert "navigator.clipboard.writeText(output)" in source
    assert "URL.createObjectURL" in source and "URL.revokeObjectURL" in source
    assert "recipe:createRecipe(selected.id,settings)" in workbench
    assert "fetchVerifiedReturnPanel(selected.id" in workbench
    assert "resetVersion={resetVersion}" in workbench
    assert "setResetVersion(n=>n+1)" in workbench
