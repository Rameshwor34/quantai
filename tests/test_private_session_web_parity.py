"""Generated native/browser session support complete receipt and rejection parity."""
from __future__ import annotations

import base64
import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from quantai.data.private_session_ledger import audit, receipt_bytes

ROOT = Path(__file__).resolve().parents[1]


def test_browser_session_exact_native_generated_receipt_parity():
    result = subprocess.run(["node", "tests/extension-web-v41.cjs", "--parity"],
                            cwd=ROOT / "apps/web", check=True, capture_output=True,
                            encoding="utf-8", timeout=60)
    witness = json.loads(result.stdout)
    assert len(witness["fixtures"]) == len(witness["admitted"]) == 10

    def inputs(fixture):
        source = base64.b64decode(fixture["source"], validate=True)
        ledger = base64.b64decode(fixture["ledger"], validate=True)
        kwargs = dict(expected_source_sha256=hashlib.sha256(source).hexdigest(),
                      expected_ledger_sha256=hashlib.sha256(ledger).hexdigest(),
                      clock=fixture["clock"], as_of_utc=fixture["asOf"])
        return source, ledger, kwargs

    for fixture, browser in zip(witness["fixtures"], witness["admitted"], strict=True):
        source, ledger, kwargs = inputs(fixture)
        assert audit(source, ledger, **kwargs) == browser
        assert receipt_bytes(source, ledger, **kwargs) == (
            json.dumps(browser, sort_keys=True, separators=(",", ":")) + "\n"
        ).encode("ascii")
    assert len(witness["rejected"]) == 30
    for fixture in witness["rejected"]:
        source, ledger, kwargs = inputs(fixture)
        with pytest.raises(ValueError):
            audit(source, ledger, **kwargs)
