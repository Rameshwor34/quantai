"""ECB reference data contracts and exact conversion/clock controls."""
from __future__ import annotations

import hashlib
import io
import json
import zipfile
from datetime import UTC, date, datetime, timedelta
from fractions import Fraction

import pytest

from quantai.data.ecb_reference_fx import (
    CURRENCIES,
    HEADER,
    MEMBER,
    SOURCE,
    asof_cross,
    audit,
    available_at,
    canonical,
    coverage,
    cross_rate,
    load_archive,
    pair_diagnostic,
    parse_csv,
)

CAPTURE = datetime(2024, 1, 10, 8, tzinfo=UTC)


def csv_bytes(rows):
    lines = [",".join(HEADER)]
    for day, rates in rows:
        lines.append(",".join([day, *(rates.get(ccy, "N/A") for ccy in CURRENCIES), ""]))
    return ("\n".join(lines) + "\n").encode("ascii")


def write_fixture(tmp_path, data, member=MEMBER):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(member, data)
    archive = buf.getvalue()
    with zipfile.ZipFile(buf) as zf:
        info = zf.infolist()[0]
    sha = hashlib.sha256(archive).hexdigest()
    record = {
        "source": SOURCE,
        "bytes": len(archive),
        "sha256": sha,
        "retrieved_utc": CAPTURE.isoformat(),
        "members": [{"name": info.filename, "bytes": info.file_size, "compressed": info.compress_size}],
    }
    receipt = json.dumps(record).encode()
    path = tmp_path / "fx.zip"
    receipt_path = tmp_path / "receipt.json"
    path.write_bytes(archive)
    receipt_path.write_bytes(receipt)
    return path, receipt_path, sha, hashlib.sha256(receipt).hexdigest()


@pytest.fixture
def sample():
    return csv_bytes([
        ("2024-01-09", {"USD": "1.2", "JPY": "150"}),
        ("2024-01-08", {"USD": "1.1", "JPY": "140"}),
        ("2024-01-05", {"USD": "1.0", "GBP": "0.8"}),
        ("2024-01-04", {"USD": "0.9", "GBP": "0.9", "JPY": "135"}),
        ("2024-01-03", {"USD": "1.0", "JPY": "130"}),
    ])


def test_archive_pins_and_receipt(tmp_path, sample):
    paths = write_fixture(tmp_path, sample)
    history = load_archive(*paths)
    assert len(history.rows) == 5
    assert history.rows[0].day == date(2024, 1, 3)
    assert history.csv_digest == hashlib.sha256(sample).hexdigest()
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        load_archive(paths[0], paths[1], "0" * 64, paths[3])
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        load_archive(paths[0], paths[1], paths[2], "0" * 64)
    original = paths[1].read_bytes()
    forged = json.loads(original)
    forged["bytes"] += 1
    payload = json.dumps(forged).encode()
    paths[1].write_bytes(payload)
    with pytest.raises(ValueError, match="receipt identity"):
        load_archive(paths[0], paths[1], paths[2], hashlib.sha256(payload).hexdigest())


def test_unexpected_zip_member(tmp_path, sample):
    with pytest.raises(ValueError, match="ZIP member"):
        load_archive(*write_fixture(tmp_path, sample, "../" + MEMBER))


@pytest.mark.parametrize("rows", [
    [("2024-01-05", {"USD": "1"}), ("2024-01-05", {"USD": "1"})],
    [("2024-01-04", {"USD": "1"}), ("2024-01-05", {"USD": "1"})],
    [("2024-01-06", {"USD": "1"})],
    [("2024-01-11", {"USD": "1"})],
    [("2024-1-05", {"USD": "1"})],
    [("2024-01-05", {"USD": "0"})],
    [("2024-01-05", {"USD": "-1"})],
    [("2024-01-05", {"USD": "NaN"})],
    [("2024-01-05", {"USD": ""})],
    [("2024-01-05", {"USD": "1e9"})],
    [("2024-01-05", {"USD": "01"})],
    [("2024-01-05", {})],
])
def test_invalid_rows(rows):
    with pytest.raises(ValueError):
        parse_csv(csv_bytes(rows), CAPTURE)


def test_exact_schema_and_placeholder(sample):
    with pytest.raises(ValueError, match="schema"):
        parse_csv(sample.replace(b"Date,", b"DATE,", 1), CAPTURE)
    with pytest.raises(ValueError, match="terminal"):
        parse_csv(sample.replace(b"2024-01-08,", b"2024-01-08,extra,", 1), CAPTURE)


def test_cross_exact_reciprocal_and_missing(sample):
    rows = parse_csv(sample, CAPTURE)
    last = rows[-1]
    assert cross_rate(last, "USD", "JPY") == 125
    assert cross_rate(last, "JPY", "USD") == Fraction(1, 125)
    assert cross_rate(last, "USD", "EUR") == Fraction(5, 6)
    assert cross_rate(last, "GBP", "USD") is None
    with pytest.raises(ValueError):
        cross_rate(last, "USD", "USD")
    with pytest.raises(ValueError):
        cross_rate(last, "XYZ", "USD")


def test_coverage_and_no_cross_gap(sample):
    rows = parse_csv(sample, CAPTURE)
    cov = coverage(rows)
    assert cov["JPY"] == {"observations": 4, "first": "2024-01-03", "last": "2024-01-09",
                           "before": 0, "inside_missing": 1, "after": 0, "runs": 2}
    assert cov["GBP"]["before"] == 1
    assert cov["GBP"]["after"] == 2
    assert cov["RUB"]["first"] is None
    p = pair_diagnostic(rows, "USD", "JPY")
    assert p["adjacent_missing_count"] == 2
    assert p["adjacent_return_count"] == 2
    assert p["reciprocity_violations"] == 0
    gap = parse_csv(csv_bytes([
        ("2024-01-09", {"USD": "1.2"}), ("2024-01-03", {"USD": "1.0"})
    ]), CAPTURE)
    assert pair_diagnostic(gap, "EUR", "USD")["adjacent_long_gap_count"] == 1


def test_clock_boundaries_dst_and_no_backfill(tmp_path, sample):
    history = load_archive(*write_fixture(tmp_path, sample))
    row = history.rows[-1]
    boundary = datetime(2024, 1, 9, 23, tzinfo=UTC)  # next midnight Berlin
    assert available_at(row, CAPTURE, "retrospective_emulation") == boundary
    assert available_at(row, CAPTURE, "capture_only") == CAPTURE
    assert asof_cross(history, CAPTURE - timedelta(microseconds=1), "EUR", "USD", "capture_only") is None
    assert asof_cross(history, CAPTURE, "EUR", "USD", "capture_only") == (row.day, Fraction(6, 5))
    assert asof_cross(history, boundary - timedelta(microseconds=1), "EUR", "USD",
                      "retrospective_emulation") == (date(2024, 1, 8), Fraction(11, 10))
    assert asof_cross(history, boundary, "EUR", "USD", "retrospective_emulation") == (row.day, Fraction(6, 5))
    assert asof_cross(history, boundary, "EUR", "GBP", "retrospective_emulation") is None
    assert asof_cross(history, boundary + timedelta(days=7), "EUR", "USD",
                      "retrospective_emulation") is None
    summer = parse_csv(csv_bytes([("2023-07-07", {"USD": "1.1"})]), CAPTURE)[0]
    assert available_at(summer, CAPTURE, "retrospective_emulation") == datetime(2023, 7, 7, 22, tzinfo=UTC)
    with pytest.raises(ValueError):
        available_at(row, CAPTURE, "unknown")
    with pytest.raises(ValueError):
        asof_cross(history, datetime(2024, 1, 10), "EUR", "USD", "capture_only")


def test_aggregate_exact_repeat_no_rows(tmp_path, sample):
    archive = load_archive(*write_fixture(tmp_path, sample))
    report = audit(archive)
    assert canonical(report) == canonical(audit(archive))
    assert report["rows"] == 5
    assert "rates" not in report and "series" not in report
    assert report["clock"]["historical_as_issued_verified"] is False
    assert report["clock"]["capture_only_available_before_capture"] == 0
    assert all(v["same_local_date_availability"] == 0 for v in report["clock"]["retrospective_emulation"].values())
