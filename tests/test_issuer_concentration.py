"""Synthetic dated linked-issuer and partial-valuation evidence."""

from __future__ import annotations

import copy
import hashlib
import json
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.multicurrency.issuer_concentration import audit
from quantai.multicurrency.model import sha

ROOT = Path(__file__).resolve().parents[1] / "scripts/fixtures"


def fixture(incomplete=False):
    name = "incomplete_synthetic" if incomplete else "synthetic"
    return (
        (ROOT / f"issuer_portfolio_{name}.json").read_bytes(),
        (ROOT / "equity_security_master.json").read_bytes(),
        (ROOT / f"issuer_mapping_{name}.json").read_bytes(),
    )


def mutate(*, intake=None, mapping=None, master=None):
    a, b, c = fixture()
    ia, ib, ic = map(json.loads, (a, b, c))
    if intake:
        intake(ia)
        a = json.dumps(ia).encode()
    if master:
        master(ib)
        b = json.dumps(ib).encode()
    if mapping:
        mapping(ic)
    ic["intake_sha256"] = hashlib.sha256(a).hexdigest()
    ic["security_master_sha256"] = hashlib.sha256(b).hexdigest()
    return audit(a, b, json.dumps(ic).encode())


def exact(v):
    return None if v is None else Fraction(int(v["numerator"]), int(v["denominator"]))


def groups(r, dimension):
    return {g["group"]: g for g in r[dimension]["groups"]}


def test_linked_share_classes_and_adr_underlying_same_issuer():
    r = audit(*fixture())
    c = r["coverage"]
    assert c["nav_complete"] and exact(c["complete_nav_base_minor"]) == 90000
    issuer = groups(r, "issuer_concentration")
    assert issuer["ISSUER1"]["instruments"] == ["CLA-A", "CLA-B"]
    assert issuer["ISSUER3"]["instruments"] == ["HOME-P", "ADR-P"]
    assert exact(issuer["ISSUER1"]["known_current_base_subtotal_minor"]) == 60000
    assert exact(issuer["ISSUER1"]["complete_group_weight"]) == Fraction(2, 3)
    assert exact(issuer["ISSUER3"]["complete_group_weight"]) == Fraction(2, 9)
    assert r["issuer_concentration"]["portfolio_cap_status"] == "known_weight_already_breaches"
    assert r["sector_concentration"]["portfolio_cap_status"] == "known_weight_already_breaches"
    assert r["positions"][0]["security_identity_claim_id"] == "identity-A-v1"
    assert r["receipt_sha256"] == sha({k: v for k, v in r.items() if k != "receipt_sha256"})


def test_stale_reference_is_not_nav_or_full_weight_and_missing_mass_disclosed():
    r = audit(*fixture(incomplete=True))
    c = r["coverage"]
    assert not c["nav_complete"] and c["complete_nav_base_minor"] is None
    assert exact(c["known_current_base_subtotal_minor_not_nav"]) == 60000
    assert exact(c["obsolete_reference_subtotal_at_current_fx_not_nav"]) == 20000
    assert c["unvalued_position_count"] == 2
    assert c["stale_reference_position_count"] == 1 and c["no_observed_mark_position_count"] == 1
    assert all(p["complete_nav_weight"] is None for p in r["positions"])
    for dimension in ("issuer_concentration", "sector_concentration"):
        assert r[dimension]["portfolio_cap_status"] == "withheld_incomplete_nav"
        assert r[dimension]["exact_concentration_withheld"]
        assert all(
            row["complete_group_weight"] is None and row["group_weight_lower_bound"] is None
            for row in r[dimension]["groups"]
        )
    stale = next(p for p in r["positions"] if p["instrument"] == "CLA-B")
    assert exact(stale["obsolete_local_reference_minor"]) == 20000
    assert stale["current_base_value_minor"] is None


def test_fresh_local_mark_without_fx_not_misrepresented_as_absent_price():
    r = mutate(intake=lambda d: d.update(fx_quotes=[]))
    c = r["coverage"]
    assert c["fresh_but_unconverted_position_count"] == 1 and c["unvalued_position_count"] == 1
    assert exact(c["known_current_base_subtotal_minor_not_nav"]) == 80000
    home = next(p for p in r["positions"] if p["instrument"] == "HOME-P")
    assert home["mark_status"] == "fresh" and exact(home["fresh_local_value_minor"]) == 10000
    assert home["current_base_value_minor"] is None


def test_partial_mapping_keeps_unmapped_value_and_bounds_without_renormalization():
    def drop(d):
        d["position_bindings"] = [r for r in d["position_bindings"] if r["instrument"] != "CLA-B"]

    r = mutate(mapping=drop)
    s = r["issuer_concentration"]
    assert exact(s["unmapped_weight_of_complete_nav"]) == Fraction(2, 9)
    g = groups(r, "issuer_concentration")["ISSUER1"]
    assert g["complete_group_weight"] is None
    assert exact(g["group_weight_lower_bound"]) == Fraction(4, 9)
    assert exact(g["group_weight_upper_bound"]) == Fraction(2, 3)
    assert g["cap_status"] == "unmapped_mass_prevents_determination"
    assert s["portfolio_cap_status"] == "withheld_incomplete_mapping"
    assert exact(r["coverage"]["complete_nav_base_minor"]) == 90000


def test_conflicting_sector_claim_withholds_sector_not_issuer():
    def conflict(d):
        claim = copy.deepcopy(d["issuer_sector_claims"][0])
        claim.update(claim_id="conflict", revision_key="sector_conflict", sector_id="TECH")
        d["issuer_sector_claims"].append(claim)

    r = mutate(mapping=conflict)
    assert r["issuer_concentration"]["mapping_complete"]
    assert not r["sector_concentration"]["mapping_complete"]
    assert exact(r["sector_concentration"]["unmapped_weight_of_complete_nav"]) == Fraction(2, 3)


def test_future_binding_revision_cannot_change_known_issuer():
    def future(d):
        row = copy.deepcopy(d["position_bindings"][0])
        row.update(
            claim_id="future",
            security_id="EQ2",
            published_utc="2025-01-02T15:00:00Z",
            observed_utc="2025-01-02T15:00:00Z",
            receipt_sha256="2" * 64,
        )
        d["position_bindings"].append(row)

    r = mutate(mapping=future)
    assert r["positions"][0]["economic_issuer_id"] == "ISSUER1"
    assert r["positions"][0]["binding_claim_id"] == "B-CLA-A"


def test_reused_ticker_does_not_inherit_old_security_issuer():
    def date(d):
        d["valuation_at"] = d["holdings_at"] = "2025-01-03T14:00:00Z"
        for p in d["positions"]:
            p["mark"].update(event_at="2025-01-03T13:30:00Z", observed_at="2025-01-03T13:31:00Z")
        for q in d["fx_quotes"]:
            q.update(event_at="2025-01-03T13:30:00Z", observed_at="2025-01-03T13:31:00Z")

    r = mutate(intake=date, mapping=lambda d: d.update(valuation_at="2025-01-03T14:00:00Z"))
    row = next(p for p in r["positions"] if p["instrument"] == "CLA-A")
    assert row["security_id"] is None and row["economic_issuer_id"] is None
    assert row["identity_status"] == "no_known_active_security_identity"


def test_ambiguous_native_alias_and_inconsistent_adr_home_issuer_withhold():
    def ambiguous(d):
        d["position_bindings"][0].update(security_id="EQ3", native_symbol="DUP")

    def wrong_home(d):
        for r in d["identities"]:
            if r["security_id"] == "HOME":
                r["issuer_id"] = "DIFFERENT"

    r = mutate(mapping=ambiguous, master=wrong_home)
    a = next(p for p in r["positions"] if p["instrument"] == "CLA-A")
    adr = next(p for p in r["positions"] if p["instrument"] == "ADR-P")
    assert a["identity_status"] == "ambiguous_active_security_identity" and a["economic_issuer_id"] is None
    assert (
        adr["identity_status"] == "unresolved_adr_home_issuer_identity" and adr["economic_issuer_id"] is None
    )


def test_exact_source_pins_and_mapping_scope_enforced():
    a, b, c = fixture()
    with pytest.raises(ValueError, match="pin exact"):
        audit(a + b"\n", b, c)
    with pytest.raises(ValueError, match="pin exact"):
        audit(a, b + b"\n", c)
    with pytest.raises(ValueError, match="outside the fixed basket"):
        mutate(mapping=lambda d: d["position_bindings"][0].update(instrument="OUTSIDE"))


def test_cli_complete_and_partial_outputs():
    import os
    import subprocess
    import sys

    repo = ROOT.parents[1]
    env = os.environ | {"PYTHONPATH": str(repo / "src")}
    cmd = [
        sys.executable,
        str(repo / "scripts/audit_issuer_concentration.py"),
        "--security-master",
        str(ROOT / "equity_security_master.json"),
    ]
    for name in ("synthetic", "incomplete_synthetic"):
        args = cmd + [
            "--intake",
            str(ROOT / f"issuer_portfolio_{name}.json"),
            "--mapping",
            str(ROOT / f"issuer_mapping_{name}.json"),
        ]
        report = json.loads(subprocess.check_output(args, env=env))
        assert report["coverage"]["nav_complete"] == (name == "synthetic")
        md = subprocess.check_output(args + ["--format", "markdown"], env=env, text=True)
        assert "Obsolete reference subtotal" in md and "Issuer Concentration" in md
        if name == "incomplete_synthetic":
            assert "withheld / unknown" in md


def test_unknown_issuer_placeholder_never_becomes_economic_group():
    def unknown(d):
        for r in d["identities"]:
            if r["issuer_id"] == "ISSUER1":
                r["issuer_id"] = "UNKNOWN"

    r = mutate(master=unknown)
    assert "UNKNOWN" not in groups(r, "issuer_concentration")
    a = next(p for p in r["positions"] if p["instrument"] == "CLA-A")
    assert a["identity_status"] == "unresolved_issuer_placeholder"
    assert a["economic_issuer_id"] is None
    assert exact(r["issuer_concentration"]["unseen_group_weight_upper_bound"]) == Fraction(2, 3)
