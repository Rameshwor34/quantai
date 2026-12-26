"""Canada benchmark acquisition failure and exact-date policy/FX/Treasury coverage."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import date, datetime, timedelta
from fractions import Fraction
from pathlib import Path

from quantai.data import bis_policy_rate as bis
from quantai.data import ecb_reference_fx as ecb
from quantai.data import treasury_macro as tsy
from quantai.paper.journal import _checked_local_path, read_bounded
from quantai.research import treasury_current_coverage as current

BOC_URL = "https://www.bankofcanada.ca/valet/observations/V39051,V39055/json?start_date=2019-01-01&end_date=2026-12-24"
BOC_SHA = "afd286722d2306f7000cdffa433b49853e4aa87674a662878e17f1750738c5b9"
WINDOWS = (
    (date(2019, 1, 1), date(2021, 12, 31)),
    (date(2022, 1, 1), date(2024, 12, 31)),
    (date(2025, 1, 1), date(2026, 12, 24)),
)
TENORS = ("2 Yr", "10 Yr")


def failure(raw: bytes) -> dict:
    if len(raw) != 323 or hashlib.sha256(raw).hexdigest() != BOC_SHA:
        raise ValueError("Canada capture receipt pin mismatch")
    item = json.loads(raw)
    if (set(item) != {"source", "request_start_utc", "method", "requested_series", "status", "reason", "response_complete_utc"}
            or item["source"] != BOC_URL or item["method"] != "GET"
            or item["requested_series"] != ["V39051", "V39055"]
            or item["status"] != 404 or item["reason"] != "HTTPError"):
        raise ValueError("unexpected capture receipt")
    a, b = (datetime.fromisoformat(item[key]) for key in ("request_start_utc", "response_complete_utc"))
    if a.utcoffset() != timedelta(0) or b.utcoffset() != timedelta(0) or a > b:
        raise ValueError("capture UTC chronology")
    return item


def valid_fx(row: ecb.ReferenceRow) -> bool:
    cc = ecb.cross_rate(row, "USD", "CAD")
    inv = ecb.cross_rate(row, "CAD", "USD")
    if cc is None or inv is None:
        return False
    if type(cc) is not Fraction or cc <= 0 or cc * inv != 1:
        raise ValueError("FX cross identity")
    return True


def changes(values: dict[date, int], start: date, end: date) -> tuple[set[date], int]:
    """Only changed exact consecutive calendar-day observations; not announcement dates."""
    days = set()
    unknown = 0
    for d in sorted(values):
        if not start <= d <= end:
            continue
        before = d - timedelta(days=1)
        if before not in values:
            unknown += 1
        elif values[before] != values[d]:
            days.add(d)
    return days, unknown


def date_panel(us: dict, ca: dict, nominal: dict, fx_rows: dict, start: date, end: date) -> dict:
    if start > end:
        raise ValueError("reversed window")
    inside = lambda source: {d for d in source if start <= d <= end}  # noqa: E731
    u, c, t, fx_any = map(inside, (us, ca, nominal, fx_rows))
    f = {d for d in fx_any if valid_fx(fx_rows[d])}
    complete_t = {d for d in t if all(nominal[d].get(k) is not None for k in TENORS)}
    common_policy = u & c
    common = complete_t & common_policy & f
    union = t | fx_any
    states = Counter()
    for d in union:
        tags = ("Treasury_complete" if d in complete_t else "Treasury_incomplete" if d in t else "Treasury_absent",
                "FX_complete" if d in f else "FX_incomplete" if d in fx_any else "FX_absent",
                "both_policy" if d in common_policy else "one_policy" if d in u | c else "no_policy")
        states["|".join(tags)] += 1
    uevent, uunknown = changes(us, start, end)
    cevent, cunknown = changes(ca, start, end)
    event_counts = {}
    for key, ev in (("US_observed_only", uevent - cevent), ("Canada_observed_only", cevent - uevent), ("both_observed", uevent & cevent)):
        event_counts[key] = {
            "observed_change_labels": len(ev),
            "both_policy_changes_ascertainable": sum(d in u and d in c and d-timedelta(days=1) in us and d-timedelta(days=1) in ca for d in ev),
            "exact_joint_same_date": len(ev & common),
            "exact_joint_same_and_previous_calendar_day": sum(d in common and d-timedelta(days=1) in common for d in ev),
        }
    return {"start": start.isoformat(), "end": end.isoformat(),
            "US_policy_labels": len(u), "CA_policy_labels": len(c), "both_policy_labels": len(common_policy),
            "Treasury_labels": len(t), "Treasury_selected_tenors_complete": len(complete_t),
            "ECB_native_labels": len(fx_any), "ECB_USD_CAD_exact_cross_complete": len(f),
            "label_union": len(union), "joint_complete": len(common),
            "union_missingness_partition": dict(states),
            "latest_joint_label": max(common).isoformat() if common else None,
            "US_unknown_previous_calendar_label": uunknown, "CA_unknown_previous_calendar_label": cunknown,
            "policy_change_label_support": event_counts,
            "actual_historical_as_issued_support": 0}


def receipt_bytes(failed_root: Path, bis_root: Path, ecb_root: Path, old_root: Path, current_root: Path) -> bytes:
    p = failed_root / "boc-source-receipt.json"
    _checked_local_path(p, exists=True)
    attempt = failure(read_bounded(p, 4096))
    unadmitted = failed_root / "boc-benchmark-yields.json"
    if unadmitted.exists() or unadmitted.is_symlink():
        raise ValueError("unadmitted Canada payload")
    for name in ("source_receipt.json", *(s.filename for s in tsy.SOURCES)):
        _checked_local_path(old_root / name, exists=True)
    for name in ("eurofxref-hist.zip", "ecb-source-receipt.json"):
        _checked_local_path(ecb_root / name, exists=True)
    old = tsy.load_pinned_sources(old_root)
    v, metadata = current.load(current_root)
    nominal, _, boundary = current.combine(old, v)
    rates = bis.load_pilot(bis_root)
    us, ca = (rates.series["D", code] for code in ("US", "CA"))
    if us.area != "United States" or ca.area != "Canada":
        raise ValueError("unexpected policy identity")
    ref = ecb.load_archive(ecb_root / "eurofxref-hist.zip", ecb_root / "ecb-source-receipt.json",
                           ecb.ARCHIVE_SHA, ecb.RECEIPT_SHA)
    rows = {r.day: r for r in ref.rows}
    if len(rows) != len(ref.rows):
        raise ValueError("duplicate FX date")
    result = {
        "schema": "quantai-canada-reference-coverage-v1",
        "classification": "actual BIS, ECB, Treasury coverage; Canadian benchmark bond yield acquisition failed",
        "Canada_benchmark": {"series": ["V39051", "V39055"], "quote_rows_admitted": 0, "attempt": attempt,
                             "source_receipt_sha256": BOC_SHA,
                             "notes": "https://www.bankofcanada.ca/rates/interest-rates/lookup-bond-yields/",
                             "api": "https://www.bankofcanada.ca/valet/docs",
                             "terms": "https://www.bankofcanada.ca/terms/",
                             "definition": "mid-market closing yields of selected approximate-tenor GoC benchmark issues; issue changes, CanDeal DNA and BoC source",
                             "rights": "third-party rights unresolved; no raw redistribution or commercial clearance"},
        "sources": {"BIS_zip_sha256": bis.ZIP_SHA256, "BIS_receipt_sha256": bis.RECEIPT_SHA256,
                    "US_policy_meta_sha256": us.metadata_hash, "Canada_policy_meta_sha256": ca.metadata_hash,
                    "ECB_zip_sha256": ref.zip_digest, "ECB_receipt_sha256": ref.receipt_digest,
                    "Treasury_archive_receipt_sha256": tsy.RECEIPT_SHA256, "Treasury_current_receipt_sha256": current.RECEIPT_SHA,
                    "Treasury_pin_count": len(metadata), "Treasury_boundary": boundary},
        "protocol": {"US_CA_policy": "BIS daily end-of-period policy rates not bond yields",
                     "FX": "ECB EUR legs; CAD per USD and reciprocal exact; reference only",
                     "Treasury": "US nominal constant maturity 2y/10y par annual yields, not Canadian selected approximate-tenor bonds",
                     "date_join": "native exact date only; no fill, different local clocks, unknown holiday gaps",
                     "change_event": "observed daily policy value change only on exact calendar day pair, not announcement time; observed-only does not imply the other series unchanged",
                     "support": "same-date or same-and-previous-calendar-day exact joint support; no event return or price metrics",
                     "historical_availability": "latest archive captures; no as-issued proof"},
        "windows": [date_panel(us.observations, ca.observations, nominal, rows, a, b) for a, b in WINDOWS],
        "claims": {"actual_Canada_benchmark_yields": False, "actual_BIS_ECB_Treasury": True,
                   "historical_as_issued_verified": False, "independent_price_validation": False,
                   "forecast_or_edge": False, "investment_signal": False, "actual_orders": False,
                   "commercial_clearance": False, "raw_rows_exported": False},
        "limitations": ["HTTP404 no benchmark data admitted and no alternate retry",
                        "policy rates, FX references and sovereign quotes are distinct financial objects",
                        "exact native dates do not ensure clocks match; no returns, causal or performance test",
                        "conditional review BIS, ECB, Treasury and BoC third-party terms", "2026 partial capture"]
    }
    raw = json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()
    result["aggregate_sha256"] = hashlib.sha256(raw).hexdigest()
    return json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode() + b"\n"
