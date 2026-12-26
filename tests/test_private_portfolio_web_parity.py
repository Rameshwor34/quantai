"""Exact rational browser and Python private intake receipt parity."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from quantai.multicurrency.intake import validate_portfolio


def test_private_portfolio_browser_exact_rational_and_digest_parity():
    web = Path(__file__).resolve().parents[1] / "apps/web"
    node = subprocess.run(["node", "tests/extension-web-v30.cjs", "--parity"], cwd=web, check=True,
                          capture_output=True, encoding="utf-8", timeout=60)
    tests = json.loads(node.stdout)
    assert len(tests["valid"]) == 14
    assert len(tests["hostile"]) == 56
    for test in tests["valid"]:
        reference = validate_portfolio(test["source"].encode("utf-8"))
        assert test["content_sha256"] == reference.pop("content_sha256")
        assert test["body"] == reference
    for test in tests["hostile"]:
        with pytest.raises(ValueError):
            validate_portfolio(test["source"].encode("utf-8"))
