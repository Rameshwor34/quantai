"""Exact native stress arithmetic/receipt parity for generated browser fixtures."""
from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path

from quantai.multicurrency.private_stress import validate_stress

ROOT = Path(__file__).resolve().parents[1]


def test_browser_stress_exact_native_generated_receipt_parity():
    result = subprocess.run(["node", "tests/extension-web-v33.cjs", "--parity"],
                            cwd=ROOT / "apps/web", check=True, capture_output=True,
                            encoding="utf-8", timeout=60)
    witness = json.loads(result.stdout)
    assert len(witness["fixtures"]) == len(witness["admitted"]) == 6
    for fixture, browser in zip(witness["fixtures"], witness["admitted"], strict=True):
        portfolio = base64.b64decode(fixture["portfolio"], validate=True)
        scenarios = base64.b64decode(fixture["scenario"], validate=True)
        native = validate_stress(portfolio, scenarios)
        assert browser == native
