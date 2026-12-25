"""Python source fixture parity and independent prefix UI contract."""
from pathlib import Path

import pytest

from quantai.validate.anytime_monitoring import REGIMES, generate_path, monitor_path

ROOT = Path(__file__).resolve().parents[1] / "apps/web/src"


@pytest.mark.parametrize("regime", REGIMES)
def test_fixed_browser_fixture_matches_python_replicate_zero(regime):
    source = (ROOT / "lib/anytimeFixture.ts").read_text(encoding="utf-8")
    signs, _ = generate_path(regime, 0)
    encoded = "".join("+" if x == 1 else "-" for x in signs)
    assert f'{regime}:"{encoded}"' in source
    assert len(monitor_path(signs)["first_crossing"]) == 5


def test_anytime_prefix_ui_scope():
    model = (ROOT / "lib/anytimeWitness.ts").read_text(encoding="utf-8")
    component = (ROOT / "components/AnytimeWitness.tsx").read_text(encoding="utf-8")
    page = (ROOT / "app/method/page.tsx").read_text(encoding="utf-8")
    assert "<AnytimeWitness/>" in page
    assert "fixture.slice(0,prefix)" in model
    assert "strictly prior sum only" in model
    assert "ordinal%LOOK_SPACING===0" in model
    assert "signs.length===HORIZON" in model
    assert "Marginal zero alone is insufficient" in component
    assert "Terminal test unavailable until 400" in component
    assert "no future signs" in component
    assert 'type="range"' in component
