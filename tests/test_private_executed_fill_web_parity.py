"""Generated native/browser complete receipt and rejection parity."""
from __future__ import annotations

import base64
import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from quantai.research.executed_fill_intake import receipt_bytes, reconcile

ROOT = Path(__file__).resolve().parents[1]


def test_browser_fill_exact_native_generated_receipt_parity():
    result = subprocess.run(["node", "tests/extension-web-v35.cjs", "--parity"],
                            cwd=ROOT / "apps/web", check=True, capture_output=True,
                            encoding="utf-8", timeout=60)
    witness = json.loads(result.stdout)
    assert len(witness["fixtures"]) == len(witness["admitted"]) == 7
    for fixture, browser in zip(witness["fixtures"], witness["admitted"], strict=True):
        source = base64.b64decode(fixture, validate=True)
        pin = hashlib.sha256(source).hexdigest()
        assert reconcile(source, expected_source_sha256=pin) == browser
        assert receipt_bytes(source, expected_source_sha256=pin) == (
            json.dumps(browser, sort_keys=True, separators=(",", ":")) + "\n"
        ).encode("ascii")
    assert len(witness["rejected"]) == 32
    for fixture in witness["rejected"]:
        source = base64.b64decode(fixture, validate=True)
        with pytest.raises(ValueError):
            reconcile(source, expected_source_sha256=hashlib.sha256(source).hexdigest())
