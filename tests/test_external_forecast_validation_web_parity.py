"""Cross-language decoded validation and CPython-compatible randrange witness."""
from __future__ import annotations

import json
import math
import random
import subprocess
from pathlib import Path

import pytest

from quantai.research.external_forecast_validation import BOOTSTRAP_SEED, validate_forecasts


def _compare(actual, expected):
    if isinstance(expected, bool) or expected is None or isinstance(expected, str):
        assert actual == expected
        assert type(actual) is type(expected)
    elif isinstance(expected, (int, float)):
        assert isinstance(actual, (int, float)) and not isinstance(actual, bool)
        assert math.isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-12)
    elif isinstance(expected, dict):
        assert isinstance(actual, dict) and actual.keys() == expected.keys()
        for key in expected:
            _compare(actual[key], expected[key])
    elif isinstance(expected, list):
        assert isinstance(actual, list) and len(actual) == len(expected)
        for item, ref in zip(actual, expected, strict=True):
            _compare(item, ref)
    else:
        raise AssertionError("Unexpected parity value type")


def _python(item):
    d = item["d"]
    return validate_forecasts(item["csv"].encode("utf-8"), horizon_minutes=d["horizon_minutes"],
                              as_of=d["as_of_utc"], block_length=d["block_length_issue_clusters"])


def test_browser_forecast_validation_exact_prng_and_decoded_parity():
    web = Path(__file__).resolve().parents[1] / "apps/web"
    node = subprocess.run(["node", "tests/extension-web-v29.cjs", "--parity"], cwd=web, check=True,
                          capture_output=True, encoding="utf-8", timeout=60)
    fixtures = json.loads(node.stdout)
    assert len(fixtures["valid"]) == 14
    assert len(fixtures["hostile"]) == 34
    rng = random.Random(BOOTSTRAP_SEED)
    assert len(fixtures["bounds"]) == len(fixtures["prng"]) == 2500
    assert fixtures["prng"] == [rng.randrange(n) for n in fixtures["bounds"]]
    for test in fixtures["valid"]:
        reference = _python(test)
        reference.pop("content_sha256")
        _compare(test["body"], reference)
    for test in fixtures["hostile"]:
        with pytest.raises(ValueError):
            _python(test)
