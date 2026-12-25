"""Independent Python parity and offline return-order UI contract."""
import json
from pathlib import Path

import pytest

from quantai.portfolio.path_order_risk import exact_order_bounds, order_risk_metrics

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "apps/web/src"


@pytest.mark.parametrize(("panel_id", "original_depth", "upper"), [
    ("crypto_majors", .5816637883850436, .9082816736492851),
    ("equity_sectors", .05592092745712551, .3094263069798713),
    ("multi_asset", .25855338821071017, .6238860435986304),
])
def test_python_reference_frictionless_equal_weight_order(panel_id, original_depth, upper):
    panel = json.loads((ROOT / f"apps/web/public/data/returns/{panel_id}.json").read_text())
    values = [
        sum(panel["returns"][a][i] for a in panel["assets"]) / len(panel["assets"])
        for i in range(len(panel["dates"]) - 120, len(panel["dates"]))
    ]
    assert order_risk_metrics(values)["max_drawdown_depth"] == pytest.approx(original_depth, abs=1e-12, rel=0)
    assert exact_order_bounds(values)["exact_maximum_possible_drawdown"] == pytest.approx(upper, abs=1e-12, rel=0)


def test_order_ui_source_and_no_dates_for_alternate_paths():
    model = (WEB / "lib/returnOrderWitness.ts").read_text(encoding="utf-8")
    component = (WEB / "components/ReturnOrderWorkbench.tsx").read_text(encoding="utf-8")
    page = (WEB / "app/risk/page.tsx").read_text(encoding="utf-8")
    assert "<ReturnOrderWorkbench selected={currentSet}/>" in page
    assert "fetchVerifiedReturnPanel" in component
    assert "controller.abort()" in component
    assert "same_multiset" in model and "constructive_error" in model
    assert "lower_floor_attainment_not_claimed:true" in model
    assert "observation ordinals, not alternate dates" in component
    assert "No result or export until verified" in component
    assert "not return vectors or path rows" in component
