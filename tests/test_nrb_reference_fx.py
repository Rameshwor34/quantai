"""Generated fixtures only; the actual NRB response is never committed."""
import copy
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from quantai.data.nrb_reference_fx import MAX_BYTES, parse_reference, receipt

FIXTURE = Path("apps/web/tests/fixtures/nrb_reference_generated.json").read_bytes()
NOW = datetime(2026, 12, 31, 18, 15, tzinfo=UTC)  # Jan 1 Nepal civil date
OBJ = json.loads(FIXTURE)


def test_exact_normalization_and_missing():
    r = parse_reference(FIXTURE, NOW)
    assert r["quote_count"] == 7
    assert r["missing_days"] == ["2026-12-30"]
    assert r["rows"][0]["quotes"]["INR"] == {
        "unit": 100, "buy": "120.01", "sell": "120.18", "buy_ticks": 12001, "sell_ticks": 12018,
    }
    assert r["rows"][0]["quotes"]["JPY"]["buy_ticks"] == 7230
    assert r["rows"][0]["quotes"]["USD"]["buy_ticks"] == 481100
    assert "KRW" not in r["rows"][1]["quotes"]
    summary = receipt(FIXTURE, NOW)
    assert summary["currency_count"] == 4 and summary["observed_days"] == 2
    assert not summary["commercial_rights_verified"] and not summary["streaming_verified"]
    assert not summary["source_clock_utc_verified"] and "rows" not in summary
    normalized = {k: v for k, v in r.items() if k not in {"sha256", "bytes"}}
    assert hashlib.sha256(json.dumps(normalized, sort_keys=True, separators=(",", ":")).encode()).hexdigest() == (
        "8c3acc38c8d29695ff2cac5cbc513448f9d44a39716584c26cbdf0155df0e795"
    )


@pytest.mark.parametrize(("path", "value"), [
    (("status", "code"), 400), (("status", "code"), True),
    (("errors", "validation"), []), (("params", "page"), "2"),
    (("params", "per_page"), "2"), (("params", "per_page"), "31\n"),
    (("params", "from"), "2026-02-30"), (("params", "to"), "2027-01-02"),
    (("params", "to"), "2026-12-28"), (("params", "from"), "2026-11-29"),
    (("pagination", "total"), 3), (("pagination", "pages"), 2),
    (("pagination", "links", "next"), "https://example.invalid"),
    (("pagination", "per_page"), 10),
    (("data", "payload", 1, "date"), "2026-12-29"),
    (("data", "payload", 0, "published_on"), "2026-12-29 24:00:00"),
    (("data", "payload", 0, "modified_on"), "2027-01-02 00:00:00"),
    (("data", "payload", 0, "rates", 1, "currency", "unit"), 1),
    (("data", "payload", 0, "rates", 1, "currency", "iso3"), "USD"),
    (("data", "payload", 0, "rates", 0, "currency", "iso3"), "BTC"),
    (("data", "payload", 0, "rates", 0, "currency", "name"), "Bad\n"),
    (("data", "payload", 0, "rates", 0, "buy"), "0.00"),
    (("data", "payload", 0, "rates", 0, "buy"), "48.151"),
    (("data", "payload", 0, "rates", 0, "buy"), "49.00"),
    (("data", "payload", 0, "rates", 0, "buy"), "48.11\n"),
    (("data", "payload", 0, "rates", 0, "buy"), 48.11),
    (("data", "payload", 0, "rates", 0, "buy"), "1e2"),
    (("data", "payload", 0, "rates"), []),
])
def test_rejected_changes(path, value):
    obj = copy.deepcopy(OBJ)
    node = obj
    for k in path[:-1]:
        node = node[k]
    node[path[-1]] = value
    with pytest.raises(ValueError):
        parse_reference(json.dumps(obj).encode(), NOW)


@pytest.mark.parametrize("raw", [
    b"", b" " * (MAX_BYTES + 1), b"\xef\xbb\xbf" + FIXTURE, b"\xff",
    FIXTURE.replace(b'"code": 200', b'"code": 200, "c\\u006fde": 200'),
    FIXTURE.replace(b'"unit": 100', b'"unit": 1e2'),
    FIXTURE.replace(b'"code": 200', b'"code": NaN'),
    FIXTURE.replace(b'"status":', b'"constructor": {}, "status":'),
    FIXTURE + b"[]",
])
def test_hostile_json(raw):
    with pytest.raises(ValueError):
        parse_reference(raw, NOW)


def test_nepal_civil_date_boundary():
    obj = copy.deepcopy(OBJ)
    obj["params"]["to"] = "2027-01-01"
    raw = json.dumps(obj).encode()
    assert parse_reference(raw, NOW)["missing_days"] == ["2026-12-30", "2027-01-01"]
    with pytest.raises(ValueError):
        parse_reference(raw, datetime(2026, 12, 31, 18, 14, 59, tzinfo=UTC))


def test_private_probe_exact_request_and_no_overwrite(monkeypatch, tmp_path):
    from email.message import Message

    from scripts import probe_nrb_reference_fx as cli

    calls = []

    class Response:
        status = 200
        headers = Message()
        headers["Content-Type"] = "application/json"

        def __init__(self, url):
            self.url = url

        def geturl(self):
            return self.url

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, bound):
            assert bound == MAX_BYTES + 1
            return FIXTURE

    class Opener:
        def open(self, req, timeout):
            assert req.full_url == (
                "https://www.nrb.org.np/api/forex/v1/rates?page=1&per_page=31&from=2026-12-29&to=2026-12-31"
            )
            assert req.get_method() == "GET" and req.get_header("Accept") == "application/json"
            assert not req.has_header("Authorization") and timeout == 15
            calls.append(req.full_url)
            return Response(req.full_url)

    def build(*handlers):
        assert isinstance(handlers[0], cli.NoRedirect)
        assert handlers[0].redirect_request() is None
        return Opener()

    monkeypatch.setattr(cli.urllib.request, "build_opener", build)
    # Freeze only the CLI's wall clock, avoiding date-sensitive CI.
    class FixedClock:
        @staticmethod
        def now(_tz):
            return NOW

    monkeypatch.setattr(cli, "datetime", FixedClock)
    assert not cli.probe("2026-12-29", "2026-12-31")["raw_saved_locally_by_request"]
    out = tmp_path / "private.nrb-reference.json"
    assert cli.probe("2026-12-29", "2026-12-31", out)["raw_saved_locally_by_request"]
    assert out.read_bytes() == FIXTURE
    with pytest.raises(ValueError):
        cli.probe("2026-12-29", "2026-12-31", out)
    assert len(calls) == 2
    assert out.read_bytes() == FIXTURE


@pytest.mark.parametrize("start,end", [("2026-11-01", "2026-12-31"), ("2027-01-02", "2027-01-03"),
                                      ("2026-12-31", "2026-12-29"), ("2026-02-30", "2026-03-01")])
def test_before_network_range_refusal(monkeypatch, start, end):
    from scripts import probe_nrb_reference_fx as cli

    class FixedClock:
        @staticmethod
        def now(_tz):
            return NOW

    monkeypatch.setattr(cli, "datetime", FixedClock)

    def no_network(*_args):
        pytest.fail("Invalid range reached network setup")

    monkeypatch.setattr(cli.urllib.request, "build_opener", no_network)
    with pytest.raises(ValueError):
        cli.probe(start, end)
