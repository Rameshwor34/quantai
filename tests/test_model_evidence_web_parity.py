"""Native integer arithmetic and optional private actual ridge aggregate proof."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from fractions import Fraction
from pathlib import Path

from quantai.data import cftc_oi_ridge as native

ROOT = Path(__file__).resolve().parents[1]


def test_browser_model_native_same_support_integer_parity():
    node = subprocess.run(["node", "tests/extension-web-v44.cjs", "--parity"],
                          cwd=ROOT / "apps/web", check=True, capture_output=True,
                          encoding="utf-8", timeout=60)
    w = json.loads(node.stdout)
    synthetic = w["synthetic"]
    assert synthetic["training"]["133742"] == {"targets": 80, "fitted": True}
    assert synthetic["cohorts"]["2025"]["contracts"]["133742"]["per_code"] == {"targets": 15, "suppressed": True}
    metric = synthetic["cohorts"]["2025"]["contracts"]["133741"]["per_code"]
    assert metric["ridge_minus_baseline_absolute_error_total_ticks"]["zero"] == 40*(110-100)
    pooled = synthetic["cohorts"]["2024-2026_holdout"]["contracts"]["133741"]["per_code"]
    assert pooled["mae_ticks"]["ridge"] == round(Fraction(40*(80+110+80),120))
    current = os.environ.get("QUANTAI_CFTC_CURRENT_ROOT")
    history = os.environ.get("QUANTAI_CFTC_HISTORY_ROOT")
    local = os.environ.get("QUANTAI_CFTC_RIDGE_WITNESS")
    if current and history and local:
        raw = native.receipt_bytes(Path(history), Path(current))
        assert raw == Path(local).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == "3fa6e17405453abd9e6868a8f8fe8303cbf461d326b9d5267ff76157142e5075"
        results = json.loads(raw)["results"]
        reviewed = w["native"]
        assert reviewed["registeredWitness"] is True
        assert reviewed["coverage"] == results["coverage"]
        assert reviewed["training"] == results["training_contracts"]
        assert reviewed["cohorts"]["2023"] == results["validation_2023_no_tuning"]
        for key, cohort in results["frozen_holdout"].items():
            assert reviewed["cohorts"][key] == cohort
