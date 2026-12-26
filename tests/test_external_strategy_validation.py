"""Synthetic-only external strategy admission and aggregate validation controls."""
from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
from itertools import pairwise
from pathlib import Path

import pytest

from quantai.research.external_strategy_validation import (
    BASE_HEADER,
    COST_BPS,
    MAX_BYTES,
    MAX_ROWS,
    SCHEMA,
    canonical_json,
    parse_paired_csv,
    read_local,
    receipt_bytes,
    validate_csv,
    verify_against_source,
    write_receipt,
)

HEADER = BASE_HEADER.encode()
BLOB = (HEADER + b",turnover\n2024-01-02,0.1,0.02,0.5\n"
        b"2024-01-03,-0.2,-0.01,1\n2024-01-05,0.05,0,0.25\n")


def validate(blob=BLOB, *, basis="gross", clock="business_daily"):
    return validate_csv(blob, basis=basis, clock=clock)


def test_hand_computed_arithmetic_and_exact_support():
    result = validate()
    assert result["schema"] == SCHEMA
    assert result["scope"] == "descriptive_only"
    assert result["coverage"] == {
        "observations": 3,
        "first_date": "2024-01-02",
        "last_date": "2024-01-05",
        "calendar_span_days": 4,
        "nominal_daily_slots": 4,
        "unobserved_nominal_slots": 1,
        "coverage_note": "Nominal slots ignore exchange holidays, closures and unknown omitted observations.",
    }
    strategy = result["strategy"]
    assert strategy["total_return"] == pytest.approx(1.1 * 0.8 * 1.05 - 1)
    assert strategy["max_drawdown"] == pytest.approx(0.2)
    assert strategy["annual_mean_return"] == pytest.approx((-0.05 / 3) * 252)
    expected_sd = math.sqrt(((0.1 + 0.05 / 3) ** 2 + (-0.2 + 0.05 / 3) ** 2
                             + (0.05 + 0.05 / 3) ** 2) / 2)
    assert strategy["annual_volatility"] == pytest.approx(expected_sd * math.sqrt(252))
    assert strategy["sharpe_zero_rf"] == pytest.approx((-0.05 / 3) / expected_sd * math.sqrt(252))
    assert result["benchmark"]["total_return"] == pytest.approx(1.02 * 0.99 - 1)
    assert result["paired"]["annual_mean_difference"] == pytest.approx((0.08 - 0.19 + 0.05) / 3 * 252)


def test_initial_nav_peak_and_degenerate_ratios():
    blob = HEADER + b"\n2024-01-02,-0.1,-0.1\n2024-01-03,-0.1,-0.1\n"
    result = validate(blob)
    assert result["strategy"]["max_drawdown"] == pytest.approx(0.19)
    assert result["strategy"]["sharpe_zero_rf"] is None
    assert result["strategy"]["annual_volatility"] == 0
    assert result["paired"]["information_ratio"] is None
    assert result["paired"]["annual_tracking_error"] == 0
    assert result["cost_sensitivity"] == {"status": "withheld_missing_turnover", "scenarios": []}


def test_fixed_cost_arithmetic_and_net_blocked():
    result = validate()
    scenarios = result["cost_sensitivity"]["scenarios"]
    assert [row["cost_bps"] for row in scenarios] == list(COST_BPS)
    assert all(row["status"] == "ok" for row in scenarios)
    assert scenarios[0]["strategy"] == result["strategy"]
    expected = (1.1 - 0.5 * 50 / 10000) * (0.8 - 1 * 50 / 10000) * (1.05 - 0.25 * 50 / 10000) - 1
    assert scenarios[-1]["strategy"]["total_return"] == pytest.approx(expected)
    assert all(x["strategy"]["total_return"] >= y["strategy"]["total_return"]
               for x, y in pairwise(scenarios))
    assert validate(basis="net")["cost_sensitivity"] == {"status": "withheld_reported_net", "scenarios": []}


def test_cost_scenario_invalid_not_false_nav():
    blob = HEADER + b",turnover\n2024-01-02,-0.999,0,10\n2024-01-03,0.1,0,1\n"
    result = validate(blob)
    scenarios = result["cost_sensitivity"]["scenarios"]
    assert scenarios[0]["status"] == "ok"
    assert all(x["status"] == "invalid_nonpositive_nav" and x["strategy"] is None for x in scenarios[1:])


def test_clock_declarations_and_distinct_vintages():
    blob = HEADER + b"\n2024-01-05,0.1,0\n2024-01-07,0,0\n"
    with pytest.raises(ValueError, match="weekend"):
        validate(blob)
    calendar = validate(blob, clock="calendar_daily")
    assert calendar["declarations"]["periods_per_year"] == 365
    assert calendar["coverage"]["nominal_daily_slots"] == 3
    assert calendar["coverage"]["unobserved_nominal_slots"] == 1
    with pytest.raises(ValueError, match="basis"):
        validate(basis="")
    with pytest.raises(ValueError, match="clock"):
        validate(clock="auto")


@pytest.mark.parametrize("replacement", [
    b"", b"NaN", b"Infinity", b"1e999", b"1e-999", b"-1", b"10.1",
    b"=2+2", b"+1", b"01", b".1", b"1.", b" 0", b"0 ", b'"0"', b"0x1",
    b"1/2", b"\x00", b"0" + b"0" * 50,
])
def test_malformed_numeric_cells_rejected(replacement):
    blob = HEADER + b"\n2024-01-02," + replacement + b",0\n2024-01-03,0,0\n"
    with pytest.raises(ValueError):
        validate(blob)


@pytest.mark.parametrize("blob", [
    b"",
    b"\xef\xbb\xbf" + BLOB,
    BLOB + b"\n",
    BLOB.replace(b"2024-01-03", b"2024-01-02"),
    BLOB.replace(b"2024-01-03", b"2023-12-31"),
    BLOB.replace(b"2024-01-03", b"2024-02-30"),
    BLOB.replace(b"2024-01-03", b"1899-12-30"),
    BLOB.replace(b"2024-01-03", b"2024-1-03"),
    BLOB.replace(b",0.02,", b",,"),
    BLOB.replace(b",0.02,", b",0.02,3,"),
    BLOB.replace(b",0.02,", b",\xff,"),
    BLOB.replace(b",0.5", b",-0.5"),
    BLOB.replace(b",0.5", b",11"),
    BLOB.replace(b"benchmark_return", b"benchmark"),
    BLOB.replace(b"\n", b"\r"),
    BLOB.replace(b"\n", b"\r\n", 1),
    HEADER + b"\n2024-01-02,0,0\n",
    b"x" * (MAX_BYTES + 1),
])
def test_invalid_table_shapes_dates_and_bounds(blob):
    with pytest.raises(ValueError):
        validate(blob)


def test_literal_grammar_and_line_endings():
    blob = HEADER + b"\r\n2024-01-02,1e-2,-0\r\n2024-01-03,1E+0,0.1"
    rows = parse_paired_csv(blob, clock="business_daily")
    assert rows.strategy == (0.01, 1)
    assert rows.benchmark == (0, 0.1)
    assert rows.turnover is None


def test_row_limit_and_extreme_compounding():
    from datetime import date, timedelta

    start = date(2000, 1, 1)
    rows = "\n".join(f"{start + timedelta(days=i)},0,0" for i in range(MAX_ROWS))
    blob = HEADER + b"\n" + rows.encode() + b"\n"
    assert validate(blob, clock="calendar_daily")["coverage"]["observations"] == MAX_ROWS
    excess = blob + f"{start + timedelta(days=MAX_ROWS)},0,0\n".encode()
    with pytest.raises(ValueError, match="row count"):
        validate(excess, clock="calendar_daily")
    extreme = blob.replace(b",0,0", b",10,0")
    with pytest.raises(ValueError, match="numeric domain"):
        validate(extreme, clock="calendar_daily")


def test_provenance_and_no_raw_rows_or_paths():
    result = validate()
    assert result["input"] == {"sha256": hashlib.sha256(BLOB).hexdigest(), "bytes": len(BLOB)}
    assert result["provenance"]["basis_and_clock"] == "user_declared_unverified"
    assert result["provenance"]["independent_validation"] == "not_established"
    assert "model_selection_and_multiple_testing" in result["provenance"]["unknown"]
    artifact = canonical_json(result)
    assert b"2024-01-03" not in artifact
    assert b"strategy_return,benchmark_return" not in artifact
    assert BLOB not in artifact
    content_hash = result.pop("content_sha256")
    assert content_hash == hashlib.sha256(canonical_json(result)).hexdigest()


def test_receipt_pinned_recompute_and_exact_no_overwrite(tmp_path):
    source, output = tmp_path / "input.csv", tmp_path / "receipt.json"
    source.write_bytes(BLOB)
    content = receipt_bytes(read_local(source), basis="gross", clock="business_daily")
    write_receipt(output, content)
    assert output.read_bytes() == content
    assert receipt_bytes(BLOB, basis="gross", clock="business_daily") == content
    pin = hashlib.sha256(content).hexdigest()
    assert verify_against_source(content, BLOB, expected_sha256=pin,
                                 basis="gross", clock="business_daily")["verified"]
    with pytest.raises(ValueError, match="digest"):
        verify_against_source(content, BLOB, expected_sha256="0"*64,
                              basis="gross", clock="business_daily")
    with pytest.raises(ValueError, match="recomputation"):
        verify_against_source(content, BLOB, expected_sha256=pin,
                              basis="net", clock="business_daily")
    with pytest.raises(FileExistsError):
        write_receipt(output, b"foreign bytes")
    assert output.read_bytes() == content
    assert sorted(p.name for p in tmp_path.iterdir()) == ["input.csv", "receipt.json"]


def test_local_regular_file_bound(tmp_path):
    oversized = tmp_path / "oversized.csv"
    oversized.write_bytes(b"x" * (MAX_BYTES + 1))
    for path in (tmp_path, oversized):
        with pytest.raises(ValueError):
            read_local(path)


def test_cli_optional_write_and_exact_verification(tmp_path):
    root = Path(__file__).resolve().parents[1]
    script = root / "scripts/validate_external_strategy.py"
    source, receipt = tmp_path / "secret-source-name.csv", tmp_path / "receipt.json"
    source.write_bytes(BLOB)
    command = [sys.executable, "-I", "-B", str(script)]
    args = [str(source), "--basis", "gross", "--clock", "business_daily"]
    preview = subprocess.run(command + ["create", *args], capture_output=True, check=True)
    assert b"secret-source-name" not in preview.stdout
    assert not receipt.exists()
    produced = subprocess.run(command + ["create", *args, "--out", str(receipt)], capture_output=True, check=True)
    assert produced.stdout == preview.stdout
    content = receipt.read_bytes()
    assert json.loads(content)["scope"] == "descriptive_only"
    verified = subprocess.run(command + ["verify", *args, "--receipt", str(receipt),
                             "--expected-sha256", hashlib.sha256(content).hexdigest()],
                              capture_output=True, check=True)
    assert json.loads(verified.stdout)["verified"]
    duplicate = subprocess.run(command + ["create", *args, "--out", str(receipt)], capture_output=True, check=False)
    assert duplicate.returncode == 2
    assert b"secret-source-name" not in duplicate.stderr
    assert receipt.read_bytes() == content
