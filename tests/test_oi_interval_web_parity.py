"""Native generated interval arithmetic and optional exact local source witness parity."""
import hashlib
import json
import os
import shutil
import subprocess
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.data import cftc_oi_ridge as ridge
from quantai.research import cftc_oi_interval as native

ROOT = Path(__file__).resolve().parents[1]


def test_oi_interval_browser_native_parity(tmp_path):
    node = shutil.which("node")
    web = Path(os.environ.get("QUANTAI_INTERVAL_WEB_CORE", ROOT / "apps/web"))
    if not node or not (web / "node_modules/typescript").exists():
        pytest.skip("Node TypeScript dependencies not installed")
    env = {**os.environ, "NODE_PATH": str(web / "node_modules"), "QUANTAI_INTERVAL_WEB_CORE": str(web)}
    script = ROOT / "apps/web/tests/extension-web-v56.cjs"

    def run(*args):
        return json.loads(subprocess.run([node, str(script), *map(str, args)], env=env,
                                         check=True, capture_output=True, text=True).stdout)

    fixed = run("--fixed")
    coverage, cal_summary, models, radii, examples = {}, {}, {}, {}, {}
    for code in ridge.CODES:
        coverage[code], examples[code] = {}, {}
        for y in ridge.YEARS:
            n = 10 if y <= 2022 else 24
            axis = 53 if y == 2024 else 52
            coverage[code][str(y)] = {"supported": n, "missing_exact_week_chain": axis-n}
            examples[code][y] = [ridge.Example((date(y, 10, 2) if y >= 2024 and i == n-1 else date(y, 1, 2)+timedelta(days=7*i)), code,
                                               1000*i, (i, 2*i, 3*i, 4*i, 5*i), 0, 0) for i in range(n)]
        train = sum((examples[code][y] for y in range(2019, 2023)), [])
        models[code] = ridge.fit(train)
        cal = examples[code][2023]
        radii[code] = native.calibrate(cal, models[code])
        cal_summary[code] = {"targets": len(cal), "training_targets": len(train), "radii": {}}
        for k, x in radii[code].items():
            cal_summary[code]["radii"][k] = {"radius_ticks": x.radius, "rank_one_indexed": x.rank,
                "calibration_in_sample_covered": sum(abs(e.y-native.centers(e, models[code])[k]) <= x.radius
                                                     for e in cal)}
    evaluation = {}
    for key, ys in native.WINDOWS:
        contracts = {}
        for code in ridge.CODES:
            items = sum((examples[code][y] for y in ys), [])
            prior = {"targets": len(items), "suppressed": False,
                     "mae_ticks": {k: round(Fraction(sum(abs(e.y-native.centers(e, models[code])[k])
                                                         for e in items), len(items))) for k in native.NAMES}}
            m = native.evaluate(items, models[code], radii[code], prior)
            contracts[code] = {"per_code": m, "four_code_common": m}
            if code != "133742":
                contracts[code]["three_core_common"] = m
        evaluation[key] = {"all_four_common_targets": 24*len(ys), "core_three_common_targets": 24*len(ys),
                           "contracts": contracts}
    body = {**fixed, "results": {"coverage": coverage, "calibration_2023_only": cal_summary,
                                  "already_examined_evaluation": evaluation}}

    def canonical(x):
        return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()

    path = tmp_path / "synthetic.json"
    path.write_bytes(canonical({**body, "aggregate_sha256": hashlib.sha256(canonical(body)).hexdigest()}) + b"\n")
    actual = run("--file", path)
    assert actual["coverage"] == coverage
    assert actual["calibration"] == cal_summary
    assert actual["cohorts"] == evaluation
    assert actual["cohorts"]["2024"]["contracts"]["099741"]["per_code"]["intervals"]["ridge"]["sparse_quarters_omitted_from_range"] == 1
    witness = os.environ.get("QUANTAI_INTERVAL_WITNESS")
    if witness:
        raw = Path(witness).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == "927b051e71e4fa6c38d28dec26baf410d9a5631f4d3af0da4271aa08e4751229"
        actual = run("--file", witness)
        expected = json.loads(raw)["results"]
        assert actual["coverage"] == expected["coverage"]
        assert actual["calibration"] == expected["calibration_2023_only"]
        assert actual["cohorts"] == expected["already_examined_evaluation"]
        private = os.environ.get("QUANTAI_INTERVAL_PRIVATE_ROOT")
        if private:
            root = Path(private)
            assert native.receipt_bytes(root/"cftc-multiyear-private", root/"cftc-current-private") == raw
