"""Coverage metadata parity; no quote-derived values leave the native input."""
import hashlib
import json
import os
import shutil
import subprocess
from collections import Counter
from datetime import timedelta
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.data.ecb_reference_fx import ReferenceRow
from quantai.research import boe_monthly_spot_reference as native

ROOT = Path(__file__).resolve().parents[1]


def test_boe_coverage_web_native_parity(tmp_path):
    node = shutil.which("node")
    web = Path(os.environ.get("QUANTAI_BOE_WEB_CORE", ROOT / "apps/web"))
    if not node or not (web / "node_modules/typescript").exists():
        pytest.skip("Node TypeScript dependencies not installed")
    env = {**os.environ, "NODE_PATH": str(web / "node_modules"), "QUANTAI_BOE_WEB_CORE": str(web)}
    script = ROOT / "apps/web/tests/extension-web-v58.cjs"

    def run(*args):
        return json.loads(subprocess.run([node, str(script), *map(str, args)], env=env,
                                         check=True, capture_output=True, text=True).stdout)

    def canonical(o):
        return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()

    def compare(o, path):
        got = run("--file", path)
        for w, x in zip(o["windows"], got["windows"], strict=True):
            assert x["start"] == w["start"] and x["end"] == w["end"]
            assert x["counts"] == {k: w[k] for k in x["counts"]}
            assert x["partition"] == w["coverage_partition_UK_US_ECB"]
            assert x["uk"] == w["UK_native_month_end_offset_days"]
            assert x["us"] == w["US_month_end_offset_days"]
            assert x["fx"] == w["ECB_month_end_offset_days"]
        for b, x in zip(o["sources"]["workbooks"], got["books"], strict=True):
            assert x["n"] == b["month_labels"]
            assert x["offsets"] == b["native_month_end_offset_days"]
            assert x["available40"] == b["available_40year"]
        assert "private_summary" not in json.dumps(got)
        assert "median" not in json.dumps(got)
        assert "negative" not in json.dumps(got)

    meta = run("--fixed")
    o = meta["fixed"]
    books, uk, us, fx = [], {}, {}, {}
    for i, (_, _, _, _, a, b, grid, n) in enumerate(native.PINS):
        rows = native.axis(a, b)
        for j, d in enumerate(rows):
            label = d-timedelta(days=1 if j % 7 == 0 else 0)
            uk[d] = {"native_date": label, 4: Decimal("2"), 20: Decimal("3")}
            if j % 3:
                us[d] = (label, {"2 Yr": Decimal("2"), "10 Yr": Decimal("3")})
            if j % 4:
                fx[d] = (d, ReferenceRow(d, {"USD": Fraction(1), "GBP": Fraction(2)}))
        books.append({**meta["books"][i], "month_labels": n,
                      "native_month_end_offset_days": dict(Counter(
                          str((d-uk[d]["native_date"]).days) for d in rows)),
                      "native_weekend_labels": sum(uk[d]["native_date"].weekday() >= 5 for d in rows),
                      "missing_2year": 0, "missing_10year": 0,
                      "available_25year": n, "available_40year": n if grid == 80 else 0})
    o["sources"]["workbooks"] = books
    o["windows"] = [native.window(uk, us, fx, a, b) for a, b in native.WINDOWS]
    o["aggregate_sha256"] = hashlib.sha256(canonical(o)).hexdigest()
    f = tmp_path / "generated.json"
    f.write_bytes(canonical(o)+b"\n")
    compare(o, f)
    witness = os.environ.get("QUANTAI_BOE_WITNESS")
    if witness:
        p = Path(witness)
        raw = p.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == "aa67d44a81a14fb6e3791f5558422f96949cdcb6f9f7628f8b24d008849103c7"
        compare(json.loads(raw), p)
