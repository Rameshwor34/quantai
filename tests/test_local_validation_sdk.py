"""Native parity and privacy controls using generated inputs only."""
import json
from dataclasses import replace
from pathlib import Path

import pytest

from quantai import local_validation_sdk as sdk
from quantai.multicurrency import intake as portfolio
from quantai.paper.model import canonical
from quantai.research import cross_family_preflight as preflight
from quantai.research import executed_fill_intake as fill
from quantai.research import external_forecast_validation as forecast
from quantai.research import external_strategy_validation as strategy

FIX = Path(__file__).parent / "fixtures"
NAMES = {
    "strategy": "import_preflight_strategy_synthetic.txt",
    "forecast": "external_forecasts_synthetic.txt",
    "portfolio": "private_portfolio_table_native_synthetic.json",
    "fill": "executed_fill_ledger_synthetic.json",
}


def pin(raw):
    return sdk.PinnedBytes(raw, sdk.sha256(raw))


def input_pair(family):
    source = pin((FIX / NAMES[family]).read_bytes())
    meta = pin((FIX / f"import_preflight_{family}_metadata_synthetic.json").read_bytes())
    return source, meta


def generated(family):
    source, meta = input_pair(family)
    d = json.loads(meta.data)["declarations"]
    if family == "strategy":
        req = sdk.StrategyRequest(source, d["basis"], d["clock"])
        raw = strategy.receipt_bytes(source.data, basis=d["basis"], clock=d["clock"])
        result, verify = sdk.run_strategy(req), sdk.verify_strategy
    elif family == "forecast":
        req = sdk.ForecastRequest(source, d["horizon_minutes"], d["as_of_utc"], d["block_length_issue_clusters"])
        raw = forecast.receipt_bytes(source.data, horizon_minutes=d["horizon_minutes"], as_of=d["as_of_utc"],
                                     block_length=d["block_length_issue_clusters"])
        result, verify = sdk.run_forecast(req), sdk.verify_forecast
    elif family == "portfolio":
        req = sdk.PortfolioRequest(source)
        raw = portfolio.receipt_bytes(source.data)
        result, verify = sdk.run_portfolio(req), sdk.verify_portfolio
    else:
        req = sdk.FillRequest(source)
        raw = fill.receipt_bytes(source.data, expected_source_sha256=source.expected_sha256)
        result, verify = sdk.run_fill(req), sdk.verify_fill
    return req, raw, result, verify


@pytest.mark.parametrize("family", NAMES)
def test_complete_native_byte_parity(family):
    req, raw, result, verify = generated(family)
    assert result.receipt == raw
    assert result.receipt_sha256 == sdk.sha256(raw)
    actual = verify(req, pin(raw))
    assert actual.receipt == raw and actual.verification == "exact_recomputed_receipt_identity"
    body = json.loads(actual.redacted_summary())
    assert body["family"] == family and not any(body["claims"].values())


@pytest.mark.parametrize("family", NAMES)
def test_preflight_parity_no_dispatch(family, monkeypatch):
    source, metadata = input_pair(family)
    raw = preflight.receipt_bytes(source.data, expected_family=family, metadata=metadata.data,
                                  expected_source_sha256=source.expected_sha256,
                                  expected_metadata_sha256=metadata.expected_sha256)
    def fail(*a, **kw):
        pytest.fail("native scoring or valuation dispatched by preflight")
    for module, name in ((portfolio, "validate_portfolio"), (fill, "reconcile"),
                         (strategy, "validate_csv"), (forecast, "validate_forecasts")):
        monkeypatch.setattr(module, name, fail)
    req = sdk.PreflightRequest(family, source, metadata)
    result = sdk.run_preflight(req)
    assert result.receipt == raw
    assert result.result_kind == "parser_diagnostics_only"
    assert sdk.verify_preflight(req, pin(raw)).receipt == raw


def test_change_control_native_parity(tmp_path):
    # Reuses exact existing generated change-control test helper, not customer data.
    from runpy import run_path

    from quantai.research import validation_change_control as change
    helper = run_path(str(Path(__file__).parent / "test_validation_change_control.py"))["make_case"]
    a, p1, b, p2, _ = helper(tmp_path)
    req = sdk.ChangeControlRequest(a, p1, b, p2)
    raw = change.receipt_bytes(a, p1, b, p2)
    result = sdk.run_change_control(req)
    assert result.receipt == raw
    assert result.status == "history_packaged_no_pooled_decision"
    assert sdk.verify_change_control(req, pin(raw)).receipt == raw


@pytest.mark.parametrize("value", [b"", bytearray(b"x"), "x", b"x"*(1024*1024+1)])
def test_source_bound_and_types(value):
    with pytest.raises(sdk.LocalValidationError) as exc:
        sdk.PinnedBytes(value, "0"*64)
    assert exc.value.code == "source_bounds"


@pytest.mark.parametrize("bad", ["0"*64, "A"*64, "x", None])
def test_pins_strict(bad):
    with pytest.raises(sdk.LocalValidationError) as exc:
        sdk.PinnedBytes(b"x", bad)
    assert exc.value.code == "pin_mismatch"


def test_typed_request_no_automatic_dispatch():
    source, _ = input_pair("strategy")
    with pytest.raises(sdk.LocalValidationError) as exc:
        sdk.run_portfolio(sdk.StrategyRequest(source, "net", "calendar_daily"))
    assert exc.value.code == "invalid_request"
    with pytest.raises(sdk.LocalValidationError) as exc:
        sdk.run_strategy({"source": source, "basis": "net", "clock": "calendar_daily"})
    assert exc.value.code == "invalid_request"


@pytest.mark.parametrize("basis,clock", [("NET", "calendar_daily"), ("net", "x"), (True, "calendar_daily")])
def test_invalid_strategy_declarations(basis, clock):
    source, _ = input_pair("strategy")
    with pytest.raises(sdk.LocalValidationError) as exc:
        sdk.run_strategy(sdk.StrategyRequest(source, basis, clock))
    assert exc.value.code == "invalid_declarations"


@pytest.mark.parametrize("horizon,utc,block", [(True, "2024-01-17T02:00:00Z", 2),
                                               (60, "private_clock", 2), (60, "2024-01-17T02:00:00Z", False)])
def test_invalid_forecast_declarations(horizon, utc, block):
    source, _ = input_pair("forecast")
    with pytest.raises(sdk.LocalValidationError) as exc:
        sdk.run_forecast(sdk.ForecastRequest(source, horizon, utc, block))
    assert exc.value.code == "invalid_declarations"
    assert "private_clock" not in str(exc.value) and exc.value.__suppress_context__


def test_bad_native_input_sanitized():
    req = sdk.StrategyRequest(pin(b"PRIVATE_INVALID_VALUE"), "net", "calendar_daily")
    with pytest.raises(sdk.LocalValidationError) as exc:
        sdk.run_strategy(req)
    assert exc.value.code == "native_rejected"
    assert "PRIVATE_INVALID_VALUE" not in str(exc.value)
    assert exc.value.__suppress_context__


def test_receipt_changed_after_new_pin_rejected():
    req, raw, _, verify = generated("strategy")
    with pytest.raises(sdk.LocalValidationError) as exc:
        verify(req, pin(raw + b" "))
    assert exc.value.code == "receipt_mismatch"


def test_invalid_verify_input_before_scoring(monkeypatch):
    source, _ = input_pair("strategy")
    monkeypatch.setattr(strategy, "receipt_bytes", lambda *a, **kw: pytest.fail("scoring run"))
    with pytest.raises(sdk.LocalValidationError) as exc:
        sdk.verify_strategy(sdk.StrategyRequest(source, "net", "calendar_daily"), b"bad")
    assert exc.value.code == "invalid_request"


def test_missing_portfolio_support_status():
    source, _ = input_pair("portfolio")
    doc = json.loads(source.data)
    doc["positions"][0]["mark"] = None
    result = sdk.run_portfolio(sdk.PortfolioRequest(pin(canonical(doc))))
    assert result.status == "support_withheld"
    assert json.loads(result.redacted_summary())["status"] == "support_withheld"


def test_preflight_blocked_not_exception():
    req = sdk.PreflightRequest("strategy", pin(b"PRIVATE_UNKNOWN"))
    result = sdk.run_preflight(req)
    assert result.status == "blocked"
    assert b"PRIVATE_UNKNOWN" not in result.redacted_summary()


def test_save_and_redacted_exact(tmp_path):
    req, raw, result, _ = generated("strategy")
    private = tmp_path / "receipt.json"
    redacted = tmp_path / "summary.json"
    sdk.save_private_receipt(result, private)
    sdk.save_redacted_summary(result, redacted)
    assert private.read_bytes() == raw and redacted.read_bytes() == result.redacted_summary()
    for data in (b"2026-01-02", b"0.005", b"calendar_daily", req.source.expected_sha256.encode()):
        assert data not in redacted.read_bytes()
        assert data.decode() not in repr(req.source)
    assert "receipt=" not in repr(result)
    for action, dest in ((sdk.save_private_receipt, private), (sdk.save_redacted_summary, redacted)):
        with pytest.raises(sdk.LocalValidationError) as exc:
            action(result, dest)
        assert exc.value.code == "destination_exists"
    body = json.loads(redacted.read_bytes())
    claimed = body.pop("content_sha256")
    assert claimed == sdk.sha256(canonical(body))


def test_forged_status_redaction_refused():
    _, _, result, _ = generated("portfolio")
    with pytest.raises(sdk.LocalValidationError):
        replace(result, status="PRIVATE_SECRET").redacted_summary()
    with pytest.raises(sdk.LocalValidationError):
        replace(result, status="support_withheld").redacted_summary()


def test_file_read_bounded_pin(tmp_path):
    source, _ = input_pair("strategy")
    target = tmp_path / "source.txt"
    target.write_bytes(source.data)
    assert sdk.PinnedBytes.read(target, source.expected_sha256) == source
    with pytest.raises(sdk.LocalValidationError) as exc:
        sdk.PinnedBytes.read(target, source.expected_sha256, limit=1)
    assert exc.value.code == "invalid_local_path"
    with pytest.raises(sdk.LocalValidationError):
        sdk.PinnedBytes.read(target, "0"*64)


def test_forecast_support_withheld():
    source, _ = input_pair("forecast")
    first = b"\n".join(source.data.splitlines()[:2]) + b"\n"
    result = sdk.run_forecast(sdk.ForecastRequest(pin(first), 60, "2024-01-01T00:30:00Z", 2))
    assert result.status == "support_withheld"
    assert json.loads(result.redacted_summary())["status"] == "support_withheld"


def test_ledger_mismatch_not_success():
    source, _ = input_pair("fill")
    doc = json.loads(source.data)
    doc["closing"]["cash"] = "1"
    result = sdk.run_fill(sdk.FillRequest(pin(canonical(doc))))
    assert result.status == "reconciliation_blocked"
    assert json.loads(result.redacted_summary())["status"] == "reconciliation_blocked"


def test_local_only_workflows_do_not_open_network(monkeypatch):
    import socket
    def refuse(*args, **kwargs):
        pytest.fail("unexpected network interaction")
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)
    for family in NAMES:
        req, raw, result, verify = generated(family)
        assert verify(req, pin(raw)).receipt == result.receipt
