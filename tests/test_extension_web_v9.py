"""Mine recipe safety, identity and A/B workflow integration."""
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "apps/web/src"


def read(path):
    return (SRC / path).read_text(encoding="utf-8")


def test_mine_recipe_pins_both_source_files_model_and_assumptions():
    source = read("lib/mineRecipe.ts")
    assert "quantai.mine-operating-recipe.v1" in source
    assert "simulation_sha256" in source and "scenario_sha256" in source
    assert "MINE_MODEL_FINGERPRINT" in source and "MINE_ASSUMPTIONS" in source
    assert "root.model_fingerprint!==MINE_MODEL_FINGERPRINT" in source
    assert "exactValues(root.model,MINE_MODEL" in source
    assert "exactValues(root.assumptions,MINE_ASSUMPTIONS" in source


def test_shared_strict_parser_rejects_prototype_duplicate_and_unknown_keys():
    mine = read("lib/mineRecipe.ts")
    execution = read("lib/executionRecipe.ts")
    shared = read("lib/recipeJson.ts")
    assert 'from "./recipeJson"' in mine and 'from "./recipeJson"' in execution
    assert "strictRecipeJson(text)" in mine
    assert "duplicate or forbidden key" in shared
    assert "RECIPE_MAX_BYTES=8192" in shared
    assert "validateScenario(s)" in mine


def test_mine_import_is_staged_and_does_not_replace_applied_results_silently():
    source = read("components/MineRecipeControls.tsx")
    assert 'type="file"' in source and "file.arrayBuffer()" in source
    assert "mineRecipeDifferences(applied,preview)" in source
    assert "current results are unchanged" in source
    assert "Mine recipe changed after review" in source
    assert "disabled={!ready}" in source
    assert "imports never make network requests" in source.lower()


def test_mine_stale_reset_export_and_local_reproduction_guide():
    source = read("components/MineRecipeControls.tsx")
    workbench = read("components/MineScenarioComparison.tsx")
    assert "const current=stale?null:createMineRecipe" in source
    assert "navigator.clipboard.writeText(output)" in source
    assert "URL.createObjectURL" in source and "URL.revokeObjectURL" in source
    assert "resetVersion={resetVersion}" in workbench and "setResetVersion(n=>n+1)" in workbench
    assert "recipe:createMineRecipe(applied.a,applied.b)" in workbench
    assert "downloadPortableRecipeGuide" in source and "downloadPortableRecipeGuide" in read(
        "components/ExecutionRecipeControls.tsx"
    )
