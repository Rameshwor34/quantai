"""Opt-in, private Twelve Data public demo API contract probe.

No private key, account, market-data export, persistence, polling, order,
commercial display, source-authenticated availability or coverage claim.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

MAX_BYTES = 32768
BASE = "https://api.twelvedata.com/time_series"
SYMBOLS = ("AAPL", "BTC/USD")
PRICE = re.compile(r"(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,12})?")
VOLUME = re.compile(r"(?:0|[1-9][0-9]{0,19})")
DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def need(condition, message):
    if not condition:
        raise ValueError(message)


def pairs(items):
    obj = {}
    for k, v in items:
        need(k not in obj and k not in {"__proto__", "constructor", "prototype"}, "duplicate/forbidden key")
        obj[k] = v
    return obj


def invalid_constant(_):
    raise ValueError("nonfinite JSON")


def receipt(raw: bytes, symbol: str, captured: datetime) -> dict:
    need(symbol in SYMBOLS, "unsupported trial symbol")
    need(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES, "response byte bound")
    need(captured.tzinfo is not None, "aware capture time required")
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=invalid_constant)
    except (UnicodeError, ValueError, RecursionError):
        raise ValueError("invalid bounded response JSON") from None
    need(type(obj) is dict and obj.get("status") == "ok" and set(obj) == {"status", "meta", "values"},
         "not an admitted success response")
    meta = obj["meta"]
    need(type(meta) is dict and meta.get("symbol") == symbol and meta.get("interval") == "1day",
         "wrong symbol or interval")
    equity = symbol == "AAPL"
    if equity:
        need(meta.get("currency") == "USD" and meta.get("exchange_timezone") == "America/New_York"
             and meta.get("exchange") == "NASDAQ" and meta.get("mic_code") in {"XNAS", "XNGS"}
             and meta.get("type") == "Common Stock", "equity metadata mismatch")
        timezone = ZoneInfo("America/New_York")
        unit = "USD"
    else:
        need(meta.get("currency_base") == "Bitcoin" and meta.get("currency_quote") == "US Dollar"
             and meta.get("exchange") == "Binance" and meta.get("type") == "Digital Currency",
             "digital-asset metadata mismatch")
        timezone = UTC
        unit = "USD"
    local_day = captured.astimezone(timezone).date()
    rows = obj["values"]
    need(type(rows) is list and 1 <= len(rows) <= 5, "response row bound")
    dates = []
    expected = {"datetime", "open", "high", "low", "close"} | ({"volume"} if equity else set())
    for row in rows:
        need(type(row) is dict and set(row) == expected, "unexpected bar fields")
        day = row["datetime"]
        need(type(day) is str and DAY.fullmatch(day) is not None, "invalid date label")
        try:
            value = date.fromisoformat(day)
        except ValueError:
            raise ValueError("invalid date label") from None
        need(value <= local_day and (not equity or value.weekday() < 5), "future or weekend equity date")
        need(not dates or value < dates[-1], "duplicate or disordered date labels")
        dates.append(value)
        prices = []
        for k in ("open", "high", "low", "close"):
            v = row[k]
            need(type(v) is str and PRICE.fullmatch(v) is not None, "invalid bounded decimal price")
            d = Decimal(v)
            need(d > 0, "nonpositive price")
            prices.append(d)
        o, h, low, c = prices
        need(low <= min(o, c) <= max(o, c) <= h, "inconsistent OHLC")
        if equity:
            v = row["volume"]
            need(type(v) is str and VOLUME.fullmatch(v) is not None, "invalid volume field")
    # No rows, prices or volumes returned, even to the console. A date strictly
    # before the capture civil date is not evidence of finality or prior availability.
    return {
        "schema": "quantai-twelvedata-demo-contract-v1",
        "source": "Twelve Data public demo API", "symbol": symbol, "interval": "1day",
        "provider_declared_exchange": meta["exchange"], "unit": unit,
        "capture_utc": captured.astimezone(UTC).isoformat(), "bytes": len(raw),
        "response_sha256": hashlib.sha256(raw).hexdigest(), "admitted_rows": len(rows),
        "first_date_label": dates[-1].isoformat(), "last_date_label": dates[0].isoformat(),
        "same_civil_date_rows_not_final": sum(v == local_day for v in dates),
        "volume_field_present": equity, "raw_or_price_export": False,
        "commercial_rights_verified": False, "streaming_verified": False,
        "actual_exchange_coverage_verified": False, "historical_as_issued_verified": False,
        "scope": "private technical evaluation; provider-reported daily labels only; no current or executable quote",
    }


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


def probe(symbol: str) -> dict:
    need(symbol in SYMBOLS, "unsupported trial symbol")
    url = BASE + "?" + urllib.parse.urlencode(
        {"symbol": symbol, "interval": "1day", "outputsize": 5, "apikey": "demo"})
    opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    with opener.open(request, timeout=15) as response:
        need(response.status == 200 and response.geturl() == url, "unexpected HTTP result or redirect")
        need(response.headers.get_content_type() == "application/json", "unexpected content type")
        raw = response.read(MAX_BYTES + 1)
        captured = datetime.now(UTC)
    return receipt(raw, symbol, captured)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--symbol", choices=SYMBOLS, required=True)
    parser.add_argument("--private-trial", action="store_true",
                        help="Confirm one evaluation request, no raw values printed or retained.")
    args = parser.parse_args()
    if not args.private_trial:
        parser.error("explicit --private-trial required")
    try:
        print(json.dumps(probe(args.symbol), indent=2, sort_keys=True))
    except (OSError, ValueError, urllib.error.URLError) as exc:
        # Never echo a provider response body or endpoint error containing data.
        print(json.dumps({"status": "withheld", "error_class": type(exc).__name__,
                          "scope": "no result retained"}))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
