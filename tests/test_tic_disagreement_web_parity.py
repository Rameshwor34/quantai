"""Native TIC sign, quarter deletion and overlap parity."""
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from quantai.research import tic_stock_flow_disagreement as native
from quantai.research import tic_treasury_holdings as tic

ROOT = Path(__file__).resolve().parents[1]


def test_tic_disagreement_web_native_parity(tmp_path):
    node = shutil.which("node")
    web = Path(os.environ.get("QUANTAI_DIS_WEB_CORE", ROOT / "apps/web"))
    if not node or not (web / "node_modules/typescript").exists():
        pytest.skip("Node TypeScript dependencies not installed")
    env = {**os.environ, "NODE_PATH": str(web / "node_modules"), "QUANTAI_DIS_WEB_CORE": str(web)}
    script = ROOT / "apps/web/tests/extension-web-v63.cjs"

    def run(*args):
        return json.loads(subprocess.run([node, str(script), *map(str, args)], env=env,
                                         check=True, capture_output=True, text=True).stdout)

    def canonical(o):
        return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()

    def compare(o, path):
        got = run("--file", path)
        for k in native.CODES:
            for w, x in zip(o["panels"][k]["windows"], got["panels"][k], strict=True):
                assert x["start"] == w["start"] and x["end"] == w["end"]
                assert x["eligible"] == w["eligible_adjacent"]
                a, b = w["sign_agreement"], x["direction"]
                assert b["net"] == a["delta_vs_net_sign_matrix"]
                assert b["adjusted"] == a["delta_vs_net_plus_valuation_sign_matrix"]
                assert b["a"] == a["net_sign_agree"] and b["b"] == a["net_plus_valuation_sign_agree"]
                assert b["difference"] == a["paired_agreement_difference"]
                assert b["robust"] == a["illustrative_half_display_tick_robust_common_support"]
                q, z = w["quarter_leave_out"], x["quarter"]
                assert z["min"] == q["paired_difference_min"] and z["max"] == q["paired_difference_max"]
                for m, t in zip(q["blocks"], z["blocks"], strict=True):
                    assert t["quarter"] == m["omitted_quarter"]
                    assert t["remaining"] == m["remaining_n"]
                    assert t["delta"] == m["paired_agreement_difference"]
        for w, x in zip(o["official_nonofficial_bridge"], got["bridges"], strict=True):
            assert x["complete"] == w["other_residual_opposing_subgroup_signs"]["complete"]
            assert x["opposed"] == w["other_residual_opposing_subgroup_signs"]["count"]

    panels = {}
    for j, c in enumerate(native.CODES):
        p = {}
        for i, m in enumerate(tic.axis()):
            p[m] = (1000+j+(i % 4)*3, (i % 3)-1, 800, 1, (i % 7)-3, 200, 0)
        panels[c] = (tic.SELECT[c], p)
    o = run("--fixed")
    o["panels"] = {c: {"name": tic.SELECT[c], "windows": [
        native.window(panels[c][1], a, b) for a, b in native.WINDOWS]} for c in native.CODES}
    o["official_nonofficial_bridge"] = [native.subgroup_bridge(panels, a, b)
                                        for a, b in native.WINDOWS]
    o["aggregate_sha256"] = hashlib.sha256(canonical(o)).hexdigest()
    f = tmp_path / "generated.json"
    f.write_bytes(canonical(o)+b"\n")
    compare(o, f)
    witness = os.environ.get("QUANTAI_DIS_WITNESS")
    if witness:
        p = Path(witness)
        raw = p.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == "4152ac973be61da5c36f1e88163e027ad4230319f0de4444c378b042e51b6294"
        compare(json.loads(raw), p)
