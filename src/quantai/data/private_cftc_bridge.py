"""Private OHLCV-to-CFTC context bridge with declared mappings and explicit clocks."""
from __future__ import annotations

import hashlib
import json
from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from fractions import Fraction
from pathlib import Path

from quantai.data import cftc_position_source as cftc
from quantai.data import private_market_ohlcv as market
from quantai.research import external_strategy_validation as native

SCHEMA = "quantai-private-cftc-context-mapping-v1"
RESULT = "quantai-private-cftc-context-support-v1"
MAX_MAPPING_BYTES = 16384
LAGS = (14, 21, 28)
# Both official archives were read, SHA-checked, expanded and parsed locally
# on 2026-12-26 06:12:35.171344 UTC; round up, never use request-start clocks.
OBSERVED_BY = datetime(2026, 12, 26, 6, 12, 36, tzinfo=UTC)
RIGHTS = "local_research_only_cftc_attributed_no_redistribution"
RELATION = "context_only_not_instrument_or_spot_equivalence"
STATUSES = ("matched", "before_first_lagged_label", "outside_supported_week",
            "archive_not_observed_at_bar_start", "missing_report", "quarantined_report",
            "unstable_source_identity_or_unit")


@dataclass(frozen=True, slots=True)
class Mapping:
    instrument: str
    family: str
    code: str
    category: str


@dataclass(frozen=True, slots=True)
class ContextRow:
    market_bar: market.MarketBar
    family: str
    cftc_code: str
    category: str
    report_day: date
    eligibility_proxy_at: datetime
    net_contract_share: Fraction
    open_interest_contracts: int


def _mapping(blob: bytes, *, expected_sha256: str, instruments: set[str]) -> tuple[Mapping, ...]:
    market._pin(blob, expected_sha256, MAX_MAPPING_BYTES)
    try:
        doc = json.loads(blob.decode("ascii"), object_pairs_hook=market._object, parse_constant=market._bad)
    except (ValueError, UnicodeDecodeError, RecursionError) as exc:
        raise ValueError("invalid bounded mapping JSON") from exc
    doc = market._keys(doc, {"schema", "rights", "relationship", "mappings"})
    market.require(doc["schema"] == SCHEMA and doc["rights"] == RIGHTS and doc["relationship"] == RELATION,
                   "explicit rights and context-only relationship required")
    rows = doc["mappings"]
    market.require(type(rows) is list and 0 < len(rows) <= len(instruments), "invalid mapping count")
    selected, used = set(), set()
    result = []
    for item in rows:
        r = market._keys(item, {"instrument", "family", "code", "category"})
        instrument = market._identifier(r["instrument"])
        spec = next((s for s in cftc.SPECS if r["family"] == s.family), None)
        market.require(spec is not None and r["code"] in spec.selected
                       and r["category"] in tuple(c[0] for c in spec.categories) + ("nonreportable",),
                       "unsupported exact source family/code/category")
        key = (spec.family, r["code"])
        market.require(instrument in instruments and instrument not in selected and key not in used,
                       "unknown, duplicate or shared instrument/source mapping")
        selected.add(instrument)
        used.add(key)
        result.append(Mapping(instrument, spec.family, r["code"], r["category"]))
    return tuple(result)


def load_source(root: Path) -> dict[str, tuple[cftc.Row, ...]]:
    """Official pinned paths only, no retrieval and no raw output."""
    receipt = json.loads(cftc.pinned(root/cftc.RECEIPT, cftc.RECEIPT_SHA, 4096))
    if receipt != [spec.capture_entry for spec in cftc.SPECS]:
        raise ValueError("source acquisition receipt mismatch")
    return {spec.family: tuple(cftc.parse_payload(cftc.unzip(
        cftc.pinned(root/spec.file, spec.sha, 4_000_000), spec), spec)) for spec in cftc.SPECS}


def align_panel(panel: market.AvailablePanel, mappings: tuple[Mapping, ...],
                source: dict[str, tuple[cftc.Row, ...]], *, lag_days: int) -> tuple[tuple[ContextRow, ...], dict]:
    """Context strictly eligible at user bar START, not its subsequent response.

    Source must come from the pinned loader for real evidence. Tests can exercise
    this pure join with generated rows. No cross-code pooling or return relation.
    """
    market.require(type(lag_days) is int and lag_days in LAGS, "fixed explicit conservative proxy lag required")
    market.require(panel.clock in market.CLOCKS and not panel.actual_as_issued_verified, "unsupported panel clock")
    # Context pairs remain within one nominal week after eligibility. The latest
    # canonical report label is selected before looking for the mapped code.
    labels = tuple(datetime.combine(day, time(), UTC) + timedelta(days=lag_days) for day in cftc.DATES)
    lookup = {m.instrument: m for m in mappings}
    indexed = {}
    unstable = set()
    for m in mappings:
        key = (m.family, m.code)
        relevant = [r for r in source[m.family] if r.code == m.code]
        if len({(r.identity, r.units) for r in relevant}) > 1:
            unstable.add(key)
        index = {}
        for r in relevant:
            if r.day in index or r.day not in cftc.DATES:
                raise ValueError("duplicate/out-of-scope report label")
            index[r.day] = r
        indexed[key] = index
    totals = Counter()
    by_mapping: dict[str, Counter] = {m.instrument: Counter() for m in mappings}
    matched = []
    for bar in panel.rows:
        m = lookup.get(bar.instrument)
        if m is None:
            totals["unmapped_available_bars"] += 1
            continue
        counts = by_mapping[bar.instrument]
        if panel.clock == "capture_only" and bar.bar_start < OBSERVED_BY:
            status = "archive_not_observed_at_bar_start"
        else:
            ix = bisect_right(labels, bar.bar_start) - 1
            if ix < 0:
                status = "before_first_lagged_label"
            elif bar.bar_start >= labels[ix] + timedelta(days=7):
                status = "outside_supported_week"
            else:
                key = (m.family, m.code)
                row = indexed[key].get(cftc.DATES[ix])
                if key in unstable:
                    status = "unstable_source_identity_or_unit"
                elif row is None:
                    status = "missing_report"
                elif any(row.errors):
                    status = "quarantined_report"
                else:
                    long_count, short_count, _ = row.parts[m.category]
                    market.require(row.oi > 0 and 0 <= long_count <= row.oi and 0 <= short_count <= row.oi,
                                   "invalid admitted source positions")
                    status = "matched"
                    matched.append(ContextRow(bar, m.family, m.code, m.category, row.day, labels[ix],
                                              Fraction(long_count-short_count, row.oi), row.oi))
        counts[status] += 1
        totals[status] += 1
    by = [{"mapping_ordinal": n, "status_counts": {k: by_mapping[m.instrument][k] for k in STATUSES}}
          for n, m in enumerate(mappings, start=1)]
    return tuple(matched), {"available_user_bars": len(panel.rows),
                            "unmapped_available_bars": totals["unmapped_available_bars"],
                            "mapped_available_bars": sum(totals[k] for k in STATUSES),
                            "status_counts": {k: totals[k] for k in STATUSES},
                            "mapping_counts": by}


def available_context_panel(csv_blob: bytes, metadata_blob: bytes, mapping_blob: bytes, *,
                            expected_csv_sha256: str, expected_metadata_sha256: str,
                            expected_mapping_sha256: str, as_of_utc: str, clock: str,
                            lag_days: int, source_dir: Path) -> tuple[tuple[ContextRow, ...], dict]:
    """Private in-memory records only, from exact pinned source and explicit mapping."""
    market.require(type(lag_days) is int and lag_days in LAGS, "fixed explicit conservative proxy lag required")
    panel = market.available_panel(csv_blob, metadata_blob, expected_csv_sha256=expected_csv_sha256,
                                   expected_metadata_sha256=expected_metadata_sha256,
                                   as_of_utc=as_of_utc, clock=clock)
    _, instruments, _, _, _ = market._metadata(metadata_blob)
    mappings = _mapping(mapping_blob, expected_sha256=expected_mapping_sha256, instruments=set(instruments))
    return align_panel(panel, mappings, load_source(source_dir), lag_days=lag_days)


def bridge(csv_blob: bytes, metadata_blob: bytes, mapping_blob: bytes, *, expected_csv_sha256: str,
           expected_metadata_sha256: str, expected_mapping_sha256: str, as_of_utc: str,
           clock: str, lag_days: int, source_dir: Path) -> dict:
    rows, coverage = available_context_panel(csv_blob, metadata_blob, mapping_blob,
                                            expected_csv_sha256=expected_csv_sha256,
                                            expected_metadata_sha256=expected_metadata_sha256,
                                            expected_mapping_sha256=expected_mapping_sha256,
                                            as_of_utc=as_of_utc, clock=clock, lag_days=lag_days,
                                            source_dir=source_dir)
    support = market.audit(csv_blob, metadata_blob, expected_csv_sha256=expected_csv_sha256,
                           expected_metadata_sha256=expected_metadata_sha256, as_of_utc=as_of_utc, clock=clock)
    # Aggregate descriptive support only; no source count values, raw user bars
    # or source position shares exported. Multiple bars may use the same report.
    coverage["distinct_mapped_reports"] = len({(x.family, x.cftc_code, x.report_day) for x in rows})
    body = {
        "schema": RESULT, "scope": "private_local_context_support_only",
        "input": {"csv_sha256": expected_csv_sha256, "metadata_sha256": expected_metadata_sha256,
                  "mapping_sha256": expected_mapping_sha256},
        "source": {"provider": "CFTC", "source_receipt_sha256": cftc.RECEIPT_SHA,
                   "archives": {s.family: s.sha for s in cftc.SPECS},
                   "source_index": cftc.INDEX, "terms": cftc.TERMS,
                   "rights": RIGHTS, "observed_by_utc_floor": OBSERVED_BY.isoformat(),
                   "observed_by_scope": "local_exact_archive_validation_witness_not_historical_release"},
        "protocol": {"clock": clock, "as_of_utc": as_of_utc, "lag_calendar_days": lag_days,
                     "eligibility": "report_date_midnight_utc_plus_lag_at_or_before_user_bar_start",
                     "max_eligible_age_days_exclusive": 7, "relation": RELATION,
                     "user_bar_role": "completed_subsequent_observation_not_known_at_bar_start",
                     "position_units": "reported_contract_counts_and_exact_net_contract_share_not_notional",
                     "no_as_issued_claim": True, "no_fallback_to_older_report": True},
        "user_support": support["coverage"], "alignment": coverage,
        "limitations": [
            "retrospective_lag_is_a_conservative_proxy_not_verified_historical_publication_or_vintage",
            "capture_only_uses_local_exact_archive_observation_floor_and_never_request_start",
            "same_report_reused_by_multiple_bars_is_not_independent_evidence",
            "explicit_context_mapping_does_not_prove_futures_spot_index_or_contract_equivalence",
            "no_price_returns_correlation_aggregation_across_codes_or_trading_prediction",
            "source_rights_review_and_user_authorization_remain_necessary_no_commercial_clearance",
        ],
    }
    body["body_sha256"] = hashlib.sha256(native.canonical_json(body)).hexdigest()
    return body
