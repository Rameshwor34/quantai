from __future__ import annotations

import json

import pandas as pd
import pytest

from quantai.data.attested_equity_panel import audit_panel, construct_panel, write_panel
from quantai.data.provider_attestation import CaptureRequest, attest_response, write_attestation_bundle

DATES = list(pd.bdate_range("2020-01-02", "2020-01-10").strftime("%Y-%m-%d"))
SETTINGS = {"start": DATES[0], "end": DATES[-1], "cutoff": "2020-01-12T00:00:00Z", "scope": "synthetic_fixture"}


def _snapshot(root, symbol, dates, closes, captured, *, scope="synthetic_fixture", event=None, sessions=None):
    timestamps = [int(pd.Timestamp(d + " 15:00", tz="UTC").timestamp()) for d in dates]
    obj = {"meta": {"symbol": symbol, "exchangeName": "NMS", "exchangeTimezoneName": "America/New_York", "dataGranularity": "1d"},
           "timestamp": timestamps, "indicators": {"adjclose": [{"adjclose": closes}],
                                                  "quote": [{"volume": [1] * len(dates)}]}}
    if event:
        ts = int(pd.Timestamp(event + " 15:00", tz="UTC").timestamp())
        obj["events"] = {"splits": {str(ts): {"date": ts}}}
    raw = json.dumps({"chart": {"error": None, "result": [obj]}}).encode()
    req = CaptureRequest(provider="yahoo_chart", symbol=symbol, exchange="NMS", start=dates[0], end=dates[-1],
                         exchange_timezone="America/New_York", captured_at=captured,
                         source_scope=scope, authorization_reference="fixture-only",
                         expected_sessions=tuple(sessions if sessions is not None else dates))
    env, _ = attest_response(raw, req)
    return write_attestation_bundle(root / "snapshots", raw, env)


def _fixture(root):
    root.mkdir()
    pd.DataFrame({"date": DATES}).to_csv(root / "calendar.csv", index=False)
    pd.DataFrame({"ticker": ["A", "B"], "start": [DATES[0], DATES[0]], "end": [DATES[-1], DATES[-1]]}).to_csv(
        root / "membership.csv", index=False)
    pd.DataFrame({"ticker": ["A", "A"], "provider": "yahoo_chart", "symbol": ["X", "Y"], "exchange": "NMS",
                  "exchange_timezone": "America/New_York", "start": [DATES[0], DATES[4]], "end": [DATES[3], DATES[-1]],
                  "identity_reference": ["fixture-map-1", "fixture-map-2"]}).to_csv(root / "instrument_map.csv", index=False)
    _snapshot(root, "X", DATES[:4], [10., 11., None, 12.], "2020-01-09T00:00:00Z", event=DATES[1])
    _snapshot(root, "X", DATES[:4], [20., 22., None, 24.], "2020-01-10T00:00:00Z", event=DATES[1])
    _snapshot(root, "X", DATES[:4], [999., 999., 999., 999.], "2020-01-13T00:00:00Z")
    _snapshot(root, "Y", DATES[4:], [30., 33., 36.], "2020-01-11T00:00:00Z")


def test_m361_exact_attested_inputs_membership_and_identity(tmp_path):
    root = tmp_path / "input"
    _fixture(root)
    result = construct_panel(root, **SETTINGS)
    assert result["panel"]["ticker"].unique().tolist() == ["A"]
    assert set(result["lineage"]["symbol"]) == {"X", "Y"}
    assert set(result["lineage"]["identity_reference"]) == {"fixture-map-1", "fixture-map-2"}
    bad = pd.read_csv(root / "instrument_map.csv")
    bad["exchange"] = "OTHER"
    bad.to_csv(root / "instrument_map.csv", index=False)
    with pytest.raises(ValueError, match="no unique explicit identity"):
        construct_panel(root, **SETTINGS)


def test_m362_cutoff_selects_latest_available_without_future_revision(tmp_path):
    root = tmp_path / "input"
    _fixture(root)
    result = construct_panel(root, **SETTINGS)
    assert result["panel"]["close"].tolist() == [20., 22., 24., 30., 33., 36.]
    assert result["metadata"]["vintage_counts"] == {"snapshot_candidates": 4, "future_captures_excluded": 1, "older_vintages_excluded": 1}
    prior = construct_panel(root, **{**SETTINGS, "cutoff": "2020-01-09T12:00:00Z"})
    assert prior["panel"]["close"].tolist() == [10., 11., 12.]


def test_m363_scope_isolation_never_promotes_synthetic_or_local_claim(tmp_path):
    root = tmp_path / "input"
    _fixture(root)
    metadata = construct_panel(root, **SETTINGS)["metadata"]
    assert not metadata["real_market_evidence_admitted"]
    assert not metadata["historical_publication_vintage_verified"]
    with pytest.raises(ValueError, match="mixed synthetic"):
        construct_panel(root, **{**SETTINGS, "scope": "authorized_local_response"})


def test_m364_missing_calendar_event_and_identity_seams_not_return_bridged(tmp_path):
    root = tmp_path / "input"
    _fixture(root)
    result = construct_panel(root, **SETTINGS)
    lineage = result["lineage"]
    assert lineage["return_status"].tolist() == [
        "first_observation_or_missing_prior", "unverified_provider_declared_corporate_event",
        "missing_expected_session", "instrument_identity_boundary",
        "provider_claim_only_no_event_declared", "provider_claim_only_no_event_declared",
    ]
    assert lineage["provider_claim_return"].notna().sum() == 2
    assert result["metadata"]["expected_member_sessions"] == 14
    assert result["metadata"]["missing_member_sessions"] == 8
    assert result["missing"]["ticker"].value_counts().to_dict() == {"B": 7, "A": 1}


def test_m365_manifest_and_independent_source_replay(tmp_path):
    root, output = tmp_path / "input", tmp_path / "output"
    _fixture(root)
    meta = write_panel(root, output, **SETTINGS)
    audit = audit_panel(root, output)
    assert audit["status"] == "local_integrity_replay_passed"
    assert audit["metadata_sha256"] == meta["metadata_sha256"]
    with pytest.raises(ValueError, match="new and separate"):
        write_panel(root, output, **SETTINGS)
    p = output / "panel.parquet"
    with p.open("ab") as fh:
        fh.write(b"tamper")
    with pytest.raises(ValueError, match="manifest failed"):
        audit_panel(root, output)


def test_m366_legacy_cache_negative_and_calendar_mismatch(tmp_path):
    root = tmp_path / "legacy"
    root.mkdir()
    pd.DataFrame({"date": DATES[:1], "close": [1.], "volume": [1.]}).to_parquet(root / "legacy.parquet")
    with pytest.raises(ValueError, match="legacy caches not admissible"):
        construct_panel(root, **SETTINGS)
    fixture = tmp_path / "fixture"
    _fixture(fixture)
    pd.DataFrame({"date": [d for d in DATES if d != DATES[2]]}).to_csv(fixture / "calendar.csv", index=False)
    with pytest.raises(ValueError, match="expected-session list"):
        construct_panel(fixture, **SETTINGS)


def test_m362_equal_timestamp_distinct_vintages_are_rejected(tmp_path):
    root = tmp_path / "input"
    _fixture(root)
    _snapshot(root, "X", DATES[:4], [90., 90., 90., 90.], "2020-01-10T00:00:00Z")
    with pytest.raises(ValueError, match="ambiguous distinct captures"):
        construct_panel(root, **SETTINGS)

def test_m364_distinct_member_spells_and_snapshot_boundaries(tmp_path):
    root = tmp_path / "input"
    root.mkdir()
    pd.DataFrame({"date": DATES}).to_csv(root / "calendar.csv", index=False)
    pd.DataFrame({"ticker": ["A", "A"], "start": [DATES[0], DATES[2]], "end": [DATES[0], DATES[-1]]}).to_csv(
        root / "membership.csv", index=False)
    pd.DataFrame({"ticker": ["A"], "provider": "yahoo_chart", "symbol": "X", "exchange": "NMS",
                  "exchange_timezone": "America/New_York", "start": DATES[0], "end": DATES[-1],
                  "identity_reference": "fixture"}).to_csv(root / "instrument_map.csv", index=False)
    _snapshot(root, "X", DATES[:4], [10., 11., 12., 13.], "2020-01-09T00:00:00Z")
    _snapshot(root, "X", DATES[4:], [14., 15., 16.], "2020-01-11T00:00:00Z")
    result = construct_panel(root, **SETTINGS)
    assert result["metadata"]["outside_membership_bars_excluded"] == 1
    status = result["lineage"]["return_status"].tolist()
    assert "membership_spell_boundary" in status
    assert "capture_snapshot_boundary" in status
    assert result["lineage"]["provider_claim_return"].notna().sum() == 3
