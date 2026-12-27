"""Causal fictional mandate revision and native exact predecessor-state witnesses."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from quantai.portfolio.dated_mandate_replay import audit, policy_for, revision_digest
from quantai.portfolio.lot_rebalance import replay_lot_rebalances

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "scripts/fixtures/lot_rebalance_replay_synthetic.json"


def revision(ident, case, observed, effective, parent=None):
    row = {
        "id": ident,
        "effective_at": effective,
        "observed_at": observed,
        "source_receipt_sha256": "f" * 64,
        "prior_revision_sha256": None if parent is None else parent["revision_sha256"],
        "policy": policy_for(case),
    }
    row["revision_sha256"] = revision_digest(row)
    return row


def run(d):
    return audit(json.dumps(d).encode())


def input_case():
    old, new = json.loads(NATIVE.read_bytes())["entries"]
    c1, c2 = old["case"], new["case"]
    c2["min_free_cash_weight_bps"] = 2500
    c2["turnover_cap_bps"] = 3000
    c2["opening_free_cash_minor"] -= 100
    r1 = revision("ORIGINAL", c1, "2019-12-01T12:00:00Z", "2019-12-01T12:00:00Z")
    r2 = revision("REVISED", c2, "2020-01-01T13:00:00Z", "2020-01-02T00:00:00Z", r1)
    first = {
        "case": c1,
        "known_revision_head_sha256": r1["revision_sha256"],
        "active_revision_sha256": r1["revision_sha256"],
        "prior_decision_sha256": None,
        "settled_previous_minor": 0,
        "withdrawal": None,
    }
    d = {
        "schema": "quantai-dated-mandate-replay-v1",
        "classification": "fictional_append_only_mandate",
        "revisions": [r1, r2],
        "decisions": [first],
    }
    p = run(d)["decision_records"][0]["decision_sha256"]
    d["decisions"].append(
        {
            "case": c2,
            "known_revision_head_sha256": r2["revision_sha256"],
            "active_revision_sha256": r2["revision_sha256"],
            "prior_decision_sha256": p,
            "settled_previous_minor": 300,
            "withdrawal": {
                "minor": 100,
                "stipulated_at": "2020-01-01T14:00:00Z",
                "observed_at": "2020-01-01T15:00:00Z",
                "receipt_sha256": "e" * 64,
            },
        }
    )
    return d


def resign_last_revision(d):
    r = d["revisions"][-1]
    r["revision_sha256"] = revision_digest(r)
    d["decisions"][-1]["known_revision_head_sha256"] = r["revision_sha256"]
    d["decisions"][-1]["active_revision_sha256"] = r["revision_sha256"]


def test_native_bridge_and_prior_decision_preserved_under_revision_withdrawal():
    d = input_case()
    r = run(d)
    assert r["status"] == "complete_model_replay"
    a, b = r["decision_records"]
    assert a["active_revision_id"] == "ORIGINAL"
    assert b["active_revision_id"] == "REVISED"
    assert b["prior_decision_sha256"] == a["decision_sha256"]
    assert b["withdrawn_free_cash_minor"] == 100
    assert b["settled_previous_minor"] == 300
    first = a["native_report"]
    second = b["native_report"]
    assert (
        second["ledger"]["opening_free_cash_minor"] == first["closing_state"]["free_cash_minor"] + 300 - 100
    )
    assert second["ledger"]["opening_unsettled_minor"] == first["closing_state"]["unsettled_minor"] - 300
    assert (
        second["ledger"]["opening_nav_minor"]
        == first["ledger"]["postcost_nav_minor"] + b["intervening_model_mark_pnl_minor"] - 100
    )
    native = replay_lot_rebalances(json.loads(NATIVE.read_bytes())["entries"])
    assert native["records"][0]["report"] == first
    assert b["native_report"]["ledger"]["feasible"] is True


def test_later_append_does_not_rewrite_prior_decision_receipts():
    d = input_case()
    before = run(d)["decision_records"]
    d["revisions"].append(
        revision(
            "FUTURE",
            d["decisions"][1]["case"],
            "2020-01-03T11:00:00Z",
            "2020-01-04T00:00:00Z",
            d["revisions"][-1],
        )
    )
    assert run(d)["decision_records"] == before


def test_announced_future_revision_is_known_but_not_active():
    d = input_case()
    d["decisions"] = d["decisions"][:1]
    r = d["revisions"][1]
    r["observed_at"] = "2019-12-31T12:00:00Z"
    r["revision_sha256"] = revision_digest(r)
    d["decisions"][0]["known_revision_head_sha256"] = r["revision_sha256"]
    a = run(d)["decision_records"][0]
    assert a["active_revision_id"] == "ORIGINAL"
    assert a["known_revision_head_sha256"] == r["revision_sha256"]


def test_late_revision_not_applied_to_earlier_decision():
    d = input_case()
    r = d["revisions"][1]
    r["observed_at"] = "2020-01-02T13:00:00Z"
    r["revision_sha256"] = revision_digest(r)
    with pytest.raises(ValueError, match="as-of revision"):
        run(d)
    d["decisions"][1]["known_revision_head_sha256"] = d["revisions"][0]["revision_sha256"]
    d["decisions"][1]["active_revision_sha256"] = d["revisions"][0]["revision_sha256"]
    with pytest.raises(ValueError, match="constraints differ"):
        run(d)
    c = d["decisions"][1]["case"]
    c["min_free_cash_weight_bps"] = 1000
    c["turnover_cap_bps"] = 9000
    assert run(d)["decision_records"][1]["active_revision_id"] == "ORIGINAL"


def test_infeasible_new_mandate_retains_prior_and_stops():
    d = input_case()
    c = d["decisions"][1]["case"]
    c["turnover_cap_bps"] = 0
    c["min_free_cash_weight_bps"] = 0
    c["assets"][0]["min_weight_bps"] = 9000
    d["revisions"][-1]["policy"] = policy_for(c)
    resign_last_revision(d)
    r = run(d)
    assert r["status"] == "stopped_at_unresolved_decision"
    assert len(r["decision_records"]) == 1
    assert r["blocker"]["step"] == 1
    assert r["blocker"]["status"] == "withheld_native_solver_or_certificate"


@pytest.mark.parametrize(
    "mutation",
    [
        lambda d: d["revisions"][1].update(prior_revision_sha256="a" * 64),
        lambda d: d["revisions"][1].update(revision_sha256="a" * 64),
        lambda d: d["revisions"][1]["policy"].update(turnover_cap_bps=1),
        lambda d: d["decisions"][1].update(prior_decision_sha256="a" * 64),
        lambda d: d["decisions"][1].update(known_revision_head_sha256="a" * 64),
        lambda d: d["decisions"][1].update(active_revision_sha256=d["revisions"][0]["revision_sha256"]),
        lambda d: d["decisions"][1]["case"].update(opening_free_cash_minor=999),
        lambda d: d["decisions"][1]["case"].update(opening_state_receipt_sha256="a" * 64),
        lambda d: d["decisions"][1].update(settled_previous_minor=9999),
        lambda d: d["decisions"][1]["withdrawal"].update(minor=900),
        lambda d: d["decisions"][1]["withdrawal"].update(observed_at="2020-01-02T12:00:01Z"),
        lambda d: d["decisions"][1]["withdrawal"].update(stipulated_at="2019-12-31T12:00:00Z"),
    ],
)
def test_hostile_changed_prefix_state_and_future_claims(mutation):
    d = input_case()
    mutation(d)
    with pytest.raises(ValueError):
        run(d)


def test_strict_prior_notice_boundary():
    d = input_case()
    d["revisions"][1]["observed_at"] = d["decisions"][1]["case"]["decision_at"]
    resign_last_revision(d)
    with pytest.raises(ValueError, match="as-of revision"):
        run(d)


def test_retroactive_effective_order_and_axis_change_rejected():
    d = input_case()
    d["revisions"][1]["effective_at"] = "2019-11-01T12:00:00Z"
    resign_last_revision(d)
    with pytest.raises(ValueError, match="effective ordering"):
        run(d)
    d = input_case()
    d["revisions"][1]["policy"]["assets"]["OTHER"] = {
        "eligible": False,
        "min_weight_bps": 0,
        "max_weight_bps": 0,
    }
    d["revisions"][1]["policy"]["target_asset_weight_bps"]["OTHER"] = 0
    resign_last_revision(d)
    with pytest.raises(ValueError, match="inventory axis"):
        run(d)


def test_cli_receipt_and_policy_deltas():
    import subprocess
    import sys

    fixture = ROOT / "scripts/fixtures/financial_dated_mandate_synthetic.json"
    cli = ROOT / "scripts/audit_dated_mandate_replay.py"
    arg = [sys.executable, str(cli), "--input", str(fixture)]
    result = subprocess.run(arg, capture_output=True, check=True).stdout
    assert json.loads(result) == audit(fixture.read_bytes())
    assert (
        json.loads(result)["receipt_sha256"]
        == "6bacbea923eac9c30a50715e02b2923bb2159aba629530668804c339c31c9f0c"
    )
    assert subprocess.run(arg, capture_output=True, check=True).stdout == result
    md = subprocess.run(arg + ["--format", "markdown"], capture_output=True, check=True, text=True).stdout
    assert "ORIGINAL" in md and "REVISED" in md and "Withdrawal" in md
    assert json.loads(result)["decision_records"][1]["policy_top_level_keys_changed"] == [
        "min_free_cash_weight_bps",
        "turnover_cap_bps",
    ]
