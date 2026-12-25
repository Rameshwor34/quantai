"""Independent Python missing-tail parity against the browser calculation."""
import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantai.portfolio.forecast import historical_loss_tail
from quantai.portfolio.missing_tail_bounds import (
    empirical_tail_identification,
    forecast_score_identification,
    mask_protocol,
    portfolio_loss_bounds,
    verify_withheld_truth,
)

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "apps/web"


def test_missing_tail_all_controls_python_parity():
    result = subprocess.run(
        ["node", "tests/extension-web-v23.cjs", "--parity"],
        cwd=WEB, capture_output=True, text=True, check=True,
    )
    payload = json.loads(result.stdout)
    assert len(payload["rows"]) == 27
    for n in (8, 10):
        expected = np.sort(np.random.default_rng(42).choice(120*n, size=int(np.ceil(.15*120*n)), replace=False))
        assert payload["scatter"][str(n)] == expected.tolist()
    for case in payload["rows"]:
        r = case["report"]
        p = json.loads((WEB / "public/data/returns" / (r["source"]["panel"]["id"]+".json")).read_text())
        full = pd.DataFrame(p["returns"], index=pd.to_datetime(p["dates"])).tail(240)
        train, heldout = full.iloc[:120], full.iloc[120:]
        w = pd.Series(1/len(full.columns), index=full.columns)
        var, es = historical_loss_tail(train.to_numpy() @ w, .95)
        assert [var, es] == pytest.approx([r["prior"]["var"], r["prior"]["es"]], abs=2e-12, rel=0)
        mask = mask_protocol(heldout.index, heldout.columns, name=r["settings"]["mask"])
        observed = heldout.mask(mask)
        lo, hi = r["settings"]["missing_return_support"]
        support = pd.DataFrame({"lower":lo,"upper":hi}, index=heldout.columns)
        bounds = portfolio_loss_bounds(observed,w,support)
        assert np.array([x["lo"] for x in case["rows"]]) == pytest.approx(bounds.loss_lower.to_numpy(), abs=2e-12,rel=0)
        assert np.array([x["hi"] for x in case["rows"]]) == pytest.approx(bounds.loss_upper.to_numpy(), abs=2e-12,rel=0)
        assert [x["missing"] for x in case["rows"]] == mask.sum(axis=1).tolist()
        tail = empirical_tail_identification(bounds,alpha=.95)
        score = forecast_score_identification(bounds,var=var,es=es,alpha=.95)
        for k,v in r["bounds"].items():
            expected = score["fz0"]["mean_bounds"] if k=="mean_fz0_bounds" else tail.get(k,score.get(k))
            if k.endswith("count_bounds"):
                assert v == expected
            else:
                assert v == pytest.approx(expected,abs=2e-12,rel=0)
        witness = verify_withheld_truth(observed,heldout,w,support,bounds,alpha=.95,var=var,es=es,tail=tail,score=score)
        for k in ("missing_truth_outside_support_cells","portfolio_loss_rows_outside_bounds",
                  "all_reported_scalar_truth_metrics_contained","containment_claim_applicable"):
            js_key = "all_scalar_metrics_contained" if k=="all_reported_scalar_truth_metrics_contained" else k
            assert r["truth"][js_key] == witness[k]
        for k,v in witness["withheld_truth_metrics"].items():
            if k.endswith("count"):
                assert r["truth"]["metrics"][k+"_bounds"] == v
            else:
                assert r["truth"]["metrics"][k+"_bounds"] == pytest.approx(v,abs=2e-12,rel=0)
        cc = observed.dropna()
        assert r["complete_case"]["n"] == len(cc)
        assert [r["complete_case"]["var"],r["complete_case"]["es"]] == pytest.approx(
            historical_loss_tail(cc.to_numpy() @ w,.95),abs=2e-12,rel=0
        )


def test_missing_tail_ui_scope():
    component = (WEB/"src/components/MissingTailWitness.tsx").read_text(encoding="utf-8")
    assert "Invalid support: containment premise fails." in component
    assert "fetchVerifiedReturnPanel" in component
    assert "setReveal(false)" in component
    assert "no result before verification" in component
    assert "not confidence intervals" in component
