"""Generated pure context bridge controls; no mandatory external data in CI."""
from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from datetime import UTC, date, datetime
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.data import cftc_position_source as cftc
from quantai.data import private_cftc_bridge as b
from quantai.data import private_market_ohlcv as market

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures"


def pin(blob):
    return hashlib.sha256(blob).hexdigest()


def fixtures():
    return tuple((FIXTURE / name).read_bytes() for name in (
        "private_cftc_bridge_ohlcv_synthetic.txt", "private_cftc_bridge_metadata_synthetic.json",
        "private_cftc_bridge_mapping_synthetic.json"))


def panel(clock="retrospective_declared_row_availability", cutoff="2024-01-24T12:00:00Z"):
    source, meta, mapping = fixtures()
    result = market.available_panel(source, meta, expected_csv_sha256=pin(source),
                                    expected_metadata_sha256=pin(meta), as_of_utc=cutoff, clock=clock)
    _, instruments, _, _, _ = market._metadata(meta)
    mappings = b._mapping(mapping, expected_sha256=pin(mapping), instruments=set(instruments))
    return result, mappings


def row(day, code, category, *, error=False, unit="synthetic"):
    return cftc.Row(day, code, "synthetic", ("synthetic", "00", "synthetic"), unit, 100,
                    {category: (35, 15, 5)}, (int(error), 0, 0, 0), None)


def source():
    a, c = date(2024, 1, 2), date(2024, 1, 9)
    return {"financial": (row(a, "133741", "leveraged_money"), row(c, "133741", "leveraged_money"),
                           row(a, "13874+", "asset_manager", error=True), row(c, "13874+", "asset_manager")),
            "disaggregated": (row(c, "088695", "managed_money"),)}


def test_exact_prior_report_join_no_missing_fallback():
    p, maps = panel()
    rows, coverage = b.align_panel(p, maps, source(), lag_days=14)
    assert coverage["available_user_bars"] == 12
    assert coverage["unmapped_available_bars"] == 3
    assert coverage["mapped_available_bars"] == 9
    assert coverage["status_counts"]["before_first_lagged_label"] == 3
    assert coverage["status_counts"]["missing_report"] == 1
    assert coverage["status_counts"]["quarantined_report"] == 1
    assert len(rows) == coverage["status_counts"]["matched"] == 4
    assert all(x.net_contract_share == Fraction(1, 5) and x.open_interest_contracts == 100 for x in rows)
    assert all(x.eligibility_proxy_at <= x.market_bar.bar_start < x.market_bar.bar_end for x in rows)
    assert rows[0].report_day == date(2024, 1, 2)
    assert rows[-1].report_day == date(2024, 1, 9)


def test_capture_never_uses_request_start_or_future_archive():
    p, maps = panel("capture_only", "2024-01-25T00:00:00Z")
    rows, cov = b.align_panel(p, maps, source(), lag_days=14)
    assert not rows and cov["status_counts"]["archive_not_observed_at_bar_start"] == 9
    p, maps = panel("capture_only", "2024-01-24T12:00:00Z")
    rows, cov = b.align_panel(p, maps, source(), lag_days=14)
    assert not rows and cov["available_user_bars"] == 0


def test_retro_lag_and_stale_boundary():
    p, maps = panel()
    rows, cov = b.align_panel(p, maps, source(), lag_days=21)
    assert len(rows) == 1 and cov["status_counts"]["before_first_lagged_label"] == 6
    rows, cov = b.align_panel(p, maps, source(), lag_days=28)
    assert not rows and cov["status_counts"]["before_first_lagged_label"] == 9
    future = replace(p.rows[0], bar_start=datetime(2025, 3, 1, tzinfo=UTC))
    rows, cov = b.align_panel(replace(p, rows=(future,)), maps, source(), lag_days=14)
    assert not rows and cov["status_counts"]["outside_supported_week"] == 1


def test_source_identity_variation_and_duplicate_block():
    p, maps = panel()
    s = source()
    s["financial"] = (replace(s["financial"][0], units="other"), *s["financial"][1:])
    rows, cov = b.align_panel(p, maps, s, lag_days=14)
    assert cov["status_counts"]["unstable_source_identity_or_unit"] == 2
    assert len(rows) == 2
    s["financial"] += (s["financial"][0],)
    with pytest.raises(ValueError):
        b.align_panel(p, maps, s, lag_days=14)


@pytest.mark.parametrize("lag", [0, 3, 7, 15, True, 14.0])
def test_invalid_lag(lag):
    p, maps = panel()
    with pytest.raises(ValueError):
        b.align_panel(p, maps, source(), lag_days=lag)


@pytest.mark.parametrize("mutation", ["rights", "relation", "unknown", "dup_instrument", "dup_source",
                                     "cross_family", "category", "unsupported", "extra", "dup_key"])
def test_mapping_negative_controls(mutation):
    _, meta, raw = fixtures()
    _, instruments, _, _, _ = market._metadata(meta)
    doc = json.loads(raw)
    if mutation == "rights":
        doc["rights"] = "commercial"
    elif mutation == "relation":
        doc["relationship"] = "equivalent"
    elif mutation == "unknown":
        doc["mappings"][0]["instrument"] = "OTHER"
    elif mutation == "dup_instrument":
        doc["mappings"][1]["instrument"] = doc["mappings"][0]["instrument"]
    elif mutation == "dup_source":
        doc["mappings"][1].update(family="financial", code="133741", category="leveraged_money")
    elif mutation == "cross_family":
        doc["mappings"][0]["family"] = "disaggregated"
    elif mutation == "category":
        doc["mappings"][0]["category"] = "managed_money"
    elif mutation == "unsupported":
        doc["mappings"][0]["code"] = "UNKNOWN"
    elif mutation == "extra":
        doc["mappings"][0]["conversion_factor"] = 1
    else:
        raw = raw.replace(b'"schema":', b'"schema":null,"schema":')
    if mutation != "dup_key":
        raw = json.dumps(doc).encode()
    with pytest.raises(ValueError):
        b._mapping(raw, expected_sha256=pin(raw), instruments=set(instruments))


def test_mapping_digest_and_generated_receipt_replay(monkeypatch, tmp_path):
    csv, meta, mapping = fixtures()
    kwargs = dict(expected_csv_sha256=pin(csv), expected_metadata_sha256=pin(meta),
                  expected_mapping_sha256=pin(mapping), as_of_utc="2024-01-24T12:00:00Z",
                  clock="retrospective_declared_row_availability", lag_days=14, source_dir=tmp_path)
    monkeypatch.setattr(b, "load_source", lambda _: source())
    left = b.bridge(csv, meta, mapping, **kwargs)
    assert left == b.bridge(csv, meta, mapping, **kwargs)
    assert left["alignment"]["status_counts"]["matched"] == 4
    assert left["alignment"]["distinct_mapped_reports"] == 4
    assert '"net_contract_share":' not in json.dumps(left)
    assert "SYN_BTC_CONTEXT" not in json.dumps(left)
    with pytest.raises(ValueError):
        b.bridge(csv, meta, mapping, **{**kwargs, "expected_mapping_sha256": "0"*64})


def test_typed_context_api_with_generated_source_only(monkeypatch, tmp_path):
    csv, meta, mapping = fixtures()
    kwargs = dict(expected_csv_sha256=pin(csv), expected_metadata_sha256=pin(meta),
                  expected_mapping_sha256=pin(mapping), as_of_utc="2024-01-24T12:00:00Z",
                  clock="retrospective_declared_row_availability", lag_days=14, source_dir=tmp_path)
    monkeypatch.setattr(b, "load_source", lambda _: source())
    rows, counts = b.available_context_panel(csv, meta, mapping, **kwargs)
    assert len(rows) == counts["status_counts"]["matched"] == 4
    assert rows[0].market_bar.open == Fraction(10)
    assert rows[0].net_contract_share == Fraction(1, 5)
    assert rows[0].market_bar.volume_unit == "base_asset_units"
    assert rows[0].open_interest_contracts == 100
    monkeypatch.setattr(b, "load_source", lambda _: pytest.fail("invalid lag must block before source access"))
    with pytest.raises(ValueError):
        b.available_context_panel(csv, meta, mapping, **{**kwargs, "lag_days": 3})
