"""Generated contract checks; never make a network request in automated tests."""
import copy
import json
from datetime import UTC, datetime

import pytest

from scripts.probe_twelvedata_trial import MAX_BYTES, receipt

NOW = datetime(2027, 1, 1, 3, 15, tzinfo=UTC)
AAPL = {"status": "ok", "meta": {"symbol": "AAPL", "interval": "1day",
        "currency": "USD", "exchange_timezone": "America/New_York", "exchange": "NASDAQ",
        "mic_code": "XNGS", "type": "Common Stock"}, "values": [
        {"datetime": "2026-12-31", "open": "1.10", "high": "1.20", "low": "1.10", "close": "1.20", "volume": "5"},
        {"datetime": "2026-12-30", "open": "1.00", "high": "1.20", "low": "0.90", "close": "1.10", "volume": "4"},
    ]}
BTC = {"status": "ok", "meta": {"symbol": "BTC/USD", "interval": "1day", "exchange": "Binance",
       "currency_base": "Bitcoin", "currency_quote": "US Dollar", "type": "Digital Currency"},
       "values": [{k: v for k, v in row.items() if k != "volume"} for row in AAPL["values"]]}


def raw(obj):
    return json.dumps(obj).encode()


@pytest.mark.parametrize("source,symbol,volume", [(AAPL, "AAPL", True), (BTC, "BTC/USD", False)])
def test_redacted_probe(source, symbol, volume):
    r = receipt(raw(source), symbol, NOW)
    assert r["admitted_rows"] == 2
    assert r["volume_field_present"] == volume
    assert r["same_civil_date_rows_not_final"] == (1 if volume else 0)
    assert r["raw_or_price_export"] is False and not r["commercial_rights_verified"]
    assert "values" not in r and "open" not in r and "close" not in r
    assert "1.20" not in json.dumps(r)


@pytest.mark.parametrize("key,bad", [("open", "0"), ("close", "5"), ("low", "1.21"),
                                     ("high", "NaN"), ("volume", "-1"), ("datetime", "2027-01-02"),
                                     ("datetime", "2026-12-27"), ("close", 1.2), ("open", "1e1")])
def test_reject_bad_rows(key, bad):
    value = copy.deepcopy(AAPL)
    value["values"][0][key] = bad
    with pytest.raises(ValueError):
        receipt(raw(value), "AAPL", NOW)


@pytest.mark.parametrize("key,bad", [("symbol", "SPY"), ("interval", "1min"), ("currency", "EUR"),
                                     ("exchange_timezone", "UTC"), ("mic_code", "UNKNOWN")])
def test_reject_bad_identity(key, bad):
    value = copy.deepcopy(AAPL)
    value["meta"][key] = bad
    with pytest.raises(ValueError):
        receipt(raw(value), "AAPL", NOW)


def test_unfinalized_crypto_current_utc_day_and_missing_volume():
    value = copy.deepcopy(BTC)
    value["values"][0]["datetime"] = "2027-01-01"
    r = receipt(raw(value), "BTC/USD", NOW)
    assert r["same_civil_date_rows_not_final"] == 1 and not r["volume_field_present"]
    assert not r["historical_as_issued_verified"]


def test_no_duplicate_dates_keys_size_or_error_response():
    value = copy.deepcopy(AAPL)
    value["values"][1]["datetime"] = value["values"][0]["datetime"]
    for data in (raw(value), b'{"status":"ok","status":"error"}', b" " * (MAX_BYTES+1),
                 b'{"status":"error","code":429,"message":"rate limit"}', b"\xff"):
        with pytest.raises(ValueError):
            receipt(data, "AAPL", NOW)


def test_probe_bounded_request_and_redacted_output(monkeypatch):
    from email.message import Message

    from scripts import probe_twelvedata_trial as trial

    calls = []

    class Response:
        status = 200
        headers = Message()
        headers["Content-Type"] = "application/json"

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def geturl(self):
            return calls[-1][0].full_url

        def read(self, n):
            assert n == MAX_BYTES + 1
            return raw(AAPL)

    class Opener:
        def open(self, request, timeout):
            calls.append((request, timeout))
            return Response()

    monkeypatch.setattr(trial.urllib.request, "build_opener", lambda *_args: Opener())
    out = trial.probe("AAPL")
    assert len(calls) == 1
    request, timeout = calls[0]
    assert timeout == 15 and request.get_method() == "GET"
    assert request.full_url == trial.BASE + "?symbol=AAPL&interval=1day&outputsize=5&apikey=demo"
    assert dict(request.header_items()) == {"Accept": "application/json"}
    assert out["raw_or_price_export"] is False


def test_no_redirect_and_unsupported_symbol():
    from scripts import probe_twelvedata_trial as trial

    assert trial.NoRedirect().redirect_request(None, None, None, 302, None, "https://elsewhere.invalid") is None
    with pytest.raises(ValueError, match="unsupported trial symbol"):
        trial.probe("not-a-trial-symbol")
