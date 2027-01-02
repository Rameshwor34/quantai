"""Bounded NRB daily indicative FX reference review; not executable market prices."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

MAX_BYTES = 128 * 1024
MAX_DAYS = 31
NRB_URL = "https://www.nrb.org.np/api/forex/v1/rates"
UNITS = {code: 1 for code in (
    "USD", "EUR", "GBP", "CHF", "AUD", "CAD", "SGD", "CNY", "SAR", "QAR",
    "THB", "AED", "MYR", "SEK", "DKK", "HKD", "KWD", "BHD", "OMR",
)}
UNITS.update(INR=100, JPY=10, KRW=100)
DAY = re.compile(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}")
CLOCK = re.compile(r"20[0-9]{2}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}")
PRICE = re.compile(r"(?:0|[1-9][0-9]{0,6})\.[0-9]{2}")


def need(condition, message):
    if not condition:
        raise ValueError(message)


def fields(value, names):
    need(type(value) is dict and set(value) == set(names.split()), "Unexpected NRB response fields.")
    return value


def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result and key not in {"__proto__", "prototype", "constructor"},
             "Duplicate or forbidden JSON field.")
        result[key] = value
    return result


def reject_number(_):
    raise ValueError("Noninteger or nonfinite JSON number.")


def day(value):
    need(type(value) is str and DAY.fullmatch(value) is not None, "Invalid NRB date label.")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError("Invalid NRB calendar date.") from None


def civil_clock(value, today):
    need(type(value) is str and CLOCK.fullmatch(value) is not None, "Invalid source civil clock.")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        raise ValueError("Invalid source civil clock.") from None
    # NRB docs do not specify a timezone or historical availability semantics.
    # Keep these as declared civil labels, not authenticated UTC receipt clocks.
    need(parsed.date() <= today, "Future source clock date.")
    return value


def integer(value, lo, hi):
    need(type(value) is int and lo <= value <= hi, "Invalid bounded NRB integer.")
    return value


def parse_reference(raw: bytes, reviewed_at: datetime) -> dict:
    """Validate exactly one complete page; preserve missing dates/currencies, not filled prices."""
    need(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES, "NRB response outside 128 KiB bounds.")
    need(reviewed_at.tzinfo is not None and reviewed_at.utcoffset() is not None, "Aware review clock required.")
    today = reviewed_at.astimezone(ZoneInfo("Asia/Kathmandu")).date()
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_float=reject_number,
                         parse_constant=reject_number)
    except (UnicodeError, ValueError, RecursionError):
        raise ValueError("Invalid bounded NRB JSON.") from None
    fields(obj, "status errors params data pagination")
    need(fields(obj["status"], "code")["code"] == 200
         and type(obj["status"]["code"]) is int and fields(obj["errors"], "validation")["validation"] is None,
         "NRB success response required.")
    p = fields(obj["params"], "date from to post_type per_page page slug q")
    need(all(p[k] is None for k in ("date", "post_type", "slug", "q"))
         and p["page"] == "1" and type(p["per_page"]) is str
         and re.fullmatch(r"[1-9][0-9]?|100", p["per_page"]), "Unexpected NRB request parameters.")
    start, end = day(p["from"]), day(p["to"])
    span = (end - start).days + 1
    need(1 <= span <= MAX_DAYS and end <= today and int(p["per_page"]) >= span,
         "Invalid or future NRB request range.")
    payload = fields(obj["data"], "payload")["payload"]
    need(type(payload) is list and 1 <= len(payload) <= span, "Invalid NRB payload size.")
    pg = fields(obj["pagination"], "page pages per_page total links")
    need(integer(pg["page"], 1, 1) == integer(pg["pages"], 1, 1)
         and integer(pg["per_page"], 1, 100) == int(p["per_page"])
         and integer(pg["total"], 1, span) == len(payload)
         and fields(pg["links"], "prev next") == {"prev": None, "next": None},
         "Incomplete or inconsistent NRB pagination.")
    rows = []
    prior = None
    count = 0
    for item in payload:
        item = fields(item, "date published_on modified_on rates")
        d = day(item["date"])
        need(start <= d <= end and (prior is None or prior < d), "Duplicate, disordered or out-of-range NRB date.")
        prior = d
        published = civil_clock(item["published_on"], today)
        modified = civil_clock(item["modified_on"], today)
        rates = item["rates"]
        need(type(rates) is list and 1 <= len(rates) <= len(UNITS), "Invalid NRB rate count.")
        quotes = {}
        for rate in rates:
            rate = fields(rate, "currency buy sell")
            curr = fields(rate["currency"], "iso3 name unit")
            code = curr["iso3"]
            need(type(code) is str and code in UNITS and code not in quotes, "Unknown or duplicate currency.")
            unit = integer(curr["unit"], 1, 100)
            need(unit == UNITS[code], "Unexpected currency quote unit.")
            need(type(curr["name"]) is str and re.fullmatch(r"[A-Za-z][A-Za-z .()'-]{0,63}", curr["name"]),
                 "Unexpected currency name format.")
            prices = []
            for side in ("buy", "sell"):
                val = rate[side]
                need(type(val) is str and PRICE.fullmatch(val) is not None, "Invalid exact NRB decimal price.")
                prices.append(int(val.replace(".", "")))
            buy, sell = prices
            need(0 < buy <= sell, "Nonpositive or crossed NRB rates.")
            # 1/10/100 source units -> exact 1/10,000 NPR per ONE foreign currency unit.
            quotes[code] = {"unit": unit, "buy": rate["buy"], "sell": rate["sell"],
                            "buy_ticks": buy * (100 // unit), "sell_ticks": sell * (100 // unit)}
        count += len(quotes)
        rows.append({"day": d.isoformat(), "published": published, "modified": modified, "quotes": quotes})
    observed = {r["day"] for r in rows}
    return {"from": start.isoformat(), "to": end.isoformat(), "rows": rows, "quote_count": count,
            "missing_days": [(start + timedelta(days=i)).isoformat() for i in range(span)
                             if (start + timedelta(days=i)).isoformat() not in observed],
            "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}


def receipt(raw: bytes, reviewed_at: datetime) -> dict:
    """No raw values: only format, counts and provenance, no license/liveness claim."""
    checked = parse_reference(raw, reviewed_at)
    return {"schema": "quantai-nrb-reference-review-v1",
            **{k: v for k, v in checked.items() if k != "rows"},
            "observed_days": len(checked["rows"]),
            "currency_count": len({code for row in checked["rows"] for code in row["quotes"]}),
            "source_clock_utc_verified": False, "historical_as_issued_verified": False,
            "streaming_verified": False, "commercial_rights_verified": False,
            "scope": "Private daily reference format check; not an executable FX quote or live equity feed."}
