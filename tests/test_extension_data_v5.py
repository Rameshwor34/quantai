from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

from quantai.data.coinmetrics import monthly_selection
from quantai.data.crypto_admission import (
    admitted_matrices,
    audit_selection_against_source,
    compare_observed_membership,
    load_crypto_admission,
    missing_intervals,
    validate_selection,
)


def _source():
    dates = pd.date_range("2019-11-01", "2020-02-29")
    return pd.DataFrame({"B": 10., "A": 10.}, index=dates)


def _select(source=None):
    return monthly_selection(_source() if source is None else source, top_n=2, start=pd.Timestamp("2020-01-01"),
                             end=pd.Timestamp("2020-01-05"))


def _panel():
    return pd.DataFrame({"date": ["2020-01-01", "2020-01-02", "2020-01-05"],
                         "ticker": ["A", "A", "A"], "close": [2., 3., 4.], "volume": [0., 1., 1.]})


def _matrices():
    return admitted_matrices(_panel(), _select(), top_n=2, start="2020-01-01", end="2020-01-05")


def test_m161_selection_validation_rejects_future_and_rank_reordering():
    select = _select()
    assert select.ticker.tolist() == ["A", "B"]
    assert len(validate_selection(select, top_n=2, start="2020-01-01", end="2020-01-05")) == 2
    shifted = select.assign(decision_date=pd.Timestamp("2020-01-01"))
    with pytest.raises(ValueError, match="prior calendar month"):
        validate_selection(shifted, top_n=2, start="2020-01-01", end="2020-01-05")
    swapped = select.assign(rank=[2, 1])
    with pytest.raises(ValueError, match="deterministic"):
        validate_selection(swapped, top_n=2, start="2020-01-01", end="2020-01-05")


def test_m162_planned_eligibility_does_not_depend_on_realized_bar():
    m = _matrices()
    assert m["planned"]["A"].all() and m["planned"]["B"].all()
    assert not m["observed"]["B"].any()
    assert m["observed"]["A"].sum() == 3
    assert m["eligible_positive_liquidity"]["A"].sum() == 2
    assert m["close"].loc["2020-01-03"].isna().all()


def test_m163_missing_interval_disclosure_distinguishes_zero_liquidity():
    result = missing_intervals(_matrices())
    assert result.to_dict("records") == [
        {"ticker": "A", "start": "2020-01-03", "end": "2020-01-04", "days": 2, "status": "no_complete_bar"},
        {"ticker": "B", "start": "2020-01-01", "end": "2020-01-05", "days": 5, "status": "no_complete_bar"},
        {"ticker": "A", "start": "2020-01-01", "end": "2020-01-01", "days": 1, "status": "zero_reported_volume"},
    ]


def test_m164_exact_source_audit_uses_cutoff_and_detects_tampering():
    source = _source()
    sel = _select(source)
    source.loc["2020-01-01":, "B"] = 1e6
    kwargs = dict(top_n=2, start="2020-01-01", end="2020-01-05")
    assert audit_selection_against_source(sel, source, **kwargs)["matches"]
    changed = sel.copy()
    changed.loc[0, "score_usd"] = 11.
    assert not audit_selection_against_source(changed, source, **kwargs)["matches"]


def test_m165_observed_mask_mismatch_and_coverage_counts():
    observed = pd.DataFrame({"ticker": ["A", "A"], "start": ["2020-01-01", "2020-01-05"],
                             "end": ["2020-01-02", None]})
    result = compare_observed_membership(_matrices(), observed)
    assert result["observed_mask_matches"]
    assert result["planned_member_days"] == 10
    assert result["missing_bar_member_days"] == 7
    assert result["zero_volume_member_days"] == 1
    observed.loc[0, "end"] = "2020-01-03"
    assert compare_observed_membership(_matrices(), observed)["recorded_observed_mask_mismatches"] == 1


def test_m166_offline_registered_bundle_and_legacy_gate(tmp_path, monkeypatch):
    def module(script):
        path = Path(__file__).resolve().parents[1] / "scripts" / script
        spec = importlib.util.spec_from_file_location(script, path)
        result = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(result)
        return result

    audit = module("audit_crypto_admission.py")
    data = tmp_path / "data"
    assert audit.audit(data)["status"] == "blocked"
    builder = module("build_coinmetrics_panels.py")
    csv = tmp_path / "csv"
    csv.mkdir()
    dates = pd.date_range("2019-08-01", "2020-03-31")
    pd.DataFrame({"time": dates, "PriceUSD": 100., "volume_reported_spot_usd_1d": 1000.,
                  "HashRate": 1000., "BlkCnt": 144.}).to_csv(csv / "btc.csv", index=False)
    monkeypatch.setattr(builder, "DATA_DIR", data)
    monkeypatch.setattr(builder, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(sys, "argv", ["build", "--cm-dir", str(csv), "--start", "2020-01-01", "--top-n", "1", "--offline"])
    assert builder.main() == 0
    admission = load_crypto_admission(data)
    assert admission["coverage"]["observed_mask_matches"]
    summary = audit.audit(data)
    assert summary["status"] == "admitted"
    assert summary == audit.audit(data)
    metadata = data / "raw/real_cm/crypto_provenance.json"
    obj = json.loads(metadata.read_text())
    obj["resolved_end"] = "2099-01-01"
    metadata.write_text(json.dumps(obj))
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        load_crypto_admission(data)
