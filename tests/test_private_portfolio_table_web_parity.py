"""Generated browser/private portfolio table adapter exact native receipt parity."""
from __future__ import annotations

import base64
import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from quantai.multicurrency.table_intake import adapt, receipt_bytes

ROOT = Path(__file__).resolve().parents[1]


def test_browser_portfolio_table_full_native_adapter_receipt_parity():
    result = subprocess.run(["node", "tests/extension-web-v45.cjs", "--parity"],
                            cwd=ROOT/"apps/web", check=True, capture_output=True,
                            encoding="utf-8", timeout=60)
    witness = json.loads(result.stdout)

    def inputs(fixture):
        sources = {k: base64.b64decode(v,validate=True) for k,v in fixture["inputs"].items()}
        config = base64.b64decode(fixture["config"],validate=True)
        kwargs = dict(source_format=fixture["format"], expected_input_sha256={
            k:hashlib.sha256(v).hexdigest() for k,v in sources.items()},
            expected_config_sha256=hashlib.sha256(config).hexdigest())
        return sources, config, kwargs

    assert len(witness["fixtures"]) == len(witness["admitted"]) == 9
    for fixture, browser in zip(witness["fixtures"],witness["admitted"],strict=True):
        sources, config, kwargs = inputs(fixture)
        native = adapt(sources,config,**kwargs)
        assert native.normalized == base64.b64decode(browser["normalized"],validate=True)
        assert native.receipt == browser["receipt"]
        assert receipt_bytes(native) == (
            json.dumps(browser["receipt"],sort_keys=True,separators=(",",":"))+"\n"
        ).encode("ascii")
    assert len(witness["rejected"]) == 37
    for fixture in witness["rejected"]:
        sources, config, kwargs = inputs(fixture)
        with pytest.raises(ValueError):
            adapt(sources,config,**kwargs)
