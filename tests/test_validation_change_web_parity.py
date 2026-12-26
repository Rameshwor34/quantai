"""Browser category/action parity against exact generated native revision receipts."""
import importlib.util
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from quantai.paper.model import canonical
from quantai.research import validation_change_control as native

ROOT = Path(__file__).resolve().parents[1]


def test_change_control_browser_native_parity(tmp_path):
    node = shutil.which("node")
    web = Path(os.environ.get("QUANTAI_CHANGE_WEB_CORE", ROOT / "apps/web"))
    if not node or not (web / "node_modules/typescript").exists():
        pytest.skip("Node TypeScript dependencies not installed")
    test_dir = Path(os.environ.get("QUANTAI_CHANGE_NATIVE_TESTS", ROOT / "tests"))
    spec = importlib.util.spec_from_file_location("generated_change_cases", test_dir / "test_validation_change_control.py")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    root = tmp_path / "case"
    root.mkdir()
    first, pin1, second, pin2, blobs = helper.make_case(root)
    baseline = native.receipt_bytes(first, pin1, second, pin2)
    receipts = [baseline]
    # Rights carry-forward and identical receipt cannot demonstrate remediation.
    p1 = helper.write_revision(first, 1, None, blobs, {"strategy": {"issue": "rights_unresolved"}})
    p2 = helper.write_revision(second, 2, p1, blobs, {"strategy": {"retest": "declared_completed"}})
    receipts.append(native.receipt_bytes(first, p1, second, p2))
    # Initial absence, still absent, added, removed and withheld.
    one = {"forecast": blobs["forecast"], "portfolio": blobs["portfolio"]}
    two = {"strategy": blobs["strategy"]}
    p1 = helper.write_revision(first, 1, None, one)
    p2 = helper.write_revision(second, 2, p1, two)
    receipts.append(native.receipt_bytes(first, p1, second, p2))
    portfolio_source = json.loads(helper.generated_sources()["portfolio"])
    portfolio_source["positions"][0]["mark"] = None
    two["portfolio"] = helper.portfolio_receipt(canonical(portfolio_source))
    p2 = helper.write_revision(second, 2, p1, two, {"portfolio": {"issue": "coverage",
                                                                        "retest": "declared_completed"}})
    receipts.append(native.receipt_bytes(first, p1, second, p2))
    # Direct native classifier oracle for generated receipt-only and both-change categories.
    for both in (False, True):
        body = json.loads(baseline)
        a = native.evidence("strategy", blobs["strategy"], native.digest(blobs["strategy"]))
        b = {**a, "receipt_sha": "1"*64}
        if both:
            b.update(input_sha="2"*64, declaration_sha="3"*64)
        first_row = {"facts": a, "issue": "none", "retest": "not_requested", "reviewer": "declared_ready"}
        second_row = {"facts": b, "issue": "changed_method", "retest": "declared_completed",
                      "reviewer": "declared_ready"}
        h = body["family_histories"][3]
        h["revision_1"] = {**native.classify(None, first_row), "family": "strategy"}
        h["revision_2"] = {**native.classify(first_row, second_row), "family": "strategy"}
        body.pop("content_sha256")
        receipts.append(canonical({**body, "content_sha256": native.digest(canonical(body))}) + b"\n")
    env = {**os.environ, "NODE_PATH": str(web / "node_modules"), "QUANTAI_CHANGE_WEB_CORE": str(web)}
    for i, raw in enumerate(receipts):
        path = tmp_path / f"{i}.json"
        path.write_bytes(raw)
        proc = subprocess.run([node, str(ROOT / "apps/web/tests/extension-web-v52.cjs"), "--file", str(path)],
                              env=env, check=True, capture_output=True, text=True)
        actual, expected = json.loads(proc.stdout), json.loads(raw)
        assert actual["histories"] == expected["family_histories"]
        assert actual["assertions"] == expected["assertions"]
