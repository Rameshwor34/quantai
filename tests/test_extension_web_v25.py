"""Independent exact-rational quantile and source ES checks for nested trees."""
import json
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantai.portfolio.nested_tail_risk import (
    paired_terminal_losses,
    probability_sensitivity,
    time_consistency_counterexample,
)

WEB = Path(__file__).resolve().parents[1] / "apps/web"


def _rational_tail(losses, probabilities, alpha):
    atoms = sorted(zip(losses,probabilities,strict=True))
    cumulative = Fraction(0)
    for i,(value,p) in enumerate(atoms):
        cumulative += p
        if cumulative >= alpha:
            var = value
            adjacent = atoms[min(i+1,len(atoms)-1)][0]
            break
    boundary = cumulative == alpha
    remaining = 1-alpha
    es = 0.
    for value,p in reversed(atoms):
        take = min(remaining,p)
        es += float(take)*value
        remaining -= take
    assert remaining == 0
    return var,es/float(1-alpha),boundary,adjacent


def _verify(js_var,js_es,js_boundary,py_var,py_es,losses,probs,alpha):
    var,es,boundary,adjacent = _rational_tail(losses,probs,alpha)
    assert js_var == pytest.approx(var,abs=2e-12,rel=0)
    assert js_es == pytest.approx(es,abs=2e-12,rel=0)
    assert js_es == pytest.approx(py_es,abs=2e-12,rel=0)
    assert js_boundary == boundary
    # The source chooses in its floating CDF; at an exact rational boundary
    # only the selected atom or its immediate successor is permissible.
    if boundary:
        assert min(abs(py_var-var),abs(py_var-adjacent)) <= 2e-12
    else:
        assert py_var == pytest.approx(var,abs=2e-12,rel=0)


def test_all_nested_modes_against_source_and_fraction_oracle():
    result = subprocess.run(
        ["node","tests/extension-web-v25.cjs","--parity"],
        cwd=WEB,capture_output=True,text=True,check=True,
    )
    data = json.loads(result.stdout)
    assert len(data["rows"]) == 12
    assert data["oracle"]["static_reversal"]
    source_oracle = time_consistency_counterexample()
    for side in ("a","b"):
        for key in ("static_terminal_es","nested_root_es"):
            assert data["oracle"][side][key] == source_oracle[side][key]
    for row in data["rows"]:
        p = json.loads((WEB/"public/data/returns"/(row["source"]["panel"]["id"]+".json")).read_text())
        frame = pd.DataFrame(p["returns"],index=pd.to_datetime(p["dates"])).tail(240)
        train,held = frame.iloc[:120],frame.iloc[120:]
        w = pd.Series(1/len(frame.columns),index=frame.columns)
        s = row["settings"]
        threshold = 0. if s["rule"]=="first_return_nonpositive" else float(np.median(train.to_numpy() @ w))
        assert s["state_threshold"] == pytest.approx(threshold,abs=2e-12,rel=0)
        losses,states = paired_terminal_losses(held,w,state_threshold=threshold)
        refs = probability_sensitivity(losses,states,alpha=s["alpha"])
        alpha = Fraction(str(s["alpha"]))
        labels = list(dict.fromkeys(states))
        counts = {name:int((states==name).sum()) for name in labels}
        for js,ref in zip(row["modes"],refs,strict=True):
            assert js["mode"] == ref["mode"] and js["status"] == ref["status"]
            if ref["risk"] is None:
                assert js["risk"] is None
                continue
            j,r = js["risk"],ref["risk"]
            assert j["n_terminal_atoms"] == r["n_terminal_atoms"] == 60
            root = {name:Fraction(counts[name],60) if js["mode"]=="empirical" else
                    Fraction(1,2) if js["mode"]=="equal" else
                    Fraction(3 if name=="lower_first" else 1,4) for name in labels}
            root_losses = []
            for jb,rb in zip(j["branches"],r["branches"],strict=True):
                label = jb["state"]
                assert label == rb["state"]
                n = counts[label]
                assert jb["n_terminal_atoms"] == rb["n_terminal_atoms"] == n
                assert jb["root_probability"] == pytest.approx(float(root[label]),abs=2e-12,rel=0)
                values = losses[states==label]
                _verify(jb["conditional_signed_var"],jb["conditional_signed_es"],jb["exact_cdf_boundary"],
                        rb["conditional_signed_var"],rb["conditional_signed_es"],values,[Fraction(1,n)]*n,alpha)
                root_losses.append(rb["conditional_signed_es"])
                assert jb["conditional_tail_expected_atom_mass"] == pytest.approx(n*float(1-alpha),abs=2e-12,rel=0)
            _verify(j["nested_root_var"],j["nested_root_es"],j["nested_exact_cdf_boundary"],
                    r["nested_root_var"],r["nested_root_es"],root_losses,list(root.values()),alpha)
            _verify(j["static_terminal_var"],j["static_terminal_es"],j["static_exact_cdf_boundary"],
                    r["static_terminal_var"],r["static_terminal_es"],losses,
                    [root[name]/counts[name] for name in states],alpha)
            for k in ("root_expected_conditional_es","nested_minus_static_es","terminal_probability_sum"):
                assert j[k] == pytest.approx(r[k],abs=2e-12,rel=0)


def test_nested_ui_scope():
    s = (WEB/"src/components/NestedTailWitness.tsx").read_text(encoding="utf-8")
    assert "not a universal static/nested ordering" in s
    assert "not estimated transition probabilities" in s
    assert "Python floating CDF may select an adjacent rank" in s
    assert "no raw return/pair vector" in s
    assert "fetchVerifiedReturnPanel" in s
