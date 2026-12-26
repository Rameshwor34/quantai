"""Pinned native paper-risk receipt and independently recomputed oracle parity."""
from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path

from quantai.paper_risk_audit.replay import load_inputs, receipt_bytes

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "scripts" / "fixtures"


def test_browser_native_paper_risk_review_generated_parity():
    node = subprocess.run(["node", "tests/extension-web-v38.cjs", "--parity"],
                          cwd=ROOT / "apps/web", check=True, capture_output=True,
                          encoding="utf-8", timeout=60)
    w = json.loads(node.stdout)
    inputs = load_inputs(FIX / "paper_risk_plan.json", "74b97457d84a893bec51a780cce6c3eacc77febdf786bd94e1116a2e55153b7b",
                         FIX / "multi_paper_signals.json", "67d0f3611546989efbcccf0e88a17e2b2b804811c7dbab556516b311c3dc587d",
                         FIX / "multi_paper_quotes.json", "3e2bb6c35e329a383250dfce9f9fdbb9837c50a1514eecd468570f0a6bd14cd0")
    native = receipt_bytes(*inputs)
    assert native == base64.b64decode(w["native"], validate=True)
    receipt = json.loads(native)
    summary = w["summary"]
    assert summary["policy"] == receipt["policy"]
    assert summary["recovery_oracle"]["allowed_vector"] == receipt["recovery_oracle"]["allowed_vector"]
    for kind in ("prefix", "full"):
        actual, original = summary[kind], receipt[kind]
        for name in ("observations", "known_nav_samples", "unknown_nav_samples", "flag_counts",
                     "native_submit_shadow_counts", "native_submit_shadow_by_baseline_result",
                     "baseline_fill_events_during_shadow_block"):
            assert actual[name] == original[name]
        assert actual["final_nav_status"] == ("unknown_withheld" if original["final_nav_cents"] is None else "known")
        assert actual["prospective_shadow_next_intent"] == (
            "would_allow" if original["last_gate_allows_next_intent"] else "would_block"
        )
    assert summary["original_sources_recomputed"] is False
    assert not any(summary["authorization"].values())
