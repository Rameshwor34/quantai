"""Native redacted preflight to browser projection parity on generated fixtures."""
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from quantai.research import cross_family_preflight as preflight

ROOT = Path(__file__).resolve().parents[1]


def test_browser_preflight_native_parity(tmp_path):
    node = shutil.which("node")
    web = Path(os.environ.get("QUANTAI_PREFLIGHT_WEB_CORE", ROOT / "apps/web"))
    if not node or not (web / "node_modules/typescript").exists():
        pytest.skip("Node TypeScript dependencies not installed")
    fixture = Path(os.environ.get("QUANTAI_PREFLIGHT_FIXTURES", ROOT / "tests/fixtures"))
    files = {"strategy": "import_preflight_strategy_synthetic.txt",
             "forecast": "external_forecasts_synthetic.txt",
             "portfolio": "private_portfolio_table_native_synthetic.json",
             "fill": "executed_fill_ledger_synthetic.json"}
    sources = {k: (fixture / v).read_bytes() for k, v in files.items()}
    meta = {k: (fixture / f"import_preflight_{k}_metadata_synthetic.json").read_bytes() for k in files}
    cases = [(k, v, meta[k], {}) for k, v in sources.items()]
    cases += [(k, v, meta[k], {}) for k in files for a, v in sources.items() if a != k]
    cases += [("strategy", b"date,strategy_return,SECRET\n2026-01-02,0.01,0.02\n", meta["strategy"], {}),
              ("strategy", b"date,strategy_return,benchmark_return\n2026-02-30,0.01,0.02\n2026-03-01,0.01,0.02\n",
               meta["strategy"], {}),
              ("strategy", sources["strategy"], None, {}),
              ("strategy", b"", meta["strategy"], {}),
              ("strategy", sources["strategy"], meta["strategy"], {"expected_source_sha256": "0"*64}),
              ("strategy", sources["strategy"], None, {"expected_metadata_sha256": "0"*64}),
              ("strategy", sources["strategy"], meta["strategy"], {"expected_metadata_sha256": "0"*64})]
    rights = json.loads(meta["strategy"])
    rights["source_authorization"] = "unknown_or_not_verified"
    cases.append(("strategy", sources["strategy"], json.dumps(rights).encode(), {}))
    rights["declarations"]["clock"] = "wrong"
    cases.append(("strategy", sources["strategy"], json.dumps(rights).encode(), {}))
    portfolio = json.loads(sources["portfolio"])
    del portfolio["positions"][0]["mark"]["event_at"]
    cases.append(("portfolio", json.dumps(portfolio).encode(), meta["portfolio"], {}))
    fill = json.loads(sources["fill"])
    del fill["opening"]["inventory"][fill["instruments"][0]]
    del fill["fills"][0]["fee"]
    cases.append(("fill", json.dumps(fill).encode(), meta["fill"], {}))
    env = {**os.environ, "NODE_PATH": str(web / "node_modules"), "QUANTAI_PREFLIGHT_WEB_CORE": str(web)}
    for index, (family, source, metadata, options) in enumerate(cases):
        raw = preflight.receipt_bytes(source, expected_family=family, metadata=metadata, **options)
        path = tmp_path / f"{index}.json"
        path.write_bytes(raw)
        expected = json.loads(raw)
        process = subprocess.run([node, str(ROOT / "apps/web/tests/extension-web-v50.cjs"), "--file", str(path)],
                                 env=env, capture_output=True, text=True)
        assert process.returncode == 0, (index, family, process.stderr)
        actual = json.loads(process.stdout)
        assert actual["family"] == expected["expected_family"]
        assert actual["detected"] == expected["detected_family"]
        assert actual["status"] == expected["status"]
        assert actual["shape"] == expected["shape_status"]
        assert actual["native"] == expected["native_admission_status"]
        assert actual["rights"] == expected["metadata"]["rights_status"]
        assert actual["diagnostics"] == expected["diagnostics"]
        assert hashlib.sha256(raw).hexdigest() not in process.stdout
