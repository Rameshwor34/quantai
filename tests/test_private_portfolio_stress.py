"""Generated private scenario hand oracles, exact admission and privacy controls."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.multicurrency.private_stress import (
    MAX_SCENARIO_BYTES,
    MONETARY_FIELDS,
    receipt_bytes,
    validate_stress,
    verify_against_sources,
)

ROOT = Path(__file__).resolve().parents[1]
PORTFOLIO = ROOT/"scripts/fixtures/private_portfolio_intake_demo.json"
SCENARIOS = ROOT/"scripts/fixtures/private_portfolio_stress_demo.json"


def portfolio():
    return json.loads(PORTFOLIO.read_bytes())


def scenarios():
    return json.loads(SCENARIOS.read_bytes())


def encode(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":")).encode()


def run(p=None,s=None):
    return validate_stress(PORTFOLIO.read_bytes() if p is None else encode(p),
                           SCENARIOS.read_bytes() if s is None else encode(s))


def frac(value):
    return Fraction(int(value["numerator"]),int(value["denominator"]))


def by_currency(row):
    return {v["currency"]:v for v in row["currency_contributions"]}


def empty_scenario():
    return {"scenario_id":1,"currency_price_shocks":[],"instrument_price_shocks":[],"fx_shocks":[]}


def test_exact_noop_and_currency_overlay_hand_oracle():
    result = run()
    assert frac(result["baseline"]["nav_base_minor"]) == 20700
    no_op, combined, currency_only = result["scenarios"]
    assert no_op["complete"] and no_op["native_currency_only_reconciled"]
    assert frac(no_op["stressed_nav_base_minor"]) == 20700
    assert frac(no_op["total_change_base_minor"]) == 0
    assert frac(no_op["total_change_fraction_of_baseline_nav"]) == 0
    assert combined["complete"] and combined["native_currency_only_reconciled"]
    assert combined["instrument_price_shock_count"] == 2
    assert frac(combined["stressed_nav_base_minor"]) == Fraction(203143,10)
    assert frac(combined["total_change_base_minor"]) == Fraction(-3857,10)
    assert frac(combined["stressed_cash_base_minor"]) == 13105
    assert frac(combined["stressed_position_base_minor"]) == Fraction(72093,10)
    assert frac(combined["total_change_fraction_of_baseline_nav"]) == Fraction(-3857,207000)
    assert frac(combined["reconciliation_residual_base_minor"]) == 0
    eur = by_currency(combined)["EUR"]
    # EUR local P=1500 cents, C=2000, s=1.2, local g=.9,
    # instrument h=1.2, price*g*h=1.08, FX multiplier .95.
    assert frac(eur["stressed_cash_base_minor"]) == 2280
    assert frac(eur["stressed_position_base_minor"]) == Fraction(9234,5)
    assert frac(eur["currency_price_effect_base_minor"]) == -180
    assert frac(eur["instrument_price_overlay_effect_base_minor"]) == 324
    assert frac(eur["cash_fx_effect_base_minor"]) == -120
    assert frac(eur["opening_position_fx_effect_base_minor"]) == -90
    assert frac(eur["price_fx_interaction_base_minor"]) == Fraction(-36,5)
    assert frac(eur["total_change_base_minor"]) == Fraction(-366,5)
    assert frac(by_currency(combined)["JPY"]["total_change_base_minor"]) == 375
    assert frac(by_currency(combined)["GBP"]["total_change_base_minor"]) == Fraction(-1375,2)
    assert frac(by_currency(combined)["USD"]["total_change_base_minor"]) == 0
    assert frac(by_currency(combined)["CAD"]["total_change_base_minor"]) == 0
    assert currency_only["instrument_price_shock_count"] == 0
    assert currency_only["native_currency_only_reconciled"]
    assert frac(currency_only["stressed_nav_base_minor"]) == 32350


def test_all_decomposition_fields_sum_exactly():
    for scenario in run()["scenarios"]:
        parts = by_currency(scenario)
        for name in MONETARY_FIELDS:
            assert frac(scenario[name]) == sum(frac(row[name]) for row in parts.values())
        for row in (*parts.values(),scenario):
            assert frac(row["total_change_base_minor"]) == frac(row["cash_change_base_minor"])+frac(row["position_change_base_minor"])
            pieces = ("currency_price_effect_base_minor","instrument_price_overlay_effect_base_minor",
                      "cash_fx_effect_base_minor","opening_position_fx_effect_base_minor",
                      "price_fx_interaction_base_minor")
            assert frac(row["total_change_base_minor"]) == sum(frac(row[k]) for k in pieces)
            assert frac(row["reconciliation_residual_base_minor"]) == 0


def test_instrument_specific_shock_does_not_apply_to_other_same_currency_holding():
    p = portfolio()
    extra = json.loads(json.dumps(p["positions"][0]))
    extra["instrument"] = "SYN-EXTRA"
    extra["quantity_units"],extra["units_per_lot"] = "2","1"
    extra["mark"]["price_major"] = "3"
    p["positions"].append(extra)
    s = scenarios()
    row = empty_scenario()
    row["instrument_price_shocks"] = [{"instrument":"SYN-EU","percent":"-10"}]
    s["scenarios"] = [row]
    result = run(p,s)["scenarios"][0]
    # Only original EUR position 1500 (not the added 600) loses 10%;
    # FX conversion 1.2 results in exactly -180 USD cents.
    assert frac(result["baseline_nav_base_minor"]) == 21420
    assert frac(result["total_change_base_minor"]) == -180
    assert frac(result["stressed_nav_base_minor"]) == 21240
    assert by_currency(result)["EUR"]["instrument_overlay_count"] == 1


def test_extreme_positive_multiplier_exact_fraction():
    s = scenarios()
    row = empty_scenario()
    row["currency_price_shocks"] = [{"currency":"EUR","percent":"500"}]
    row["instrument_price_shocks"] = [{"instrument":"SYN-EU","percent":"-99.999999"}]
    s["scenarios"] = [row]
    result = run(s=s)["scenarios"][0]
    eur = by_currency(result)["EUR"]
    assert frac(eur["stressed_position_base_minor"]) == 1800*Fraction(6,100000000)
    assert frac(eur["stressed_position_base_minor"]) > 0
    assert frac(eur["stressed_cash_base_minor"]) == 2400
    assert frac(result["reconciliation_residual_base_minor"]) == 0


def test_resolved_fx_shock_does_not_reselect_route():
    p = portfolio()
    p["fx_quotes"].append({
        "from_currency":"JPY","to_currency":"USD","to_major_per_from_major":"0.008",
        "event_at":"2026-01-02T16:05:00Z","observed_at":"2026-01-02T16:20:00Z",
    })
    s = scenarios()
    row = empty_scenario()
    row["fx_shocks"] = [{"currency":"JPY","percent":"-50"}]
    s["scenarios"] = [row]
    result = run(p,s)["scenarios"][0]
    jpy = by_currency(result)["JPY"]
    assert frac(jpy["baseline_nav_base_minor"]) == 4000
    assert frac(jpy["stressed_nav_base_minor"]) == 2000
    assert frac(jpy["total_change_base_minor"]) == -2000


@pytest.mark.parametrize("kind",["stale_mark","absent_mark","missing_fx","stale_fx"])
def test_incomplete_baseline_withholds_whole_stress_including_unaffected_currencies(kind):
    p = portfolio()
    if kind == "stale_mark":
        p["positions"][0]["mark"]["event_at"] = "2026-01-02T15:29:59Z"
    elif kind == "absent_mark":
        p["positions"][0]["mark"] = None
    elif kind == "missing_fx":
        p["fx_quotes"].pop(0)
    else:
        p["fx_quotes"][0]["event_at"] = "2026-01-02T15:29:59Z"
    result = run(p)
    assert result["baseline"]["nav_complete"] is False
    assert result["baseline"]["nav_base_minor"] is None
    for scenario in result["scenarios"]:
        assert not scenario["complete"]
        assert scenario["status"] == "withheld_incomplete_baseline"
        assert not scenario["native_currency_only_reconciled"]
        assert scenario["total_change_fraction_of_baseline_nav"] is None
        for row in [scenario,*scenario["currency_contributions"]]:
            assert all(row[key] is None for key in MONETARY_FIELDS)


@pytest.mark.parametrize("value",["-100","-101","501","500.000001","1e2","01","+5","0.0000001",
                                  "NaN","Infinity",True,1.5,None,"-999","",[]])
def test_invalid_shock_values(value):
    s = scenarios()
    s["scenarios"][1]["fx_shocks"][0]["percent"] = value
    with pytest.raises(ValueError):
        run(s=s)


@pytest.mark.parametrize("axis,key,value",[
    ("currency_price_shocks","currency","USD"),  # cash-only
    ("currency_price_shocks","currency","CAD"),  # inactive
    ("currency_price_shocks","currency","ZZZ"),
    ("instrument_price_shocks","instrument","SYN-UNKNOWN"),
    ("fx_shocks","currency","USD"),  # base FX shock prohibited
    ("fx_shocks","currency","CAD"),  # inactive
    ("fx_shocks","currency","ZZZ"),
])
def test_unknown_or_inapplicable_shock_keys(axis,key,value):
    s = scenarios()
    s["scenarios"][1][axis].append({key:value,"percent":"0"})
    with pytest.raises(ValueError,match="shock key"):
        run(s=s)


@pytest.mark.parametrize("axis",["currency_price_shocks","instrument_price_shocks","fx_shocks"])
def test_duplicate_axes_rejected(axis):
    s = scenarios()
    s["scenarios"][1][axis].append(s["scenarios"][1][axis][0])
    with pytest.raises(ValueError,match="duplicate"):
        run(s=s)


@pytest.mark.parametrize("key,value",[
    ("base_currency","EUR"),
    ("fx_direction","local_major_per_base_major"),
    ("shock_units","absolute_price"),
    ("unlisted_shocks","guess"),
    ("local_overlay","override"),
    ("mode","live"),
    ("schema","other"),
])
def test_explicit_scenario_semantics(key,value):
    s = scenarios()
    s[key] = value
    with pytest.raises(ValueError,match="declarations"):
        run(s=s)


def test_scenario_ids_and_bounds_and_json_refusal():
    s = scenarios()
    s["scenarios"][0]["scenario_id"] = True
    with pytest.raises(ValueError,match="scenario IDs"):
        run(s=s)
    s["scenarios"] = []
    with pytest.raises(ValueError):
        run(s=s)
    s["scenarios"] = [dict(empty_scenario(),scenario_id=i) for i in range(1,18)]
    with pytest.raises(ValueError):
        run(s=s)
    for raw in (b"",b'x'*(MAX_SCENARIO_BYTES+1),b"\xef\xbb\xbf{}",b'{"mode":1,"mode":2}',b'{"x":NaN}',b"\xff"):
        with pytest.raises(ValueError):
            validate_stress(PORTFOLIO.read_bytes(),raw)


def test_raw_privacy_and_three_independent_pins():
    p,s = PORTFOLIO.read_bytes(),SCENARIOS.read_bytes()
    receipt = receipt_bytes(p,s)
    assert receipt == receipt_bytes(p,s)
    for key in (b"SYN-EU",b"SYN-JP",b"SYN-GB",b'"quantity_units"',b'"price_major"',b'"to_major_per_from_major"',
                b'"instrument_price_shocks"',b'"instrument"'):
        assert key not in receipt
    pins = dict(expected_portfolio_sha256=hashlib.sha256(p).hexdigest(),
                expected_scenarios_sha256=hashlib.sha256(s).hexdigest(),
                expected_receipt_sha256=hashlib.sha256(receipt).hexdigest())
    assert verify_against_sources(receipt,p,s,**pins)["verified"]
    for key in pins:
        with pytest.raises(ValueError,match="digest mismatch"):
            verify_against_sources(receipt,p,s,**{**pins,key:"0"*64})
    changed_s = encode(scenarios())
    with pytest.raises(ValueError,match="recomputation"):
        verify_against_sources(receipt,p,changed_s,
                               **{**pins,"expected_scenarios_sha256":hashlib.sha256(changed_s).hexdigest()})
    changed_p = encode(portfolio())
    with pytest.raises(ValueError,match="recomputation"):
        verify_against_sources(receipt,changed_p,s,
                               **{**pins,"expected_portfolio_sha256":hashlib.sha256(changed_p).hexdigest()})
    forged = receipt.replace(b"exact_hypothetical_sensitivity",b"fabricated",1)
    with pytest.raises(ValueError,match="recomputation"):
        verify_against_sources(forged,p,s,**{**pins,"expected_receipt_sha256":hashlib.sha256(forged).hexdigest()})


def test_cli_preview_exact_verify_no_overwrite_and_generic_errors(tmp_path):
    p,s,o = tmp_path/"private-holdings-source-RANDOM.json",tmp_path/"private-scenario-source-RANDOM.json",tmp_path/"receipt.json"
    p.write_bytes(PORTFOLIO.read_bytes())
    s.write_bytes(SCENARIOS.read_bytes())
    cmd = [sys.executable,"-I","-S","-B",str(ROOT/"scripts/validate_private_portfolio_stress.py")]
    args = ["--portfolio",str(p),"--scenarios",str(s)]
    preview = subprocess.run(cmd+["create",*args],capture_output=True,check=True)
    assert not o.exists()
    assert b"private-holdings-source-RANDOM" not in preview.stdout and b"private-scenario-source-RANDOM" not in preview.stdout
    written = subprocess.run(cmd+["create",*args,"--out",str(o)],capture_output=True,check=True)
    assert preview.stdout == written.stdout
    content = o.read_bytes()
    verified = subprocess.run(cmd+["verify",*args,"--receipt",str(o),
                                   "--expected-portfolio-sha256",hashlib.sha256(p.read_bytes()).hexdigest(),
                                   "--expected-scenarios-sha256",hashlib.sha256(s.read_bytes()).hexdigest(),
                                   "--expected-receipt-sha256",hashlib.sha256(content).hexdigest()],
                              capture_output=True,check=True)
    assert json.loads(verified.stdout)["verified"]
    rejected = subprocess.run(cmd+["create",*args,"--out",str(o)],capture_output=True,check=False)
    assert rejected.returncode == 2
    assert o.read_bytes() == content
    assert b"private-scenario-source-RANDOM" not in rejected.stderr
    s.write_bytes(b"PRIVATE-SENSITIVE-TOKEN")
    invalid = subprocess.run(cmd+["create",*args],capture_output=True,check=False)
    assert invalid.returncode == 2
    assert b"PRIVATE-SENSITIVE-TOKEN" not in invalid.stderr
