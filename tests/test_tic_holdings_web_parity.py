"""Generated native TIC residual arithmetic and optional private aggregate parity."""
import hashlib
import json
import os
import shutil
import subprocess
from datetime import date
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.data.ecb_reference_fx import ReferenceRow
from quantai.research import tic_treasury_holdings as native

ROOT = Path(__file__).resolve().parents[1]


def test_tic_holdings_web_native_parity(tmp_path):
    node = shutil.which("node")
    web = Path(os.environ.get("QUANTAI_TIC_WEB_CORE", ROOT / "apps/web"))
    if not node or not (web / "node_modules/typescript").exists():
        pytest.skip("Node TypeScript dependencies not installed")
    env = {**os.environ, "NODE_PATH": str(web / "node_modules"), "QUANTAI_TIC_WEB_CORE": str(web)}
    script = ROOT / "apps/web/tests/extension-web-v61.cjs"

    def run(*args):
        return json.loads(subprocess.run([node, str(script), *map(str, args)], env=env,
                                         check=True, capture_output=True, text=True).stdout)

    def canonical(o):
        return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()

    def compare(o, path):
        got = run("--file", path)
        assert got["global"] == o["coverage"]["missing_by_native_field"]
        for k in native.SELECT:
            for w, x in zip(o["selected"][k]["windows"], got["selected"][k], strict=True):
                assert x["start"] == w["start"] and x["end"] == w["end"]
                assert x["n"] == w["native_months"] and x["missing"] == w["missing_by_native_field"]
                assert x["diagnostics"] == {k: w[k] for k in x["diagnostics"]}
        for w, x in zip(o["grand_total_context"], got["grand"], strict=True):
            assert x["n"] == w["TIC_native_month"]
            assert x["numeric"] == w.get("TIC_stock_numeric", 0)
            assert x["joint"] == w.get("all_native_month_context", 0)
            assert x["last"] == w.get("last_native_dates_equal", 0)
            assert x["shared"] == w.get("any_exact_shared_market_date", 0)

    panel, us, fx, index = {}, {}, {}, {}
    for i, m in enumerate(native.axis()):
        net = None if m < native.BREAK else 1
        val = None if m < native.BREAK else 2
        panel[m] = (100+i, net, 80+i, net, val, 20, 0)
        d = date.fromisoformat(m+"-05")
        if i % 3:
            us[d] = {"2 Yr": Decimal("2"), "10 Yr": Decimal("3")}
        if i % 4:
            fx[d] = ReferenceRow(d, {"USD": Fraction(1)})
        index[d] = 1000000
    o = run("--fixed")
    o["coverage"] = {"native_code_panels": 91, "native_months_each": 82, "rows": 7462,
                     "first": native.START, "last": native.END,
                     "missing_by_native_field": {k: 91*sum(v[i] is None for v in panel.values())
                                                 for i, k in enumerate(native.COLS[3:])}}
    o["selected"] = {c: {"name": n, "windows": [
        {"start": a, "end": b, **native.diagnostics(panel, a, b)}
        for a, b in native.WINDOWS]} for c, n in native.SELECT.items()}
    o["grand_total_context"] = native.context(panel, us, fx, index)
    o["aggregate_sha256"] = hashlib.sha256(canonical(o)).hexdigest()
    f = tmp_path / "generated.json"
    f.write_bytes(canonical(o)+b"\n")
    compare(o, f)
    witness = os.environ.get("QUANTAI_TIC_WITNESS")
    if witness:
        p = Path(witness)
        raw = p.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == "db91473b3e2df9a3ad924a09c743c9017bbb686d99a92c09086d8de6ad30f8ca"
        compare(json.loads(raw), p)
