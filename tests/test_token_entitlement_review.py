"""Exact fictional chain-contract migrations and fork/airdrop rights."""

from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.research.token_entitlement_review import audit

FIXTURE = Path(__file__).resolve().parents[1] / "scripts/fixtures/financial_token_entitlement_synthetic.json"


def data():
    return json.loads(FIXTURE.read_bytes())


def run(d=None):
    return audit(FIXTURE.read_bytes() if d is None else json.dumps(d).encode())["reviews"]


def f(v):
    return None if v is None else Fraction(int(v["numerator"]), int(v["denominator"]))


def action(row, k):
    return next(x for x in row["actions"] if x["action"] == k)


def test_same_ticker_distinct_identity_and_full_native_conversion():
    a, b, c, d, e = run()
    old, new = [x for x in a["known_registry_identities"] if x["ticker"] == "FICT_SAME"]
    assert old["chain"] != new["chain"] and old["contract"] != new["contract"]
    assert a["actions"] == []
    assert f(a["conditional_complete_reference_total_minor"]) == 700
    assert action(b, "FICT_MIGRATE")["state"] == "announced_not_effective"
    assert f(b["conditional_complete_reference_total_minor"]) == 700
    assert action(c, "FICT_MIGRATE")["state"] == "awaiting_observed_settlement"
    assert f(action(c, "FICT_MIGRATE")["entitled_target_atomic"]) == 25
    assert c["opening_plus_supported_settlement_atomic"] == {"FICT_OLD": 125, "FICT_PARENT": 4}
    assert c["conditional_complete_reference_total_minor"] is None
    m = action(d, "FICT_MIGRATE")
    assert m["state"] == "settled_declared_units"
    assert m["applied_old_debit_atomic"] == 125 and m["applied_new_credit_atomic"] == 25
    assert d["opening_plus_supported_settlement_atomic"] == {
        "FICT_OLD": 0,
        "FICT_PARENT": 4,
        "FICT_NEW": 25,
        "FICT_FORK": 100,
    }
    assert action(e, "FICT_FORK_ACTION")["applied_old_debit_atomic"] == 0
    assert action(e, "FICT_FORK_ACTION")["applied_new_credit_atomic"] == 100
    assert action(e, "FICT_AIRDROP")["state"] == "declared_ineligible"
    assert d["conditional_complete_reference_total_minor"] is None
    assert f(d["supported_reference_subtotal_minor_not_total"]) == 700
    assert e["opening_plus_supported_settlement_atomic"] == d["opening_plus_supported_settlement_atomic"]
    assert f(e["conditional_complete_reference_total_minor"]) == 730


def test_fractional_atomic_right_remains_unresolved_without_price():
    d = data()
    d["actions"][0]["new_major_per_old_num"] = 2
    d["actions"][0]["new_major_per_old_den"] = 3
    d["settlements"][0]["new_credit_atomic"] = 8
    r = run(d)[-1]
    a = action(r, "FICT_MIGRATE")
    assert f(a["entitled_target_atomic"]) == Fraction(25, 3)
    assert f(a["unresolved_fractional_target_atomic"]) == Fraction(1, 3)
    assert a["state"] == "settled_whole_fraction_unresolved"
    assert r["opening_plus_supported_settlement_atomic"]["FICT_NEW"] == 8
    assert r["conditional_complete_reference_total_minor"] is None


def test_unproven_venue_entitlement_does_not_invent_credit_or_total():
    d = data()
    d["entitlements"][2].update(eligibility="unknown", entitled_source_atomic=None)
    r = run(d)[-1]
    a = action(r, "FICT_AIRDROP")
    assert a["state"] == "entitlement_unresolved"
    assert a["entitled_target_atomic"] is None
    assert "FICT_DROP" not in r["opening_plus_supported_settlement_atomic"]
    assert r["conditional_complete_reference_total_minor"] is None


def test_mismatched_credit_does_not_apply_debit_or_credit():
    d = data()
    d["settlements"][0]["new_credit_atomic"] = 24
    r = run(d)[-1]
    a = action(r, "FICT_MIGRATE")
    assert a["state"] == "settlement_quantity_conflict"
    assert a["claimed_old_debit_atomic"] == 125 and a["claimed_new_credit_atomic"] == 24
    assert a["applied_old_debit_atomic"] == a["applied_new_credit_atomic"] == 0
    assert r["opening_plus_supported_settlement_atomic"]["FICT_OLD"] == 125
    assert "FICT_NEW" not in r["opening_plus_supported_settlement_atomic"]
    assert r["conditional_complete_reference_total_minor"] is None


def test_fork_cannot_burn_parent_balance():
    d = data()
    d["settlements"][1]["old_debit_atomic"] = 1
    a = action(run(d)[-1], "FICT_FORK_ACTION")
    assert a["state"] == "settlement_quantity_conflict"
    assert a["applied_old_debit_atomic"] == 0


def test_late_identity_withholds_migration_until_known():
    d = data()
    d["registry"][1]["observed_at"] = "2020-01-02T04:00:00Z"
    rows = run(d)
    assert action(rows[-2], "FICT_MIGRATE")["state"] == "target_identity_unavailable"
    assert rows[-2]["opening_plus_supported_settlement_atomic"]["FICT_OLD"] == 125
    assert action(rows[-1], "FICT_MIGRATE")["state"] == "settled_declared_units"


def test_observed_claim_without_notice_withheld_no_future_terms():
    d = data()
    d["actions"][0]["observed_at"] = "2020-01-02T04:00:00Z"
    r = run(d)[2]
    assert "FICT_MIGRATE" not in [x["action"] for x in r["actions"]]
    assert r["observed_entitlement_or_settlement_without_known_notice"] == ["FICT_MIGRATE"]
    assert r["conditional_complete_reference_total_minor"] is None


def test_later_mark_not_backdated_and_prefix_receipt_preserved():
    d = data()
    previous = run(d)
    d["marks"].append(
        {
            **d["marks"][-1],
            "source_at": "2020-01-03T00:00:00Z",
            "observed_at": "2020-01-03T01:00:00Z",
            "reference_num": 999,
        }
    )
    assert run(d) == previous


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["registry"][1].update(
            chain=d["registry"][0]["chain"], contract=d["registry"][0]["contract"]
        ),
        lambda d: d["registry"][1].update(decimals=13),
        lambda d: d["registry"][1].update(asset="REAL_TOKEN"),
        lambda d: d["opening"]["balances"].pop(),
        lambda d: d["opening"]["balances"][0].update(atomic=True),
        lambda d: d["actions"][0].update(new_major_per_old_den=0),
        lambda d: d["actions"][0].update(target_asset="FICT_OLD"),
        lambda d: d["actions"][0].update(snapshot="FICT_OTHER"),
        lambda d: d["entitlements"][0].update(snapshot_atomic=124),
        lambda d: d["entitlements"][0].update(entitled_source_atomic=126),
        lambda d: d["entitlements"][2].update(eligibility="unknown"),
        lambda d: d["settlements"][0].update(source_at="2020-01-01T03:00:00Z"),
        lambda d: d["settlements"].append(dict(d["settlements"][0])),
        lambda d: d["reviews"][1].update(at=d["reviews"][0]["at"]),
        lambda d: d["marks"][0].update(observed_at="2020-01-01T00:00:00Z"),
    ],
)
def test_invalid_identity_clock_scope_and_duplicate_rejected(change):
    d = data()
    change(d)
    with pytest.raises(ValueError):
        run(d)


def test_eligible_airdrop_credits_only_explicit_observed_units_and_needs_mark():
    d = data()
    d["actions"][2]["new_major_per_old_den"] = 2
    d["entitlements"][2].update(eligibility="eligible", entitled_source_atomic=4)
    d["settlements"].append(
        {**d["settlements"][1], "action": "FICT_AIRDROP", "new_credit_atomic": 2, "receipt_sha256": "d" * 64}
    )
    r = run(d)[-1]
    assert action(r, "FICT_AIRDROP")["state"] == "settled_declared_units"
    assert r["opening_plus_supported_settlement_atomic"]["FICT_DROP"] == 2
    assert r["opening_plus_supported_settlement_atomic"]["FICT_PARENT"] == 4
    assert "FICT_DROP" in r["unpriced_or_restricted_asset_ids"]
    assert r["conditional_complete_reference_total_minor"] is None
    d["marks"].append({**d["marks"][-1], "asset": "FICT_DROP", "reference_num": 17})
    assert f(run(d)[-1]["conditional_complete_reference_total_minor"]) == 764


def test_stale_or_incomplete_coverage_withholds_total():
    d = data()
    d["max_mark_age_seconds"] = 30
    assert all(r["conditional_complete_reference_total_minor"] is None for r in run(d))
    d = data()
    d["reviews"][-1]["coverage"] = "incomplete"
    r = run(d)[-1]
    assert f(r["supported_reference_subtotal_minor_not_total"]) == 730
    assert r["conditional_complete_reference_total_minor"] is None


def test_duplicate_economic_notice_different_identity_refused():
    d = data()
    d["actions"].append({**d["actions"][1], "id": "FICT_DUPLICATE", "receipt_sha256": "a" * 64})
    with pytest.raises(ValueError, match="duplicate economic"):
        run(d)


def test_local_cli_repeat_and_markdown():
    import subprocess
    import sys

    cli = FIXTURE.parents[1] / "audit_token_entitlement_review.py"
    arg = [sys.executable, str(cli), "--input", str(FIXTURE)]
    a = subprocess.run(arg, capture_output=True, check=True).stdout
    b = subprocess.run(arg, capture_output=True, check=True).stdout
    assert a == b and json.loads(a) == audit(FIXTURE.read_bytes())
    assert json.loads(a)["receipt_sha256"] == "39538f25bde652d93e136bc26f31b92ad5da64049e8cfbb093c6edcdcf6d1492"
    md = subprocess.run(arg + ["--format", "markdown"], capture_output=True, check=True, text=True).stdout
    assert "Fictional" in md and "FICT_MIGRATE" in md and "withheld" in md
