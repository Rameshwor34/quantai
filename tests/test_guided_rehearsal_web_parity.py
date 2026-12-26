"""Native count/status witnesses for the guided synthetic rehearsal, not customer evidence."""
from __future__ import annotations

import base64
import hashlib
import json
import subprocess
from pathlib import Path

from quantai.multicurrency.intake import validate_portfolio
from quantai.multicurrency.private_stress import validate_stress
from quantai.multicurrency.stress_review import build_review
from quantai.research.executed_fill_intake import reconcile
from quantai.research.external_forecast_validation import validate_forecasts
from quantai.research.external_strategy_validation import validate_csv
from quantai.research.local_evidence_dossier import verify_paper

ROOT = Path(__file__).resolve().parents[1]


def test_guided_rehearsal_native_support_and_status_witnesses():
    node = subprocess.run(["node", "tests/extension-web-v36.cjs", "--parity"],
                          cwd=ROOT / "apps/web", check=True, capture_output=True,
                          encoding="utf-8", timeout=60)
    witness = json.loads(node.stdout)
    rows = {r["id"]: r for r in witness["rows"]}
    f = witness["fixtures"]
    raw = {k: base64.b64decode(v, validate=True) for k, v in f.items() if k != "declaration"}
    strategy = validate_csv(raw["strategy"], basis="gross", clock="business_daily")
    assert rows["strategy"]["count"] == rows["strategy"]["paired"] == strategy["coverage"]["observations"]
    d = f["declaration"]
    forecasts = validate_forecasts(raw["forecast"], horizon_minutes=d["horizon_minutes"],
                                   as_of=d["as_of_utc"], block_length=d["block_length_issue_clusters"])
    assert rows["forecast"]["count"] == forecasts["coverage"]["issued_rows"]
    assert rows["forecast"]["paired"] == forecasts["paired"]["count"]
    portfolio = validate_portfolio(raw["portfolio"])
    assert portfolio["complete_portfolio"]["nav_complete"] and rows["portfolio"]["count"] == 1
    stress = validate_stress(raw["portfolio"], raw["scenario"])
    assert all(x["complete"] for x in stress["scenarios"])
    assert rows["stress"]["count"] == len(stress["scenarios"])
    review = build_review(raw["portfolioReceipt"], raw["stressReceipt"],
                          expected_portfolio_receipt_sha256=hashlib.sha256(raw["portfolioReceipt"]).hexdigest(),
                          expected_stress_receipt_sha256=hashlib.sha256(raw["stressReceipt"]).hexdigest(),
                          portfolio_source_class="synthetic-fixture", scenario_source_class="synthetic-fixture")
    assert review["mode"] == "aggregate_only_summary_review"
    assert rows["review"]["count"] == review["scenario_count"]
    assert rows["paper"]["count"] == verify_paper(raw["paper"])["observations_reported"]
    filled = reconcile(raw["ledger"], expected_source_sha256=hashlib.sha256(raw["ledger"]).hexdigest())
    assert rows["ledger"]["count"] == filled["coverage"]["fill_count"]
    assert filled["status"] == "matched_declared_snapshots"
