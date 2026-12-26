"""Exact rational TIC prior context native/browser parity, including huge integer witness."""
import hashlib
import json
import os
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.research import tic_prior_context as native
from quantai.research import tic_treasury_holdings as tic

ROOT = Path(__file__).resolve().parents[1]


def test_tic_prior_web_native_parity(tmp_path):
    node = shutil.which("node")
    web = Path(os.environ.get("QUANTAI_PRIOR_WEB_CORE", ROOT / "apps/web"))
    if not node or not (web / "node_modules/typescript").exists():
        pytest.skip("Node TypeScript dependencies not installed")
    env = {**os.environ, "NODE_PATH": str(web / "node_modules"), "QUANTAI_PRIOR_WEB_CORE": str(web)}
    script = ROOT / "apps/web/tests/extension-web-v62.cjs"

    def run(*args):
        return json.loads(subprocess.run([node, str(script), *map(str, args)], env=env,
                                         check=True, capture_output=True, text=True).stdout)

    def canonical(o):
        return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()

    def stats(o, x):
        assert x["n"] == o["n"]
        for a, b in (("mean", "mean_ppm"), ("median", "median_ppm"), ("meanAbs", "mean_abs_ppm")):
            assert x[a] == ({k: list(map(str, v)) for k, v in o[b].items()} if o[b] else None)

    def compare(o, path):
        got = run("--file", path)
        for k in native.CODES:
            for w, x in zip(o["panels"][k]["windows"], got["panels"][k], strict=True):
                assert x["start"] == w["start"] and x["end"] == w["end"]
                assert x["common"] == w["common_all_lag_outcomes"]
                assert x["eligible"] == w["eligible_adjacent_outcomes"]
                assert x["unclassified"] == w["unclassified_by_lag"]
                assert x["transitions"] == w["context_label_transitions_vs_primary"]
                stats(w["unpartitioned_common"], x["baseline"])
                for lag in native.LAGS:
                    for state in native.LABELS:
                        stats(w["fixed_partitions"][str(lag)][state], x["groups"][str(lag)][state])

    panel, im, tm = {}, {}, {}
    for i, m in enumerate(tic.axis()):
        panel[m] = (100003+i*7, 3, 80000+i*7, 3, -2 if i % 2 else 2, 20003, 0)
        im[m] = Fraction(100+i % 7)
        tm[m] = Fraction((i % 3)-1)
    o = run("--fixed")
    o["panels"] = {c: {"name": tic.SELECT[c], "windows": [
        native.window(panel, a, b, im, tm) for a, b in native.WINDOWS]} for c in native.CODES}
    o["aggregate_sha256"] = hashlib.sha256(canonical(o)).hexdigest()
    f = tmp_path / "generated.json"
    f.write_bytes(canonical(o)+b"\n")
    compare(o, f)
    witness = os.environ.get("QUANTAI_PRIOR_WITNESS")
    if witness:
        p = Path(witness)
        raw = p.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == "a446d69e1bc7edfecbbf92c501c752b9732e36e891779d6aed876e84938e95fc"
        compare(json.loads(raw), p)
