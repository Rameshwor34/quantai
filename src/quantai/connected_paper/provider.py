"""Bounded Alpaca Basic IEX observations and paper-account transport.

Credentials are loaded only when explicitly enabled by the local operator.
No redirect, environment proxy, paid feed fallback, or live trading host.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from urllib.parse import urlsplit

import requests

from quantai.quote_stream.model import clock

DATA_HOST = "https://data.alpaca.markets"
PAPER_HOST = "https://paper-api.alpaca.markets"
MAX_RESPONSE = 1024 * 1024
SYMBOL = re.compile(r"[A-Z][A-Z0-9.]{0,15}\Z")
TOKEN = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
AMOUNT = re.compile(r"-?(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,9})?\Z")


class ProviderError(RuntimeError):
    """Sanitized transport/response error; never includes provider body or keys."""


@dataclass(frozen=True)
class PaperConfig:
    key: str = field(repr=False)
    secret: str = field(repr=False)

    def __post_init__(self):
        if any(type(x) is not str or not x or not x.isascii() or not x.isprintable() or len(x)>256 for x in (self.key,self.secret)):
            raise ProviderError("Invalid local paper credential format.")

    @classmethod
    def from_env(cls) -> PaperConfig:
        if os.environ.get("QUANTAI_PAPER_PRIVATE_USE") != "I_ACCEPT_PERSONAL_PAPER_ONLY":
            raise ProviderError("Private paper-only entitlement must be explicitly declared.")
        key = os.environ.get("QUANTAI_ALPACA_PAPER_KEY", "")
        secret = os.environ.get("QUANTAI_ALPACA_PAPER_SECRET", "")
        if not key or not secret:
            raise ProviderError("Set paper-only credentials locally; never use live keys.")
        return cls(key, secret)


def symbol(value: str) -> str:
    if type(value) is not str or not SYMBOL.fullmatch(value):
        raise ValueError("US equity ticker required (uppercase, bounded characters).")
    return value


def token(value: str) -> str:
    if type(value) is not str or not TOKEN.fullmatch(value):
        raise ValueError("Invalid bounded client-order identifier.")
    return value


def amount(value: Any, *, positive: bool = False) -> Decimal:
    if type(value) not in (str, int, Decimal):
        raise ValueError("Expected exact decimal value.")
    text = str(value)
    if not AMOUNT.fullmatch(text):
        raise ValueError("Decimal out of scope.")
    number = Decimal(text)
    if positive and number <= 0:
        raise ValueError("Positive decimal required.")
    return number


def _pairs(pairs: list[tuple[str, Any]]) -> dict:
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("Duplicate JSON field.")
        out[key] = value
    return out


def _invalid_constant(_: str) -> None:
    raise ValueError("Nonfinite JSON number.")


def parse_json(raw: bytes) -> Any:
    if not 0 < len(raw) <= MAX_RESPONSE:
        raise ValueError("Invalid response length.")
    return json.loads(raw, parse_float=Decimal, parse_constant=_invalid_constant, object_pairs_hook=_pairs)


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def allowed_endpoint(method: str, url: str, params, payload) -> bool:
    """Independently fence transport to the free market feed and paper endpoints."""
    if type(url) is not str or type(method) is not str or not url.isascii() or not url.isprintable():
        return False
    try:
        u = urlsplit(url)
        port = u.port
    except ValueError:
        return False
    # Reject normalization (leading spaces, empty query/fragment delimiters,
    # or control characters) rather than relying on transport URL rewriting.
    if (u.scheme != "https" or u.username or u.password or port is not None
            or url != f"https://{u.netloc}{u.path}" or u.query or u.fragment):
        return False
    if u.netloc=="data.alpaca.markets":
        m=re.fullmatch(r"/v2/stocks/([A-Z][A-Z0-9.]{0,15})/quotes/latest",u.path)
        return method=="GET" and m is not None and params=={"feed":"iex","currency":"USD"} and payload is None
    if u.netloc!="paper-api.alpaca.markets":
        return False
    if method=="GET" and payload is None:
        if u.path in {"/v2/account","/v2/clock","/v2/positions"} or re.fullmatch(r"/v2/assets/[A-Z][A-Z0-9.]{0,15}",u.path):
            return params is None
        if u.path=="/v2/orders":
            return params=={"status":"all","limit":100,"direction":"desc","nested":"false"}
        if u.path=="/v2/orders:by_client_order_id":
            return type(params) is dict and set(params)=={"client_order_id"} and type(params["client_order_id"]) is str and TOKEN.fullmatch(params["client_order_id"]) is not None
        if u.path=="/v2/account/activities/FILL":
            return params=={"page_size":100,"direction":"desc"}
    if method=="POST" and u.path=="/v2/orders" and params is None and type(payload) is dict:
        if set(payload)!={"client_order_id","symbol","qty","side","type","time_in_force","limit_price","extended_hours"}:
            return False
        if ((payload["side"], payload["type"], payload["time_in_force"]) != ("buy", "limit", "day")
                or payload["extended_hours"] is not False
                or type(payload["qty"]) is not str or not re.fullmatch(r"[1-9][0-9]{0,2}", payload["qty"])
                or type(payload["limit_price"]) is not str
                or not re.fullmatch(r"(?:0|[1-9][0-9]{0,11})\.[0-9]{2}", payload["limit_price"])):
            return False
        try:
            token(payload["client_order_id"])
            symbol(payload["symbol"])
            qty=amount(payload["qty"],positive=True)
            limit=amount(payload["limit_price"],positive=True)*100
            return qty==qty.to_integral_value() and 1<=qty<=100 and limit==limit.to_integral_value() and qty*limit<=100_000
        except ValueError:
            return False
    return method=="DELETE" and re.fullmatch(r"/v2/orders/[A-Za-z0-9_-]{1,64}",u.path) is not None and params is None and payload is None


class PaperProvider:
    def __init__(self, config: PaperConfig):
        self._config = config
        self._session = requests.Session()
        self._session.trust_env = False
        self._last_request = 0.0

    def close(self) -> None:
        self._session.close()

    def _request(self, method: str, url: str, *, params=None, payload=None, missing_ok=False) -> tuple[Any, str, str]:
        if not allowed_endpoint(method,url,params,payload):
            raise ProviderError("Endpoint outside free IEX/private paper allowlist.")
        headers = {"APCA-API-KEY-ID": self._config.key, "APCA-API-SECRET-KEY": self._config.secret,
                   "Accept": "application/json", "Accept-Encoding": "identity"}
        # Explicitly bound the single-user request pace; no retries or polling.
        pause = 0.5 - (time.monotonic() - self._last_request)
        if pause > 0:
            time.sleep(pause)
        self._last_request = started = time.monotonic()
        try:
            with self._session.request(method, url, headers=headers, params=params, json=payload,
                                       timeout=(5, 10), allow_redirects=False, stream=True) as response:
                if response.status_code == 404 and missing_ok:
                    return None, utc_now(), ""
                if response.status_code == 204 and method == "DELETE":
                    return None, utc_now(), hashlib.sha256(b"").hexdigest()
                if response.status_code not in (200, 201):
                    raise ProviderError(f"Provider returned HTTP {response.status_code}; no fallback.")
                buffer = bytearray()
                for chunk in response.iter_content(16384):
                    buffer.extend(chunk)
                    if len(buffer) > MAX_RESPONSE or time.monotonic() - started > 20:
                        raise ProviderError("Provider response exceeded bounds.")
                raw = bytes(buffer)
                return parse_json(raw), utc_now(), hashlib.sha256(raw).hexdigest()
        except (requests.RequestException, ValueError, RecursionError, UnicodeError):
            raise ProviderError("Provider transport or JSON validation failed; no retry.") from None

    def quote(self, ticker: str, *, max_age_seconds: int = 30) -> dict:
        ticker = symbol(ticker)
        data, received, digest = self._request("GET", f"{DATA_HOST}/v2/stocks/{ticker}/quotes/latest",
                                              params={"feed": "iex", "currency": "USD"})
        return normalize_quote(data, ticker, received, digest, max_age_seconds=max_age_seconds)

    def account(self) -> tuple[Any, str, str]:
        return self._request("GET", PAPER_HOST + "/v2/account")

    def asset(self, ticker: str) -> tuple[Any, str, str]:
        return self._request("GET", PAPER_HOST + "/v2/assets/" + symbol(ticker))

    def market_clock(self) -> tuple[Any, str, str]:
        return self._request("GET", PAPER_HOST + "/v2/clock")

    def positions(self) -> tuple[Any, str, str]:
        return self._request("GET", PAPER_HOST + "/v2/positions")

    def orders(self) -> tuple[Any, str, str]:
        return self._request("GET", PAPER_HOST + "/v2/orders",
                             params={"status": "all", "limit": 100, "direction": "desc", "nested": "false"})

    def submit_paper_buy(self, client_id: str, ticker: str, shares: int, limit_cents: int) -> tuple[Any, str, str]:
        # Fixed paper host; this deliberately does not support live, market, sell, leverage or crypto.
        if type(shares) is not int or not 1 <= shares <= 100 or type(limit_cents) is not int or not 1 <= limit_cents or shares * limit_cents > 100_000:
            raise ValueError("Outside whole-share paper buy prototype bounds.")
        payload = {"client_order_id": token(client_id), "symbol": symbol(ticker), "qty": str(shares),
                   "side": "buy", "type": "limit", "time_in_force": "day",
                   "limit_price": f"{limit_cents // 100}.{limit_cents % 100:02}", "extended_hours": False}
        return self._request("POST", PAPER_HOST + "/v2/orders", payload=payload)
    def cancel_paper_order(self, provider_id: str) -> tuple[Any, str, str]:
        return self._request("DELETE", PAPER_HOST + "/v2/orders/" + token(provider_id))

    def fill_activities(self) -> tuple[Any, str, str]:
        return self._request("GET", PAPER_HOST + "/v2/account/activities/FILL",
                             params={"page_size": 100, "direction": "desc"})
    def find_order(self, client_id: str) -> tuple[Any, str, str]:
        return self._request("GET", PAPER_HOST + "/v2/orders:by_client_order_id",
                             params={"client_order_id": token(client_id)}, missing_ok=True)


def normalize_quote(data: Any, ticker: str, received: str, digest: str, *, max_age_seconds: int = 30) -> dict:
    ticker = symbol(ticker)
    if type(max_age_seconds) is not int or not 1 <= max_age_seconds <= 60:
        raise ValueError("Quote age threshold must be 1-60 seconds.")
    if type(data) is not dict or data.get("symbol") != ticker or data.get("currency", "USD") != "USD":
        raise ValueError("Provider symbol or denomination mismatch.")
    q = data.get("quote")
    if type(q) is not dict:
        raise ValueError("Missing quote.")
    bid, ask = amount(q.get("bp")), amount(q.get("ap"))
    if min(bid, ask) < 0 or bid > ask:
        raise ValueError("Negative or crossed displayed prices.")
    bs, size = q.get("bs"), q.get("as")
    if any(type(x) is not int or not 0 <= x <= 2**32 - 1 for x in (bs, size)):
        raise ValueError("Invalid displayed share size.")
    if any(type(q.get(k)) is not str or not re.fullmatch(r"[A-Z0-9]{1,4}", q[k]) for k in ("bx", "ax", "z")):
        raise ValueError("Missing or invalid exchange and tape identifiers.")
    flags = q.get("c")
    if type(flags) is not list or len(flags) > 16 or any(type(x) is not str or len(x) > 8 or not x.isascii() for x in flags):
        raise ValueError("Quote condition flags invalid.")
    at_ns, at = clock(q.get("t"))
    received_ns, received = clock(received)
    age_ns = received_ns - at_ns
    reasons = []
    if age_ns < 0 or age_ns > max_age_seconds * 10**9:
        reasons.append("Quote was future-dated or stale at receipt.")
    if min(bid, ask) == 0 or min(bs, size) == 0:
        reasons.append("No active two-sided displayed price and size.")
    if age_ns >= 0 and age_ns <= max_age_seconds * 10**9 and not reasons:
        state = "fresh_reference"
    else:
        state = "withheld"
    return {"provider": "alpaca", "feed": "iex", "coverage": "single_venue_not_nbbo", "currency": "USD",
            "symbol": ticker, "event_at": at, "received_at": received, "age_ns": age_ns,
            "bid": str(bid), "ask": str(ask), "bid_size": bs, "ask_size": size,
            "bid_exchange": q["bx"], "ask_exchange": q["ax"], "tape": q["z"], "conditions": flags,
            "payload_sha256": digest, "state": state, "reasons": reasons,
            "execution_eligible": False, "redistribution_cleared": False}
