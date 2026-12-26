"""Generated separate return exports: exact native job and adversarial alignment."""
import json
from pathlib import Path

import pytest

from quantai import local_validation_sdk as sdk
from quantai import sdk_local_jobs as jobs
from quantai.paper.model import canonical
from quantai.research import external_strategy_validation as native
from quantai.research import separate_return_onboarding as onboard
from quantai.research.validation_change_control import digest

FIX = Path(__file__).parent/"fixtures"
NAMES = (
    "separate_return_strategy_synthetic.txt", "separate_return_benchmark_synthetic.txt",
    "separate_return_expected_dates_synthetic.txt", "separate_return_config_synthetic.json",
)


def pin(raw):
    return sdk.PinnedBytes(raw, digest(raw))


def generated():
    return tuple(pin((FIX/name).read_bytes()) for name in NAMES)


def replace_input(index, raw):
    values = list(generated())
    values[index] = pin(raw)
    return tuple(values)


def config_change(**updates):
    obj = json.loads(generated()[3].data)
    obj.update(updates)
    return pin(canonical(obj))


def test_generated_native_job_exact_token_and_expected_calendar(tmp_path):
    args = generated()
    output = tmp_path/"onboarded"
    info = onboard.prepare(*args, output)
    assert info["native_scoring_dispatched"] is False
    expected = (
        b"date,strategy_return,benchmark_return,turnover\n"
        b"2026-01-02,0.0100,0.002,0.10\n"
        b"2026-01-05,-2e-2,0.001,0.20\n"
        b"2026-01-07,0.0,-0.005,0\n"
        b"2026-01-08,3e-2,0.01,0.15\n"
    )
    assert (output/onboard.NORMALIZED).read_bytes() == expected
    body = json.loads((output/onboard.COMPLETE).read_bytes())
    assert body["matched_rows"] == 4 and body["omitted_nominal_weekdays"] == 1
    assert body["declared_fee_basis"] == "gross_before_reported_costs"
    assert not any(body["assertions"].values())
    assert onboard.verify(*args, output, info["onboarding_receipt_sha256"])["verified"]
    # The separate SDK job is explicitly invoked only in this generated test.
    job_out = tmp_path/"native-job"
    completed = jobs.run(output/onboard.MANIFEST, info["job_manifest_sha256"], job_out)
    assert jobs.verify(output/onboard.MANIFEST, info["job_manifest_sha256"], job_out,
                       completed["job_run_sha256"])["exact_local_recomputation"]
    assert (job_out/"job-0001-preflight.json").read_bytes() == (output/onboard.PREFLIGHT).read_bytes()
    expected_receipt = native.receipt_bytes(expected, basis="gross", clock="business_daily")
    row = json.loads((job_out/jobs.COMPLETE).read_bytes())["jobs"][0]
    assert row["native_receipt_sha256"] == digest(expected_receipt)
    assert row["status"] == "native_descriptive_receipt_completed"
    assert not (job_out/"job-0001-private-native.json").exists()


def test_two_compose_results_exact_no_source_mutation():
    inputs = generated()
    original = tuple(v.data for v in inputs)
    assert onboard.compose(*inputs) == onboard.compose(*inputs)
    assert tuple(v.data for v in inputs) == original


def test_crlf_converted_only_for_native_csv():
    a = generated()
    b = list(a)
    b[0] = pin(a[0].data.replace(b"\n", b"\r\n"))
    assert onboard.compose(*a)[0] == onboard.compose(*b)[0]
    assert onboard.compose(*a)[1] != onboard.compose(*b)[1]  # exact original source commitments


@pytest.mark.parametrize("index,old,new", [
    (0, b"2026-01-05", b"2026-01-02"),  # duplicate
    (1, b"2026-01-07", b"2026-01-06"),  # same count, wrong expected label
    (0, b"2026-01-05", b"2026-01-09"),  # out of order
    (1, b"2026-01-02", b"2026-01-03"),  # weekend
    (0, b"2026-01-02", b"2026-01-02T00:00:00Z"),  # timestamp not date
    (1, b"2026-01-07", b"2026-02-30"),  # invalid date
    (0, b"0.0100", b"1%"),  # no percentage coercion
    (0, b"0.0100", b""),  # missing return
    (0, b"0.0100", b"1e-400"),  # underflow
    (0, b"0.0100", b"-1"),  # invalid daily simple return
    (1, b"0.002", b"NaN"),  # nonfinite
    (0, b"0.10\n", b"-0.10\n"),  # invalid turnover
    (0, b"0.10\n", b"\n"),  # missing turnover
    (1, b"date,daily_simple_return", b"date,return_percent"),
    (2, b"2026-01-05", b"2026-01-02"),  # duplicate calendar
])
def test_hostile_source_cells_and_alignment(index, old, new):
    raw = generated()[index].data
    assert old in raw
    with pytest.raises(ValueError):
        onboard.compose(*replace_input(index, raw.replace(old, new, 1)))


@pytest.mark.parametrize("index", [0, 1, 2])
def test_missing_rows_never_inner_joined(index):
    raw = generated()[index].data
    altered = b"\n".join(raw.splitlines()[:-1])+b"\n"
    with pytest.raises(ValueError):
        onboard.compose(*replace_input(index, altered))


def test_all_sources_omitting_calendar_day_still_refused():
    args = list(generated())
    sets = [
        b"date,daily_simple_return,turnover\n2026-01-01,0.01,0\n2026-01-03,0.02,0\n",
        b"date,daily_simple_return\n2026-01-01,0.01\n2026-01-03,0.02\n",
        b"date\n2026-01-01\n2026-01-03\n",
    ]
    args[:3] = [pin(v) for v in sets]
    args[3] = config_change(clock="calendar_daily", calendar_policy="complete_utc_calendar_daily")
    with pytest.raises(ValueError):
        onboard.compose(*args)


def test_calendar_daily_contiguous_and_optional_turnover():
    args = list(generated())
    args[0] = pin(b"date,daily_simple_return\n2026-01-02,0.01\n2026-01-03,0.02\n")
    args[1] = pin(b"date,daily_simple_return\n2026-01-02,0.0\n2026-01-03,0.01\n")
    args[2] = pin(b"date\n2026-01-02\n2026-01-03\n")
    args[3] = config_change(clock="calendar_daily", calendar_policy="complete_utc_calendar_daily",
                            strategy_turnover="not_provided", strategy_basis="net", benchmark_basis="net",
                            strategy_fee_basis="net_after_reported_costs", benchmark_fee_basis="net_after_reported_costs",
                            strategy_external_cash_flows="already_source_adjusted_as_declared",
                            benchmark_external_cash_flows="already_source_adjusted_as_declared")
    files, raw = onboard.compose(*args)
    assert files[onboard.NORMALIZED].startswith(b"date,strategy_return,benchmark_return\n")
    result = json.loads(raw)
    assert result["matched_rows"] == 2 and result["omitted_nominal_weekdays"] is None
    assert result["turnover_declared"] is False and result["declared_basis"] == "net"


@pytest.mark.parametrize("change", [
    {"benchmark_basis": "net"}, {"benchmark_fee_basis": "net_after_reported_costs"},
    {"benchmark_external_cash_flows": "already_source_adjusted_as_declared"},
    {"return_units": "percent"}, {"timezone": "Asia/Kathmandu"},
    {"date_label_semantics": "local_market_session_date"}, {"calendar_policy": "infer_holidays"},
    {"source_authorization": "unknown_or_not_verified"}, {"strategy_turnover": "not_provided"},
])
def test_incompatible_declaration_blocks_manifest(change):
    args = (*generated()[:3], config_change(**change))
    with pytest.raises(ValueError):
        onboard.compose(*args)


def test_preflight_only_no_scoring_network_or_actual_native_job(monkeypatch):
    import socket
    def refuse(*args, **kwargs):
        pytest.fail("unexpected native scoring or network")
    monkeypatch.setattr(native, "validate_csv", refuse)
    monkeypatch.setattr(jobs, "run", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    files, raw = onboard.compose(*generated())
    assert json.loads(files[onboard.PREFLIGHT])["actual_native_validation_run"] is False
    assert json.loads(raw)["assertions"]["native_scoring_dispatched"] is False


def test_refusal_before_output_directory_creation(tmp_path):
    args = replace_input(1, generated()[1].data.replace(b"2026-01-07", b"2026-01-06"))
    out = tmp_path/"onboarded"
    with pytest.raises(ValueError):
        onboard.prepare(*args, out)
    assert not out.exists()


def test_immutable_output_and_verify_tamper(tmp_path):
    args = generated()
    out = tmp_path/"onboarded"
    result = onboard.prepare(*args, out)
    original = {f.name: f.read_bytes() for f in out.iterdir()}
    with pytest.raises(FileExistsError):
        onboard.prepare(*args, out)
    assert {f.name: f.read_bytes() for f in out.iterdir()} == original
    (out/onboard.MANIFEST).write_bytes(b"tampered")
    with pytest.raises(ValueError):
        onboard.verify(*args, out, result["onboarding_receipt_sha256"])


def test_independent_input_and_completion_pins(tmp_path):
    target = tmp_path/"strategy.txt"
    target.write_bytes(generated()[0].data)
    with pytest.raises(ValueError):
        onboard.read_input(target, "0"*64, native.MAX_BYTES)
    args = generated()
    result = onboard.prepare(*args, tmp_path/"onboarded")
    with pytest.raises(ValueError):
        onboard.verify(*args, tmp_path/"onboarded", "0"*64)
    assert result["onboarding_receipt_sha256"] != "0"*64
