"""Generated-only exact session-ledger and mixed calendar controls."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.data.private_session_ledger import audit, available_session_panel, receipt_bytes, verify_receipt

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "tests/fixtures/private_session_ohlcv_synthetic.txt"
LEDGER = ROOT / "tests/fixtures/private_session_ledger_synthetic.json"
RETRO = "retrospective_declared_rows_and_calendar"
CAPTURE = "capture_only"
CUT = "2026-03-09T14:00:00Z"


def pin(blob):
    return hashlib.sha256(blob).hexdigest()


def options(source, ledger, clock=RETRO, as_of=CUT):
    return dict(expected_source_sha256=pin(source), expected_ledger_sha256=pin(ledger),
                clock=clock, as_of_utc=as_of)


def run(source=None, ledger=None, clock=RETRO, as_of=CUT):
    source = CSV.read_bytes() if source is None else source
    ledger = LEDGER.read_bytes() if ledger is None else ledger
    return audit(source, ledger, **options(source, ledger, clock, as_of))


def test_mixed_sessions_dst_overnight_holiday_counts():
    receipt = run()
    c = receipt["coverage"]
    assert c["calendar_count"] == c["instrument_count"] == 3
    assert c["grid_cells"] == 60 and c["available_cells_as_of"] == 8
    eq, crypto, ov = c["calendars"]
    assert eq["grid_cells"] == 52 and eq["observed_cells"] == 4 and eq["missing_cells_in_capture"] == 48
    assert eq["declared_holiday_count"] == 1 and eq["declared_nontrading_day_count"] == 2
    assert eq["completed_cells_as_of"] == 28 and eq["completed_missing_cells_as_of"] == 25
    assert eq["completed_unavailable_cells_as_of"] == 1 and eq["future_observed_cells_as_of"] == 1
    assert eq["available_cells_as_of"] == 2 and eq["zero_volume_available_as_of"] == 0
    assert crypto["grid_cells"] == 5 and crypto["available_cells_as_of"] == 3
    assert crypto["fully_available_completed_instrument_sessions_as_of"] == 3
    assert ov["grid_cells"] == ov["available_cells_as_of"] == 3 and ov["overnight_utc_session_count"] == 1
    assert ov["complete_instrument_sessions_in_capture"] == 1
    assert not receipt["clock"]["actual_as_issued_verified"]


def test_capture_requires_both_sources_and_typed_overnight_rows():
    source, ledger = CSV.read_bytes(), LEDGER.read_bytes()
    panel = available_session_panel(source, ledger, **options(source, ledger))
    overnight = [x for x in panel.rows if x.calendar_id == "SYN_OVERNIGHT_CAL"]
    assert len(overnight) == 3 and {x.session_id for x in overnight} == {"OV9"}
    assert overnight[0].bar.bar_start.date().isoformat() == "2026-03-08"
    assert overnight[0].session_label.isoformat() == "2026-03-09"
    assert overnight[0].bar.open == Fraction(10) and overnight[0].bar.volume_unit == "contracts"
    assert overnight[0].price_basis == "raw_unadjusted"
    assert not panel.actual_as_issued_verified
    assert run(clock=CAPTURE, as_of="2026-03-11T12:00:00Z")["coverage"]["available_cells_as_of"] == 0
    assert run(clock=CAPTURE, as_of="2026-03-12T00:00:00Z")["coverage"]["available_cells_as_of"] == 12
    assert run(as_of="2026-03-09T14:05:00Z")["coverage"]["available_cells_as_of"] == 9


@pytest.mark.parametrize("kind", ["holiday", "weekend", "wrong_grid", "wrong_end", "other_instrument",
                                 "duplicate", "out_of_order", "pre_release", "post_capture", "high", "volume"])
def test_extra_or_invalid_bar_rejected(kind):
    lines = CSV.read_bytes().decode().splitlines()
    idx = next(i for i, line in enumerate(lines) if line.startswith("SYN_EQ,"))
    cell = lines[idx].split(",")
    if kind == "holiday":
        cell[1:4] = ["2026-03-10T14:30:00Z","2026-03-10T14:45:00Z","2026-03-10T14:46:00Z"]
    elif kind == "weekend":
        cell[1:4] = ["2026-03-07T14:30:00Z","2026-03-07T14:45:00Z","2026-03-07T14:46:00Z"]
    elif kind == "wrong_grid":
        cell[1] = "2026-03-06T14:31:00Z"
    elif kind == "wrong_end":
        cell[2] = "2026-03-06T14:46:00Z"
    elif kind == "other_instrument":
        cell[0] = "SYN_CR"
    elif kind == "duplicate":
        lines.insert(idx, lines[idx])
    elif kind == "out_of_order":
        lines[idx], lines[idx-1] = lines[idx-1], lines[idx]
    elif kind == "pre_release":
        cell[3] = cell[1]
    elif kind == "post_capture":
        cell[3] = "2026-03-13T00:00:00Z"
    elif kind == "high":
        cell[5] = "8"
    else:
        cell[8] = "-1"
    if kind not in ("duplicate", "out_of_order"):
        lines[idx] = ",".join(cell)
    with pytest.raises(ValueError):
        run(source=("\n".join(lines)+"\n").encode())


@pytest.mark.parametrize("kind", ["missing_label","duplicate_label","duplicate_session","closed_has_open",
                                 "overlap","invalid_duration","wrong_calendar","unknown_calendar",
                                 "unaligned_interval","rights","timezone","unused_calendar","label_date"])
def test_mismatched_session_ledger_rejected(kind):
    doc = json.loads(LEDGER.read_bytes())
    cal = doc["calendars"][0]
    if kind == "missing_label":
        cal["sessions"].pop(1)
    elif kind == "duplicate_label":
        cal["sessions"][1]["session_date"] = cal["sessions"][0]["session_date"]
    elif kind == "duplicate_session":
        cal["sessions"][1]["session_id"] = cal["sessions"][0]["session_id"]
    elif kind == "closed_has_open":
        cal["sessions"][1]["open_utc"] = "2026-03-07T14:30:00Z"
    elif kind == "overlap":
        cal["sessions"][3]["open_utc"] = "2026-03-06T20:00:00Z"
        cal["sessions"][3]["close_utc"] = "2026-03-06T23:00:00Z"
    elif kind == "invalid_duration":
        cal["sessions"][0]["close_utc"] = "2026-03-08T21:00:00Z"
    elif kind == "wrong_calendar":
        doc["instruments"][0]["calendar_id"] = "SYN_CRYPTO_CAL"
    elif kind == "unknown_calendar":
        doc["instruments"][0]["calendar_id"] = "UNKNOWN"
    elif kind == "unaligned_interval":
        doc["instruments"][0]["interval"] = "1h"
    elif kind == "rights":
        doc["calendar_authorization"] = "unknown"
    elif kind == "timezone":
        doc["timezone"] = "America/New_York"
    elif kind == "unused_calendar":
        clone = dict(cal,calendar_id="EXTRA")
        doc["calendars"].append(clone)
    else:
        cal["sessions"][3]["open_utc"] = "2026-03-25T13:30:00Z"
        cal["sessions"][3]["close_utc"] = "2026-03-25T20:00:00Z"
    with pytest.raises(ValueError):
        run(ledger=json.dumps(doc).encode())


def test_duplicate_json_and_adjusted_clock():
    raw = LEDGER.read_bytes()
    with pytest.raises(ValueError):
        run(ledger=raw.replace(b'"schema":', b'"schema":null,"schema":'))
    doc = json.loads(raw)
    doc["instruments"][0]["price_basis"] = "split_adjusted_capture_vintage"
    adjusted = json.dumps(doc).encode()
    with pytest.raises(ValueError):
        run(ledger=adjusted)
    assert run(ledger=adjusted, clock=CAPTURE, as_of="2026-03-12T00:00:00Z")["coverage"]["available_cells_as_of"] == 12


def test_future_declared_session_not_missing_in_capture():
    doc = json.loads(LEDGER.read_bytes())
    cal = doc["calendars"][1]
    cal["last_session_date"] = "2026-03-12"
    for n in (11,12):
        cal["sessions"].append(dict(session_id=f"CR{n}",session_date=f"2026-03-{n}",
                                    status="open",open_utc=f"2026-03-{n}T00:00:00Z",
                                    close_utc=f"2026-03-{n+1}T00:00:00Z"))
    crypto = run(ledger=json.dumps(doc).encode())["coverage"]["calendars"][1]
    assert crypto["grid_cells"] == 7 and crypto["uncompleted_cells_at_source_capture"] == 2
    assert crypto["missing_cells_in_capture"] == 0


def test_pins_canonical_repeat_and_no_raw_rows():
    source, ledger = CSV.read_bytes(), LEDGER.read_bytes()
    kwargs = options(source,ledger)
    receipt = receipt_bytes(source,ledger,**kwargs)
    assert receipt == receipt_bytes(source,ledger,**kwargs)
    assert b"SYN_EQ" not in receipt and b"OV9" not in receipt
    assert verify_receipt(receipt,source,ledger,expected_receipt_sha256=pin(receipt),**kwargs)["verified"]
    with pytest.raises(ValueError):
        audit(source,ledger,**{**kwargs,"expected_ledger_sha256":"0"*64})
    with pytest.raises(ValueError):
        audit(source,ledger,**{**kwargs,"expected_source_sha256":"0"*64})
    with pytest.raises(ValueError):
        verify_receipt(receipt+b" ",source,ledger,expected_receipt_sha256=pin(receipt+b" "),**kwargs)


def test_cli_new_receipt_no_overwrite(tmp_path):
    target = tmp_path/"receipt.json"
    cmd = [sys.executable,"-B",str(ROOT/"scripts/audit_private_session_ledger.py"),
           "--source",str(CSV),"--ledger",str(LEDGER),"--expected-source-sha256",pin(CSV.read_bytes()),
           "--expected-ledger-sha256",pin(LEDGER.read_bytes()),"--clock",RETRO,"--as-of-utc",CUT]
    a = subprocess.run(cmd+["--write-receipt",str(target)],capture_output=True,check=True)
    b = subprocess.run(cmd,capture_output=True,check=True)
    assert a.stdout == b.stdout == target.read_bytes()
    assert subprocess.run(cmd+["--write-receipt",str(target)],capture_output=True).returncode == 2
    result = subprocess.run(cmd+["--verify-receipt",str(target),"--expected-receipt-sha256",pin(a.stdout)],
                            capture_output=True,check=True)
    assert json.loads(result.stdout)["verified"]


def test_explicit_dst_shift_and_cross_calendar_mapping_mismatch():
    source, ledger = CSV.read_bytes(), LEDGER.read_bytes()
    p = available_session_panel(source, ledger, **options(source, ledger, as_of="2026-03-09T14:05:00Z"))
    equities = [r for r in p.rows if r.bar.instrument == "SYN_EQ"]
    assert equities[0].session_open.hour == 14 and equities[0].session_open.minute == 30
    assert equities[-1].session_open.hour == 13 and equities[-1].session_open.minute == 30
    assert equities[-1].session_id == "EQ9"
    # Keep every calendar assigned and valid interval divisibility, but swap
    # mappings so existing source rows cannot fit their declared intervals.
    doc = json.loads(ledger)
    doc["instruments"][0]["calendar_id"] = "SYN_CRYPTO_CAL"
    doc["instruments"][1]["calendar_id"] = "SYN_EQUITY_CAL"
    doc["instruments"][1]["interval"] = "15m"
    with pytest.raises(ValueError, match="outside declared instrument calendar|bar end/availability mismatch"):
        run(ledger=json.dumps(doc).encode())
