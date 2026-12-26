"""Actual Japan-US policy context and US Treasury coverage; JGB acquisition blocked."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from statistics import median

from quantai.data import bis_policy_rate as bis
from quantai.data import treasury_macro as tsy
from quantai.paper.journal import _checked_local_path, read_bounded
from quantai.research import treasury_current_coverage as current

MOF_INDEX = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/index.htm"
MOF_QA = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/qa.htm"
MOF_TERMS = "https://www.mof.go.jp/english/about_mof/notice/index.html"
MOF_BASE = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"
MOF_RECEIPT = "jgb-mof-source-receipt.json"
MOF_SHA = "9b1e48302c1c462f6f7531a3dc71427c0a93074fd6374c15e13dd252e8961974"
WINDOWS = (
    (date(2019, 1, 1), date(2021, 12, 31)),
    (date(2022, 1, 1), date(2024, 3, 20)),
    (date(2024, 3, 21), date(2024, 7, 31)),
    (date(2024, 8, 1), date(2024, 12, 31)),
    (date(2025, 1, 1), date(2026, 12, 24)),
)


def clock(text: str) -> datetime:
    d = datetime.fromisoformat(text)
    if d.utcoffset() != timedelta(0):
        raise ValueError("UTC required")
    return d.astimezone(UTC)


def failed_attempts(raw: bytes) -> list[dict]:
    if len(raw) != 568 or hashlib.sha256(raw).hexdigest() != MOF_SHA:
        raise ValueError("Japan acquisition receipt identity mismatch")
    rows = json.loads(raw)
    fields = {"key", "source", "request_start_utc", "method", "status", "reason", "response_complete_utc"}
    if not isinstance(rows, list) or len(rows) != 2:
        raise ValueError("exact two failed captures required")
    end = None
    for item, (key, suffix) in zip(rows, (("historical", "historical/jgbcme_all.csv"), ("current", "jgbcme.csv"))):
        if (set(item) != fields or item["key"] != key or item["source"] != MOF_BASE + suffix
                or item["method"] != "GET" or item["reason"] != "URLError" or item["status"] != "blocked"):
            raise ValueError("unexpected Japan attempt")
        start, finish = clock(item["request_start_utc"]), clock(item["response_complete_utc"])
        if start > finish or (end is not None and start < end):
            raise ValueError("capture chronology")
        end = finish
    return rows


def as_bp_ticks(value: Decimal) -> int:
    if not isinstance(value, Decimal) or not value.is_finite():
        raise ValueError("finite annual percentage quote required")
    scaled = value * 10000
    if scaled != scaled.to_integral_value():
        raise ValueError("unexpected quote precision")
    return int(scaled)


def summary(values: list[int]) -> dict:
    if not values:
        return {"count": 0, "median_basis_points": None, "negative": 0, "zero": 0, "positive": 0}
    return {"count": len(values), "median_basis_points": float(Decimal(str(median(values))) / 100),
            "negative": sum(v < 0 for v in values), "zero": sum(v == 0 for v in values),
            "positive": sum(v > 0 for v in values)}


def panel(us: dict, jp: dict, nominal: dict, start: date, end: date) -> dict:
    if start > end:
        raise ValueError("reversed window")
    u = {d for d in us if start <= d <= end}
    j = {d for d in jp if start <= d <= end}
    n = {d for d in nominal if start <= d <= end}
    complete = {d for d in n if nominal[d].get("2 Yr") is not None and nominal[d].get("10 Yr") is not None}
    common = sorted(u & j & complete)
    states = Counter()
    gaps = []
    slopes = []
    near = []
    joint = Counter()
    for d in sorted(n):
        state = ("US_policy" if d in u else "no_US_policy") + ("_JP_policy" if d in j else "_no_JP_policy")
        states[state] += 1
    for d in common:
        g = us[d] - jp[d]
        q2, q10 = (as_bp_ticks(nominal[d][k]) for k in ("2 Yr", "10 Yr"))
        slope = q10 - q2
        gaps.append(g)
        slopes.append(slope)
        near.append(q2 - us[d])
        joint[("positive" if g > 0 else "zero" if g == 0 else "negative") + "_gap_" +
              ("positive" if slope > 0 else "zero" if slope == 0 else "negative") + "_slope"] += 1
    return {"window_start": start.isoformat(), "window_end": end.isoformat(),
            "US_policy_labels": len(u), "JP_policy_labels": len(j), "US_Treasury_nominal_labels": len(n),
            "US_Treasury_selected_tenors_complete": len(complete), "US_JP_policy_common_labels": len(u & j),
            "policy_label_states_on_Treasury_dates": dict(states),
            "native_exact_common_complete_labels": len(common),
            "Treasury_without_both_policy_labels": len(n - (u & j)),
            "common_complete_last_label": common[-1].isoformat() if common else None,
            "US_minus_JP_policy_gap": summary(gaps), "US_10y_minus_2y_par_slope": summary(slopes),
            "US_2y_par_minus_US_policy": summary(near), "joint_sign_counts": dict(joint),
            "actual_historical_as_issued_support": 0}


def receipt_bytes(failed_root: Path, bis_root: Path, archival_root: Path, current_root: Path) -> bytes:
    p = failed_root / MOF_RECEIPT
    _checked_local_path(p, exists=True)
    attempts = failed_attempts(read_bounded(p, 4096))
    for name in ("jgb-historical.csv", "jgb-current.csv"):
        if (failed_root / name).exists() or (failed_root / name).is_symlink():
            raise ValueError("unadmitted Japan payload present")
    for name in ("source_receipt.json", *(s.filename for s in tsy.SOURCES)):
        _checked_local_path(archival_root / name, exists=True)
    old = tsy.load_pinned_sources(archival_root)
    values, metadata = current.load(current_root)
    nominal, _, boundary = current.combine(old, values)
    rates = bis.load_pilot(bis_root)
    us, jp = (rates.series["D", code] for code in ("US", "JP"))
    if us.area != "United States" or jp.area != "Japan":
        raise ValueError("wrong policy-rate series identity")
    result = {
        "schema": "quantai-sovereign-cross-market-coverage-v1",
        "classification": "actual local US Treasury and BIS policy-rate comparison; Japan sovereign quote acquisition blocked",
        "Japan_MOF": {"index": MOF_INDEX, "methodology": MOF_QA, "terms": MOF_TERMS,
                      "attempt_receipt_sha256": MOF_SHA, "attempts": attempts,
                      "quote_rows_admitted": 0, "published_method": "semiannual compounded constant maturity JGB secondary market 15:00 JST, next-business-day 09:30 JST release",
                      "third_party_basis": "JSDA OTC reference statistical prices; PDL1.0 conditional, no redistribution"},
        "sources": {"BIS_zip_sha256": bis.ZIP_SHA256, "BIS_receipt_sha256": bis.RECEIPT_SHA256,
                    "BIS_US_daily_metadata_sha256": us.metadata_hash, "BIS_JP_daily_metadata_sha256": jp.metadata_hash,
                    "Treasury_archive_receipt_sha256": tsy.RECEIPT_SHA256, "Treasury_current_receipt_sha256": current.RECEIPT_SHA,
                    "Treasury_current_pin_count": len(metadata), "Treasury_boundary": boundary,
                    "rights": "conditional review: BIS source terms, Treasury site policies, Japan MOF and upstream JSDA rights"},
        "protocol": {"units": "annual percentage points converted to basis points; one integer tick is 0.01 basis point",
                     "US_policy": "BIS daily end-of-period Federal Reserve target midpoint",
                     "JP_policy": "BIS daily short-term BOJ policy conventions with definition breaks at 2024-03-21 and 2024-08-01",
                     "US_Treasury": "nominal 2y/10y constant maturity par quotations",
                     "joins": "exact native date labels, no fill or inference of simultaneous publication; missing and holidays not conflated",
                     "windows": "fixed chronology with documented Japan definition breaks; descriptive only; 2026 partial",
                     "common_only": "all medians and sign counts use identical complete joint labels"},
        "coverage": [panel(us.observations, jp.observations, nominal, a, b) for a, b in WINDOWS],
        "limitations": ["no Japan sovereign yield source payload; BOJ policy is not JGB sovereign market yield",
                        "different policy rate conventions, not identical instruments; no carry, FX or risk-free return estimate",
                        "different local market clocks, no synchronized or historical first-publication evidence",
                        "BIS latest capture ends 2026-12-21; Treasury capture extends to 2026-12-24; no assumed final labels",
                        "no inferred causal relationship, valuation, edge, recommendation, order or commercial approval"],
        "claims": {"actual_US_Treasury_and_BIS_data": True, "actual_JGB_data": False,
                   "historical_as_issued_verified": False, "independent_price_validation": False,
                   "forecast_or_edge": False, "investment_signal": False, "actual_orders": False,
                   "commercial_clearance": False, "raw_rows_exported": False},
    }
    raw = json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()
    result["aggregate_sha256"] = hashlib.sha256(raw).hexdigest()
    return json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode() + b"\n"
