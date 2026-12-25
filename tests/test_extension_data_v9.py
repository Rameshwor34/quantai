from __future__ import annotations

import json
from dataclasses import replace

import pandas as pd
import pytest

from quantai.data.provider_attestation import (
    PROVIDER_ROUTES,
    CaptureRequest,
    attest_response,
    legacy_cache_witness,
    read_attestation_bundle,
    verify_attestation,
    write_attestation_bundle,
)


def _request():
    return CaptureRequest(provider="yahoo_chart", symbol="MOCK", exchange="NMS", start="2020-01-02", end="2020-01-06",
                          exchange_timezone="America/New_York", captured_at="2020-01-07T01:00:00+00:00",
                          source_scope="synthetic_fixture", authorization_reference="synthetic-test",
                          expected_sessions=("2020-01-02", "2020-01-03", "2020-01-06"))


def _body():
    ts = [int(pd.Timestamp(d, tz="UTC").timestamp()) for d in ("2020-01-02 15:00", "2020-01-03 15:00", "2020-01-06 15:00")]
    return {"chart": {"error": None, "result": [{
        "meta": {"symbol": "MOCK", "exchangeName": "NMS", "exchangeTimezoneName": "America/New_York", "dataGranularity": "1d"},
        "timestamp": ts, "indicators": {"adjclose": [{"adjclose": [10., None, 11.]}],
                                       "quote": [{"volume": [100, 200, 0], "close": [100., 101., 110.]}]}
    }]}}


def _raw(body=None):
    return json.dumps(_body() if body is None else body, sort_keys=True).encode()


def test_m321_explicit_adjusted_field_and_identity_are_mandatory():
    envelope, rows = attest_response(_raw(), _request())
    assert rows["close"].tolist() == [10., 11.]
    assert envelope["expected_session_coverage"] == {"expected": 3, "missing": ["2020-01-03"]}
    body = _body()
    del body["chart"]["result"][0]["indicators"]["adjclose"]
    with pytest.raises(ValueError, match="raw close cannot substitute"):
        attest_response(_raw(body), _request())
    with pytest.raises(ValueError, match="identity mismatch"):
        attest_response(_raw(), replace(_request(), symbol="OTHER"))


def test_m322_timezones_source_timestamps_and_capture_chronology():
    envelope, rows = attest_response(_raw(), _request())
    assert rows.iloc[0].source_timestamp_utc == "2020-01-02T15:00:00+00:00"
    assert rows.iloc[0].exchange_timezone == "America/New_York"
    assert envelope["historical_publication_vintage_verified"] is False
    with pytest.raises(ValueError, match="timezone mismatch"):
        attest_response(_raw(), replace(_request(), exchange_timezone="UTC"))
    with pytest.raises(ValueError, match="capture chronology"):
        attest_response(_raw(), replace(_request(), captured_at="2020-01-05T00:00:00Z"))
    with pytest.raises(ValueError, match="explicit timezone"):
        attest_response(_raw(), replace(_request(), captured_at="2020-01-07T00:00:00"))


def test_m323_byte_hash_replay_and_duplicate_keys():
    raw = _raw()
    envelope, rows = attest_response(raw, _request())
    pd.testing.assert_frame_equal(rows, verify_attestation(raw, envelope))
    with pytest.raises(ValueError, match="attestation mismatch"):
        verify_attestation(raw + b" ", envelope)
    tampered = dict(envelope, n_rows=999)
    with pytest.raises(ValueError, match="attestation mismatch"):
        verify_attestation(raw, tampered)
    with pytest.raises(ValueError, match="duplicate response JSON key"):
        attest_response(b'{"chart": {}, "chart": {}}', _request())


def test_m324_snapshot_identity_is_content_addressed_and_non_overwriting(tmp_path):
    raw = _raw()
    first, _ = attest_response(raw, _request())
    second, _ = attest_response(raw, replace(_request(), captured_at="2020-01-08T00:00:00Z"))
    assert first["request_identity_sha256"] == second["request_identity_sha256"]
    assert first["snapshot_id"] != second["snapshot_id"]
    path = write_attestation_bundle(tmp_path, raw, first)
    assert path == write_attestation_bundle(tmp_path, raw, first)
    assert read_attestation_bundle(path)[0] == first
    (path / "response.json").write_bytes(raw + b" ")
    with pytest.raises(ValueError, match="no replacement"):
        write_attestation_bundle(tmp_path, raw, first)


def test_m325_scope_lineage_cannot_elevate_fixture_or_provider_claim_to_authenticity(tmp_path):
    envelope, rows = attest_response(_raw(), _request())
    assert rows["response_sha256"].eq(envelope["response_sha256"]).all()
    assert rows["snapshot_id"].eq(envelope["snapshot_id"]).all()
    assert rows["source_scope"].eq("synthetic_fixture").all()
    assert not envelope["real_market_evidence"] and not envelope["independent_adjustment_verified"]
    cache = tmp_path / "old.parquet"
    pd.DataFrame({"date": ["2020-01-02"], "close": [10.], "volume": [100]}).to_parquet(cache)
    assert not legacy_cache_witness(cache)["admitted_provider_declaration"]
    local, _ = attest_response(_raw(), replace(_request(), source_scope="authorized_local_response", authorization_reference="local-consent-record"))
    assert not local["provider_authentication_verified"] and not local["real_market_evidence"]


def test_m326_official_route_configuration_never_guarantees_free_full_history():
    assert len(PROVIDER_ROUTES) >= 4
    assert "not_confirmed_free" in PROVIDER_ROUTES["alpha_vantage_daily_adjusted"]["status"]
    assert "no redistribution" in PROVIDER_ROUTES["tiingo_eod"]["scope"].lower()
    assert "not_free_bulk" in PROVIDER_ROUTES["yahoo_chart"]["status"]
    assert "not_full_coverage" in PROVIDER_ROUTES["nasdaq_sharadar_sample"]["status"]
