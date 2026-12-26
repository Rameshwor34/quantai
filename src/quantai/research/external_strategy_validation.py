"""Local, bounded, descriptive validation of externally supplied paired daily returns.

A digest establishes byte identity, not accuracy, copyright permission, causal validity,
or a recommendation. This deliberately never executes a model, calls a network, or
accepts missing observations as zero.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import stat
import tempfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path

MAX_BYTES = 256 * 1024
MAX_ROWS = 4096
MIN_ROWS = 2
MAX_LOG_NAV = 600.0
COST_BPS = (0, 5, 10, 25, 50)
SCHEMA = "quantai-external-strategy-validation-v1"
BASE_HEADER = "date,strategy_return,benchmark_return"
TURNOVER_HEADER = BASE_HEADER + ",turnover"
DATE_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
NUMBER_PATTERN = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?\Z")
UNKNOWN = (
    "data_provenance_and_licence",
    "point_in_time_information_availability",
    "unreported_missing_observations_and_exchange_holidays",
    "strategy_training_and_holdout_boundaries",
    "model_selection_and_multiple_testing",
    "cash_flows_corporate_actions_and_benchmark_identity",
    "turnover_authenticity_and_actual_execution_costs",
)


@dataclass(frozen=True, slots=True)
class PairedDailyReturns:
    dates: tuple[date, ...]
    strategy: tuple[float, ...]
    benchmark: tuple[float, ...]
    turnover: tuple[float, ...] | None


def _check_declarations(basis: str, clock: str) -> int:
    if basis not in ("gross", "net"):
        raise ValueError("basis must explicitly be gross or net")
    if clock not in ("business_daily", "calendar_daily"):
        raise ValueError("clock must explicitly be business_daily or calendar_daily")
    return 252 if clock == "business_daily" else 365


def _parse_number(cell: str, *, turnover: bool = False) -> float:
    if not 0 < len(cell) <= 48 or not NUMBER_PATTERN.fullmatch(cell):
        raise ValueError("invalid numeric cell syntax")
    value = float(cell)
    if not math.isfinite(value):
        raise ValueError("nonfinite numeric cell")
    if value == 0 and any(c in "123456789" for c in re.split("[eE]", cell, maxsplit=1)[0]):
        raise ValueError("numeric underflow")
    if not (0 <= value <= 10 if turnover else -1 < value <= 10):
        raise ValueError("numeric cell outside admitted daily domain")
    return 0.0 if value == 0 else value


def parse_paired_csv(blob: bytes, *, clock: str) -> PairedDailyReturns:
    """Exact local CSV schema: every data row must have both observations."""
    _check_declarations("gross", clock)
    if type(blob) is not bytes or not 0 < len(blob) <= MAX_BYTES:
        raise ValueError("empty or oversized CSV")
    try:
        content = blob.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError("CSV must use the restricted ASCII UTF-8 subset") from exc
    if "\r" in content:
        if "\r" in content.replace("\r\n", "") or "\n" in content.replace("\r\n", ""):
            raise ValueError("CSV must use consistent LF or CRLF line endings")
        content = content.replace("\r\n", "\n")
    lines = content.split("\n")
    if lines[-1] == "":
        lines.pop()
    if not lines or lines[0] not in (BASE_HEADER, TURNOVER_HEADER):
        raise ValueError("unexpected CSV header")
    has_turnover = lines[0] == TURNOVER_HEADER
    if not MIN_ROWS <= len(lines) - 1 <= MAX_ROWS:
        raise ValueError("CSV row count outside bounds")
    dates: list[date] = []
    strategy: list[float] = []
    benchmark: list[float] = []
    turnover: list[float] = []
    for line in lines[1:]:
        cells = line.split(",")
        if len(cells) != (4 if has_turnover else 3):
            raise ValueError("unpaired or malformed CSV row")
        day = cells[0]
        if not DATE_PATTERN.fullmatch(day):
            raise ValueError("invalid ISO daily date")
        try:
            parsed = date.fromisoformat(day)
        except ValueError as exc:
            raise ValueError("invalid ISO daily date") from exc
        if not 1900 <= parsed.year <= 2199:
            raise ValueError("date outside admitted range")
        if dates and parsed <= dates[-1]:
            raise ValueError("dates must be strictly increasing and unique")
        if clock == "business_daily" and parsed.weekday() >= 5:
            raise ValueError("weekend observation conflicts with business_daily")
        dates.append(parsed)
        strategy.append(_parse_number(cells[1]))
        benchmark.append(_parse_number(cells[2]))
        if has_turnover:
            turnover.append(_parse_number(cells[3], turnover=True))
    return PairedDailyReturns(
        tuple(dates), tuple(strategy), tuple(benchmark), tuple(turnover) if has_turnover else None
    )


def _mean_sample_sd(values: tuple[float, ...]) -> tuple[float, float]:
    # Two-pass population mean and sample SD, fixed iteration order for JS parity.
    total = 0.0
    for value in values:
        total += value
    avg = total / len(values)
    squared = 0.0
    for value in values:
        delta = value - avg
        squared += delta * delta
    return avg, math.sqrt(squared / (len(values) - 1))


def _series_metrics(values: tuple[float, ...], periods: int) -> dict:
    log_nav, log_peak, drawdown = 0.0, 0.0, 0.0
    for value in values:
        if not -1 < value <= 10 or not math.isfinite(value):
            raise ValueError("series outside positive NAV domain")
        log_nav += math.log1p(value)
        if abs(log_nav) > MAX_LOG_NAV:
            raise ValueError("compounded NAV outside bounded numeric domain")
        log_peak = max(log_peak, log_nav)
        drawdown = max(drawdown, -math.expm1(log_nav - log_peak))
    mean, sd = _mean_sample_sd(values)
    return {
        "total_return": math.expm1(log_nav),
        "annual_mean_return": mean * periods,
        "annual_volatility": sd * math.sqrt(periods),
        "sharpe_zero_rf": mean / sd * math.sqrt(periods) if sd > 1e-15 else None,
        "max_drawdown": drawdown,
    }


def _paired_metrics(strategy: tuple[float, ...], benchmark: tuple[float, ...], periods: int) -> dict:
    active = tuple(s - b for s, b in zip(strategy, benchmark, strict=True))
    mean, sd = _mean_sample_sd(active)
    return {
        "annual_mean_difference": mean * periods,
        "annual_tracking_error": sd * math.sqrt(periods),
        "information_ratio": mean / sd * math.sqrt(periods) if sd > 1e-15 else None,
    }


def _coverage(rows: PairedDailyReturns, clock: str) -> dict:
    start, end = rows.dates[0], rows.dates[-1]
    span = (end - start).days + 1
    weekday_slots = sum(date.fromordinal(i).weekday() < 5
                        for i in range(start.toordinal(), end.toordinal() + 1))
    slots = weekday_slots if clock == "business_daily" else span
    return {
        "observations": len(rows.dates),
        "first_date": start.isoformat(),
        "last_date": end.isoformat(),
        "calendar_span_days": span,
        "nominal_daily_slots": slots,
        "unobserved_nominal_slots": slots - len(rows.dates),
        "coverage_note": "Nominal slots ignore exchange holidays, closures and unknown omitted observations.",
    }


def _cost_sensitivity(rows: PairedDailyReturns, basis: str, periods: int) -> dict:
    if basis == "net":
        return {"status": "withheld_reported_net", "scenarios": []}
    if rows.turnover is None:
        return {"status": "withheld_missing_turnover", "scenarios": []}
    scenarios = []
    for bps in COST_BPS:
        costs = tuple(turnover * bps / 10_000 for turnover in rows.turnover)
        adjusted = tuple(r - fee for r, fee in zip(rows.strategy, costs, strict=True))
        if any(r <= -1 for r in adjusted):
            scenarios.append({"cost_bps": bps, "status": "invalid_nonpositive_nav",
                              "strategy": None, "paired": None})
            continue
        try:
            strategy = _series_metrics(adjusted, periods)
        except ValueError:
            scenarios.append({"cost_bps": bps, "status": "invalid_numeric_domain",
                              "strategy": None, "paired": None})
            continue
        scenarios.append({"cost_bps": bps, "status": "ok", "strategy": strategy,
                          "paired": _paired_metrics(adjusted, rows.benchmark, periods)})
    return {"status": "available", "scenarios": scenarios}


def canonical_json(value: dict) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("ascii")


def validate_csv(blob: bytes, *, basis: str, clock: str) -> dict:
    """Compute aggregate arithmetic; return no source rows, exportable claims or actions."""
    periods = _check_declarations(basis, clock)
    rows = parse_paired_csv(blob, clock=clock)
    body = {
        "schema": SCHEMA,
        "scope": "descriptive_only",
        "input": {"sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)},
        "declarations": {
            "basis": basis,
            "clock": clock,
            "return_units": "daily_simple_fraction",
            "periods_per_year": periods,
            "turnover_supplied": rows.turnover is not None,
            "turnover_units": "one_way_notional_fraction_of_start_nav" if rows.turnover is not None else None,
        },
        "coverage": _coverage(rows, clock),
        "strategy": _series_metrics(rows.strategy, periods),
        "benchmark": _series_metrics(rows.benchmark, periods),
        "paired": _paired_metrics(rows.strategy, rows.benchmark, periods),
        "cost_sensitivity": _cost_sensitivity(rows, basis, periods),
        "provenance": {
            "byte_identity": "sha256_of_supplied_bytes",
            "basis_and_clock": "user_declared_unverified",
            "unknown": list(UNKNOWN),
            "independent_validation": "not_established",
        },
        "limitations": {
            "metric_basis": "Observed paired slots only; arithmetic annualization, not CAGR or expected future return.",
            "risk_free_rate": 0,
            "cost_model": "Hypothetical additive fee per start NAV; unchanged benchmark, no spread or market impact.",
            "leakage": "Cannot detect training leakage, selection bias, or actual information availability from returns alone.",
            "decision": "Not financial advice, independent research certification, or permission for any trade.",
        },
    }
    return {**body, "content_sha256": hashlib.sha256(canonical_json(body)).hexdigest()}


def _safe_stat(info: os.stat_result, *, directory: bool = False) -> bool:
    return (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)) and not (
        getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    )


def _safe_parent(path: Path) -> None:
    # Avoid directory reparse/symlink traversal. Does not promise a hostile filesystem sandbox.
    for parent in path.absolute().parents:
        if not _safe_stat(parent.lstat(), directory=True):
            raise ValueError("unsafe directory")


def read_local(path: Path, *, limit: int = MAX_BYTES) -> bytes:
    """Bounded local regular-file read with same-path / descriptor checks."""
    _safe_parent(path)
    before = path.lstat()
    if not _safe_stat(before) or not 0 < before.st_size <= limit:
        raise ValueError("unsafe, empty or oversized local file")
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        if not _safe_stat(opened) or not os.path.samestat(before, opened):
            raise ValueError("local input identity changed")
        blob = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    observed = path.lstat()
    if (not _safe_stat(observed) or not os.path.samestat(after, observed)
            or after.st_size != before.st_size or after.st_mtime_ns != before.st_mtime_ns
            or len(blob) != before.st_size or len(blob) > limit):
        raise ValueError("local input changed while reading")
    return blob


def receipt_bytes(blob: bytes, *, basis: str, clock: str) -> bytes:
    return canonical_json(validate_csv(blob, basis=basis, clock=clock)) + b"\n"


def write_receipt(path: Path, blob: bytes) -> None:
    """Opt-in, atomic no-replace hard-link publication. No unsafe fallback."""
    path = path.absolute()
    _safe_parent(path)
    if path.exists() or path.is_symlink():
        raise FileExistsError("receipt destination already exists")
    fd, name = tempfile.mkstemp(prefix=".quantai-validation-", suffix=".tmp", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(blob)
            stream.flush()
            os.fsync(stream.fileno())
        _safe_parent(path)
        os.link(temporary, path)
    finally:
        temporary.unlink()


def verify_against_source(receipt: bytes, source: bytes, *, expected_sha256: str,
                          basis: str, clock: str) -> dict:
    """Exact byte comparison against independently supplied pin and recomputation."""
    if not re.fullmatch("[0-9a-f]{64}", expected_sha256) or hashlib.sha256(receipt).hexdigest() != expected_sha256:
        raise ValueError("independently pinned receipt digest mismatch")
    if receipt_bytes(source, basis=basis, clock=clock) != receipt:
        raise ValueError("receipt differs from recomputation")
    return {"verified": True, "receipt_sha256": expected_sha256, "scope": "byte_identity_and_descriptive_arithmetic"}
