"""Synthetic-only OHLCV support, exact admission and clock controls."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.data.private_market_ohlcv import audit, available_panel, receipt_bytes, verify_receipt

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "tests/fixtures/private_market_ohlcv_synthetic.txt"
META = ROOT / "tests/fixtures/private_market_ohlcv_metadata_synthetic.json"
RETRO = "retrospective_declared_row_availability"
CAPTURE = "capture_only"


def pin(blob):
    return hashlib.sha256(blob).hexdigest()


def run(source=None, meta=None, clock=RETRO, when="2026-01-03T12:00:00Z"):
    source = CSV.read_bytes() if source is None else source
    meta = META.read_bytes() if meta is None else meta
    return audit(source, meta, expected_csv_sha256=pin(source), expected_metadata_sha256=pin(meta),
                 clock=clock, as_of_utc=when)


def test_declared_support_and_no_imputation():
    result = run()
    c = result["coverage"]
    assert c["grid_cells"] == 8 and c["observed_cells"] == 6 and c["missing_cells_in_capture"] == 2
    assert c["completed_grid_cells_as_of"] == 4 and c["completed_observed_cells_as_of"] == 3
    assert c["missing_completed_cells_in_capture"] == 1 and c["completed_but_unavailable_cells_as_of"] == 1
    assert c["future_observed_cells_as_of"] == 3 and c["available_cells_as_of"] == 2
    assert c["fully_matched_slots_as_of"] == 1 and c["no_available_instrument_slots_as_of"] == 1
    assert c["zero_volume_observed_cells"] == 1 and c["zero_volume_available_cells_as_of"] == 0
    assert not result["clock"]["actual_as_issued_verified"]
    assert result["declarations"]["currency_and_unit_pairs"] == 2


def test_capture_vs_retrospective_and_exact_cutoff():
    assert run(clock=CAPTURE)["coverage"]["available_cells_as_of"] == 0
    assert run(clock=CAPTURE, when="2026-01-06T00:00:00Z")["coverage"]["available_cells_as_of"] == 6
    assert run(when="2026-01-04T01:59:59Z")["coverage"]["available_cells_as_of"] == 2
    assert run(when="2026-01-04T02:00:00Z")["coverage"]["available_cells_as_of"] == 3
    later = run(when="2026-01-06T00:00:00Z")["coverage"]
    assert later["fully_matched_slots_as_of"] == 2 and later["partially_matched_slots_as_of"] == 2
    assert later["zero_volume_available_cells_as_of"] == 1


@pytest.mark.parametrize(("index", "bad"), [
    (0, "OTHER"), (1, "2026-01-01T00:01:00Z"),
    (1, "2026-01-01T00:00:00+00:00"), (1, "2026-02-30T00:00:00Z"),
    (2, "2026-01-02T00:01:00Z"), (3, "2026-01-01T23:59:59Z"),
    (3, "2026-01-07T00:00:00Z"), (4, "0"), (4, "13"), (5, "10"),
    (6, "11"), (7, "0"), (8, "-1"), (8, "1e3"), (8, "0.0000000000001"),
    (8, "1000000000000000"), (8, '"100"'),
])
def test_row_negative_controls(index, bad):
    lines = CSV.read_bytes().decode().splitlines()
    cells = lines[1].split(",")
    cells[index] = bad
    lines[1] = ",".join(cells)
    with pytest.raises(ValueError):
        run(source=("\n".join(lines)+"\n").encode())


@pytest.mark.parametrize("kind", ["duplicate", "reordered", "header", "blank", "mixed", "unknown"])
def test_csv_structure(kind):
    lines = CSV.read_bytes().decode().splitlines()
    if kind == "duplicate":
        lines.insert(2, lines[1])
    elif kind == "reordered":
        lines[1], lines[2] = lines[2], lines[1]
    elif kind == "header":
        lines[0] += ",provider"
    elif kind == "blank":
        lines.insert(2, "")
    elif kind == "mixed":
        lines[1] += "\r"
    else:
        lines[2] += ",EXTRA"
    with pytest.raises(ValueError):
        run(source=("\n".join(lines)+"\n").encode())


@pytest.mark.parametrize(("key", "bad"), [
    ("timezone", "America/New_York"), ("calendar", "exchange"), ("interval", "2d"),
    ("price_basis", "undefined"), ("source_authorization", "unknown"),
    ("grid_end_exclusive_utc", "2026-01-05T00:01:00Z"),
    ("captured_at_utc", "2026-01-02T00:00:00Z"), ("volume_basis", "unknown"),
])
def test_metadata_negative_controls(key, bad):
    doc = json.loads(META.read_bytes())
    doc[key] = bad
    with pytest.raises(ValueError):
        run(meta=json.dumps(doc).encode())


def test_adjusted_capture_only_and_duplicate_metadata():
    doc = json.loads(META.read_bytes())
    doc["price_basis"] = "split_adjusted_capture_vintage"
    changed = json.dumps(doc).encode()
    with pytest.raises(ValueError, match="adjusted historical"):
        run(meta=changed)
    assert run(meta=changed, clock=CAPTURE, when="2026-01-06T00:00:00Z")["coverage"]["available_cells_as_of"] == 6
    with pytest.raises(ValueError):
        run(meta=META.read_bytes().replace(b'"schema":', b'"schema":null,"schema":'))


def test_weekday_and_intraday_without_holiday_inference():
    doc = json.loads(META.read_bytes())
    doc["calendar"] = "utc_weekday_daily_grid"
    source = b"\n".join(CSV.read_bytes().splitlines()[:4])+b"\n"
    result = run(source=source, meta=json.dumps(doc).encode(), when="2026-01-06T00:00:00Z")
    assert result["coverage"]["grid_slots"] == 2
    assert result["coverage"]["missing_cells_in_capture"] == 1
    doc["calendar"] = "utc_calendar_grid"
    doc["interval"] = "5m"
    doc["grid_end_exclusive_utc"] = "2026-01-01T00:15:00Z"
    source = CSV.read_bytes().splitlines()[0]+b"\nSYN_A,2026-01-01T00:00:00Z,2026-01-01T00:05:00Z,2026-01-01T00:06:00Z,1,2,1,2,0\n"
    result = run(source=source, meta=json.dumps(doc).encode(), when="2026-01-01T00:06:00Z")
    assert result["coverage"]["available_cells_as_of"] == 1
    assert result["coverage"]["missing_completed_cells_in_capture"] == 1
    assert result["coverage"]["grid_cells"] == 6


def test_independent_pins_and_exact_recompute():
    source, meta = CSV.read_bytes(), META.read_bytes()
    kwargs = dict(expected_csv_sha256=pin(source), expected_metadata_sha256=pin(meta),
                  clock=RETRO, as_of_utc="2026-01-03T12:00:00Z")
    receipt = receipt_bytes(source, meta, **kwargs)
    assert receipt == receipt_bytes(source, meta, **kwargs)
    assert b"SYN_A" not in receipt and b"SYN_B" not in receipt
    assert verify_receipt(receipt, source, meta, expected_receipt_sha256=pin(receipt), **kwargs)["verified"]
    with pytest.raises(ValueError):
        audit(source, meta, **{**kwargs, "expected_metadata_sha256": "0"*64})
    with pytest.raises(ValueError):
        audit(source, meta, **{**kwargs, "expected_csv_sha256": "0"*64})
    with pytest.raises(ValueError):
        verify_receipt(receipt+b" ", source, meta, expected_receipt_sha256=pin(receipt+b" "), **kwargs)


def test_cli_private_no_overwrite(tmp_path):
    path = tmp_path / "private.json"
    command = [sys.executable, "-B", str(ROOT / "scripts/audit_private_market_ohlcv.py"),
               "--csv", str(CSV), "--metadata", str(META), "--expected-csv-sha256", pin(CSV.read_bytes()),
               "--expected-metadata-sha256", pin(META.read_bytes()), "--as-of-utc", "2026-01-03T12:00:00Z",
               "--clock", RETRO]
    one = subprocess.run(command+["--write-receipt", str(path)], capture_output=True, check=True)
    two = subprocess.run(command, capture_output=True, check=True)
    assert one.stdout == two.stdout == path.read_bytes()
    assert subprocess.run(command+["--write-receipt", str(path)], capture_output=True).returncode == 2
    verified = subprocess.run(command+["--verify-receipt", str(path), "--expected-receipt-sha256", pin(one.stdout)],
                              capture_output=True, check=True)
    assert json.loads(verified.stdout)["verified"]


def test_typed_available_panel_only_exposes_admitted_rows():
    source, meta = CSV.read_bytes(), META.read_bytes()
    kwargs = dict(expected_csv_sha256=pin(source), expected_metadata_sha256=pin(meta),
                  as_of_utc="2026-01-03T12:00:00Z")
    panel = available_panel(source, meta, clock=RETRO, **kwargs)
    assert len(panel.rows) == 2
    assert panel.rows[0].instrument == "SYN_A" and panel.rows[1].instrument == "SYN_B"
    assert panel.rows[1].volume == Fraction(41, 2)
    assert panel.rows[0].price_currency == "USD" and panel.rows[1].price_currency == "JPY"
    assert not panel.actual_as_issued_verified
    assert available_panel(source, meta, clock=CAPTURE, **kwargs).rows == ()
    complete = available_panel(source, meta, clock=CAPTURE, **{**kwargs, "as_of_utc": "2026-01-06T00:00:00Z"})
    assert len(complete.rows) == 6 and sum(x.volume == 0 for x in complete.rows) == 1
