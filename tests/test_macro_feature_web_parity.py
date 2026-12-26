"""Synthetic native macro model outputs and optional exact private witness parity."""
import hashlib
import json
import os
import shutil
import subprocess
from datetime import date, timedelta
from pathlib import Path

import pytest

from quantai.data import cftc_oi_ridge as ridge
from quantai.research import cftc_macro_ridge_exploratory as native

ROOT = Path(__file__).resolve().parents[1]


def test_macro_feature_browser_native_parity(tmp_path):
    node = shutil.which("node")
    web = Path(os.environ.get("QUANTAI_MACRO_WEB_CORE", ROOT / "apps/web"))
    if not node or not (web / "node_modules/typescript").exists():
        pytest.skip("Node TypeScript dependencies not installed")
    env = {**os.environ, "NODE_PATH": str(web / "node_modules"), "QUANTAI_MACRO_WEB_CORE": str(web)}
    script = ROOT / "apps/web/tests/extension-web-v53.cjs"

    def run(*args):
        return json.loads(subprocess.run([node, str(script), *map(str, args)], env=env,
                                         check=True, capture_output=True, text=True).stdout)

    fixed = run("--fixed")
    coverage, training, models, features = {}, {}, {}, {}
    for code in ridge.CODES:
        coverage[code], features[code] = {}, {}
        for y in ridge.YEARS:
            n = 10 if y <= 2022 else 24
            axis = 53 if y == 2024 else 52
            coverage[code][str(y)] = {"macro_supported": n, "native_missing_exact_week_chain": axis-n}
            features[code][y] = [native.Extended(ridge.Example(date(y, 1, 2)+timedelta(days=7*i),
                                                               code, 1000*i, (i, 2*i, 3*i, 4*i, 5*i), 0, 0), 0)
                                 for i in range(n)]
        train = sum((features[code][y] for y in range(2019, 2023)), [])
        models[code] = (ridge.fit([x.original for x in train]), native.fit_macro(train))
        training[code] = {"targets": 40, "both_models_fitted": True}
    evaluation = {}
    for key, ys in [("2023_untuned_validation", [2023]), ("2024", [2024]), ("2025", [2025]),
                    ("2026_partial", [2026]), ("2024_26_already_examined", [2024, 2025, 2026])]:
        contracts = {}
        for code in ridge.CODES:
            e = native.evaluate(sum((features[code][y] for y in ys), []), *models[code])
            contracts[code] = {"per_contract": e, "four_common": e}
            if code != "133742":
                contracts[code]["core_common"] = e
        evaluation[key] = {"four_common_targets": 24*len(ys), "core_common_targets": 24*len(ys),
                           "contracts": contracts}
    body = {**fixed, "results": {"coverage": coverage, "matched_training": training, "evaluation": evaluation}}

    def canonical(x):
        return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()

    path = tmp_path / "synthetic.json"
    path.write_bytes(canonical({**body, "aggregate_sha256": hashlib.sha256(canonical(body)).hexdigest()}) + b"\n")
    actual = run("--file", path)
    assert actual["coverage"] == coverage
    assert actual["training"] == training
    assert actual["cohorts"] == evaluation
    witness = os.environ.get("QUANTAI_MACRO_WITNESS")
    if witness:
        raw = Path(witness).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == "b380ef354e901e2bb46214f0d24a8545c39f191764054b9ae2ca673cafd7ba52"
        actual = run("--file", witness)
        expected = json.loads(raw)["results"]
        assert actual["coverage"] == expected["coverage"]
        assert actual["training"] == expected["matched_training"]
        assert actual["cohorts"] == expected["evaluation"]
        private = os.environ.get("QUANTAI_MACRO_PRIVATE_ROOT")
        if private:
            root = Path(private)
            assert native.receipt_bytes(root/"cftc-multiyear-private", root/"cftc-current-private",
                                        root, root/"treasury-current-private") == raw
