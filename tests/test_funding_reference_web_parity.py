"""Generated native statistic and optional actual private aggregate parity."""
import hashlib
import json
import os
import shutil
import subprocess
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from quantai.research import nyfed_funding_reference as native

ROOT = Path(__file__).resolve().parents[1]


def test_funding_web_native_parity(tmp_path):
    node = shutil.which("node")
    web = Path(os.environ.get("QUANTAI_FUNDING_WEB_CORE", ROOT / "apps/web"))
    if not node or not (web / "node_modules/typescript").exists():
        pytest.skip("Node TypeScript dependencies not installed")
    env = {**os.environ, "NODE_PATH": str(web / "node_modules"), "QUANTAI_FUNDING_WEB_CORE": str(web)}
    script = ROOT / "apps/web/tests/extension-web-v57.cjs"

    def run(*args):
        return json.loads(subprocess.run([node, str(script), *map(str, args)], env=env,
                                         check=True, capture_output=True, text=True).stdout)

    def canonical(o):
        return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()

    def compare(o, path):
        got = run("--file", path)
        assert got["overviews"] == o["source_overviews"]
        for w, x in zip(o["windows"], got["windows"], strict=True):
            assert x["start"] == w["start"] and x["end"] == w["end"]
            assert x["counts"] == {k: w[k] for k in x["counts"]}
            assert x["metrics"] == {k: w[k] for k in x["metrics"]}
            assert x["partition"] == w["joint_complete_partition_SOFR_OBFR_Treasury_ECB"]
            assert x["latest"] == w["latest_joint_effective_label"]

    days = [date(y, 1, 2) for y in (2019, 2023, 2025)]
    sofr = {d: native.Rate(d, 100+i, (90, 95, 105, 110), False, None)
            for i, d in enumerate(days)}
    obfr = {d: native.Rate(d, 101-i, (90, 98, 105, 110), False, None)
            for i, d in enumerate(days)}
    bill = {d: {"13 WEEKS COUPON EQUIVALENT": Decimal("1.05")} for d in days}
    fx = {d: SimpleNamespace(rates={"USD": Decimal("1.2")}) for d in days}
    o = run("--fixed")
    o["source_overviews"] = {k: native.overview(v) for k, v in {"SOFR": sofr, "OBFR": obfr}.items()}
    o["windows"] = [native.fixed_window(sofr, obfr, bill, fx, a, b) for a, b in native.WINDOWS]
    o["aggregate_sha256"] = hashlib.sha256(canonical(o)).hexdigest()
    f = tmp_path / "generated.json"
    f.write_bytes(canonical(o)+b"\n")
    compare(o, f)
    witness = os.environ.get("QUANTAI_FUNDING_WITNESS")
    if witness:
        p = Path(witness)
        compare(json.loads(p.read_bytes()), p)
