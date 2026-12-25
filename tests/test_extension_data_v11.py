from __future__ import annotations

import json

import pandas as pd
import pytest

from quantai.data.equity_asof_replay import audit_replay, replay_asof, write_replay
from quantai.data.provider_attestation import CaptureRequest, attest_response, write_attestation_bundle

D = list(pd.bdate_range("2020-01-02", "2020-01-10").strftime("%Y-%m-%d"))


def _capture(root, dates, closes, captured, *, event=None, scope="synthetic_fixture"):
    timestamps = [int(pd.Timestamp(d + " 15:00", tz="UTC").timestamp()) for d in dates]
    result = {"meta": {"symbol": "X", "exchangeName": "NMS", "exchangeTimezoneName": "America/New_York", "dataGranularity": "1d"},
              "timestamp": timestamps, "indicators": {"adjclose": [{"adjclose": closes}],
                                                     "quote": [{"volume": [10] * len(dates)}]}}
    if event:
        ts = int(pd.Timestamp(event + " 15:00", tz="UTC").timestamp())
        result["events"] = {"splits": {str(ts): {"date": ts}}}
    raw = json.dumps({"chart": {"error": None, "result": [result]}}).encode()
    request = CaptureRequest(provider="yahoo_chart", symbol="X", exchange="NMS", exchange_timezone="America/New_York",
                             start=dates[0], end=dates[-1], captured_at=captured, source_scope=scope,
                             authorization_reference="fixture-only", expected_sessions=tuple(dates))
    env, _ = attest_response(raw, request)
    return write_attestation_bundle(root / "snapshots", raw, env)


def _fixture(root):
    root.mkdir()
    pd.DataFrame({"date": D}).to_csv(root / "calendar.csv", index=False)
    pd.DataFrame({"ticker": ["A"], "start": [D[0]], "end": [D[-1]]}).to_csv(root / "membership.csv", index=False)
    pd.DataFrame({"ticker": ["A"], "provider": "yahoo_chart", "symbol": "X", "exchange": "NMS",
                  "exchange_timezone": "America/New_York", "start": D[0], "end": D[-1],
                  "identity_reference": "fixture-id"}).to_csv(root / "instrument_map.csv", index=False)
    _capture(root, D[:3], [10., 11., 12.], "2020-01-06T16:00:00Z")
    _capture(root, D[:3], [20., 22., None], "2020-01-07T16:00:00Z")
    _capture(root, D[:3], [30., 33., 36.], "2020-01-08T16:00:00Z")
    # Ask for Jan 3 and Jan 6 event values at different decision clocks.
    pd.DataFrame([
        ("unavailable", "A", "2020-01-06T15:30:00Z", D[2], D[1]),
        ("first", "A", "2020-01-06T17:00:00Z", D[2], D[1]),
        ("rev", "A", "2020-01-07T17:00:00Z", D[3], D[1]),
        ("missing", "A", "2020-01-07T17:00:00Z", D[3], D[2]),
        ("later", "A", "2020-01-08T17:00:00Z", D[4], D[2]),
    ], columns=["decision_id", "ticker", "decision_at", "decision_session", "event_session"]).to_csv(root / "decisions.csv", index=False)


def test_m401_decision_specific_capture_cutoff_and_event_timestamp(tmp_path):
    root = tmp_path / "input"
    _fixture(root)
    result = replay_asof(root, scope="synthetic_fixture")
    rows = result["decisions"].set_index("decision_id")
    assert rows.loc["unavailable", "status"] == "no_capture_available_by_decision"
    assert rows.loc["first", "close"] == 11.
    assert rows.loc["rev", "close"] == 22.
    assert rows.loc["first", "source_timestamp_utc"] == "2020-01-03T15:00:00+00:00"
    assert rows.loc["first", "captured_at_utc"] == "2020-01-06T16:00:00+00:00"
    assert rows.loc["first", "decision_at_utc"] == "2020-01-06T17:00:00+00:00"


def test_m402_future_vintage_mutation_does_not_change_earlier_economic_observations(tmp_path):
    root = tmp_path / "input"
    _fixture(root)
    first = replay_asof(root, scope="synthetic_fixture")["decisions"]
    _capture(root, D[:3], [999., 999., 999.], "2020-01-10T17:00:00Z")
    later = replay_asof(root, scope="synthetic_fixture")["decisions"]
    stable = ["decision_id", "status", "snapshot_id", "close", "provider_claim_return", "revision_delta"]
    pd.testing.assert_frame_equal(first[stable], later[stable])
    assert (later["future_captures_excluded"] == first["future_captures_excluded"] + 1).all()


def test_m403_event_session_and_decision_clock_admission(tmp_path):
    root = tmp_path / "input"
    _fixture(root)
    path = root / "decisions.csv"
    decision = pd.read_csv(path).iloc[:1].copy()
    decision["event_session"] = D[-1]
    decision.to_csv(path, index=False)
    with pytest.raises(ValueError, match="cannot follow"):
        replay_asof(root, scope="synthetic_fixture")
    decision["event_session"] = D[0]
    decision["decision_at"] = "2020-01-05T17:00:00Z"
    decision.to_csv(path, index=False)
    with pytest.raises(ValueError, match="exchange-local decision session"):
        replay_asof(root, scope="synthetic_fixture")


def test_m404_latest_missing_never_falls_back_and_tied_capture_fails_closed(tmp_path):
    root = tmp_path / "input"
    _fixture(root)
    rows = replay_asof(root, scope="synthetic_fixture")["decisions"].set_index("decision_id")
    assert rows.loc["missing", "status"] == "latest_capture_missing_event_bar"
    assert pd.isna(rows.loc["missing", "close"])
    _capture(root, D[:3], [200., 220., 240.], "2020-01-07T16:00:00Z")
    rows = replay_asof(root, scope="synthetic_fixture")["decisions"].set_index("decision_id")
    assert rows.loc["rev", "status"] == "ambiguous_latest_capture_timestamp"
    assert rows.loc["first", "close"] == 11.


def test_m405_aggregate_revision_coverage_and_no_unsafe_bridging(tmp_path):
    root = tmp_path / "input"
    _fixture(root)
    result = replay_asof(root, scope="synthetic_fixture")
    meta = result["metadata"]
    assert meta["decision_count"] == 5 and meta["available_claims"] == 3
    assert meta["missing_or_blocked_claims"] == 2
    assert meta["prior_vintage_comparisons"] == 1
    assert meta["nonzero_revision_comparisons"] == 1 and meta["max_absolute_close_revision"] == 11
    assert meta["provider_claim_return_count"] == 3
    assert not meta["historical_publication_vintage_verified"]
    # Same membership spell required for historical event and current decision.
    pd.DataFrame({"ticker": ["A", "A"], "start": [D[0], D[3]], "end": [D[2], D[-1]]}).to_csv(root / "membership.csv", index=False)
    rows = replay_asof(root, scope="synthetic_fixture")["decisions"].set_index("decision_id")
    assert rows.loc["rev", "status"] == "not_in_same_membership_spell"
    assert rows.loc["first", "status"] == "available_provider_claim"


def test_m406_independent_offline_manifest_replay_and_legacy_rejection(tmp_path):
    root, out = tmp_path / "input", tmp_path / "output"
    _fixture(root)
    built = write_replay(root, out, scope="synthetic_fixture")
    audited = audit_replay(root, out)
    assert audited["status"] == "local_asof_replay_verified"
    assert audited["metadata_sha256"] == built["metadata_sha256"]
    assert not audited["real_market_evidence_admitted"]
    path = out / "decisions.parquet"
    with path.open("ab") as fh:
        fh.write(b"tamper")
    with pytest.raises(ValueError, match="manifest gate"):
        audit_replay(root, out)
    old = tmp_path / "legacy"
    old.mkdir()
    pd.DataFrame({"close": [10.]}).to_parquet(old / "old.parquet")
    with pytest.raises(ValueError, match="legacy caches not admissible"):
        replay_asof(old, scope="authorized_local_response")


def test_m405_provider_declared_event_and_missing_prior_return_never_filled(tmp_path):
    root = tmp_path / "input"
    _fixture(root)
    # Fourth capture of same request is available only for the later decision.
    _capture(root, D[:3], [30., None, 36.], "2020-01-08T16:30:00Z", event=D[2])
    rows = replay_asof(root, scope="synthetic_fixture")["decisions"].set_index("decision_id")
    assert rows.loc["later", "return_status"] == "missing_prior_expected_session"
    assert pd.isna(rows.loc["later", "provider_claim_return"])
    _capture(root, D[:3], [30., 33., 36.], "2020-01-08T16:45:00Z", event=D[2])
    rows = replay_asof(root, scope="synthetic_fixture")["decisions"].set_index("decision_id")
    assert rows.loc["later", "return_status"] == "unverified_provider_declared_event"
    assert pd.isna(rows.loc["later", "provider_claim_return"])
