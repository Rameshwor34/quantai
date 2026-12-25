from __future__ import annotations

import json

import pandas as pd
import pytest

from quantai.data.equity_causal_dataset import (
    audit_separated,
    build_features,
    build_separated,
    build_targets,
    write_separated,
)
from quantai.data.provider_attestation import CaptureRequest, attest_response, write_attestation_bundle

D = list(pd.bdate_range("2020-01-02", "2020-01-10").strftime("%Y-%m-%d"))
SET = {"scope": "synthetic_fixture", "lookback": 2, "horizon": 2, "evaluation_cutoff": "2020-01-10T20:00:00Z"}


def _capture(root, dates, closes, captured, *, event=None, symbol="X"):
    ts = [int(pd.Timestamp(d + " 15:00", tz="UTC").timestamp()) for d in dates]
    item = {"meta": {"symbol": symbol, "exchangeName": "NMS", "exchangeTimezoneName": "America/New_York", "dataGranularity": "1d"},
            "timestamp": ts, "indicators": {"adjclose": [{"adjclose": closes}], "quote": [{"volume": [10] * len(ts)}]}}
    if event:
        e = int(pd.Timestamp(event + " 15:00", tz="UTC").timestamp())
        item["events"] = {"dividends": {str(e): {"date": e}}}
    raw = json.dumps({"chart": {"error": None, "result": [item]}}).encode()
    request = CaptureRequest(provider="yahoo_chart", symbol=symbol, exchange="NMS", exchange_timezone="America/New_York",
                             start=dates[0], end=dates[-1], captured_at=captured, source_scope="synthetic_fixture",
                             authorization_reference="fixture-only", expected_sessions=tuple(dates))
    envelope, _ = attest_response(raw, request)
    return write_attestation_bundle(root / "snapshots", raw, envelope)


def _fixture(root):
    root.mkdir()
    pd.DataFrame({"date": D}).to_csv(root / "calendar.csv", index=False)
    pd.DataFrame({"ticker": ["A"], "start": [D[0]], "end": [D[-1]]}).to_csv(root / "membership.csv", index=False)
    pd.DataFrame({"ticker": ["A"], "provider": "yahoo_chart", "symbol": "X", "exchange": "NMS",
                  "exchange_timezone": "America/New_York", "start": D[0], "end": D[-1],
                  "identity_reference": "fixture-id"}).to_csv(root / "instrument_map.csv", index=False)
    _capture(root, D[:3], [10., 11., 12.], "2020-01-06T16:00:00Z")
    _capture(root, D[:3], [20., 22., 24.], "2020-01-07T16:00:00Z")
    _capture(root, D[2:5], [30., 33., 36.], "2020-01-08T16:00:00Z")
    _capture(root, D[2:5], [40., 44., 48.], "2020-01-09T16:00:00Z")
    # A different earlier decision at same anchor before capture demonstrates no backfill.
    pd.DataFrame([("missing", "A", "2020-01-06T15:30:00Z", D[2], D[2]),
                  ("available", "A", "2020-01-06T17:00:00Z", D[2], D[2])],
                 columns=["decision_id", "ticker", "decision_at", "decision_session", "event_session"]).to_csv(root / "decisions.csv", index=False)


def test_m441_exact_anchor_and_horizon_sessions(tmp_path):
    root = tmp_path / "input"
    _fixture(root)
    data = build_separated(root, **SET)
    target = data["targets"].iloc[1]
    assert target["target_anchor_session"] == D[2]
    assert target["target_end_session"] == D[4]
    assert target["target_horizon_sessions"] == 2
    path = root / "decisions.csv"
    invalid = pd.read_csv(path)
    invalid.loc[0, "event_session"] = D[1]
    invalid.to_csv(path, index=False)
    with pytest.raises(ValueError, match="no stale-anchor"):
        build_features(root, scope="synthetic_fixture", lookback=2)


def test_m442_rolling_feature_uses_only_past_same_capture_and_missing_not_backfilled(tmp_path):
    root = tmp_path / "input"
    _fixture(root)
    features, _ = build_features(root, scope="synthetic_fixture", lookback=2)
    f = features.set_index("decision_id")
    assert f.loc["missing", "feature_status"] == "no_capture_available_by_decision"
    assert pd.isna(f.loc["missing", "rolling_cumulative_return"])
    assert f.loc["available", "rolling_cumulative_return"] == pytest.approx(.2)
    assert f.loc["available", "rolling_mean_return"] == pytest.approx((11 / 10 - 1 + 12 / 11 - 1) / 2)
    assert f.loc["available", "feature_capture_at_utc"] == "2020-01-06T16:00:00+00:00"
    assert all(not c.startswith("target_") for c in f.columns)


def test_m443_target_uses_separate_evaluation_vintage_and_mutation_no_feature_leak(tmp_path):
    root = tmp_path / "input"
    _fixture(root)
    before = build_separated(root, **SET)
    t = before["targets"].iloc[1]
    assert t["target_provider_claim_return"] == pytest.approx(.2)
    assert t["target_anchor_close_from_evaluation_vintage"] == 40
    assert t["target_end_close_from_evaluation_vintage"] == 48
    _capture(root, D[2:5], [50., 60., 75.], "2020-01-10T17:00:00Z")
    changed = build_separated(root, **SET)
    pd.testing.assert_frame_equal(before["features"], changed["features"])
    assert changed["targets"].iloc[1]["target_provider_claim_return"] == pytest.approx(.5)
    _capture(root, D[2:5], [100., 200., 300.], "2020-01-13T17:00:00Z")
    late = build_separated(root, **SET)
    pd.testing.assert_frame_equal(changed["features"], late["features"])
    pd.testing.assert_frame_equal(changed["targets"], late["targets"])


def test_m443_future_payload_not_parsed_by_feature_builder(tmp_path):
    root = tmp_path / "input"
    _fixture(root)
    first, _ = build_features(root, scope="synthetic_fixture", lookback=2)
    late = _capture(root, D[2:5], [90., 100., 110.], "2020-01-09T17:00:00Z")
    # Intentionally corrupt a future-only payload; it may be hashed but not parsed by features.
    (late / "response.json").write_bytes(b"not a JSON response")
    second, metadata = build_features(root, scope="synthetic_fixture", lookback=2)
    pd.testing.assert_frame_equal(first, second)
    assert metadata["future_capture_payloads_parsed_by_feature_builder"] is False
    with pytest.raises(ValueError):
        build_targets(root, scope="synthetic_fixture", horizon=2, evaluation_cutoff=SET["evaluation_cutoff"])


def test_m444_event_gap_member_spell_and_identity_boundaries(tmp_path):
    root = tmp_path / "input"
    _fixture(root)
    _capture(root, D[:3], [10., 11., 12.], "2020-01-06T16:30:00Z", event=D[1])
    feature, _ = build_features(root, scope="synthetic_fixture", lookback=2)
    assert feature.iloc[1]["feature_status"] == "provider_declared_corporate_event"
    assert pd.isna(feature.iloc[1]["rolling_mean_return"])
    _capture(root, D[2:5], [40., None, 48.], "2020-01-10T16:00:00Z")
    targets, _ = build_targets(root, scope="synthetic_fixture", horizon=2, evaluation_cutoff=SET["evaluation_cutoff"])
    assert targets.iloc[1]["target_status"] == "missing_expected_session_bar"
    assert pd.isna(targets.iloc[1]["target_provider_claim_return"])
    pd.DataFrame({"ticker": ["A", "A"], "start": [D[0], D[2]], "end": [D[1], D[-1]]}).to_csv(root / "membership.csv", index=False)
    feature, _ = build_features(root, scope="synthetic_fixture", lookback=2)
    assert feature.iloc[1]["feature_status"] == "membership_spell_boundary"


def test_m445_independent_manifest_replay_and_separate_outputs(tmp_path):
    root, out = tmp_path / "input", tmp_path / "output"
    _fixture(root)
    meta = write_separated(root, out, **SET)
    verified = audit_separated(root, out)
    assert verified["status"] == "local_causal_separation_replayed"
    assert verified["metadata_sha256"] == meta["metadata_sha256"]
    assert verified["features"]["available_features"] == 1
    assert verified["targets"]["available_targets"] == 2
    assert not verified["feature_target_joint_materialized"]
    assert not verified["real_market_evidence_admitted"]
    assert "target_provider_claim_return" not in pd.read_parquet(out / "features.parquet").columns
    with (out / "targets.parquet").open("ab") as fh:
        fh.write(b"tamper")
    with pytest.raises(ValueError, match="manifest gate"):
        audit_separated(root, out)


def test_m446_legacy_cache_rejected_and_early_evaluation_cutoff(tmp_path):
    root = tmp_path / "legacy"
    root.mkdir()
    pd.DataFrame({"close": [10.]}).to_parquet(root / "old.parquet")
    with pytest.raises(ValueError, match="legacy caches not admissible"):
        build_features(root, scope="authorized_local_response", lookback=2)
    fixture = tmp_path / "fixture"
    _fixture(fixture)
    targets, _ = build_targets(fixture, scope="synthetic_fixture", horizon=2, evaluation_cutoff="2020-01-07T17:00:00Z")
    assert targets["target_status"].eq("evaluation_cutoff_precedes_target_session").all()
