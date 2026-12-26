"""Direct native computation parity for the generated local browser project only."""
from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path

import pytest

from quantai.multicurrency.intake import validate_portfolio
from quantai.research.external_forecast_validation import validate_forecasts
from quantai.research.external_strategy_validation import validate_csv

ROOT = Path(__file__).resolve().parents[1]


def _equivalent(browser, native):
    if isinstance(native, dict):
        assert browser.keys() == native.keys()
        for k, value in native.items():
            _equivalent(browser[k], value)
    elif isinstance(native, list):
        assert len(browser) == len(native)
        for x, y in zip(browser, native, strict=True):
            _equivalent(x, y)
    elif isinstance(native, float):
        assert browser == pytest.approx(native, rel=1e-12, abs=1e-14)
    else:
        assert browser == native


def test_generated_browser_project_native_recomputation():
    completed = subprocess.run(["node", "tests/extension-web-v32.cjs", "--parity"],
                               cwd=ROOT / "apps/web", check=True, capture_output=True,
                               encoding="utf-8", timeout=60)
    witness = json.loads(completed.stdout)
    sources = witness["fixtures"]
    blob = [base64.b64decode(x["bytes"], validate=True) for x in sources]
    s, f, p = witness["receipts"]
    reference_s = validate_csv(blob[0], basis=sources[0]["declaration"]["basis"],
                               clock=sources[0]["declaration"]["calendar"])
    d = sources[1]["declaration"]
    reference_f = validate_forecasts(blob[1], horizon_minutes=d["horizon_minutes"],
                                    as_of=d["as_of_utc"], block_length=d["block_length_issue_clusters"])
    reference_p = validate_portfolio(blob[2])
    for actual, reference in zip((s, f, p), (reference_s, reference_f, reference_p), strict=True):
        reference.pop("content_sha256", None)
        _equivalent(actual, reference)
    manifest = witness["manifest"]
    assert [x["reported_units"] for x in manifest["items"]] == [6, 33, 1]
    assert [x["paired_support_count"] for x in manifest["items"]] == [6, 27, None]
    assert all(x["source_recomputed"] for x in manifest["items"])
    assert not any(manifest["authorization"].values())
