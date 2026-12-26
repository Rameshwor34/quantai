"""Independent native aggregate checks for the redacted browser Evidence Desk."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path

from quantai.multicurrency.intake import validate_portfolio
from quantai.paper.model import canonical
from quantai.research.dossier_v2_receipt_checks import verify_forecast
from quantai.research.local_evidence_dossier import verify_external, verify_paper

ROOT = Path(__file__).resolve().parents[1]


def _native_frame(browser_text):
    e = json.loads(browser_text)
    body = e["body"]
    # Native float serialization is intentionally distinct. Reframe the decoded
    # aggregate only for independently exercising native summary validators.
    return canonical({**body, "content_sha256": hashlib.sha256(canonical(body)).hexdigest()}) + b"\n"


def test_browser_desk_native_aggregate_summary_support_and_redaction():
    node = subprocess.run(["node", "tests/extension-web-v31.cjs", "--parity"],
                          cwd=ROOT / "apps/web", check=True, capture_output=True, encoding="utf-8", timeout=60)
    witness = json.loads(node.stdout)
    receipts = witness["receipts"]
    strategy = verify_external(_native_frame(receipts["strategy"]))
    forecast = verify_forecast(_native_frame(receipts["forecast"]))
    empty_forecast = verify_forecast(_native_frame(receipts["noPair"]))
    paper = verify_paper(receipts["paper"].encode("ascii"))
    implementation = Path(os.environ.get("QUANTAI_DESK_REPO_ROOT", str(ROOT)))
    raw = (implementation / "scripts/fixtures/private_portfolio_intake_demo.json").read_bytes()
    reference = validate_portfolio(raw)
    browser = json.loads(receipts["portfolio"])
    assert browser["content_sha256"] == reference.pop("content_sha256")
    assert browser["body"] == reference
    summary = witness["summary"]
    assert [(x["kind"], x["reported_units"], x["paired_support_count"]) for x in summary["items"]] == [
        ("strategy", strategy["observations_reported"], strategy["observations_reported"]),
        ("forecast", forecast["reported_units"], forecast["joint_support_count"]),
        ("portfolio", 1, None),
        ("paper", paper["observations_reported"], None),
    ]
    assert empty_forecast["joint_support_count"] == 0
    assert summary["receipt_counts"] == {"strategy": 1, "forecast": 1, "portfolio": 1, "paper": 1}
    assert summary["sources_recomputed"] == 0
    assert not any(summary["authorization"].values())
    assert all(not x["source_recomputed"] for x in summary["items"])
    text = json.dumps(summary, sort_keys=True)
    assert not any(s in text for s in ("USD", "2024-", "2026-", "total_return", "brier", "nav_base_minor",
                                      "receipt_file_sha256", "SYN0", "fileSha"))
