"""Native safe-summary categorical parity; never access private proof or replay trial."""
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from quantai.research import trial_evaluation_summary as native
from quantai.research import trial_install_readiness as install

ROOT = Path(__file__).resolve().parents[1]


def test_trial_summary_browser_native_parity(tmp_path):
    node = shutil.which("node")
    web = Path(os.environ.get("QUANTAI_TRIAL_WEB_CORE", ROOT / "apps/web"))
    if not node or not (web / "node_modules/typescript").exists():
        pytest.skip("Node TypeScript dependencies not installed")
    env = {**os.environ, "NODE_PATH": str(web / "node_modules"), "QUANTAI_TRIAL_WEB_CORE": str(web)}
    script = ROOT / "apps/web/tests/extension-web-v54.cjs"
    base = dict(schema=install.SCHEMA, revision="a"*40, archive_sha256="b"*64,
                python_version="3.12.0", python_final_release=True, stdlib_probe="isolated_stdlib_imports_pass",
                extraction="fresh_exact_extraction", disk=install.CATEGORIES[0], memory=install.CATEGORIES[0],
                optional_full_stack=dict(node_version="20.0.0", next_engine_minimum="18.0.0",
                                         node_engine_status="declared_minimum_met",
                                         python_direct={"mock-a": "declared_range_met", "mock-b": "missing"},
                                         npm_direct={"mock-c": "unverified_metadata"}))
    cases = [
        base,
        {**base, "disk": install.CATEGORIES[1], "memory": install.CATEGORIES[2], "optional_full_stack": None},
        {**base, "python_version": "3.11.0", "python_final_release": False,
         "stdlib_probe": "isolated_stdlib_probe_unavailable", "extraction": "missing_or_unsafe_extraction",
         "disk": install.CATEGORIES[2], "memory": install.CATEGORIES[1]},
        {**base, "optional_full_stack": {**base["optional_full_stack"], "node_version": None,
                                        "node_engine_status": "unavailable_or_unsupported_engine_range"}},
        {**base, "optional_full_stack": {**base["optional_full_stack"], "node_version": "17.0.0",
                                        "node_engine_status": "declared_minimum_not_met",
                                        "python_direct": {"mock": "declared_range_not_met"},
                                        "npm_direct": {"mock": "lock_version_mismatch"}}},
        {**base, "optional_full_stack": None},
    ]

    def project(path):
        return json.loads(subprocess.run([node, str(script), "--file", str(path)], env=env,
                                         check=True, capture_output=True, text=True).stdout)

    def compare(actual, expected):
        assert actual["technical"] == expected["technical_execution"]
        assert actual["arithmetic"] == expected["generated_workflow_arithmetic"]
        assert actual["gates"] == expected["recorded_first_run_gates"]
        assert actual["actions"] == expected["recorded_installation_actions"]
        assert actual["installation"] == expected["recorded_installation"]
        assert actual["authorization"] == expected["authorization"]
        if expected["recorded_node_engine_status"] is None:
            assert actual["optional"] is None
        else:
            assert actual["optional"]["node"] == expected["recorded_node_engine_status"]
            assert actual["optional"]["python"] == expected["recorded_python_direct_status_counts"]
            assert actual["optional"]["npm"] == expected["recorded_npm_direct_status_counts"]

    for j, obs in enumerate(cases):
        expected = native._body(install.summarize(obs), {"python": "3.12.0", "platform_family": "other"})
        raw = native.canonical(expected) + b"\n"
        path = tmp_path / f"{j}.json"
        path.write_bytes(raw)
        compare(project(path), expected)
    witness = os.environ.get("QUANTAI_TRIAL_WITNESS")
    if witness:
        raw = Path(witness).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == "5369e21a333f3448326def542a1a283588898a22ecaf663f9a3a59bfaab8244c"
        compare(project(Path(witness)), json.loads(raw))
