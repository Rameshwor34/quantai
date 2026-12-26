"""Generated native stock-accounting and optional private aggregate parity."""
import hashlib
import json
import os
import shutil
import subprocess
from datetime import timedelta
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.data.ecb_reference_fx import ReferenceRow
from quantai.research import singapore_monetary_survey as native

ROOT = Path(__file__).resolve().parents[1]


def test_singapore_survey_web_native_parity(tmp_path):
    node = shutil.which("node")
    web = Path(os.environ.get("QUANTAI_SG_WEB_CORE", ROOT / "apps/web"))
    if not node or not (web / "node_modules/typescript").exists():
        pytest.skip("Node TypeScript dependencies not installed")
    env = {**os.environ, "NODE_PATH": str(web / "node_modules"), "QUANTAI_SG_WEB_CORE": str(web)}
    script = ROOT / "apps/web/tests/extension-web-v59.cjs"

    def run(*args):
        return json.loads(subprocess.run([node, str(script), *map(str, args)], env=env,
                                         check=True, capture_output=True, text=True).stdout)

    def canonical(o):
        return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()

    def compare(o, path):
        got = run("--file", path)
        assert got["negativeCells"] == o["survey"]["negative_cells_by_series"]
        assert got["histograms"] == o["reconciliation"]["residual_histogram_ticks"]
        for w, x in zip(o["windows"], got["windows"], strict=True):
            assert x["start"] == w["start"] and x["end"] == w["end"]
            assert x["counts"] == {k: w[k] for k in x["counts"]}
            assert x["partition"] == w["coverage_states_Treasury_ECB"]
            assert x["changes"] == {k: w[k] for k in x["changes"]}

    panel, us, fx = {}, {}, {}
    for i, d in enumerate(native.axis()):
        panel[d] = (100+i, 50, 150+i, 100+i, 20, 80+i+(i % 3)-1, 10, 40, 20, 20, 20)
        if i % 3:
            us[d] = (d-timedelta(days=1), {"2 Yr": Decimal("2"), "10 Yr": Decimal("3")})
        if i % 4:
            fx[d] = (d, ReferenceRow(d, {"USD": Fraction(1), "SGD": Fraction(2)}))
    o = run("--fixed")
    o["survey"] = {"series_count": 11, "months": 64, "numeric_cells": 704,
                   "first_period": "2021-07-31", "last_period": "2026-10-31",
                   "negative_cells_by_series": {k.strip(): sum(v[i] < 0 for v in panel.values())
                                                for i, k in enumerate(native.SERIES)}}
    o["reconciliation"] = native.reconcile(panel)
    o["windows"] = [native.window(panel, us, fx, a, b) for a, b in native.WINDOWS]
    o["aggregate_sha256"] = hashlib.sha256(canonical(o)).hexdigest()
    f = tmp_path / "generated.json"
    f.write_bytes(canonical(o)+b"\n")
    compare(o, f)
    witness = os.environ.get("QUANTAI_SG_WITNESS")
    if witness:
        p = Path(witness)
        raw = p.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == "fd1d96f6598a8b40c7bf8d0e2ea0d610a3cee165477a03fb383a178948a451e8"
        compare(json.loads(raw), p)
