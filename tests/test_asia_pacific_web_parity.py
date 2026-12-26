"""Native synthetic source-study arithmetic and browser aggregate projection parity."""
import hashlib
import json
import os
import shutil
import subprocess
from datetime import date
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.data import asia_pacific_reference_quality as native
from quantai.data import bis_policy_rate as bis
from quantai.data.ecb_reference_fx import ReferenceRow

ROOT = Path(__file__).resolve().parents[1]


def test_asia_browser_native_parity(tmp_path):
    node = shutil.which("node")
    web = Path(os.environ.get("QUANTAI_ASIA_WEB_CORE", ROOT / "apps/web"))
    if not node or not (web / "node_modules/typescript").exists():
        pytest.skip("Node TypeScript dependencies not installed")
    env = {**os.environ, "NODE_PATH": str(web / "node_modules"), "QUANTAI_ASIA_WEB_CORE": str(web)}
    script = ROOT / "apps/web/tests/extension-web-v47.cjs"

    def run(*args):
        return json.loads(subprocess.run([node, str(script), *map(str, args)], env=env,
                                         check=True, capture_output=True, text=True).stdout)

    fixed = run("--fixed")
    labels = [date(2020, 1, 31), date(2023, 1, 31), date(2025, 1, 30)]
    fx = tuple(ReferenceRow(d, {"EUR": Fraction(1), "USD": Fraction(5, 4), "AUD": Fraction(2),
                                "NZD": Fraction(3), "JPY": Fraction(200), "CNY": Fraction(8),
                                "KRW": Fraction(1800), "INR": Fraction(100)}) for d in labels)

    def series(a, frequency, observations):
        return bis.Series(frequency, a, native.AREAS[a][0], observations, frozenset(),
                          "fixture", "fixture", "")

    daily = {a: series(a, "D", dict.fromkeys(labels, 10)) for a in native.AREAS}
    monthly = {a: series(a, "M", {d.replace(day=1): 10 for d in labels}) for a in native.AREAS}
    daily["JP"] = series("JP", "D", {labels[0]: 20, labels[-1]: 10})
    result = native.study(fx, daily, monthly)
    body = {**fixed, "actual_existing_source_results": result}

    def canonical(x):
        return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()

    raw = canonical({**body, "aggregate_sha256": hashlib.sha256(canonical(body)).hexdigest()}) + b"\n"
    f = tmp_path / "synthetic.json"
    f.write_bytes(raw)
    actual = run("--file", f)
    for k, w in result["windows"].items():
        assert actual["windows"][k]["daily"] == w["daily_common"]
        for a, row in w["per_pair_daily"].items():
            assert actual["windows"][k]["pairs"][a]["joint"] == row["pair_fx_and_both_policy_common"]
            assert actual["windows"][k]["pairs"][a]["monthly"]["counts"] == w["pair_specific_monthly"][a]["counts"]
    for a, z in result["latest_source_label_frontier"].items():
        assert actual["frontier"][a]["dailyGap"] == z["daily_label_gap_from_latest_reference"]
    witness = os.environ.get("QUANTAI_ASIA_WITNESS")
    if witness:
        actual = run("--file", witness)
        native_results = json.loads(Path(witness).read_bytes())["actual_existing_source_results"]
        assert actual["windows"]["2025-2026"]["daily"] == native_results["windows"]["2025-2026"]["daily_common"]
