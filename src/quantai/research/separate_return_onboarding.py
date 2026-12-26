"""Join explicitly separate daily-return exports only on exact pinned label identity.

No opportunistic intersection, calendar inference, timezone conversion, fee/flow
estimation, scoring, model execution, market access, or native result generation.
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from quantai import local_validation_sdk as sdk
from quantai import sdk_local_jobs as jobs
from quantai.paper.journal import _checked_local_path
from quantai.paper.model import canonical
from quantai.research import cross_family_preflight as preflight
from quantai.research import external_strategy_validation as native
from quantai.research.private_validation_project import _output_path
from quantai.research.validation_change_control import bounded_json, digest, fields, pin, require

SCHEMA = "quantai-separate-dated-return-onboarding-v1"
RECEIPT = "quantai-separate-dated-return-onboarding-receipt-v1"
MAX_CONFIG = 8192
MAX_CALENDAR = 65536
HEADER = "date,daily_simple_return"
TURNOVER = HEADER + ",turnover"
NORMALIZED = "paired-returns.txt"
META = "strategy-preflight-metadata.json"
PREFLIGHT = "preflight.json"
MANIFEST = "job-spec.json"
COMPLETE = "onboarding-receipt.json"
CONFIG_KEYS = {
    "schema", "strategy_basis", "benchmark_basis", "strategy_fee_basis", "benchmark_fee_basis",
    "strategy_external_cash_flows", "benchmark_external_cash_flows", "return_units",
    "date_label_semantics", "timezone", "clock", "calendar_policy", "strategy_turnover", "source_authorization",
}


def _choice(value, options):
    require(type(value) is str and value in options, "unsupported explicit source declaration")
    return value


def _config(raw: bytes) -> dict:
    require(type(raw) is bytes and 0 < len(raw) <= MAX_CONFIG, "bounded declaration required")
    obj = fields(bounded_json(raw), CONFIG_KEYS)
    require(obj["schema"] == SCHEMA and all(type(v) is str for v in obj.values()),
            "unsupported exact onboarding declaration schema")
    basis = _choice(obj["strategy_basis"], {"gross", "net"})
    require(obj["benchmark_basis"] == basis, "both return series must declare common gross/net basis")
    fee = "gross_before_reported_costs" if basis == "gross" else "net_after_reported_costs"
    require(obj["strategy_fee_basis"] == fee and obj["benchmark_fee_basis"] == fee,
            "explicit compatible fee basis required")
    flow = _choice(obj["strategy_external_cash_flows"], {
        "none_declared", "already_source_adjusted_as_declared",
    })
    require(obj["benchmark_external_cash_flows"] == flow, "incompatible cash-flow declarations")
    require(obj["return_units"] == "daily_simple_fraction"
            and obj["date_label_semantics"] == "utc_date_label_not_observation_timestamp"
            and obj["timezone"] == "UTC", "explicit UTC daily labels and simple-fraction units required")
    clock = _choice(obj["clock"], {"business_daily", "calendar_daily"})
    expected = "complete_utc_calendar_daily" if clock == "calendar_daily" else "caller_declared_weekday_sessions"
    require(obj["calendar_policy"] == expected, "explicit compatible expected calendar required")
    _choice(obj["strategy_turnover"], {"not_provided", "measured_one_way_notional_fraction_of_start_nav"})
    require(obj["source_authorization"] == "user_owned_or_authorized", "unknown source rights cannot form native job")
    return obj


def _lines(blob: bytes, cap: int) -> list[str]:
    require(type(blob) is bytes and 0 < len(blob) <= cap, "bounded source required")
    try:
        content = blob.decode("ascii")
    except UnicodeError:
        raise ValueError("restricted ASCII source required") from None
    if "\r" in content:
        require("\r" not in content.replace("\r\n", "") and "\n" not in content.replace("\r\n", ""),
                "mixed line endings rejected")
        content = content.replace("\r\n", "\n")
    lines = content.split("\n")
    if lines[-1] == "":
        lines.pop()
    require(native.MIN_ROWS <= len(lines)-1 <= native.MAX_ROWS and all(lines),
            "bounded complete nonempty row records required")
    return lines


def _day(cell: str, clock: str) -> date:
    require(native.DATE_PATTERN.fullmatch(cell) is not None, "exact ISO date label required")
    try:
        day = date.fromisoformat(cell)
    except ValueError:
        raise ValueError("invalid daily date label") from None
    require(1900 <= day.year <= 2199 and (clock != "business_daily" or day.weekday() < 5),
            "date outside native declared clock/domain")
    return day


def _calendar(raw: bytes, clock: str) -> tuple[date, ...]:
    lines = _lines(raw, MAX_CALENDAR)
    require(lines[0] == "date", "exact expected-date header required")
    dates = []
    for text in lines[1:]:
        day = _day(text, clock)
        if dates:
            require(day > dates[-1], "expected dates must be increasing and unique")
            if clock == "calendar_daily":
                require(day == dates[-1] + timedelta(days=1), "calendar-daily expected ledger has a missing day")
        dates.append(day)
    return tuple(dates)


def _series(raw: bytes, clock: str, turnover: bool) -> tuple[tuple[date, ...], tuple[tuple[str, ...], ...]]:
    lines = _lines(raw, native.MAX_BYTES)
    require(lines[0] == (TURNOVER if turnover else HEADER), "unexpected exact return-export header")
    dates, tokens = [], []
    for text in lines[1:]:
        cells = text.split(",")
        require(len(cells) == (3 if turnover else 2), "missing or malformed return-export cell")
        day = _day(cells[0], clock)
        require(not dates or day > dates[-1], "return-export dates must increase and be unique")
        # Native lexical and finite/daily-domain validation. Retain exact
        # original numeric tokens; never reformat or scale them.
        native._parse_number(cells[1])
        if turnover:
            native._parse_number(cells[2], turnover=True)
        dates.append(day)
        tokens.append(tuple(cells[1:]))
    return tuple(dates), tuple(tokens)


def _pinned(value, cap: int) -> sdk.PinnedBytes:
    require(type(value) is sdk.PinnedBytes and 0 < len(value.data) <= cap, "bounded independently pinned input required")
    require(digest(value.data) == pin(value.expected_sha256), "independent input pin mismatch")
    return value


def compose(strategy: sdk.PinnedBytes, benchmark: sdk.PinnedBytes,
            calendar: sdk.PinnedBytes, config: sdk.PinnedBytes) -> tuple[dict[str, bytes], bytes]:
    strategy = _pinned(strategy, native.MAX_BYTES)
    benchmark = _pinned(benchmark, native.MAX_BYTES)
    calendar = _pinned(calendar, MAX_CALENDAR)
    config = _pinned(config, MAX_CONFIG)
    d = _config(config.data)
    has_turnover = d["strategy_turnover"] != "not_provided"
    expected = _calendar(calendar.data, d["clock"])
    s_dates, s_values = _series(strategy.data, d["clock"], has_turnover)
    b_dates, b_values = _series(benchmark.data, d["clock"], False)
    require(s_dates == expected and b_dates == expected,
            "strategy, benchmark and expected-date ledger must have identical ordered labels")
    lines = [native.TURNOVER_HEADER if has_turnover else native.BASE_HEADER]
    for day, s, b in zip(expected, s_values, b_values, strict=True):
        pieces = [day.isoformat(), s[0], b[0]]
        if has_turnover:
            pieces.append(s[1])
        lines.append(",".join(pieces))
    normalized = ("\n".join(lines)+"\n").encode("ascii")
    # Native approved paired schema, no approximated or inferred rows.
    paired = native.parse_paired_csv(normalized, clock=d["clock"])
    require(paired.dates == expected and (paired.turnover is not None) == has_turnover,
            "normalized native admission differs from exact declared support")
    metadata = canonical({
        "schema": preflight.SCHEMA, "family": "strategy",
        "source_authorization": d["source_authorization"],
        "declarations": {"basis": d["strategy_basis"], "clock": d["clock"]},
    })+b"\n"
    diagnostic = sdk.run_preflight(sdk.PreflightRequest(
        "strategy", sdk.PinnedBytes(normalized, digest(normalized)),
        sdk.PinnedBytes(metadata, digest(metadata)),
    ))
    require(diagnostic.status == "preflight_ready_for_designated_native_validation",
            "generated native preflight not ready")
    manifest = canonical({
        "schema": jobs.SCHEMA, "jobs": [{
            "job_id": "onboarded-paired-strategy", "family": "strategy",
            "mode": "preflight_then_native", "output": "redacted_only",
            "source": {"file": NORMALIZED, "sha256": digest(normalized)},
            "metadata": {"file": META, "sha256": digest(metadata)},
        }],
    })+b"\n"
    files = {NORMALIZED: normalized, META: metadata, PREFLIGHT: diagnostic.receipt, MANIFEST: manifest}
    span = (expected[-1]-expected[0]).days + 1
    weekdays = sum((expected[0]+timedelta(days=i)).weekday() < 5 for i in range(span))
    body = {
        "schema": RECEIPT, "scope": "exact_separate_dated_return_onboarding_only",
        "input_commitments": {
            "strategy_sha256": strategy.expected_sha256, "benchmark_sha256": benchmark.expected_sha256,
            "expected_date_ledger_sha256": calendar.expected_sha256, "declarations_sha256": config.expected_sha256,
        },
        "declared_basis": d["strategy_basis"], "declared_fee_basis": d["strategy_fee_basis"],
        "declared_external_cash_flows": d["strategy_external_cash_flows"], "declared_clock": d["clock"],
        "calendar_policy": d["calendar_policy"], "date_label_semantics": d["date_label_semantics"],
        "matched_rows": len(expected),
        "omitted_nominal_weekdays": weekdays-len(expected) if d["clock"] == "business_daily" else None,
        "turnover_declared": has_turnover, "preflight_status": diagnostic.status,
        "artifacts": [{"file": name, "sha256": digest(raw), "bytes": len(raw)}
                      for name, raw in sorted(files.items())],
        "assertions": {
            "official_exchange_calendar_verified": False, "actual_observation_clocks_verified": False,
            "source_rights_verified": False, "native_scoring_dispatched": False, "performance_validated": False,
            "cash_flow_or_fee_authenticity_verified": False, "public_sharing_cleared": False,
            "trade_authorized": False,
        },
        "limitations": [
            "Expected dates are caller-supplied; weekday omissions are not inferred holidays or filled.",
            "UTC labels are not actual observation timestamps or information-availability proof.",
            "Simple fractions, fee and external cash-flow treatments are caller declarations; no recalculation or adjustment.",
            "Redacted preflight is parser admission, not approval, source authenticity or native validation.",
            "Normalized CSV retains private numeric source tokens; local output is not cleared for sharing.",
            "Generated job explicitly schedules native descriptive validation only if separately run.",
        ],
    }
    return files, canonical({**body, "content_sha256": digest(canonical(body))})+b"\n"


def read_input(path: Path, expected: str, limit: int) -> sdk.PinnedBytes:
    return sdk.PinnedBytes.read(_checked_local_path(path, exists=True), expected, limit=limit)


def prepare(strategy: sdk.PinnedBytes, benchmark: sdk.PinnedBytes, calendar: sdk.PinnedBytes,
            config: sdk.PinnedBytes, output: Path) -> dict:
    output = _output_path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError("onboarding output already exists")
    files, completion = compose(strategy, benchmark, calendar, config)
    output.mkdir()
    for name, raw in sorted(files.items()):
        native.write_receipt(output/name, raw)
    # Completion-last with exact local inventory. Existing job runner readback
    # uses job-run.json when supplied; here our own marker is a normal artifact.
    jobs._readback(output, files)
    native.write_receipt(output/COMPLETE, completion)
    jobs._readback(output, {**files, COMPLETE: completion})
    return {"onboarding_receipt_sha256": digest(completion), "job_manifest_sha256": digest(files[MANIFEST]),
            "preflight_receipt_sha256": digest(files[PREFLIGHT]), "native_scoring_dispatched": False}


def verify(strategy: sdk.PinnedBytes, benchmark: sdk.PinnedBytes, calendar: sdk.PinnedBytes,
           config: sdk.PinnedBytes, output: Path, completion_pin: str) -> dict:
    output = _output_path(output)
    observed = native.read_local(_checked_local_path(output/COMPLETE, exists=True), limit=65536)
    require(digest(observed) == pin(completion_pin), "independent completion pin mismatch")
    files, completion = compose(strategy, benchmark, calendar, config)
    require(observed == completion, "onboarding completion differs from exact recomposition")
    jobs._readback(output, {**files, COMPLETE: completion})
    return {"verified": True, "onboarding_receipt_sha256": completion_pin,
            "job_manifest_sha256": digest(files[MANIFEST]), "preflight_receipt_sha256": digest(files[PREFLIGHT]),
            "native_scoring_dispatched": False}
