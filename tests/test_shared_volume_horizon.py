"""Known generated exact session volumes; no real market or orders."""
from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime, timedelta
from fractions import Fraction

import pytest

from quantai.data.private_market_ohlcv import HEADER
from quantai.portfolio.shared_volume_horizon import SCHEMA, review

FIRST = date(2026, 1, 5)
LAST = date(2026, 2, 2)
CAPTURE = "2026-02-02T18:00:00Z"
CUT = "2026-02-03T12:00:00Z"


def pin(blob):
    return hashlib.sha256(blob).hexdigest()


def stamp(day, hour):
    return datetime(day.year, day.month, day.day, hour, tzinfo=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def fixtures():
    # 21 weekdays in 29 contiguous calendar labels, two 1h bars per session.
    day = FIRST
    labels, rows = [], []
    n = 0
    while day <= LAST:
        opened = day.weekday() < 5
        labels.append({"session_id": day.isoformat(), "session_date": day.isoformat(),
                       "status": "open" if opened else "caller_declared_nontrading_day",
                       "open_utc": stamp(day, 14) if opened else None,
                       "close_utc": stamp(day, 16) if opened else None})
        if opened:
            for hour in (14, 15):
                # A daily total 800 then 1000 for all 20 remaining sessions;
                # B daily total 400 for all 21. Close deliberately constant.
                for symbol, volume in (("ALPHA", 400 if n == 0 else 500), ("BETA", 200)):
                    rows.append([symbol, stamp(day, hour), stamp(day, hour+1),
                                 stamp(day, hour+1), "10", "10", "10", "10", str(volume)])
            n += 1
        day += timedelta(days=1)
    assert n == 21
    ledger = {"schema": "quantai-private-session-ledger-v1",
              "source_authorization": "user_owned_or_authorized",
              "calendar_authorization": "user_owned_or_authorized_declared_not_official",
              "timezone": "UTC", "session_label_basis": "caller_declared_local_date_not_verified",
              "availability_basis": "user_declared_row_availability_not_authenticated",
              "source_captured_at_utc": CAPTURE, "calendar_captured_at_utc": CAPTURE,
              "calendars": [{"calendar_id": "SYN_EQ", "timezone_label": "UTC",
                             "first_session_date": FIRST.isoformat(), "last_session_date": LAST.isoformat(),
                             "sessions": labels}],
              "instruments": [{"instrument": name, "calendar_id": "SYN_EQ", "interval": "1h",
                               "price_currency": "USD", "volume_unit": "shares",
                               "price_basis": "raw_unadjusted"} for name in ("ALPHA", "BETA")]}
    plan = {"schema": SCHEMA, "scope": "generated_only",
            "share_basis": "caller_declared_same_native_share_basis_unverified",
            "as_of_utc": CUT, "positions_observed_at_utc": "2026-02-03T10:00:00Z",
            "window_first_label": FIRST.isoformat(), "window_last_label": LAST.isoformat(),
            "positions": [{"position_id": "p1", "instrument": "ALPHA", "direction": "long", "shares": 100},
                          {"position_id": "p2", "instrument": "ALPHA", "direction": "short", "shares": 140},
                          {"position_id": "p3", "instrument": "BETA", "direction": "long", "shares": 30}]}
    return rows, ledger, plan


def encode(rows, ledger, plan):
    return ((HEADER+"\n"+"\n".join(",".join(row) for row in rows)+"\n").encode(),
            json.dumps(ledger, sort_keys=True).encode(), json.dumps(plan, sort_keys=True).encode())


def run(rows=None, ledger=None, plan=None):
    default_rows, default_ledger, default_plan = fixtures()
    source, ledger_blob, plan_blob = encode(
        default_rows if rows is None else rows, default_ledger if ledger is None else ledger,
        default_plan if plan is None else plan,
    )
    return review(source, ledger_blob, plan_blob, expected_source_sha256=pin(source),
                  expected_ledger_sha256=pin(ledger_blob), expected_plan_sha256=pin(plan_blob))


def test_exact_shared_pool_cash_free_proxy_and_stress():
    body = run()
    a, b = body["instruments"]
    assert a["complete_prior_sessions"] == b["complete_prior_sessions"] == 21
    assert a["gross_shares"] == 240 and a["long_shares"] == 100 and a["short_shares"] == 140
    assert Fraction(a["mean_reported_shares"]) == Fraction(20800, 21)
    assert a["min_reported_shares"] == "800"
    assert [s["capacity_whole_shares_per_volume_day"] for s in a["scenarios"]] == [49, 40, 20, 10]
    assert [s["shared_gross_volume_days"] for s in a["scenarios"]] == [5, 6, 12, 24]
    assert [s["naive_ignoring_shared_capacity_max_days"] for s in a["scenarios"]] == [3, 4, 7, 14]
    assert [s["shared_gross_volume_days"] for s in b["scenarios"]] == [2, 2, 3, 6]
    assert [s["independent_instrument_parallel_volume_days"] for s in body["conditional_parallel"]] == [5, 6, 12, 24]
    assert not body["actual_liquidation_or_execution_supported"] and not body["actual_as_issued_verified"]
    assert body == run()
    raw = dict(body)
    digest = raw.pop("body_sha256")
    assert hashlib.sha256(json.dumps(raw, sort_keys=True, separators=(",", ":")).encode()).hexdigest() == digest


def test_same_instrument_partition_does_not_change_shared_horizon():
    _, _, plan = fixtures()
    plan["positions"] = [{"position_id": "combined", "instrument": "ALPHA", "direction": "long", "shares": 240},
                         plan["positions"][-1]]
    a = run(plan=plan)["instruments"][0]
    assert [s["shared_gross_volume_days"] for s in a["scenarios"]] == [5, 6, 12, 24]
    assert [s["naive_ignoring_shared_capacity_max_days"] for s in a["scenarios"]] == [5, 6, 12, 24]


def test_missing_single_bar_withholds_not_replacing_with_other_day():
    rows, ledger, plan = fixtures()
    del rows[0]
    body = run(rows, ledger, plan)
    a, b = body["instruments"]
    assert a["complete_prior_sessions"] == 20 and a["status"] == "withheld"
    assert "missing_or_late_session_volume" in a["reasons"]
    assert a["scenarios"] == [] and b["status"] == "conditional_volume_proxy_only"
    assert all(s["independent_instrument_parallel_volume_days"] is None for s in body["conditional_parallel"])


def test_reported_zero_is_known_but_conservative_scenario_has_no_positive_capacity():
    rows, ledger, plan = fixtures()
    rows[0][-1] = rows[2][-1] = "0"
    a = run(rows, ledger, plan)["instruments"][0]
    assert a["complete_prior_sessions"] == 21 and a["zero_volume_sessions"] == 1
    assert a["min_reported_shares"] == "0"
    assert a["scenarios"][0]["shared_gross_volume_days"] is not None
    for scenario in a["scenarios"][1:]:
        assert scenario["status"] == "no_positive_capacity_under_scenario"
        assert scenario["shared_gross_volume_days"] is None


def test_fractional_shares_disqualify_instead_of_rounding():
    rows, ledger, plan = fixtures()
    rows[0][-1] = "400.1"
    a = run(rows, ledger, plan)["instruments"][0]
    assert a["status"] == "withheld" and "fractional_reported_shares" in a["reasons"]


@pytest.mark.parametrize("basis,unit", [("split_adjusted_capture_vintage", "shares"),
                                       ("raw_unadjusted", "contracts")])
def test_incompatible_basis_or_unit_withheld(basis, unit):
    _, ledger, _ = fixtures()
    ledger["instruments"][0].update(price_basis=basis, volume_unit=unit)
    a = run(ledger=ledger)["instruments"][0]
    assert a["status"] == "withheld" and "unsupported_native_share_basis" in a["reasons"]


def test_window_ends_early_no_substitution():
    _, _, plan = fixtures()
    plan["window_last_label"] = "2026-01-30"
    a = run(plan=plan)["instruments"][0]
    assert a["declared_open_sessions"] == 20 and a["status"] == "withheld"


def test_stale_window_does_not_produce_current_horizon():
    _, _, plan = fixtures()
    plan.update(as_of_utc="2026-02-10T12:00:00Z", positions_observed_at_utc="2026-02-10T11:00:00Z")
    a = run(plan=plan)["instruments"][0]
    assert a["status"] == "withheld" and "window_not_strictly_prior_or_stale" in a["reasons"]


def test_capture_at_cutoff_not_prior():
    _, ledger, _ = fixtures()
    ledger["source_captured_at_utc"] = CUT
    with pytest.raises(ValueError, match="strictly prior"):
        run(ledger=ledger)


@pytest.mark.parametrize("mutation", ["duplicate", "fraction", "boolean", "unknown", "future", "old", "basis"])
def test_invalid_position_and_plan_rejected(mutation):
    _, _, plan = fixtures()
    if mutation == "duplicate":
        plan["positions"][1]["position_id"] = plan["positions"][0]["position_id"]
    if mutation == "fraction":
        plan["positions"][0]["shares"] = 1.5
    if mutation == "boolean":
        plan["positions"][0]["shares"] = True
    if mutation == "unknown":
        plan["positions"][0]["instrument"] = "UNKNOWN"
    if mutation == "future":
        plan["positions_observed_at_utc"] = CUT
    if mutation == "old":
        plan["positions_observed_at_utc"] = "2026-01-01T00:00:00Z"
    if mutation == "basis":
        plan["share_basis"] = "unknown"
    with pytest.raises(ValueError):
        run(plan=plan)


def test_different_calendars_do_not_claim_parallel_completion():
    _, ledger, _ = fixtures()
    import copy
    other = copy.deepcopy(ledger["calendars"][0])
    other["calendar_id"] = "OTHER"
    ledger["calendars"].append(other)
    ledger["instruments"][1]["calendar_id"] = "OTHER"
    body = run(ledger=ledger)
    assert not body["same_declared_calendar"]
    assert all(s["independent_instrument_parallel_volume_days"] is None for s in body["conditional_parallel"])


def test_independent_plan_pin_check():
    source, ledger, plan = encode(*fixtures())
    with pytest.raises(ValueError, match="digest mismatch"):
        review(source, ledger, plan, expected_source_sha256=pin(source),
               expected_ledger_sha256=pin(ledger), expected_plan_sha256="a"*64)


def test_cli_aggregate_default_private_receipt_exact_verification_and_no_overwrite(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "scripts/audit_shared_volume_horizon.py"
    command = [sys.executable, "-I", "-B", str(script)]
    for role, blob in zip(("source", "ledger", "plan"), encode(*fixtures()), strict=True):
        path = tmp_path / f"{role}.txt"
        path.write_bytes(blob)
        command.extend([f"--{role}", str(path), f"--expected-{role}-sha256", pin(blob)])
    default = subprocess.run(command, capture_output=True, check=True, text=True)
    summary = json.loads(default.stdout)
    assert summary["supported_groups"] == 2 and not summary["actual_execution_supported"]
    assert "ALPHA" not in default.stdout and "shares" not in default.stdout
    receipt = tmp_path / "private-receipt.json"
    write = subprocess.run([*command, "--write-private-receipt", str(receipt)],
                           capture_output=True, check=True, text=True)
    assert json.loads(write.stdout)["receipt_sha256"] == summary["receipt_sha256"] == pin(receipt.read_bytes())
    assert json.loads(receipt.read_bytes()) == run()
    verify_command = [*command, "--verify-private-receipt", str(receipt),
                      "--expected-receipt-sha256", summary["receipt_sha256"]]
    assert json.loads(subprocess.run(verify_command, capture_output=True, check=True).stdout)["verified"]
    overwrite = subprocess.run([*command, "--write-private-receipt", str(receipt)], capture_output=True)
    assert overwrite.returncode == 2 and pin(receipt.read_bytes()) == summary["receipt_sha256"]
    receipt.write_bytes(receipt.read_bytes() + b" ")
    assert subprocess.run(verify_command, capture_output=True).returncode == 2
