"""Generated-only executed-fill reconciliation controls."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.research.executed_fill_intake import receipt_bytes, reconcile, verify_receipt

FIXTURE = Path(__file__).parent / "fixtures" / "executed_fill_ledger_synthetic.json"


def _digest(blob):
    return hashlib.sha256(blob).hexdigest()


def _sample():
    return json.loads(FIXTURE.read_bytes())


def _execute(document):
    blob = json.dumps(document).encode("ascii")
    return reconcile(blob, expected_source_sha256=_digest(blob))


def test_exact_balances_and_no_identifiers():
    blob = FIXTURE.read_bytes()
    result = reconcile(blob, expected_source_sha256=_digest(blob))
    assert result["status"] == "matched_declared_snapshots"
    assert result["cash"]["computed_closing"] == "9647/10"
    assert result["cash"]["buy_notional"] == "50"
    assert result["cash"]["sell_notional"] == "15"
    assert result["cash"]["fees"] == "3/10"
    assert result["cash"]["gross_executed_notional"] == "65"
    assert result["cash"]["minimum_replayed_cash"] == "9647/10"
    assert result["inventory"] == {"matching_count": 3, "mismatch_count": 0, "conservation": True}
    assert result["coverage"]["same_timestamp_following_count"] == 1
    assert result["coverage"]["touched_instrument_count"] == 2
    assert result["cash_conservation"]
    witness = receipt_bytes(blob, expected_source_sha256=_digest(blob))
    assert b"SYN_A" not in witness and b"SYN1" not in witness
    assert witness == receipt_bytes(blob, expected_source_sha256=_digest(blob))
    assert verify_receipt(witness, blob, expected_source_sha256=_digest(blob),
                          expected_receipt_sha256=_digest(witness))["verified"]


@pytest.mark.parametrize(("key", "value"), [
    ("sequence", 2), ("sequence", True), ("sequence", 0),
    ("timestamp", "2026-01-01T00:00:00Z"), ("timestamp", "2026-01-03T00:00:00Z"),
    ("timestamp", "2026-01-02T00:00:00Z"),
    ("timestamp", "2026-01-01T01:00:00+00:00"), ("timestamp", "2026-02-30T01:00:00Z"),
    ("currency", "EUR"), ("instrument", "OTHER"), ("fill_id", "unsafe/name"),
    ("price", "0"), ("price", "-1"), ("price", 10), ("price", "1e2"),
    ("signed_quantity", "0"), ("signed_quantity", "-0"), ("signed_quantity", "1000000000000000"),
    ("fee", "-0.01"), ("fee", "0.0000000000001"), ("fee", None),
])
def test_fail_closed_rows(key, value):
    doc = _sample()
    doc["fills"][0][key] = value
    with pytest.raises(ValueError):
        _execute(doc)


def test_duplicate_fills_and_nonmonotone_time():
    doc = _sample()
    doc["fills"][1]["fill_id"] = doc["fills"][0]["fill_id"]
    with pytest.raises(ValueError):
        _execute(doc)
    doc = _sample()
    doc["fills"][1]["timestamp"] = "2026-01-01T00:59:59Z"
    with pytest.raises(ValueError):
        _execute(doc)


def test_missing_fill_not_silently_recovered():
    doc = _sample()
    doc["fills"].pop(1)
    with pytest.raises(ValueError):
        _execute(doc)
    doc["fills"][1]["sequence"] = 2
    result = _execute(doc)
    assert result["status"] == "snapshot_mismatch"
    assert result["inventory"]["mismatch_count"] == 1


def test_negative_path_rejected_even_if_closing_positive():
    doc = _sample()
    doc["opening"]["cash"] = "10"
    with pytest.raises(ValueError, match="negative cash"):
        _execute(doc)
    doc = _sample()
    doc["fills"][0]["signed_quantity"] = "-2"
    with pytest.raises(ValueError, match="negative cash or inventory"):
        _execute(doc)


def test_snapshot_mismatch_and_exact_small_fee():
    doc = _sample()
    doc["fills"][2]["fee"] = "0.000000000001"
    result = _execute(doc)
    assert result["status"] == "snapshot_mismatch"
    assert result["cash"]["computed_minus_declared_closing"] == "-1/1000000000000"
    assert result["inventory"]["mismatch_count"] == 0


@pytest.mark.parametrize("mutation", ["absent", "negative", "duplicate", "extra", "scope", "unknown"])
def test_schema_and_snapshot_controls(mutation):
    doc = _sample()
    if mutation == "absent":
        del doc["opening"]["inventory"]["UNCHANGED"]
    elif mutation == "negative":
        doc["opening"]["inventory"]["UNCHANGED"] = "-1"
    elif mutation == "duplicate":
        doc["instruments"].append("SYN_A")
    elif mutation == "extra":
        doc["fills"][0]["fx_rate"] = "1.0"
    elif mutation == "scope":
        doc["declarations"]["cash_flow_scope"] = "withdrawals"
    else:
        doc["opening"]["inventory"]["EXTRA"] = "0"
    with pytest.raises(ValueError):
        _execute(doc)


def test_independent_pins_and_recomputation():
    blob = FIXTURE.read_bytes()
    receipt = receipt_bytes(blob, expected_source_sha256=_digest(blob))
    with pytest.raises(ValueError):
        reconcile(blob, expected_source_sha256="0"*64)
    with pytest.raises(ValueError):
        verify_receipt(receipt, blob, expected_source_sha256=_digest(blob), expected_receipt_sha256="0"*64)
    changed = receipt.replace(b"matched_declared_snapshots", b"snapshot_mismatch")
    with pytest.raises(ValueError, match="recomputation"):
        verify_receipt(changed, blob, expected_source_sha256=_digest(blob),
                       expected_receipt_sha256=_digest(changed))


@pytest.mark.parametrize("blob", [b'{"schema":1,"schema":2}', b'{"a":NaN}', b'\xff', b"", b'[]'])
def test_invalid_json(blob):
    with pytest.raises(ValueError):
        reconcile(blob, expected_source_sha256=_digest(blob))


def test_cli_private_write_and_verify(tmp_path):
    runner = FIXTURE.parents[2] / "scripts" / "intake_executed_fills.py"
    pin = _digest(FIXTURE.read_bytes())
    base = [sys.executable, "-B", str(runner), "--source", str(FIXTURE), "--expected-source-sha256", pin]
    destination = tmp_path / "private.json"
    one = subprocess.run(base + ["--write-receipt", str(destination)], capture_output=True, check=True)
    two = subprocess.run(base, capture_output=True, check=True)
    assert one.stdout == two.stdout == destination.read_bytes()
    blocked = subprocess.run(base + ["--write-receipt", str(destination)], capture_output=True)
    assert blocked.returncode == 2 and destination.read_bytes() == one.stdout
    verified = subprocess.run(base + ["--verify-receipt", str(destination), "--expected-receipt-sha256",
                                    _digest(one.stdout)], capture_output=True, check=True)
    assert json.loads(verified.stdout)["verified"]
