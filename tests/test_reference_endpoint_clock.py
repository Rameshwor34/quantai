from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from quantai.data.reference_endpoint_clock import CapturedInterval, compare_captured_intervals, review

ROOT = Path(__file__).resolve().parents[1]


def t(s: str) -> datetime:
    return datetime.fromisoformat(s).astimezone(UTC)


def test_document_labels_and_cutoff_counts():
    r = review()
    assert r["counts"] == {
        "h10_document_labels": 30, "h10_documents": 6,
        "conditional_treasury_method_rows": 29, "documented_ecb_closure_labels": 2,
        "pairs_within_five_calendar_days": 27, "historical_cutoff_eligible": 0,
        "confirmed_synchronous_intervals": 0,
    }
    assert len({x["label"] for x in r["rows"]}) == 30
    assert len({x["h10_document_url"] for x in r["rows"]}) == 6
    assert all(x["label"] < x["h10_document_date"] for x in r["rows"])
    assert r["h10_schedule_cutoff_counts_only"] == {
        "same_day_1600_et": 0, "same_day_1830_et": 0,
        "release_day_1614_et": 0, "release_day_1616_et": 30,
    }
    assert all(x["actual_historical_receipt_utc"] is None and not x["historical_cutoff_eligible"]
               and x["h10_broad_exact_observation_endpoint"] is None for x in r["rows"])


@pytest.mark.parametrize("day,h10,tsy,ecb,release", [
    ("2024-03-08", "17:00", "20:30", "13:10", "2024-03-11T20:15:00+00:00"),
    ("2024-03-11", "16:00", "19:30", "13:10", "2024-03-18T20:15:00+00:00"),
    ("2024-04-02", "16:00", "19:30", "12:10", "2024-04-08T20:15:00+00:00"),
    ("2024-11-01", "16:00", "19:30", "13:10", "2024-11-04T21:15:00+00:00"),
    ("2024-11-04", "17:00", "20:30", "13:10", "2024-11-12T21:15:00+00:00"),
])
def test_independent_utc_clock_oracle(day, h10, tsy, ecb, release):
    row = next(x for x in review()["rows"] if x["label"] == day)
    assert row["h10_noon_method_proxy_utc"] == f"{day}T{h10}:00+00:00"
    assert row["treasury_quoting_method_proxy_utc"] == f"{day}T{tsy}:00+00:00"
    assert row["ecb_time_interpretations"]["frankfurt_civil"]["observation_proxy_utc"] == f"{day}T{ecb}:00+00:00"
    assert row["h10_release_schedule_proxy_utc"] == release
    assert row["treasury_minus_h10_nominal_minutes"] == 210


def test_dst_interval_lengths_and_unverified_closures():
    r = review()
    pairs = {(x["earlier"], x["later"]): x for x in r["pairs"]}
    for dates, hours, diff in ((("2024-03-08", "2024-03-11"), 71, -60),
                               (("2024-11-01", "2024-11-04"), 73, 60)):
        x = pairs[dates]
        assert x["h10_nominal_duration_minutes"] == hours * 60
        assert x["ecb_sensitivity"]["frankfurt_civil"]["ecb_nominal_duration_minutes"] == 72 * 60
        assert x["ecb_sensitivity"]["frankfurt_civil"]["h10_minus_ecb_duration_minutes"] == diff
    for day in ("2024-03-29", "2024-04-01"):
        x = next(x for x in r["rows"] if x["label"] == day)
        assert x["ecb_schedule_state"] == "documented_TARGET_closure"
        assert list(x["ecb_time_interpretations"].values()) == [None, None]
        assert x["h10_bilateral_numeric_in_document"]
    assert r["ecb_clock_interpretation_sensitivity"] == {
        "frankfurt_civil": {"ecb_lead_minutes_histogram": {"170": 14, "230": 14}, "unequal_nominal_duration_pairs": 2},
        "literal_cet": {"ecb_lead_minutes_histogram": {"170": 18, "230": 10}, "unequal_nominal_duration_pairs": 2},
    }


def test_dated_funding_exception_not_calendar_duration_guess():
    e = review()["nyfed_good_friday_exception"]
    assert not e["sofr_published_on_or_for_closed_date"]
    assert e["obfr_publication_on_and_for_closed_date_documented"]
    assert e["settlement_to_maturity_calendar_days"] == 4
    assert e["actual_transaction_timestamps"] is None and e["actual_receipt_utc"] is None
    assert e["next_repo_publication_date"] == e["maturity_date"] == "2024-04-01"


def sample() -> CapturedInterval:
    return CapturedInterval("fictional", t("2025-01-02T10:00:00+00:00"),
                            t("2025-01-03T10:00:00+00:00"),
                            t("2025-01-02T10:01:00+00:00"),
                            t("2025-01-03T10:01:00+00:00"), "a"*64, "b"*64)


def test_exact_receipts_before_cutoff_and_zone_normalization():
    a = sample()
    b = replace(a, series="other", start=a.start.astimezone(timezone(timedelta(hours=5, minutes=45))))
    assert compare_captured_intervals(a, b, a.end_received + timedelta(microseconds=1))["status"] == "matched_clock_only"
    for cut in (a.end, a.end_received, a.end_received - timedelta(microseconds=1)):
        assert compare_captured_intervals(a, b, cut)["reason"] == "not_strictly_known_before_cutoff"
    assert compare_captured_intervals(a, replace(b, start=b.start-timedelta(hours=1)), a.end_received+timedelta(seconds=1))["reason"] == "different_interval_endpoints"
    assert compare_captured_intervals(a, replace(b, start_received=a.end_received+timedelta(hours=1)), a.end_received+timedelta(seconds=1))["reason"] == "not_strictly_known_before_cutoff"


@pytest.mark.parametrize("changes", [
    {"start_sha256": ""},
    {"end_sha256": "G"*64},
    {"series": ""},
    {"series": None},
    {"start": datetime(2025, 1, 2)},
    {"end": t("2025-01-02T10:00:00+00:00")},
    {"end_received": t("2025-01-03T09:59:59+00:00")},
    {"start_received": t("2025-01-02T09:59:59+00:00")},
])
def test_invalid_clock_or_pin_refused(changes):
    a = sample()
    with pytest.raises(ValueError):
        compare_captured_intervals(a, replace(a, **changes), a.end_received + timedelta(days=1))


def test_isolated_cli_repeat_and_digest(tmp_path):
    cmd = [sys.executable, "-I", "-B", str(ROOT / "scripts/audit_reference_endpoint_clock.py")]
    a = subprocess.check_output(cmd, cwd=tmp_path)
    b = subprocess.check_output(cmd, cwd=tmp_path)
    assert a == b
    body = json.loads(a)
    pin = body.pop("body_sha256")
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    assert hashlib.sha256(raw.encode()).hexdigest() == pin
