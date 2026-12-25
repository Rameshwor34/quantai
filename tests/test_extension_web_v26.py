"""Exact rational TV mass oracle and independent Python upper-ES LP parity."""
import json
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantai.portfolio.tv_tail_ambiguity import tv_tail_bounds

WEB = Path(__file__).resolve().parents[1] / "apps/web"


def _rational_tail(losses, masses):
    atoms = sorted((v,m) for v,m in zip(losses,masses,strict=True) if m)
    total = sum(masses)
    cumulative = 0
    for i,(v,m) in enumerate(atoms):
        cumulative += m
        if cumulative*20 >= 19*total:
            return v,cumulative*20==19*total,atoms[min(i+1,len(atoms)-1)][0]
    raise AssertionError("Missing probability mass")


def _extreme(losses,delta,upper):
    # Independent rational endpoint transfer with explicit Fraction weights.
    n = len(losses)
    q = [Fraction(1,n)]*n
    order = sorted(range(n),key=lambda i:losses[i],reverse=not upper)
    target = order[-1]
    remaining = delta
    for i in order:
        if losses[i] == losses[target]:
            break
        moved = min(remaining,q[i])
        q[i] -= moved
        q[target] += moved
        remaining -= moved
    return q


def _check_var(js,py,losses,masses,boundary):
    value,exact,next_value = _rational_tail(losses,masses)
    assert js == pytest.approx(value,abs=2e-12,rel=0)
    assert exact == boundary
    if exact:
        assert min(abs(py-value),abs(py-next_value)) <= 2e-12
    else:
        assert py == pytest.approx(value,abs=2e-12,rel=0)


def test_tv_all_72_bounds_and_independent_lp():
    result = subprocess.run(
        ["node","tests/extension-web-v26.cjs","--parity"],
        cwd=WEB,capture_output=True,text=True,check=True,
    )
    data = json.loads(result.stdout)
    assert len(data["rows"]) == 12
    assert data["violations"] == 4
    count = 0
    for report in data["rows"]:
        p = json.loads((WEB/"public/data/returns"/(report["source"]["panel"]["id"]+".json")).read_text())
        frame = pd.DataFrame(p["returns"],index=pd.to_datetime(p["dates"])).tail(240)
        series = -frame.to_numpy() @ np.full(len(frame.columns),1/len(frame.columns))
        start = report["settings"]["block"]*30
        train,held = series[start:start+120],series[start+120:start+150]
        assert report["heldout_loss_above_training_max_count"] == int((held>train.max()).sum())
        for key,losses in (("training",train),("heldout_hindsight",held)):
            phase = report[key]
            assert phase["n"] == len(losses)
            assert phase["support_min"] == pytest.approx(float(losses.min()),abs=2e-12,rel=0)
            assert phase["support_max"] == pytest.approx(float(losses.max()),abs=2e-12,rel=0)
            for b in phase["bounds"]:
                count += 1
                d = Fraction(str(b["delta"]))
                ref = tv_tail_bounds(losses,np.full(len(losses),1/len(losses)),alpha=.95,delta=float(d))
                assert b["signed_es_bounds"] == pytest.approx(ref["signed_es_bounds"],abs=2e-12,rel=0)
                assert b["nominal_es"] == pytest.approx(ref["nominal_es"],abs=2e-12,rel=0)
                assert b["worst_es_closed_formula"] == pytest.approx(ref["worst_es_closed_formula"],abs=2e-12,rel=0)
                assert b["signed_es_bounds"][1] == pytest.approx(ref["independent_upper_lp"]["upper_es"],abs=1e-7,rel=0)
                _check_var(b["nominal_var"],ref["nominal_var"],losses,[Fraction(1,len(losses))]*len(losses),b["exact_cdf_boundaries"][0])
                for i,upper in enumerate((False,True)):
                    q = _extreme(losses,d,upper)
                    _check_var(b["signed_var_bounds"][i],ref["signed_var_bounds"][i],losses,q,b["exact_cdf_boundaries"][i+1])
                    cert = "upper_certificate" if upper else "lower_certificate"
                    assert b[cert]["cdf_certificate_max_error"] == 0
                    for field in ("tv_used","mass_transfer","probability_sum"):
                        assert b[cert][field] == pytest.approx(ref[cert][field],abs=2e-12,rel=0)
                for c in b["cdf"]:
                    # Floating portfolio dot products can differ at a support
                    # endpoint; verify exact CDF using the nearest original atom.
                    threshold = losses[np.argmin(np.abs(losses-c["threshold"]))]
                    nominal = Fraction(int((losses<=threshold).sum()),len(losses))
                    assert c["nominal"] == pytest.approx(float(nominal),abs=2e-12,rel=0)
                    assert c["lower_loss"] == pytest.approx(float(min(1,nominal+d)),abs=2e-12,rel=0)
                    expected = 1 if threshold==losses.max() else max(0,nominal-d)
                    assert c["upper_loss"] == pytest.approx(float(expected),abs=2e-12,rel=0)
    assert count == 72
    oracle = tv_tail_bounds([0.,2.,10.],[.5,.4,.1],alpha=.75,delta=.1)
    assert data["oracle"]["signed_es_bounds"] == pytest.approx(oracle["signed_es_bounds"],abs=2e-12,rel=0)


def test_tv_ui_claim_boundaries():
    s = (WEB/"src/components/TvTailWitness.tsx").read_text(encoding="utf-8")
    assert "Observed support violation" in s
    assert "no guarantee for future losses" in s
    assert "not a browser LP" in s
    assert "not forecasts or investment advice" in s
    assert "fetchVerifiedReturnPanel" in s
