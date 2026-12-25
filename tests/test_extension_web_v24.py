"""Independent fixed-weight ES attribution browser parity."""
import json
import subprocess
from pathlib import Path

import pandas as pd
import pytest

from quantai.portfolio.es_attribution import directional_es_sensitivity, empirical_es_attribution

WEB = Path(__file__).resolve().parents[1] / "apps/web"


def _compare(js, py):
    if isinstance(py, bool) or isinstance(py, int):
        assert js == py
    elif isinstance(py, float):
        assert js == pytest.approx(py, abs=2e-12,rel=0)
    elif isinstance(py, dict):
        for k,v in py.items():
            if k != "scope":
                _compare(js[k], v)
    elif isinstance(py, list):
        assert len(js) == len(py)
        for a,b in zip(js, py, strict=True):
            _compare(a,b)
    else:
        assert js == py


def test_all_fixed_es_windows_and_tie_oracle():
    result = subprocess.run(
        ["node","tests/extension-web-v24.cjs","--parity"],
        cwd=WEB,capture_output=True,text=True,check=True,
    )
    data = json.loads(result.stdout)
    assert len(data["rows"]) == 24
    for report in data["rows"]:
        p = json.loads((WEB/"public/data/returns"/(report["source"]["panel"]["id"]+".json")).read_text())
        frame = pd.DataFrame(p["returns"],index=pd.to_datetime(p["dates"])).tail(240)
        settings = report["settings"]
        start = settings["block"]*30
        train, held = frame.iloc[start:start+120],frame.iloc[start+120:start+150]
        w = pd.Series(1/len(frame.columns),index=frame.columns)
        groups = {"first_asset":[frame.columns[0]],"remaining_assets":list(frame.columns[1:]),
                  "all_assets":list(frame.columns)}
        for key,window in (("training",train),("heldout_hindsight",held)):
            ref = empirical_es_attribution(window,w,alpha=settings["alpha"],groups=groups)
            _compare(report[key],ref)
        d = w*0
        d.loc[settings["donor"]] = -1
        d.loc[settings["recipient"]] = 1
        ref = directional_es_sensitivity(train,w,d,alpha=settings["alpha"],step=.01,bounds=(0,.4))
        _compare(report["training_transfer"],ref)
    toy = pd.DataFrame({"a":[-.4,0,0],"b":[0,-.4,0]})
    w = pd.Series({"a":.5,"b":.5})
    groups = {"first_asset":["a"],"remaining_assets":["b"],"all_assets":["a","b"]}
    _compare(data["oracle"]["attribution"],empirical_es_attribution(toy,w,alpha=2/3,groups=groups))
    d = pd.Series({"a":-1.,"b":1.})
    _compare(data["oracle"]["transfer"],directional_es_sensitivity(toy,w,d,alpha=2/3,step=.05))


def test_es_ui_claim_boundaries():
    s = (WEB/"src/components/EsAttributionWitness.tsx").read_text(encoding="utf-8")
    assert "Both upper bounds cannot occur together" in s
    assert "Not the optimized historical-min-ES policy" in s
    assert "not realized positions or a forecast" in s
    assert "no row weights or raw returns" in s
    assert "fetchVerifiedReturnPanel" in s
