"""Exact native aggregate-only review parity on generated paired receipts."""
from __future__ import annotations

import base64
import hashlib
import json
import subprocess
from pathlib import Path

from quantai.multicurrency.model import canonical
from quantai.multicurrency.stress_review import build_review, review_bytes

ROOT = Path(__file__).resolve().parents[1]


def test_browser_stress_review_native_json_parity():
    node = subprocess.run(["node", "tests/extension-web-v34.cjs", "--parity"],
                          cwd=ROOT / "apps/web", check=True, capture_output=True,
                          encoding="utf-8", timeout=60)
    records = json.loads(node.stdout)
    assert len(records) == 2
    for record in records:
        a = base64.b64decode(record["portfolio"], validate=True)
        b = base64.b64decode(record["stress"], validate=True)
        opts = dict(expected_portfolio_receipt_sha256=hashlib.sha256(a).hexdigest(),
                    expected_stress_receipt_sha256=hashlib.sha256(b).hexdigest(),
                    portfolio_source_class="synthetic-fixture", scenario_source_class="synthetic-fixture")
        result = build_review(a, b, **opts)
        assert record["review"] == result
        assert record["jsonText"].encode("ascii") == canonical(record["review"]) + b"\n" == review_bytes(a, b, format="json", **opts)
