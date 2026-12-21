"""Campaign wiring: each market's holdout is opened with its own data."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_campaign():
    spec = importlib.util.spec_from_file_location("run_campaign", ROOT / "scripts" / "run_campaign.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def test_open_holdouts_uses_each_markets_own_prep():
    mod = _load_campaign()
    prep_all = {
        "equities": {"market": "equities", "universes": {"pit": {"long": object()}}},
        "crypto": {"market": "crypto", "universes": {"pit": {"long": object()}}},
    }
    seen = mod.open_holdouts(prep_all, cmodel={}, commit=None, opener=lambda prep, c, k: {"market": prep["market"]})
    assert seen == {"equities": {"market": "equities"}, "crypto": {"market": "crypto"}}
    assert all(p["universes"]["pit"]["long"] is None for p in prep_all.values())


def test_source_titles_cover_real_sources():
    mod = _load_campaign()
    assert "crypto" in mod.SOURCE_TITLES["real_cm"]
    assert "real data" in mod.SOURCE_TITLES["real_cm"]["crypto"]
