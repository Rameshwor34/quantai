"""Verify decoded browser and Python aggregates against the same synthetic inputs.

Native browser and Python receipt hashes intentionally differ in their float encoding.
"""
import json
import math
import subprocess
from pathlib import Path

import pytest

from quantai.research.external_strategy_validation import validate_csv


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


def test_browser_strategy_validation_decoded_parity():
    web = Path(__file__).resolve().parents[1] / "apps/web"
    completed = subprocess.run(
        ["node", "tests/extension-web-v27.cjs", "--parity"],
        cwd=web, check=True, capture_output=True, encoding="utf-8", timeout=60,
    )
    fixtures = json.loads(completed.stdout)
    assert len(fixtures["valid"]) == 11
    assert len(fixtures["hostile"]) == 25
    for item in fixtures["valid"]:
        expected = validate_csv(item["csv"].encode("utf-8"), basis=item["d"]["basis"], clock=item["d"]["calendar"])
        expected.pop("content_sha256")
        _compare(item["body"], expected)
    for item in fixtures["hostile"]:
        with pytest.raises(ValueError):
            validate_csv(item["csv"].encode("utf-8"), basis=item["d"]["basis"], clock=item["d"]["calendar"])
