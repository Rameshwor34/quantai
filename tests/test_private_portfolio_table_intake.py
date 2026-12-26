"""Generated table adapter controls and exact native valuation parity."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.multicurrency import intake
from quantai.multicurrency.table_intake import HEADERS, adapt, receipt_bytes, verify_receipt

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT/"tests/fixtures"
CONFIG = FIXTURES/"private_portfolio_table_config_synthetic.json"
NATIVE = FIXTURES/"private_portfolio_table_native_synthetic.json"


def pin(blob):
    return hashlib.sha256(blob).hexdigest()


def tables():
    return {k: (FIXTURES/f"private_portfolio_table_{k}_synthetic.txt").read_bytes() for k in HEADERS}


def options(inputs, config, fmt="csv_tables"):
    return dict(source_format=fmt, expected_input_sha256={k: pin(v) for k,v in inputs.items()},
                expected_config_sha256=pin(config))


def run(inputs=None, config=None, fmt="csv_tables"):
    inputs = tables() if inputs is None else inputs
    config = CONFIG.read_bytes() if config is None else config
    return adapt(inputs, config, **options(inputs, config, fmt))


def test_generated_full_receipt_native_parity():
    csv_result = run()
    json_result = run({"native_json": NATIVE.read_bytes()}, fmt="native_json")
    assert csv_result.normalized == json_result.normalized
    native = intake.validate_portfolio(csv_result.normalized)
    assert csv_result.receipt["native_aggregate"] == native
    assert json_result.receipt["native_aggregate"] == native
    assert csv_result.receipt["native_receipt_sha256"] == pin(intake.receipt_bytes(csv_result.normalized))
    assert native["complete_portfolio"]["nav_base_minor"] == {"numerator":"20700","denominator":"1"}
    assert csv_result.receipt["status"] == "complete_native_valuation"
    assert json.loads(csv_result.normalized)["cash"][0] == {"currency":"CAD","amount_major":"0"}
    assert b"SYN-EU" not in receipt_bytes(csv_result)


def test_deterministic_normalization_preserves_explicit_prices_and_pins_change():
    original = run()
    changed = tables()
    lines = changed["holdings"].splitlines()
    changed["holdings"] = b"\n".join([lines[0],*reversed(lines[1:])])+b"\n"
    result = run(changed)
    assert original.normalized == result.normalized
    assert original.receipt["inputs"]["holdings"] != result.receipt["inputs"]["holdings"]
    assert original.receipt["native_aggregate"] == result.receipt["native_aggregate"]
    assert json.loads(result.normalized)["positions"][0]["mark"]["price_major"] == "10.00"


def test_missing_mark_stale_mark_and_missing_fx_withhold_all_financial_aggregate():
    inputs = tables()
    inputs["marks"] = inputs["marks"].replace(b"SYN-EU,present,EUR,10.00,major_per_unit,2026-01-02T16:00:00Z,2026-01-02T16:15:00Z",
                                              b"SYN-EU,absent,,,,,")
    result = run(inputs)
    native = intake.validate_portfolio(result.normalized)
    assert result.receipt["status"] == "withheld_incomplete_valuation"
    assert result.receipt["native_aggregate"] is None
    assert result.receipt["complete_portfolio"] == native["complete_portfolio"]
    assert all(v is None for k,v in result.receipt["complete_portfolio"].items() if k!="nav_complete")
    assert result.receipt["native_receipt_sha256"] == pin(intake.receipt_bytes(result.normalized))
    assert result.receipt["coverage"]["absent_mark_count"] == 1
    inputs = tables()
    inputs["marks"] = inputs["marks"].replace(b"2026-01-02T16:00:00Z",b"2026-01-02T15:29:59Z")
    result = run(inputs)
    assert result.receipt["coverage"]["stale_mark_count"] == 3 and result.receipt["native_aggregate"] is None
    inputs = tables()
    inputs["fx"] = b"\n".join(inputs["fx"].splitlines()[:2])+b"\n"
    result = run(inputs)
    assert result.receipt["coverage"]["active_missing_fx_currency_count"] > 0 and result.receipt["native_aggregate"] is None


@pytest.mark.parametrize(("table","old","new"),[
    ("currencies",b"CAD,2",b"CAD,02"),("currencies",b"CAD,2",b"CAD,5"),
    ("cash",b"CAD,0\n",b""),("cash",b"CAD,0",b"CAD,0\nCAD,0"),
    ("cash",b"EUR,20.00",b"EUR,20.001"),("cash",b"EUR,20.00",b"EUR,-1"),
    ("holdings",b"SYN-EU,EUR,1.5,0.5",b"SYN-EU,EUR,1.55,0.5"),
    ("holdings",b"SYN-EU,EUR,1.5,0.5",b"SYN-EU,EUR,0,0.5"),
    ("holdings",b"SYN-EU",b"SYN-GB"),("holdings",b"SYN-EU",b"syn-eu"),
    ("holdings",b"SYN-EU,EUR",b"SYN-EU,XYZ"),
    ("marks",b"SYN-EU,present",b"SYN-GB,present"),("marks",b"SYN-EU,present",b"UNKNOWN,present"),
    ("marks",b"SYN-EU,present",b"SYN-EU,absent"),
    ("marks",b"SYN-EU,present,EUR",b"SYN-EU,present,GBP"),
    ("marks",b"10.00,major_per_unit",b"0.01,major_per_unit"),
    ("marks",b"10.00,major_per_unit",b"10.00,major_per_lot"),
    ("marks",b"2026-01-02T16:15:00Z",b"2026-01-02T16:31:00Z"),
    ("fx",b"EUR,USD,1.2",b"EUR,USD,0"),
    ("fx",b"EUR,USD,1.2",b"EUR,USD,1e1"),
    ("fx",b"USD,GBP,0.8",b"USD,GBP,1.234567891234"),
    ("fx",b"USD,GBP,0.8",b"USD,EUR,0.8"),
    ("fx",b"EUR,USD,1.2",b"EUR,USD, 1.2"),
    ("fx",b"EUR,USD,1.2",b'EUR,USD,"1.2"'),
])
def test_invalid_table_controls(table,old,new):
    inputs = tables()
    inputs[table] = inputs[table].replace(old,new)
    with pytest.raises(ValueError):
        run(inputs)


def test_missing_explicit_mark_and_csv_structure():
    inputs = tables()
    inputs["marks"] = b"\n".join(inputs["marks"].splitlines()[:3])+b"\n"
    with pytest.raises(ValueError,match="one explicit mark"):
        run(inputs)
    inputs = tables()
    inputs["cash"] = inputs["cash"].replace(b"\n",b"\r\n",1)
    with pytest.raises(ValueError):
        run(inputs)
    inputs = tables()
    inputs["cash"] = inputs["cash"].replace(b"\n",b"\r\n")
    assert run(inputs).normalized == run().normalized


@pytest.mark.parametrize(("key","bad"),[
    ("source_authorization","unknown"),("snapshot_basis","cash_missing"),("mark_basis","guess"),
    ("fx_basis","infer"),("holdings_at","2026-01-02T16:00:00Z"),
    ("max_mark_age_seconds",True),("base_currency","XYZ"),
])
def test_config_controls(key,bad):
    config = json.loads(CONFIG.read_bytes())
    config[key] = bad
    with pytest.raises(ValueError):
        run(config=json.dumps(config).encode())


def test_native_json_conflicts_and_missing_cash():
    doc = json.loads(NATIVE.read_bytes())
    doc["base_currency"] = "GBP"
    with pytest.raises(ValueError):
        run({"native_json":json.dumps(doc).encode()},fmt="native_json")
    doc = json.loads(NATIVE.read_bytes())
    doc["cash"].pop(0)
    with pytest.raises(ValueError,match="explicit cash"):
        run({"native_json":json.dumps(doc).encode()},fmt="native_json")
    raw = NATIVE.read_bytes().replace(b'"schema":',b'"schema":null,"schema":')
    with pytest.raises(ValueError):
        run({"native_json":raw},fmt="native_json")


def test_pins_and_verification():
    inputs, config = tables(), CONFIG.read_bytes()
    kwargs = options(inputs,config)
    result = adapt(inputs,config,**kwargs)
    receipt = receipt_bytes(result)
    assert verify_receipt(receipt,inputs,config,expected_receipt_sha256=pin(receipt),**kwargs)["verified"]
    with pytest.raises(ValueError):
        adapt(inputs,config,**{**kwargs,"expected_config_sha256":"0"*64})
    with pytest.raises(ValueError):
        adapt(inputs,config,**{**kwargs,"expected_input_sha256":{**kwargs["expected_input_sha256"],"cash":"0"*64}})
    with pytest.raises(ValueError):
        verify_receipt(receipt+b" ",inputs,config,expected_receipt_sha256=pin(receipt+b" "),**kwargs)


def test_opt_in_normalized_cli_no_overwrite(tmp_path):
    raw = NATIVE.read_bytes()
    base = [sys.executable,"-B",str(ROOT/"scripts/intake_private_portfolio_tables.py"),"--format","native_json",
            "--config",str(CONFIG),"--expected-config-sha256",pin(CONFIG.read_bytes()),
            "--native-json",str(NATIVE),"--expected-native-json-sha256",pin(raw)]
    dest = tmp_path/"normalized.json"
    first = subprocess.run(base+["--write-normalized",str(dest)],capture_output=True,check=True)
    second = subprocess.run(base,capture_output=True,check=True)
    assert first.stdout == second.stdout
    assert dest.read_bytes() == run().normalized
    assert subprocess.run(base+["--write-normalized",str(dest)],capture_output=True).returncode == 2
    receipt = tmp_path/"receipt.json"
    assert subprocess.run(base+["--write-receipt",str(receipt)],capture_output=True,check=True).stdout == first.stdout
    assert receipt.read_bytes() == first.stdout
    verified = subprocess.run(base+["--verify-receipt",str(receipt),"--expected-receipt-sha256",pin(first.stdout)],
                              capture_output=True,check=True)
    assert json.loads(verified.stdout)["verified"]
