"""Independent generated paper-only provider and durable dispatch safety checks."""
from __future__ import annotations

from copy import deepcopy

import pytest

from quantai.connected_paper import service
from quantai.connected_paper.fills import compare_fills
from quantai.connected_paper.journal import Journal
from quantai.connected_paper.provider import (
    DATA_HOST,
    PAPER_HOST,
    PaperConfig,
    PaperProvider,
    ProviderError,
    allowed_endpoint,
    normalize_quote,
    parse_json,
)

FRESH = "2027-01-04T15:00:00.123456789Z"
RECEIVED = "2027-01-04T15:00:01.123456789Z"
LATER = "2027-01-04T15:00:02.123456789Z"
DIGEST = "a" * 64
ORDER = {"client_order_id": "generated-intent", "symbol": "SPY", "qty": "2", "side": "buy",
         "type": "limit", "time_in_force": "day", "limit_price": "100.00", "extended_hours": False}
QUOTE = {"symbol": "SPY", "currency": "USD", "quote": {"bp": "99.99", "ap": "100.00", "bs": 2, "as": 2,
          "bx": "V", "ax": "V", "z": "B", "c": ["R"], "t": FRESH}}


@pytest.mark.parametrize("method,url,params,payload", [
    ("GET", DATA_HOST + "/v2/stocks/SPY/quotes/latest", {"feed": "iex", "currency": "USD"}, None),
    ("GET", PAPER_HOST + "/v2/account", None, None),
    ("GET", PAPER_HOST + "/v2/orders:by_client_order_id", {"client_order_id": "generated-intent"}, None),
    ("POST", PAPER_HOST + "/v2/orders", None, ORDER),
    ("DELETE", PAPER_HOST + "/v2/orders/generated-provider-id", None, None),
])
def test_exact_paper_allowlist(method, url, params, payload):
    assert allowed_endpoint(method, url, params, payload)


@pytest.mark.parametrize("method,url,params,payload", [
    ("POST", "https://api.alpaca.markets/v2/orders", None, ORDER),
    ("POST", PAPER_HOST + ".example.invalid/v2/orders", None, ORDER),
    ("POST", PAPER_HOST + ":443/v2/orders", None, ORDER),
    ("POST", PAPER_HOST + ":invalid/v2/orders", None, ORDER),
    ("POST", " " + PAPER_HOST + "/v2/orders", None, ORDER),
    ("POST", PAPER_HOST + "/v2/ord\ners", None, ORDER),
    ("POST", PAPER_HOST + "/v2/orders?", None, ORDER),
    ("POST", PAPER_HOST + "/v2/orders#", None, ORDER),
    ("POST", PAPER_HOST + "/v2/orders?x=1", None, ORDER),
    ("POST", PAPER_HOST + "/v2/orders", None, {**ORDER, "side": "sell"}),
    ("POST", PAPER_HOST + "/v2/orders", None, {**ORDER, "type": "market"}),
    ("POST", PAPER_HOST + "/v2/orders", None, {**ORDER, "qty": "0.5"}),
    ("POST", PAPER_HOST + "/v2/orders", None, {**ORDER, "qty": "100", "limit_price": "100.00"}),
    ("POST", PAPER_HOST + "/v2/orders", None, {**ORDER, "symbol": "BTC/USD"}),
    ("POST", PAPER_HOST + "/v2/orders", None, {**ORDER, "extended_hours": True}),
    ("POST", PAPER_HOST + "/v2/orders", None, {**ORDER, "extended_hours": 0}),
    ("POST", PAPER_HOST + "/v2/orders", None, {**ORDER, "qty": 2}),
    ("POST", PAPER_HOST + "/v2/orders", None, {**ORDER, "qty": "2.0"}),
    ("POST", PAPER_HOST + "/v2/orders", None, {**ORDER, "limit_price": "100"}),
    ("POST", PAPER_HOST + "/v2/orders", None, {**ORDER, "limit_price": "100.0"}),
    ("POST", PAPER_HOST + "/v2/orders", None, {**ORDER, "limit_price": "100.001"}),
    ("GET", DATA_HOST + "/v2/stocks/SPY/quotes/latest", {"feed": "sip", "currency": "USD"}, None),
    ("GET", DATA_HOST + "/v2/stocks/SPY/quotes/latest", {"feed": "iex", "currency": "EUR"}, None),
    ("GET", DATA_HOST + "/v2/stocks/SPY/quotes/latest", {"feed": "iex", "currency": "USD", "extra": "x"}, None),
    ("DELETE", "https://api.alpaca.markets/v2/orders/id", None, None),
])
def test_outside_allowlist_never_reaches_http(monkeypatch, method, url, params, payload):
    assert not allowed_endpoint(method, url, params, payload)
    provider = PaperProvider(PaperConfig("generated-key", "generated-secret"))
    try:
        def fail(*_args, **_kwargs):
            pytest.fail("Egress attempted outside paper-only allowlist")

        monkeypatch.setattr(provider._session, "request", fail)
        with pytest.raises(ProviderError):
            provider._request(method, url, params=params, payload=payload)
        assert provider._session.trust_env is False
    finally:
        provider.close()


@pytest.mark.parametrize("raw", [b'{"x":1,"x":2}', b'{"x":NaN}', b""])
def test_reject_bad_provider_json(raw):
    with pytest.raises(ValueError):
        parse_json(raw)


def test_nanosecond_reference_states():
    v = normalize_quote(QUOTE, "SPY", RECEIVED, DIGEST)
    assert v["age_ns"] == 10**9 and v["state"] == "fresh_reference"
    assert not v["execution_eligible"] and not v["redistribution_cleared"]
    assert normalize_quote(QUOTE, "SPY", "2027-01-04T15:00:31.123456790Z", DIGEST)["state"] == "withheld"
    assert normalize_quote(QUOTE, "SPY", "2027-01-04T15:00:00.123456788Z", DIGEST)["state"] == "withheld"
    invalid = deepcopy(QUOTE)
    invalid["quote"]["bs"] = 0
    assert normalize_quote(invalid, "SPY", RECEIVED, DIGEST)["state"] == "withheld"


class FakePaper:
    """All provider-shaped inputs are generated, not a real brokerage session."""

    def __init__(self):
        self.submit_calls = 0
        self.cancel_calls = 0
        self.account_id = "generated-account"
        self.order = None
        self.raise_dispatch = True

    def account(self):
        return ({"id": self.account_id, "currency": "USD", "status": "ACTIVE", "trading_blocked": False,
                 "account_blocked": False, "trade_suspended_by_user": False, "cash": "1000.00",
                 "equity": "1000.00"}, RECEIVED, DIGEST)

    def asset(self, ticker):
        return {"symbol": ticker, "class": "us_equity", "status": "active", "tradable": True}, RECEIVED, DIGEST

    def market_clock(self):
        return {"is_open": True, "timestamp": FRESH}, RECEIVED, DIGEST

    def find_order(self, _cid):
        return self.order, LATER, DIGEST

    def quote(self, ticker, max_age_seconds=15):
        return normalize_quote(QUOTE, ticker, RECEIVED, DIGEST, max_age_seconds=max_age_seconds)

    def submit_paper_buy(self, *_args):
        self.submit_calls += 1
        if self.raise_dispatch:
            raise ProviderError("generated ambiguous acknowledgement")
        return self.order, LATER, DIGEST

    def cancel_paper_order(self, _provider_id):
        self.cancel_calls += 1
        return None, LATER, DIGEST


def order_row(status="partially_filled", filled="1", at=FRESH):
    return {"id": "generated-provider-id", "client_order_id": ORDER["client_order_id"],
            "symbol": "SPY", "asset_class": "us_equity", "side": "buy", "type": "limit", "time_in_force": "day",
            "order_class": "simple", "extended_hours": False, "limit_price": "100.00", "qty": "2",
            "status": status, "filled_qty": filled, "updated_at": at}


def test_uncertain_attempt_reopen_partial_fill_cancel(monkeypatch, tmp_path):
    monkeypatch.setattr(service, "utc_now", lambda: RECEIVED)
    provider = FakePaper()
    path = tmp_path / "generated-paper.sqlite3"
    journal = Journal(path)
    cid = ORDER["client_order_id"]
    try:
        intent = service.stage(provider, journal, cid, "SPY", 2, "100.00")
        with pytest.raises(ValueError):
            service.dispatch(provider, journal, cid, {**intent, "shares": 3})
        assert provider.submit_calls == 0
        assert service.dispatch(provider, journal, cid, intent)["state"] == "dispatch_unknown"
        assert provider.submit_calls == 1
    finally:
        journal.close()
    journal = Journal(path)
    try:
        with pytest.raises(ValueError):
            service.dispatch(provider, journal, cid, intent)
        assert provider.submit_calls == 1
        assert service.reconcile_order(provider, journal, cid)["state"] == "unresolved"
        provider.account_id = "other-generated-account"
        with pytest.raises(ValueError):
            service.reconcile_order(provider, journal, cid)
        provider.account_id = "generated-account"
        provider.order = order_row()
        assert service.reconcile_order(provider, journal, cid)["observation"]["filled"] == 1
        assert service.cancel(provider, journal, cid, "generated-provider-id")["state"] == "cancel_unknown"
        assert provider.cancel_calls == 1
        with pytest.raises(ValueError):
            service.cancel(provider, journal, cid, "generated-provider-id")
        provider.order = order_row("canceled", "1", at=RECEIVED)
        assert service.reconcile_order(provider, journal, cid)["observation"]["status"] == "canceled"
        state, _, _ = journal.read()
        assert state[cid]["state"] == "terminal" and state[cid]["observation"]["filled"] == 1
        # A quantity agreement is not a reconciliation of actual cash.
        rows = [{"activity_type": "FILL", "id": "generated::fill", "order_id": "generated-provider-id",
                 "symbol": "SPY", "side": "buy", "type": "partial_fill", "qty": "1", "cum_qty": "1",
                 "leaves_qty": "1", "price": "99.99", "transaction_time": FRESH}]
        match = compare_fills(state, intent["account_scope"], rows, LATER)
        assert match["matched_orders"][0]["state"] == "quantity_agrees_on_page"
        assert not match["cash_or_settlement_verified"]
        assert compare_fills(state, intent["account_scope"], [], LATER)["matched_orders"][0]["state"] == "withheld"
        provider.order = order_row("filled", "2", at=LATER)
        with pytest.raises(ValueError):
            service.reconcile_order(provider, journal, cid)
    finally:
        journal.close()
