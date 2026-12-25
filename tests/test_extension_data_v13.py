from __future__ import annotations

import json

import pandas as pd
import pytest

from quantai.data.equity_causal_dataset import write_separated
from quantai.data.equity_supervised_admission import (
    FEATURES,
    audit_admission,
    build_admission,
    write_admission,
)
from quantai.data.provider_attestation import CaptureRequest, attest_response, write_attestation_bundle

DATES = list(pd.bdate_range("2020-01-02", periods=16).strftime("%Y-%m-%d"))


def _time(i, hour):
    return f"{DATES[i]}T{hour}:00:00Z"


def _capture(root, i, *, late_override=None):
    prices = [float(10 + j) for j in range(i + 1)]
    if i == 5:
        prices[5] = None
    if i >= 8:
        prices[4] = 20. if late_override is None else late_override
    source = [int(pd.Timestamp(d + " 15:00", tz="UTC").timestamp()) for d in DATES[:i + 1]]
    body = {"chart": {"error": None, "result": [{
        "meta": {"symbol": "X", "exchangeName": "NMS", "exchangeTimezoneName": "America/New_York", "dataGranularity": "1d"},
        "timestamp": source, "indicators": {"adjclose": [{"adjclose": prices}], "quote": [{"volume": [10] * len(prices)}]}
    }]}}
    request = CaptureRequest(provider="yahoo_chart", symbol="X", exchange="NMS", exchange_timezone="America/New_York",
                             start=DATES[0], end=DATES[-1], captured_at=_time(i, "16"),
                             source_scope="synthetic_fixture", authorization_reference="fixture-only", expected_sessions=tuple(DATES))
    raw = json.dumps(body).encode()
    envelope, _ = attest_response(raw, request)
    write_attestation_bundle(root / "snapshots", raw, envelope)


def _fixture(tmp_path):
    root, causal, folds = tmp_path / "input", tmp_path / "causal", tmp_path / "folds.csv"
    root.mkdir()
    pd.DataFrame({"date": DATES}).to_csv(root / "calendar.csv", index=False)
    pd.DataFrame({"ticker": ["A"], "start": [DATES[0]], "end": [DATES[-1]]}).to_csv(root / "membership.csv", index=False)
    pd.DataFrame({"ticker": ["A"], "provider": "yahoo_chart", "symbol": "X", "exchange": "NMS",
                  "exchange_timezone": "America/New_York", "start": DATES[0], "end": DATES[-1],
                  "identity_reference": "fixture-map"}).to_csv(root / "instrument_map.csv", index=False)
    for i in range(2, 15):
        _capture(root, i)
    rows = [(f"d{i}", "A", _time(i, "17"), DATES[i], DATES[i]) for i in range(2, 13)]
    rows.append(("d6early", "A", f"{DATES[6]}T15:30:00Z", DATES[6], DATES[6]))
    pd.DataFrame(rows, columns=["decision_id", "ticker", "decision_at", "decision_session", "event_session"]).to_csv(root / "decisions.csv", index=False)
    pd.DataFrame([
        ("F1", DATES[2], DATES[5], DATES[6], DATES[7], _time(6, "14"), _time(9, "20"), 1),
        ("F2", DATES[2], DATES[10], DATES[11], DATES[12], _time(11, "14"), _time(14, "20"), 1),
    ], columns=["fold_id", "train_start", "train_end", "test_start", "test_end", "fit_at",
                "test_evaluation_cutoff", "embargo_sessions"]).to_csv(folds, index=False)
    write_separated(root, causal, scope="synthetic_fixture", lookback=2, horizon=2, evaluation_cutoff=_time(15, "20"))
    return root, causal, folds


def test_m481_independent_joint_identity_and_feature_allowlist(tmp_path):
    root, causal, folds = _fixture(tmp_path)
    result = build_admission(root, causal, folds)
    assert result["features"].columns.tolist() == ["fold_id", "role", "decision_id", *FEATURES]
    assert result["labels"].columns.tolist() == ["fold_id", "role", "decision_id", "provider_claim_target"]
    pd.testing.assert_frame_equal(result["features"].iloc[:, :3], result["labels"].iloc[:, :3])
    assert not result["metadata"]["model_training_performed"]


def test_m482_same_cohort_earliest_decision_even_if_missing_feature(tmp_path):
    root, causal, folds = _fixture(tmp_path)
    ledger = build_admission(root, causal, folds)["ledger"].set_index(["fold_id", "decision_id"])
    assert ledger.loc[("F1", "d6early"), "admission_status"] == "missing_feature"
    assert ledger.loc[("F1", "d6"), "admission_status"] == "duplicate_cohort_earliest_decision_only"
    assert ledger.loc[("F2", "d6"), "admission_status"] == "duplicate_cohort_earliest_decision_only"
    plan = pd.read_csv(folds)
    plan.loc[0, "fit_at"] = _time(7, "18")
    plan.to_csv(folds, index=False)
    with pytest.raises(ValueError, match="bracket test"):
        build_admission(root, causal, folds)


def test_m483_inclusive_calendar_purge_and_prior_test_embargo(tmp_path):
    root, causal, folds = _fixture(tmp_path)
    ledger = build_admission(root, causal, folds)["ledger"].set_index(["fold_id", "decision_id"])
    assert ledger.loc[("F1", "d4"), "admission_status"] == "purged_inclusive_label_overlap"
    assert ledger.loc[("F1", "d4"), "target_end_session"] == DATES[6]
    assert ledger.loc[("F1", "d5"), "admission_status"] == "purged_inclusive_label_overlap"
    assert ledger.loc[("F2", "d8"), "admission_status"] == "embargoed_prior_test_block"
    assert ledger.loc[("F2", "d9"), "admission_status"] == "purged_inclusive_label_overlap"


def test_m484_fit_vintage_rebuilt_not_global_label_and_missing_cutoff(tmp_path):
    root, causal, folds = _fixture(tmp_path)
    result = build_admission(root, causal, folds)
    labels = result["labels"].set_index(["fold_id", "decision_id"])
    ledger = result["ledger"].set_index(["fold_id", "decision_id"])
    assert labels.loc[("F1", "d2"), "provider_claim_target"] == pytest.approx(14 / 12 - 1)
    assert ledger.loc[("F1", "d2"), "later_minus_fold_label"] == pytest.approx((20 / 12 - 1) - (14 / 12 - 1))
    assert ledger.loc[("F1", "d3"), "admission_status"] == "missing_fold_cutoff_label"
    assert ledger.loc[("F1", "d3"), "target_status"] == "missing_expected_session_bar"
    assert ledger.loc[("F1", "d2"), "label_capture_at_utc"] < ledger.loc[("F1", "d2"), "label_cutoff_utc"]


def test_m485_denominator_first_coverage_and_later_vintage_diagnostics(tmp_path):
    root, causal, folds = _fixture(tmp_path)
    coverage = build_admission(root, causal, folds)["metadata"]["cohort_coverage"]
    assert coverage["F1:train"]["scheduled_decisions"] == 4
    assert coverage["F1:train"]["admitted"] == 1
    assert coverage["F1:train"]["status_counts"] == {"admitted": 1, "missing_fold_cutoff_label": 1, "purged_inclusive_label_overlap": 2}
    assert coverage["F1:test"]["scheduled_decisions"] == 3
    assert coverage["F1:test"]["unique_ticker_session_cohorts"] == 2
    assert coverage["F1:train"]["different_later_vintage_labels"] == 1


def test_m486_independent_manifest_and_late_mutation_does_not_change_fit_label(tmp_path):
    root, causal, folds = _fixture(tmp_path)
    out = tmp_path / "out"
    metadata = write_admission(root, causal, folds, out)
    verified = audit_admission(root, causal, folds, out)
    assert verified["status"] == "synthetic_supervised_admission_replayed"
    assert verified["metadata_sha256"] == metadata["metadata_sha256"]
    before = pd.read_parquet(out / "labels.parquet")
    _capture(root, 15, late_override=50.)
    later = tmp_path / "causal-later"
    write_separated(root, later, scope="synthetic_fixture", lookback=2, horizon=2, evaluation_cutoff=_time(15, "20"))
    after = build_admission(root, later, folds)
    pd.testing.assert_frame_equal(before, after["labels"])
    assert after["metadata"]["cohort_coverage"]["F1:train"]["max_abs_later_vintage_label_difference"] > metadata["cohort_coverage"]["F1:train"]["max_abs_later_vintage_label_difference"]
    with pytest.raises(ValueError, match="differs"):
        audit_admission(root, causal, folds, out)
