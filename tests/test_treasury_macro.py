from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest

from quantai.data.treasury_macro import (
    NY,
    SOURCES,
    Archive,
    FeatureIndex,
    Observation,
    available_at,
    build_features,
    coverage,
    load_pinned_sources,
    parse_archive,
    summarize_schedule,
)

CAPTURE = datetime(2026, 12, 26, 4, 30, tzinfo=UTC)


def _fixture(payload):
    return parse_archive(payload, "nominal", ("2 Yr", "10 Yr"), CAPTURE)


def test_parse_exact_decimal_negative_blank_zero_coverage():
    archive = _fixture(b"Date,2 Yr,10 Yr\n12/31/24,0,1.21\n12/30/24,,1.12\n12/7/24,-0.05,1.10\n")
    assert archive.rows[date(2024, 12, 7)]["2 Yr"] == Decimal("-0.05")
    assert archive.rows[date(2024, 12, 30)]["2 Yr"] is None
    assert archive.rows[date(2024, 12, 31)]["2 Yr"] == 0
    fields = coverage(archive)["series"]["2 Yr"]
    assert fields["observed"] == 2
    assert fields["missing_between"] == 1
    assert fields["longest_interior_source_row_gap"] == 1
    assert fields["negative_count"] == fields["zero_count"] == 1


@pytest.mark.parametrize("bad", [
    b"Date,2 Yr,10 Yr\n12/31/24,0,1\n12/31/24,0,1\n",
    b"Date,2 Yr,10 Yr\n12/30/24,0,1\n12/31/24,0,1\n",
    b"Date,2 Yr,10 Yr\n12/31/24,nan,1\n",
    b"Date,2 Yr,10 Yr\n12/31/24,inf,1\n",
    b"Date,2 Yr,10 Yr\n12/31/24,001,1\n",
    b"Date,2 Yr,10 Yr\n12/31/24,101,1\n",
    b"Date,2 Yr,10 Yr\n12/31/24,1\n",
    b"Date,2 Yr,10 Yr\n12/31/24,1,2,3\n",
    b"Date,10 Yr,2 Yr\n12/31/24,1,2\n",
    b"Date,2 Yr,10 Yr\n001/1/24,1,2\n",
    b"Date,2 Yr,10 Yr\n01/01/25,1,2\n",
    b"Date,2 Yr,10 Yr\n",
])
def test_invalid_source_rejected(bad):
    with pytest.raises(ValueError):
        _fixture(bad)


def test_pinned_receipt_never_admits_tampered_source(tmp_path):
    (tmp_path / "source_receipt.json").write_text(json.dumps([s.expected_receipt for s in SOURCES]), encoding="utf-8")
    with pytest.raises(ValueError, match="source identity mismatch"):
        load_pinned_sources(tmp_path)


def test_joint_matched_dates_units_and_capture_max():
    day = date(2024, 12, 30)
    missing = date(2024, 12, 31)
    nominal = Archive("nominal", SOURCES[0].columns, {
        day: dict.fromkeys(SOURCES[0].columns, Decimal("4.17")),
        missing: dict.fromkeys(SOURCES[0].columns, Decimal("4.17"))
    }, CAPTURE)
    real = Archive("real", SOURCES[2].columns, {
        day: dict.fromkeys(SOURCES[2].columns, Decimal("1.91"))
    }, CAPTURE + timedelta(seconds=2))
    bill = Archive("bill", SOURCES[1].columns, {
        day: dict.fromkeys(SOURCES[1].columns, Decimal("3.00"))
    }, CAPTURE - timedelta(seconds=2))
    features = build_features({"nominal": nominal, "real": real, "bill": bill})
    assert features["nominal_minus_real_10y_bp"] == (
        Observation(day, Decimal(226), CAPTURE + timedelta(seconds=2)),
    )
    assert features["bill_13w_coupon_yield_bp"][0].value_bp == 300
    assert len(features["nominal_10y_minus_2y_bp"]) == 2


def test_capture_and_retrospective_clock_differ_no_same_day():
    day = date(2024, 12, 27)
    observation = Observation(day, Decimal("5.0"), CAPTURE)
    assert available_at(observation, "capture_only") == CAPTURE
    assert available_at(observation, "retrospective_lag_emulation", 1) == datetime(2024, 12, 28, 5, tzinfo=UTC)
    strict = FeatureIndex((observation,), "capture_only")
    retrospective = FeatureIndex((observation,), "retrospective_lag_emulation", 1)
    same_day_close = datetime(2024, 12, 27, 16, tzinfo=NY)
    assert strict.lookup(same_day_close).status == retrospective.lookup(same_day_close).status == "clock_unavailable"
    assert strict.lookup(CAPTURE - timedelta(microseconds=1)).status == "clock_unavailable"
    assert strict.lookup(CAPTURE).status == "stale"
    exact = available_at(observation, "retrospective_lag_emulation", 1)
    assert retrospective.lookup(exact - timedelta(microseconds=1)).status == "clock_unavailable"
    assert retrospective.lookup(exact).status == "supported"


def test_dst_timezone_and_weekend_boundary():
    fri = Observation(date(2024, 3, 8), Decimal(2), CAPTURE)
    assert available_at(fri, "retrospective_lag_emulation", 1) == datetime(2024, 3, 9, 5, tzinfo=UTC)
    assert available_at(fri, "retrospective_lag_emulation", 7) == datetime(2024, 3, 15, 4, tzinfo=UTC)
    idx = FeatureIndex((fri,), "retrospective_lag_emulation", 1)
    assert idx.lookup(datetime(2024, 3, 9, tzinfo=UTC)).status == "clock_unavailable"
    assert idx.lookup(datetime(2024, 3, 9, 5, tzinfo=UTC)).status == "supported"


def test_stale_previous_and_no_hindsight():
    obs = tuple(Observation(day, Decimal(i), CAPTURE) for i, day in enumerate((
        date(2024, 12, 1), date(2024, 12, 20), date(2024, 12, 23), date(2024, 12, 31)
    )))
    idx = FeatureIndex(obs, "retrospective_lag_emulation", 1)
    decision = datetime(2024, 12, 23, 16, tzinfo=NY)
    earlier = idx.lookup(decision)
    assert earlier.observation == obs[1] and earlier.previous is None
    next_day = idx.lookup(datetime(2024, 12, 24, 16, tzinfo=NY))
    assert next_day.observation == obs[2] and next_day.previous == obs[1]
    # New Year: source date Dec 31 not visible before Jan 1 NY midnight; previous too stale
    last = idx.lookup(datetime(2024, 12, 31, 23, tzinfo=NY))
    assert last.status == "stale"
    assert idx.lookup(datetime(2025, 1, 1, 0, tzinfo=NY)).observation == obs[3]
    summary = summarize_schedule(idx, (decision, datetime(2024, 12, 31, 23, tzinfo=NY)))
    assert summary == {"decisions": 2, "supported": 1, "stale": 1, "clock_unavailable": 0,
                       "with_previous_within_age_cap": 0, "max_supported_age_local_calendar_days": 3}


def test_invalid_clock_and_order_fail_closed():
    one = Observation(date(2024, 12, 30), Decimal(1), CAPTURE)
    with pytest.raises(ValueError):
        available_at(one, "retrospective_lag_emulation", 0)
    with pytest.raises(ValueError):
        available_at(one, "capture_only", 1)
    idx = FeatureIndex((one,), "capture_only")
    with pytest.raises(ValueError):
        idx.lookup(datetime(2024, 12, 30))
    with pytest.raises(ValueError):
        idx.lookup(CAPTURE, 32)
    with pytest.raises(ValueError):
        FeatureIndex((one, one), "capture_only")

def test_direct_source_pin_rejects_changed_bytes_and_oversize(tmp_path):
    import hashlib

    from quantai.data.treasury_macro import _bytes

    payload = b"Date,2 Yr\n12/31/24,1\n"
    p = tmp_path / "fixture.csv"
    p.write_bytes(payload)
    pin = hashlib.sha256(payload).hexdigest()
    assert _bytes(tmp_path, "fixture.csv", pin, cap=len(payload)) == payload
    with pytest.raises(ValueError, match="source too large"):
        _bytes(tmp_path, "fixture.csv", pin, cap=len(payload) - 1)
    p.write_bytes(payload.replace(b",1", b",2"))
    with pytest.raises(ValueError, match="source identity mismatch"):
        _bytes(tmp_path, "fixture.csv", pin)


def test_capture_mode_fresh_exact_cutoff_and_no_previous_future_capture():
    captured = datetime(2024, 12, 31, 21, 30, tzinfo=UTC)
    older = Observation(date(2024, 12, 30), Decimal(10), captured)
    latest = Observation(date(2024, 12, 31), Decimal(15), captured + timedelta(minutes=5))
    idx = FeatureIndex((older, latest), "capture_only")
    assert idx.lookup(captured - timedelta(microseconds=1)).status == "clock_unavailable"
    at_old = idx.lookup(captured)
    assert at_old.observation == older and at_old.previous is None
    at_new = idx.lookup(latest.captured_at)
    assert at_new.observation == latest and at_new.previous == older
    assert at_new.status == "supported"
