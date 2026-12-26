"""Generated private portfolio intake arithmetic and admission controls."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.multicurrency.intake import (
    MAX_BYTES,
    admit_intake,
    receipt_bytes,
    validate_portfolio,
    verify_against_source,
)
from quantai.multicurrency.valuation import value_basket

FIXTURE = Path(__file__).resolve().parents[1] / "scripts/fixtures/private_portfolio_intake_demo.json"


def demo():
    return json.loads(FIXTURE.read_bytes())


def encode(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), allow_nan=False).encode()


def run(value=None):
    return validate_portfolio(FIXTURE.read_bytes() if value is None else encode(value))


def frac(value):
    assert value is not None
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def currencies(result):
    return {row["currency"]: row for row in result["currency_exposures"]}


def test_exact_lot_and_native_snapshot_arithmetic():
    raw = FIXTURE.read_bytes()
    intake = admit_intake(raw)
    assert intake.fixture.positions[0].units == 3  # 1.5 shares / 0.5 shares per lot
    assert intake.fixture.marks[0].minor_per_unit == 500  # EUR cents per half-share lot
    native = value_basket(intake.fixture, intake.fixture.closing_at)
    result = run()
    complete = result["complete_portfolio"]
    expected_values = {
        "USD": 10000,
        "EUR": (2000+3*500)*Fraction(6,5),
        "JPY": (1000+20*200)*Fraction(6,5)*Fraction(100,160),
        "GBP": 2*1100*Fraction(5,4),
        "CAD": 0,
    }
    expected_nav = sum(expected_values.values())
    assert native.nav_minor == expected_nav == 20700
    assert frac(complete["nav_base_minor"]) == expected_nav
    assert frac(complete["cash_base_minor"]) == 10000+2000*Fraction(6,5)+1000*Fraction(3,4)
    assert frac(complete["position_base_minor"]) == 7550
    assert frac(complete["nonbase_currency_value_fraction"]) == Fraction(107,207)
    assert frac(complete["currency_value_hhi"]) == sum(Fraction(v,expected_nav)**2 for v in expected_values.values())
    by_code = currencies(result)
    for code, expected in expected_values.items():
        assert frac(by_code[code]["native_currency_nav_base_minor"]) == expected
        assert frac(by_code[code]["complete_portfolio_weight"]) == Fraction(expected,expected_nav)
    assert by_code["EUR"]["fx_route"] == "direct"
    assert by_code["JPY"]["fx_route"] == "fixed-anchor"
    assert by_code["JPY"]["fx_uses_reciprocal"]
    assert by_code["GBP"]["fx_route"] == "direct"
    assert by_code["GBP"]["fx_uses_reciprocal"]
    assert by_code["CAD"]["fx_route"] == "inactive-no-conversion-required"
    assert result["coverage"]["fresh_mark_count"] == 3


def test_direct_fx_route_conflict_and_stale_fallback():
    value = demo()
    value["fx_quotes"].append({
        "from_currency":"JPY", "to_currency":"USD", "to_major_per_from_major":"0.008",
        "event_at":"2026-01-02T16:05:00Z", "observed_at":"2026-01-02T16:20:00Z",
    })
    direct = run(value)
    assert frac(direct["complete_portfolio"]["nav_base_minor"]) == 20950
    assert currencies(direct)["JPY"]["fx_route"] == "direct"
    assert currencies(direct)["JPY"]["fx_anchor_alternate_disagrees"] is True
    value["fx_quotes"][-1]["event_at"] = "2026-01-02T15:29:59Z"
    fallback = run(value)
    assert frac(fallback["complete_portfolio"]["nav_base_minor"]) == 20700
    assert currencies(fallback)["JPY"]["fx_route"] == "fixed-anchor"
    assert fallback["coverage"]["stale_fx_quote_count"] == 1


def test_exact_noninteger_base_minor_no_rounding():
    value = demo()
    value["fx_quotes"][0]["to_major_per_from_major"] = "1.123"
    result = run(value)
    expected = 10000+3500*Fraction(1123,1000)+5000*Fraction(1123,1600)+2750
    assert frac(result["complete_portfolio"]["nav_base_minor"]) == expected
    assert expected.denominator > 1


def test_stale_missing_marks_and_inactive_currency():
    value = demo()
    value["positions"][0]["mark"]["event_at"] = "2026-01-02T15:29:59Z"
    value["positions"][1]["mark"] = None
    result = run(value)
    assert result["coverage"]["stale_mark_count"] == 1
    assert result["coverage"]["absent_mark_count"] == 1
    assert result["coverage"]["fresh_mark_count"] == 1
    assert result["complete_portfolio"]["nav_complete"] is False
    assert all(v is None for k,v in result["complete_portfolio"].items() if k != "nav_complete")
    assert all(row["complete_portfolio_weight"] is None for row in result["currency_exposures"])
    by_code = currencies(result)
    assert by_code["EUR"]["position_local_minor"] is None
    assert by_code["JPY"]["position_local_minor"] is None
    assert frac(by_code["GBP"]["native_currency_nav_base_minor"]) == 2750
    assert frac(by_code["CAD"]["native_currency_nav_base_minor"]) == 0


def test_missing_active_fx_path_null_full_nav_no_arbitrary_bridge():
    value = demo()
    value["fx_quotes"].pop(0)
    # Fresh EUR/GBP edge and GBP/USD exist, but only declared EUR anchor may
    # bridge currencies. EUR itself must not route through arbitrary GBP.
    value["fx_quotes"].append({
        "from_currency":"EUR","to_currency":"GBP","to_major_per_from_major":"0.9",
        "event_at":"2026-01-02T16:05:00Z","observed_at":"2026-01-02T16:20:00Z",
    })
    result = run(value)
    assert result["coverage"]["active_missing_fx_currency_count"] == 2
    assert currencies(result)["EUR"]["fx_route"] == "missing-or-stale"
    assert currencies(result)["JPY"]["fx_route"] == "missing-or-stale"
    assert result["complete_portfolio"]["nav_base_minor"] is None


def test_freshness_boundary_and_explicit_cash_only_snapshot():
    value = demo()
    value["positions"][0]["mark"]["event_at"] = "2026-01-02T15:30:00Z"
    assert run(value)["coverage"]["fresh_mark_count"] == 3
    value["positions"] = []
    value["cash"] = [{"currency":"USD","amount_major":"1.25"}]
    value["fx_quotes"] = []
    result = run(value)
    assert frac(result["complete_portfolio"]["nav_base_minor"]) == 125
    assert frac(result["complete_portfolio"]["currency_value_hhi"]) == 1
    assert frac(result["complete_portfolio"]["nonbase_currency_value_fraction"]) == 0
    assert result["coverage"]["active_missing_fx_currency_count"] == 0


@pytest.mark.parametrize("path,value", [
    (("schema",),"other"),
    (("holding_basis",),"short"),
    (("base_currency",),"ZZZ"),
    (("anchor_currency",),"USD"),
    (("holdings_at",),"2026-01-01T16:30:00Z"),
    (("valuation_at",),"2026-01-02T16:30:00+00:00"),
    (("max_mark_age_seconds",),0),
    (("max_fx_age_seconds",),True),
    (("currencies",0,"minor_digits"),True),
    (("currencies",0,"minor_digits"),5),
    (("cash",0,"amount_major"),"-1.00"),
    (("cash",0,"amount_major"),"0.001"),
    (("cash",0,"amount_major"),1.0),
    (("cash",0,"amount_major"),"01"),
    (("cash",0,"amount_major"),"1e3"),
    (("cash",0,"amount_major"),"100000000000000000"),
    (("cash",0,"currency"),"ZZZ"),
    (("positions",0,"quantity_units"),"1.55"),
    (("positions",0,"quantity_units"),"-1.5"),
    (("positions",0,"quantity_units"),"0"),
    (("positions",0,"units_per_lot"),"0"),
    (("positions",0,"units_per_lot"),"0.33"),
    (("positions",0,"quote_basis"),"major_per_contract"),
    (("positions",0,"mark","price_basis"),"major_per_lot"),
    (("positions",0,"mark","currency"),"USD"),
    (("positions",0,"mark","price_major"),"0.01"),  # one half-share lot is half-cent
    (("positions",0,"mark","price_major"),"0"),
    (("positions",0,"mark","price_major"),-1),
    (("positions",0,"mark","observed_at"),"2026-01-02T16:30:01Z"),
    (("positions",0,"mark","event_at"),"2026-01-02T16:20:01Z"),
    (("positions",0,"instrument"),"=unsafe"),
    (("fx_quotes",0,"to_major_per_from_major"),"0"),
    (("fx_quotes",0,"to_major_per_from_major"),"-1"),
    (("fx_quotes",0,"to_major_per_from_major"),"1.000000000001"),
    (("fx_quotes",0,"observed_at"),"2026-01-02T16:31:00Z"),
    (("fx_quotes",0,"event_at"),"2026-01-02T16:21:00Z"),
    (("fx_quotes",0,"to_currency"),"EUR"),
    (("fx_quotes",0,"from_currency"),"ZZZ"),
])
def test_negative_numeric_unit_clock_and_currency_controls(path,value):
    input_doc = demo()
    target = input_doc
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises(ValueError):
        run(input_doc)


@pytest.mark.parametrize("group", ["cash","positions","currencies","fx_quotes"])
def test_duplicate_rows_rejected(group):
    value = demo()
    value[group].append(value[group][0])
    with pytest.raises(ValueError):
        run(value)


def test_conflicting_reciprocal_not_double_counted():
    value = demo()
    value["fx_quotes"].append({
        "from_currency":"USD", "to_currency":"EUR", "to_major_per_from_major":"0.8",
        "event_at":"2026-01-02T16:00:00Z","observed_at":"2026-01-02T16:10:00Z",
    })
    with pytest.raises(ValueError,match="FX quote"):
        run(value)


def test_json_admission_and_raw_privacy():
    raw = FIXTURE.read_bytes()
    for bad in (b"", b"x"*(MAX_BYTES+1), b"\xef\xbb\xbf"+raw, b'{"schema":1,"schema":2}', b'{"x":NaN}', b"\xff"):
        with pytest.raises(ValueError):
            validate_portfolio(bad)
    result = run()
    assert result["input"]["sha256"] == hashlib.sha256(raw).hexdigest()
    receipt = receipt_bytes(raw)
    for identifier in (b"SYN-EU",b"SYN-JP",b"SYN-GB",b'"quantity_units"',b'"price_major"',b'"to_major_per_from_major"'):
        assert identifier not in receipt
    assert result["scope"] == "private_descriptive_fixed_basket_only"
    assert "not verified" in result["limitations"]["data_rights_and_authenticity"]
    assert receipt == receipt_bytes(raw)
    checksum = hashlib.sha256(receipt).hexdigest()
    assert verify_against_source(receipt,raw,expected_sha256=checksum)["verified"]
    with pytest.raises(ValueError,match="digest"):
        verify_against_source(receipt,raw,expected_sha256="0"*64)
    # Semantic same JSON with different bytes cannot pass a source byte receipt.
    with pytest.raises(ValueError,match="recomputation"):
        verify_against_source(receipt,encode(demo()),expected_sha256=checksum)


def test_cli_opt_in_no_overwrite_and_private_errors(tmp_path):
    root = Path(__file__).resolve().parents[1]
    script = root/"scripts/validate_private_portfolio.py"
    source = tmp_path/"private-holding-file.json"
    output = tmp_path/"receipt.json"
    source.write_bytes(FIXTURE.read_bytes())
    cmd = [sys.executable,"-I","-S","-B",str(script)]
    preview = subprocess.run(cmd+["create",str(source)],capture_output=True,check=True)
    assert b"private-holding-file" not in preview.stdout
    assert not output.exists()
    written = subprocess.run(cmd+["create",str(source),"--out",str(output)],capture_output=True,check=True)
    assert written.stdout == preview.stdout
    content = output.read_bytes()
    verified = subprocess.run(cmd+["verify",str(source),"--receipt",str(output),"--expected-sha256",
                                   hashlib.sha256(content).hexdigest()],capture_output=True,check=True)
    assert json.loads(verified.stdout)["verified"]
    duplicate = subprocess.run(cmd+["create",str(source),"--out",str(output)],capture_output=True,check=False)
    assert duplicate.returncode == 2
    assert output.read_bytes() == content
    assert b"private-holding-file" not in duplicate.stderr
    invalid = tmp_path/"private-invalid.json"
    invalid.write_bytes(b"PRIVATE-CUSTOMER-IDENTITY")
    rejected = subprocess.run(cmd+["create",str(invalid)],capture_output=True,check=False)
    assert rejected.returncode == 2
    assert b"PRIVATE-CUSTOMER-IDENTITY" not in rejected.stderr
    assert b"private-invalid" not in rejected.stderr
