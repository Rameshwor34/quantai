"""Synthetic native capture-clock parity and optional local actual CFTC aggregate proof."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

from quantai.data import cftc_current_bridge as native
from quantai.data import cftc_position_source as base

ROOT = Path(__file__).resolve().parents[1]


def test_browser_cftc_capture_scope_and_native_local_witness():
    node = subprocess.run(["node", "tests/extension-web-v42.cjs", "--parity"],
                          cwd=ROOT / "apps/web", check=True, capture_output=True,
                          encoding="utf-8", timeout=60)
    witness = json.loads(node.stdout)
    synthetic = witness["synthetic"]
    rows = [base.Row(day, code, "SYNTHETIC", ("CME", "00", "133"), "(TEST)",
                     100, {}, (0, 0, 0, 0), 0)
            for day in native.axis(2026) for code in native.CODES]
    capture = datetime(2026, 12, 26, 6, 0, 0, 2, tzinfo=UTC)
    for label, issue in (("before", capture-timedelta(microseconds=1)),
                         ("at", capture), ("due", native.SCHEDULE[-1][0])):
        original = native.view_status(rows, capture, issue)
        reviewed = synthetic[label]["view"]
        assert original["status"] == reviewed["status"]
        assert reviewed["source_lateness_verified"] is False
        if label == "before":
            assert synthetic[label]["annual"] == []
            assert "latest_observed_report_label" not in reviewed
        else:
            assert original["latest_observed_report_label"] == reviewed["latest_observed_report_label"]
            assert reviewed["next_expected_label"] is None
    current = os.environ.get("QUANTAI_CFTC_CURRENT_ROOT")
    history = os.environ.get("QUANTAI_CFTC_HISTORY_ROOT")
    local = os.environ.get("QUANTAI_CFTC_AGGREGATE_WITNESS")
    if current and history and local:
        # The actual local receipt and raw archive directories are deliberately NOT bundled or published.
        raw = native.receipt_bytes(Path(current), Path(history))
        assert raw == Path(local).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == "6d26279ad7e2857cc6f0fd1461423800294b8077d452c32669d8a26ae60bf81d"
        captured = json.loads(raw)
        summary = witness["native"]
        assert summary["registered_native_witness_pin_matches"] is True
        assert summary["original_sources_recomputed"] is False
        for year in summary["annual"]:
            reference = captured["chronological_coverage"][str(year["year"])]
            for key in ("report_labels", "contract_codes", "quarantine_rows",
                        "all_four_common_reconciled_labels"):
                assert year[key] == reference[key]
            for code in year["selected"]:
                original = reference["selected_codes"][code["contract_code"]]
                for key in ("observed_labels", "reconciled_labels", "identity_triplet_count"):
                    assert code[key] == original[key]
