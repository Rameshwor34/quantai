"""Generated native/browser complete OHLCV receipt and rejection parity."""
from __future__ import annotations

import base64
import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from quantai.data.private_market_ohlcv import audit, receipt_bytes

ROOT = Path(__file__).resolve().parents[1]


def test_browser_market_support_exact_native_generated_parity():
    result = subprocess.run(["node", "tests/extension-web-v37.cjs", "--parity"],
                            cwd=ROOT / "apps/web", check=True, capture_output=True,
                            encoding="utf-8", timeout=60)
    witness = json.loads(result.stdout)
    assert len(witness["fixtures"]) == len(witness["admitted"]) == 11

    def inputs(fixture):
        source = base64.b64decode(fixture["csv"], validate=True)
        metadata = base64.b64decode(fixture["metadata"], validate=True)
        kwargs = dict(expected_csv_sha256=hashlib.sha256(source).hexdigest(),
                      expected_metadata_sha256=hashlib.sha256(metadata).hexdigest(),
                      clock=fixture["clock"], as_of_utc=fixture["asOf"])
        return source, metadata, kwargs

    for fixture, browser in zip(witness["fixtures"], witness["admitted"], strict=True):
        source, metadata, kwargs = inputs(fixture)
        assert audit(source, metadata, **kwargs) == browser
        assert receipt_bytes(source, metadata, **kwargs) == (
            json.dumps(browser, sort_keys=True, separators=(",", ":")) + "\n"
        ).encode("ascii")
    assert len(witness["rejected"]) == 33
    for fixture in witness["rejected"]:
        source, metadata, kwargs = inputs(fixture)
        with pytest.raises(ValueError):
            audit(source, metadata, **kwargs)
