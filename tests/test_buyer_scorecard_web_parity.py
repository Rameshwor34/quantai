"""Browser source-free scorecard parity using generated native inputs only."""
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from quantai.research import buyer_pilot_scorecard as score

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("variant", ["generated", "observer", "over_budget", "untrusted", "ineligible", "failed"])
def test_browser_scorecard_native_parity(tmp_path, variant):
    node = shutil.which("node")
    web = Path(os.environ.get("QUANTAI_SCORE_WEB_CORE", ROOT / "apps" / "web"))
    if not node or not (web / "node_modules" / "typescript").exists():
        pytest.skip("Node TypeScript dependencies not installed")
    folder = tmp_path / "packet"
    score.prepare_demo(folder)
    p, o = folder / "protocol.json", folder / "observations.json"
    protocol, observer = json.loads(p.read_bytes()), json.loads(o.read_bytes())
    if variant != "generated":
        protocol["mode"] = "authorized_local_observer"
        observer.update(mode=protocol["mode"], observer_mode=score.MODES[protocol["mode"]],
                        rights_gate="declared_authorized_local", privacy_gate="declared_authorized_local",
                        observer_consent_gate="declared_voluntary_observer_consent")
    if variant == "over_budget":
        observer["tasks"]["strategy"]["elapsed_ms"] = 60001
    if variant == "untrusted":
        observer["privacy_gate"] = "unknown"
    if variant == "ineligible":
        observer["tasks"]["strategy"]["eligibility"] = "ineligible"
    if variant == "failed":
        protocol["tasks"]["strategy"]["criteria"]["minimum_observations"] = 3
    pr = score.canonical(protocol) + b"\n"
    observer["protocol_sha256"] = hashlib.sha256(pr).hexdigest()
    ob = score.canonical(observer) + b"\n"
    p.write_bytes(pr)
    o.write_bytes(ob)
    raw = score.compose(p, hashlib.sha256(pr).hexdigest(), o, hashlib.sha256(ob).hexdigest())[score.JSON]
    path = tmp_path / "review.json"
    path.write_bytes(raw)
    env = {**os.environ, "NODE_PATH": str(web / "node_modules"), "QUANTAI_SCORE_WEB_CORE": str(web)}
    result = subprocess.run([node, str(ROOT / "apps/web/tests/extension-web-v46.cjs"), "--file", str(path)],
                            env=env, check=True, capture_output=True, text=True)
    actual, expected = json.loads(result.stdout), json.loads(raw)
    assert actual["mode"] == expected["mode"]
    assert actual["privacy"] == expected["privacy_rights_status"]
    for k, r in expected["task_results"].items():
        assert actual["rows"][k] == {"label": r["label"], "technical": r["technical_status"],
                                     "timing": r["time_status"], "acceptance": r["local_pilot_task_acceptance"],
                                     "checks": r["checks"]}
