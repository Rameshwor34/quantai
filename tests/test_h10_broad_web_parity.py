"""Generated native H10 exact arithmetic and optional private aggregate parity."""
import hashlib
import json
import os
import shutil
import subprocess
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.data.ecb_reference_fx import ReferenceRow
from quantai.research import fed_h10_broad_reference as native

ROOT = Path(__file__).resolve().parents[1]


def test_h10_broad_web_native_parity(tmp_path):
    node = shutil.which("node")
    web = Path(os.environ.get("QUANTAI_H10_WEB_CORE", ROOT / "apps/web"))
    if not node or not (web / "node_modules/typescript").exists():
        pytest.skip("Node TypeScript dependencies not installed")
    env = {**os.environ, "NODE_PATH": str(web / "node_modules"), "QUANTAI_H10_WEB_CORE": str(web)}
    script = ROOT / "apps/web/tests/extension-web-v60.cjs"

    def run(*args):
        return json.loads(subprocess.run([node, str(script), *map(str, args)], env=env,
                                         check=True, capture_output=True, text=True).stdout)

    def canonical(o):
        return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()

    def compare(o, path):
        got = run("--file", path)
        assert got["numeric"] == o["source_coverage"]["numeric"]
        assert got["nd"] == o["source_coverage"]["explicit_ND"]
        assert got["mean"] == o["rebase_check"]["mean_index_ticks_fraction"]
        assert got["delta"] == o["rebase_check"]["mean_minus_100_index_ticks_fraction"]
        for w, x in zip(o["windows"], got["windows"], strict=True):
            assert x["start"] == w["start"] and x["end"] == w["end"]
            assert x["counts"] == {k: w[k] for k in x["counts"]}
            assert x["partition"] == w["presence_partition_H10_ECB_Treasury_funding"]
            assert x["levels"] == {k: w[k] for k in x["levels"]}
            assert x["latest"] == w["latest_three_source_common"]

    panel, us, fx, sofr, obfr = {}, {}, {}, {}, {}
    for i, d in enumerate(native.axis()):
        panel[d] = 1000000 + int(i == 0) if i < 22 else (None if i % 5 == 0 else 1000000+i)
        if i % 3:
            us[d] = {"2 Yr": Decimal("2"), "10 Yr": Decimal("3")}
        if i % 4:
            fx[d] = ReferenceRow(d, {"USD": Fraction(1)})
        if d.year >= 2019 and i % 7:
            sofr[d] = 1
            obfr[d] = 1
    o = run("--fixed")
    n = sum(v is not None for v in panel.values())
    o["source_coverage"] = {"weekday_labels": len(panel), "numeric": n, "explicit_ND": len(panel)-n,
                            "first": min(panel).isoformat(), "last": max(panel).isoformat()}
    o["rebase_check"] = native.rebase(panel)
    o["windows"] = [native.window(panel, fx, us, sofr, obfr, a, b) for a, b in native.WINDOWS]
    o["aggregate_sha256"] = hashlib.sha256(canonical(o)).hexdigest()
    f = tmp_path / "generated.json"
    f.write_bytes(canonical(o)+b"\n")
    compare(o, f)
    witness = os.environ.get("QUANTAI_H10_WITNESS")
    if witness:
        p = Path(witness)
        raw = p.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == "f71c6cedff332f60eae4ec788d71e883792227a4f9cb4574a37d76ed27789ec3"
        compare(json.loads(raw), p)
