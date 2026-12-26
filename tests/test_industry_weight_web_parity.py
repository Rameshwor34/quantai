"""Private industry native category/coverage parity, no proprietary numerical projections."""
import hashlib
import json
import os
import shutil
import subprocess
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.research import ff_industry_weighting_context as native

ROOT = Path(__file__).resolve().parents[1]


def test_industry_weight_web_native_parity(tmp_path):
    node = shutil.which("node")
    web = Path(os.environ.get("QUANTAI_INDUSTRY_WEB_CORE", ROOT / "apps/web"))
    if not node or not (web / "node_modules/typescript").exists():
        pytest.skip("Node TypeScript dependencies not installed")
    env = {**os.environ, "NODE_PATH": str(web / "node_modules"), "QUANTAI_INDUSTRY_WEB_CORE": str(web)}
    script = ROOT / "apps/web/tests/extension-web-v65.cjs"

    def run(*args):
        return json.loads(subprocess.run([node, str(script), *map(str, args)], env=env,
                                         check=True, capture_output=True, text=True).stdout)

    def canonical(o):
        return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()

    def cat(s):
        return "EW greater" if s > 0 else "VW greater" if s < 0 else "Equal"

    def projected(o):
        n = o["n"]
        if not n:
            return {"n": 0, "low": 0, "disagreement": 0, "ties": 0,
                    "direction": "Unavailable", "frequency": "Unavailable", "mixed": False}
        direction = cat(Fraction(*o["mean_ew_minus_vw_bp"]))
        frequency = cat(2*o["ew_exceeds_vw"]+o["zero_ties"]-n)
        return {"n": n, "low": o["firm_count_below_20"], "disagreement": o["weighting_sign_disagreement"],
                "ties": o["zero_ties"], "direction": direction, "frequency": frequency,
                "mixed": direction != frequency and direction != "Equal" and frequency != "Equal"}

    def compare(o, path):
        got = run("--file", path)
        assert got["sections"] == {k: {"rows": a["rows"], "missing": a["missing_cells"]}
                                    for k, a in o["coverage"]["sections"].items()}
        for w, x in zip(o["weighting"], got["weighting"], strict=True):
            assert x["common"] == w["common_six_industries"]
            for k in native.SELECT:
                for s in ("own", "common"):
                    assert x["industries"][k][s] == projected(w["industries"][k][s])
        for w, x in zip(o["BTC_context"], got["btc"], strict=True):
            assert x["common"] == w["six_industry_common"] and x["complete"] == w["BTC_complete"]
            for k in native.SELECT:
                labels = {None: "Unavailable", -1: "Negative", 0: "Zero", 1: "Positive"}
                assert x["industries"][k]["vw"] == labels[w["industries"][k]["VW_BTC_descriptive"]["r_sign"]]
                assert x["industries"][k]["ew"] == labels[w["industries"][k]["EW_BTC_descriptive"]["r_sign"]]
        for k in ("r_squared", "mean_ew", "mean_abs", "firm_count_min"):
            assert k not in json.dumps(got)

    panel = {k: {} for k in ("vw_month", "ew_month", "firms")}
    for i, m in enumerate(native.axis("month")):
        panel["vw_month"][m] = {k: (i % 7)-3 for k in native.SELECT}
        panel["ew_month"][m] = {k: (i % 9)-4 for k in native.SELECT}
        panel["firms"][m] = {k: 10+i % 25 for k in native.SELECT}
    first, last = date(2014, 12, 31), date(2026, 4, 30)
    prices = {first+timedelta(days=i): Fraction(100+i+(i % 17)**2)
              for i in range((last-first).days+1)}
    o = run("--fixed")
    o["coverage"] = {"native_industries": 49, "native_month_labels": 1204,
                     "sections": {k: {"rows": n, "missing_cells": 0}
                                  for k, _, n, _, _ in native.SECTIONS}}
    o["weighting"] = [native.fixed_weight(panel, a, b) for a, b in native.WINDOWS]
    o["BTC_context"] = [native.btc_context(panel, prices, a, b) for a, b in native.btc.WINDOWS]
    o["aggregate_sha256"] = hashlib.sha256(canonical(o)).hexdigest()
    f = tmp_path / "generated.json"
    f.write_bytes(canonical(o)+b"\n")
    compare(o, f)
    witness = os.environ.get("QUANTAI_INDUSTRY_WITNESS")
    if witness:
        p = Path(witness)
        raw = p.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == "eed4ae947f2a07c54c008cd711111f3e0f7addeff93ba2765fe5b50913176a9c"
        compare(json.loads(raw), p)
