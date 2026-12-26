"""Native attribution parity, retaining only support and categorical comparisons."""
import hashlib
import json
import os
import shutil
import subprocess
from datetime import date
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.research import btc_regional_factor_attribution as native

ROOT = Path(__file__).resolve().parents[1]


def test_btc_regional_web_native_parity(tmp_path):
    node = shutil.which("node")
    web = Path(os.environ.get("QUANTAI_BTC_REGIONAL_WEB_CORE", ROOT / "apps/web"))
    if not node or not (web / "node_modules/typescript").exists():
        pytest.skip("Node TypeScript dependencies not installed")
    env = {**os.environ, "NODE_PATH": str(web / "node_modules"), "QUANTAI_BTC_REGIONAL_WEB_CORE": str(web)}
    script = ROOT / "apps/web/tests/extension-web-v64.cjs"

    def run(*args):
        return json.loads(subprocess.run([node, str(script), *map(str, args)], env=env,
                                         check=True, capture_output=True, text=True).stdout)

    def canonical(o):
        return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()

    def category(x):
        return "Reduced" if x < 0 else "Increased" if x > 0 else "Equal"

    def projected(o):
        n = o["n"]
        if not n:
            return {"n": 0, "absolute": "Unavailable", "squared": "Unavailable",
                    "frequency": "Unavailable", "mixedMagnitude": False}
        absolute = category(Fraction(*o["paired_mean_abs_difference_bp"]))
        squared = category(Fraction(*o["mean_squared_factor_residual_bp2"]) -
                           Fraction(*o["mean_squared_baseline_bp2"]))
        less, _, greater = o["factor_abs_residual_less_equal_greater"]
        frequency = "More often lower" if less > greater else "More often higher" if less < greater else "Equal frequency"
        return {"n": n, "absolute": absolute, "squared": squared, "frequency": frequency,
                "mixedMagnitude": (frequency == "More often lower" and absolute == "Increased") or
                                  (frequency == "More often higher" and absolute == "Reduced")}

    def compare(o, path):
        got = run("--file", path)
        assert got["source"]["complete"] == o["coverage"]["counts"]["complete_BTC_months"]
        for w, x in zip(o["windows"], got["windows"], strict=True):
            assert x["start"] == w["start"] and x["end"] == w["end"]
            assert x["common"] == w["four_region_common"]
            for k in native.REGIONS:
                assert x["regions"][k]["own"] == projected(w["regions"][k]["own_support"])
                assert x["regions"][k]["common"] == projected(w["regions"][k]["all_region_common_support"])
        for private_key in ("beta_median", "mean_abs", "mean_squared", "paired_mean_abs_difference"):
            assert private_key not in json.dumps(got)

    panels = {k: {} for k in native.REGIONS}
    m = date(2011, 1, 1)
    for i in range(185):
        for j, k in enumerate(native.REGIONS):
            if i != 184 and not (j == 3 and i == 20):
                panels[k][m] = ((i % (7+j))-3, (i % 11)-4)
        m = native.shift(m, 1)
    o = run("--fixed")
    counts = {"candidate_calendar_months": 185, "complete_BTC_months": 184,
              **{f"joint_{k}_months": len(panels[k]) for k in native.REGIONS}}
    aggregation = {k: ({"native_monthly_labels": 448} if k == "emerging" else {
        "candidate_months": 436, "complete_weekday_label_and_factor_months": 436,
        "missing_weekday_label_months": 0, "missing_factor_months": 0,
        "max_abs_wrong_direct_excess_compound_gap_percentage_points": 0.125,
        "market_method": "compound rounded daily market total (Mkt-RF + RF) and RF separately, subtract cumulative RF",
        "long_short_method": "sum daily percentage spreads, not compounding investable long-short returns"
    }) for k in native.REGIONS}
    o["coverage"] = {"BTC_native_labels": 6351, "BTC_positive_price_labels": 6000,
                     "BTC_start": "2009-01-03", "BTC_last": "2026-05-24",
                     "counts": counts, "factor_aggregation": aggregation}
    o["windows"] = [native.compare(panels, a, b) for a, b in native.WINDOWS]
    o["aggregate_sha256"] = hashlib.sha256(canonical(o)).hexdigest()
    f = tmp_path / "generated.json"
    f.write_bytes(canonical(o)+b"\n")
    compare(o, f)
    witness = os.environ.get("QUANTAI_BTC_REGIONAL_WITNESS")
    if witness:
        p = Path(witness)
        raw = p.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == "17a825edb2606c02dd829c4d45beccf2180b4a364c2c2668da3c877a82d6f5e5"
        compare(json.loads(raw), p)
