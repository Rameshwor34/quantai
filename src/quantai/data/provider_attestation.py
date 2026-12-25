"""Future adjusted-price response attestation; local integrity, never provider authentication.

No network implementation. Preserve exact response bytes and a separate hashed envelope in an
authorized capture workflow. A synthetic fixture is not admissible market evidence, and even
a real local response is a provider declaration, not verified corporate actions or as-issued history.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from quantai.data.manifest import sha256_bytes, sha256_file

SCHEMA_VERSION = 1
PROVIDER_ROUTES = {
    "tiingo_eod": {
        "documentation": "https://www.tiingo.com/documentation/end-of-day",
        "terms": "https://www.tiingo.com/documentation/general",
        "pricing": "https://www.tiingo.com/pricing",
        "access": "Free individual Starter advertises 500 unique symbols/month, 50 requests/hour, 1000/day and 1GB/month; registration/token required.",
        "scope": "Personal internal use only; no redistribution. Do not publish or share data/derived results without confirmed permission.",
        "required_field": "adjClose with explicit security identity and provider session semantics",
        "status": "conditional_private_research_candidate; no account, access, licensing or historical coverage tested",
    },
    "alpha_vantage_daily_adjusted": {
        "documentation": "https://www.alphavantage.co/documentation/",
        "terms": "https://www.alphavantage.co/support/",
        "pricing": "https://www.alphavantage.co/premium/",
        "access": "Daily Adjusted is marked premium despite the free API key. Educational/open-source access mentioned for general datasets, not this endpoint guaranteed.",
        "scope": "No purchase or assumption of entitlement; obtain explicit adjusted endpoint access and research/publication terms before any capture.",
        "required_field": "5. adjusted close in TIME_SERIES_DAILY_ADJUSTED with metadata and split/dividend events",
        "status": "not_confirmed_free_daily_adjusted",
    },
    "yahoo_chart": {
        "documentation": "https://help.yahoo.com/kb/finance/historical-prices-sln2311.html",
        "terms": "https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html",
        "adjustment_definition": "https://stage.help.yahoo.com/kb/adjusted-close-sln28256.html",
        "access": "Historical values may be viewed; official historical CSV download requires Gold and can be unavailable for some instruments.",
        "scope": "Chart JSON parser only; Yahoo terms require express prior permission for automated collection. No retrieval or paid use authorized by this format.",
        "required_field": "chart.result[0].indicators.adjclose[0].adjclose (never raw quote.close fallback)",
        "status": "technical_parser_only; not_free_bulk_research_route",
    },
    "fmp_dividend_adjusted": {
        "documentation": "https://site.financialmodelingprep.com/developer/docs/stable/historical-price-eod-dividend-adjusted",
        "terms": "https://site.financialmodelingprep.com/terms-of-service",
        "plan_constraints": "https://site.financialmodelingprep.com/faqs",
        "pricing": "https://site.financialmodelingprep.com/developer/docs/pricing",
        "access": "Provider documents a dividend-adjusted EOD endpoint, but free-plan entitlement, date span and publication rights not confirmed.",
        "scope": "Provider FAQ says Basic permits evaluation calculations, but persistent local database needs paid subscription. No archival use assumed; generic split-adjusted close does not establish dividend adjustment.",
        "required_field": "explicit dividend-adjusted endpoint and documented field semantics",
        "status": "unverified_free_access_and_terms",
    },
    "nasdaq_sharadar_sample": {
        "documentation": "https://data.nasdaq.com/databases/SEP/documentation?anchor=sample-data",
        "access": "Documentation advertises free sample symbols for September–December 2018; full 1998+ historical product not established as free.",
        "scope": "Sample only; confirm account/licence and specific sample scope before any download; not full study coverage.",
        "required_field": "documented adjusted close and lastupdated field; retain ticker metadata",
        "status": "limited_sample_candidate_not_full_coverage",
    },
}


def _canonical_hash(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def _utc(value: str) -> str:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("capture timestamp must carry an explicit timezone")
    return dt.astimezone(UTC).isoformat()


def _date(value: str) -> str:
    d = pd.Timestamp(value)
    if pd.isna(d) or d.tz is not None or d != d.normalize():
        raise ValueError("request bounds must be calendar dates")
    return d.date().isoformat()


@dataclass(frozen=True)
class CaptureRequest:
    provider: str
    symbol: str
    exchange: str
    start: str
    end: str
    exchange_timezone: str
    captured_at: str
    source_scope: str
    authorization_reference: str
    expected_sessions: tuple[str, ...] = ()
    interval: str = "1d"


def _request(request: CaptureRequest) -> dict:
    r = asdict(request)
    if request.provider != "yahoo_chart":
        raise ValueError("only the local Yahoo chart technical parser is implemented")
    if not re.fullmatch(r"[A-Za-z0-9.^=_-]+", request.symbol) or not re.fullmatch(r"[A-Za-z0-9_-]+", request.exchange):
        raise ValueError("invalid provider instrument identity")
    if request.interval != "1d":
        raise ValueError("only daily data can be admitted")
    if request.source_scope not in {"synthetic_fixture", "authorized_local_response"}:
        raise ValueError("explicit synthetic or authorized local capture scope required")
    if not request.authorization_reference.strip() or "://" in request.authorization_reference:
        raise ValueError("local authorization reference required (no URL or credentials)")
    r["start"], r["end"] = _date(request.start), _date(request.end)
    if r["start"] > r["end"]:
        raise ValueError("inverted request window")
    ZoneInfo(request.exchange_timezone)
    r["captured_at"] = _utc(request.captured_at)
    sessions = [_date(s) for s in request.expected_sessions]
    if sessions != sorted(set(sessions)) or any(s < r["start"] or s > r["end"] for s in sessions):
        raise ValueError("expected sessions must be unique ordered dates inside requested window")
    r["expected_sessions"] = sessions
    return r


def _unique_mapping(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate response JSON key: {key}")
        result[key] = value
    return result


def _bad_number(value):
    raise ValueError(f"invalid response JSON number: {value}")


def _parse(raw: bytes, request: dict) -> list[dict]:
    if not isinstance(raw, bytes) or not raw:
        raise ValueError("exact nonempty response bytes are required")
    body = json.loads(raw, object_pairs_hook=_unique_mapping, parse_constant=_bad_number)
    chart = body["chart"]
    if chart.get("error") is not None or len(chart.get("result") or []) != 1:
        raise ValueError("error or ambiguous provider response")
    result = chart["result"][0]
    meta = result["meta"]
    if meta.get("symbol") != request["symbol"] or meta.get("exchangeName") != request["exchange"]:
        raise ValueError("provider response instrument identity mismatch")
    if meta.get("exchangeTimezoneName") != request["exchange_timezone"]:
        raise ValueError("provider response timezone mismatch")
    if meta.get("dataGranularity") != "1d":
        raise ValueError("provider response granularity missing or not daily")
    adj = result["indicators"].get("adjclose") or []
    if len(adj) != 1 or adj[0].get("adjclose") is None:
        raise ValueError("explicit adjusted-close field absent; raw close cannot substitute")
    ts = result["timestamp"]
    adjusted = adj[0]["adjclose"]
    quotes = result["indicators"].get("quote") or []
    if len(quotes) != 1:
        raise ValueError("ambiguous quote arrays")
    volumes = quotes[0]["volume"]
    if not len(ts) or len(ts) != len(adjusted) or len(ts) != len(volumes):
        raise ValueError("misaligned response arrays")
    if any(type(t) is not int for t in ts) or ts != sorted(set(ts)):
        raise ValueError("source timestamps must be increasing unique integer epoch seconds")
    rows = []
    seen = set()
    captured = datetime.fromisoformat(request["captured_at"])
    zone = ZoneInfo(request["exchange_timezone"])
    for stamp, close, volume in zip(ts, adjusted, volumes, strict=True):
        dt = datetime.fromtimestamp(stamp, UTC)
        day = dt.astimezone(zone).date().isoformat()
        if day in seen or day < request["start"] or day > request["end"] or dt > captured:
            raise ValueError("source bar violates daily identity, request window or capture chronology")
        seen.add(day)
        # Null adjusted close or volume is unresolved missingness; no invented bar.
        if close is None or volume is None:
            continue
        if type(close) not in (int, float) or type(volume) not in (int, float) or not np.isfinite(close) or not np.isfinite(volume) or close <= 0 or volume < 0:
            raise ValueError("invalid adjusted close or raw volume")
        rows.append({"date": day, "symbol": request["symbol"], "exchange": request["exchange"],
                     "source_timestamp_utc": dt.isoformat(), "exchange_timezone": request["exchange_timezone"],
                     "close": float(close), "volume": float(volume),
                     "price_basis": "provider_adjusted_close"})
    if not rows:
        raise ValueError("no complete explicitly adjusted observations")
    expected = set(request["expected_sessions"])
    if expected and any(r["date"] not in expected for r in rows):
        raise ValueError("admitted bar outside supplied expected-session scope")
    return rows


def attest_response(raw: bytes, request: CaptureRequest) -> tuple[dict, pd.DataFrame]:
    """Derive an immutable content-addressed envelope and row lineage from captured bytes."""
    req = _request(request)
    rows = _parse(raw, req)
    body_hash = sha256_bytes(raw)
    identity = {k: req[k] for k in ("provider", "symbol", "exchange", "start", "end", "interval", "exchange_timezone")}
    expected = set(req["expected_sessions"])
    observed = {r["date"] for r in rows}
    envelope = {"schema_version": SCHEMA_VERSION, "request": req,
                "request_identity_sha256": _canonical_hash(identity),
                "response_sha256": body_hash, "response_bytes": len(raw),
                "normalized_rows_sha256": _canonical_hash(rows), "n_rows": len(rows),
                "first_session": rows[0]["date"], "last_session": rows[-1]["date"],
                "expected_session_coverage": {"expected": len(expected), "missing": sorted(expected - observed)}
                if expected else None,
                "adjusted_price_basis_declared": True, "independent_adjustment_verified": False,
                "provider_authentication_verified": False, "historical_publication_vintage_verified": False,
                "real_market_evidence": False,
                "notes": "Local byte/field integrity only. Capture time is not historical publication time; source timestamp identifies a bar, not when it was observable."}
    envelope["snapshot_id"] = _canonical_hash(envelope)
    frame = pd.DataFrame(rows).assign(response_sha256=body_hash, snapshot_id=envelope["snapshot_id"],
                                     source_scope=req["source_scope"])
    return envelope, frame


def verify_attestation(raw: bytes, envelope: dict) -> pd.DataFrame:
    """Recompute every attested field and row digest; fail closed on changed bytes/identity."""
    req = dict(envelope["request"])
    req["expected_sessions"] = tuple(req["expected_sessions"])
    rebuilt, rows = attest_response(raw, CaptureRequest(**req))
    if rebuilt != envelope:
        raise ValueError("response attestation mismatch")
    return rows


def write_attestation_bundle(root: Path, raw: bytes, envelope: dict) -> Path:
    """Exclusive snapshot directory; existing bytes may be replayed, never silently replaced."""
    verify_attestation(raw, envelope)
    target = Path(root) / envelope["snapshot_id"]
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        target.mkdir(exist_ok=False)
    except FileExistsError:
        if (target / "response.json").read_bytes() != raw or json.loads((target / "attestation.json").read_text(encoding="utf-8")) != envelope:
            raise ValueError("existing content-addressed snapshot differs; no replacement") from None
        return target
    with (target / "response.json").open("xb") as fh:
        fh.write(raw)
    with (target / "attestation.json").open("x", encoding="utf-8") as fh:
        json.dump(envelope, fh, sort_keys=True, indent=2, allow_nan=False)
    return target


def read_attestation_bundle(target: Path) -> tuple[dict, pd.DataFrame]:
    """Reject renamed or incomplete bundle directories."""
    target = Path(target)
    envelope = json.loads((target / "attestation.json").read_text(encoding="utf-8"))
    if target.name != envelope["snapshot_id"]:
        raise ValueError("snapshot directory identity mismatch")
    return envelope, verify_attestation((target / "response.json").read_bytes(), envelope)


def legacy_cache_witness(path: Path) -> dict:
    """Local old parquet has no exact response envelope; numerical values cannot upgrade it."""
    cols = list(pd.read_parquet(path).columns)
    return {"cache_sha256": sha256_file(path), "columns": cols,
            "source_response_attestation_available": False, "admitted_provider_declaration": False,
            "status": "legacy_basis_unverified; no response bytes or capture envelope supplied"}
