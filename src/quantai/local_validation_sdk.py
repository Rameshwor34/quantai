"""Local-only developer SDK around explicit native validation contracts.

No network, order interface, source autodetection, pooled score, or new
financial calculation. Native receipts may contain sensitive aggregate values.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from quantai.multicurrency import intake as portfolio
from quantai.paper.model import canonical
from quantai.research import cross_family_preflight as preflight
from quantai.research import executed_fill_intake as fill
from quantai.research import external_forecast_validation as forecast
from quantai.research import external_strategy_validation as strategy
from quantai.research import validation_change_control as change

Family = Literal["strategy", "forecast", "portfolio", "fill"]
Basis = Literal["gross", "net"]
Clock = Literal["business_daily", "calendar_daily"]
REDACTED_SCHEMA = "quantai-local-validation-sdk-summary-v1"
MAX_INPUT = 1024 * 1024
ERRORS = {
    "invalid_request": "Use the exact typed request for the explicitly selected SDK method.",
    "source_bounds": "Supply nonempty exact bytes within the documented native source limit.",
    "pin_mismatch": "Obtain a separate trusted SHA-256 pin and verify the exact bytes.",
    "invalid_declarations": "Review the declared basis, clock, forecast horizon, cutoff or block size.",
    "native_rejected": "Run the local schema preflight and correct recorded inputs; never invent or coerce values.",
    "native_receipt_invalid": "Review the native producer version or receipt envelope before using this SDK result.",
    "receipt_mismatch": "Retain both files; investigate source, declarations or runtime differences.",
    "invalid_local_path": "Use an explicit local regular file or a new output destination.",
    "destination_exists": "Choose a new output filename; existing evidence is not replaced.",
    "preflight_rejected": "Check input and metadata pin, family and native preflight schema.",
    "change_control_rejected": "Check both independently pinned revision manifests and each local evidence receipt.",
}


class LocalValidationError(ValueError):
    """Stable categorical error, never embeds native exception or private values."""

    def __init__(self, code: str):
        self.code = code
        self.remediation = ERRORS[code]
        super().__init__(f"{code}: {self.remediation}")


def _fail(code: str) -> None:
    raise LocalValidationError(code) from None


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _pin(value) -> str:
    if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        _fail("pin_mismatch")
    return value


@dataclass(frozen=True, slots=True)
class PinnedBytes:
    """Exact caller-supplied bytes and separately recorded pin; not source authenticity."""

    data: bytes = field(repr=False)
    expected_sha256: str = field(repr=False)

    def __post_init__(self) -> None:
        if type(self.data) is not bytes or not 0 < len(self.data) <= MAX_INPUT:
            _fail("source_bounds")
        if sha256(self.data) != _pin(self.expected_sha256):
            _fail("pin_mismatch")

    @classmethod
    def read(cls, path: Path, expected_sha256: str, *, limit: int = MAX_INPUT) -> PinnedBytes:
        if not isinstance(path, Path) or type(limit) is not int or not 0 < limit <= MAX_INPUT:
            _fail("invalid_local_path")
        _pin(expected_sha256)
        try:
            data = strategy.read_local(path, limit=limit)
        except (OSError, ValueError, TypeError):
            _fail("invalid_local_path")
        return cls(data, expected_sha256)


@dataclass(frozen=True, slots=True)
class StrategyRequest:
    source: PinnedBytes = field(repr=False)
    basis: Basis
    clock: Clock


@dataclass(frozen=True, slots=True)
class ForecastRequest:
    source: PinnedBytes = field(repr=False)
    horizon_minutes: int
    as_of_utc: str = field(repr=False)
    block_length_issue_clusters: int


@dataclass(frozen=True, slots=True)
class PortfolioRequest:
    source: PinnedBytes = field(repr=False)


@dataclass(frozen=True, slots=True)
class FillRequest:
    source: PinnedBytes = field(repr=False)


@dataclass(frozen=True, slots=True)
class PreflightRequest:
    family: Family
    source: PinnedBytes = field(repr=False)
    metadata: PinnedBytes | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class ChangeControlRequest:
    prior_manifest: Path = field(repr=False)
    prior_manifest_sha256: str = field(repr=False)
    current_manifest: Path = field(repr=False)
    current_manifest_sha256: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class ValidationResult:
    """Explicit private native bytes plus separate redacted metadata; not a public clearance."""

    family: str
    result_kind: str
    status: str
    receipt: bytes = field(repr=False)
    receipt_sha256: str = field(repr=False)
    verification: str

    def redacted_summary(self) -> bytes:
        _result(self)
        # Receipt SHA is an identifying commitment; original source digest,
        # paths, timestamps, amounts, returns and native metric values omitted.
        body = {
            "schema": REDACTED_SCHEMA,
            "family": self.family, "result_kind": self.result_kind, "status": self.status,
            "receipt_sha256": self.receipt_sha256, "verification": self.verification,
            "claims": {
                "source_authenticity": False, "independent_validation": False,
                "model_performance": False, "valuation_certification": False, "rights_verified": False,
                "review_approval": False, "trade_authorized": False,
            },
            "limitations": [
                "Local native descriptive or diagnostics status only, not actual independent validation.",
                "Receipt digests can be identifying; redacted output is not automatically cleared for publication.",
            ],
        }
        return canonical({**body, "content_sha256": sha256(canonical(body))}) + b"\n"


def _source(request, expected, limit: int) -> PinnedBytes:
    if type(request) is not expected or type(request.source) is not PinnedBytes:
        _fail("invalid_request")
    source = request.source
    if not 0 < len(source.data) <= limit:
        _fail("source_bounds")
    if sha256(source.data) != _pin(source.expected_sha256):
        _fail("pin_mismatch")
    return source


def _native_result(family: Family, raw: bytes, source: PinnedBytes) -> ValidationResult:
    receipt_sha = sha256(raw)
    try:
        facts = change.evidence("ledger" if family == "fill" else family, raw, receipt_sha)
    except (ValueError, TypeError, KeyError, ArithmeticError):
        _fail("native_receipt_invalid")
    if facts["input_sha"] != source.expected_sha256:
        _fail("native_receipt_invalid")
    return ValidationResult(family, "native_descriptive_receipt", facts["support"], raw, receipt_sha,
                            "computed_locally_pinned_source")


def _native_call(function, *args, **kwargs):
    try:
        return function(*args, **kwargs)
    except (ValueError, TypeError, KeyError, ArithmeticError, OverflowError, RuntimeError):
        _fail("native_rejected")


def run_strategy(request: StrategyRequest) -> ValidationResult:
    source = _source(request, StrategyRequest, strategy.MAX_BYTES)
    if type(request.basis) is not str or request.basis not in ("gross", "net"):
        _fail("invalid_declarations")
    if type(request.clock) is not str or request.clock not in ("business_daily", "calendar_daily"):
        _fail("invalid_declarations")
    raw = _native_call(strategy.receipt_bytes, source.data, basis=request.basis, clock=request.clock)
    return _native_result("strategy", raw, source)


def run_forecast(request: ForecastRequest) -> ValidationResult:
    source = _source(request, ForecastRequest, forecast.MAX_BYTES)
    if (type(request.horizon_minutes) is not int or not 1 <= request.horizon_minutes <= forecast.MAX_HORIZON_MINUTES
            or type(request.block_length_issue_clusters) is not int
            or not 1 <= request.block_length_issue_clusters <= forecast.MAX_BLOCK_LENGTH
            or type(request.as_of_utc) is not str):
        _fail("invalid_declarations")
    try:
        forecast.parse_utc(request.as_of_utc)
    except (ValueError, TypeError):
        _fail("invalid_declarations")
    raw = _native_call(forecast.receipt_bytes, source.data, horizon_minutes=request.horizon_minutes,
                       as_of=request.as_of_utc, block_length=request.block_length_issue_clusters)
    return _native_result("forecast", raw, source)


def run_portfolio(request: PortfolioRequest) -> ValidationResult:
    source = _source(request, PortfolioRequest, portfolio.MAX_BYTES)
    return _native_result("portfolio", _native_call(portfolio.receipt_bytes, source.data), source)


def run_fill(request: FillRequest) -> ValidationResult:
    source = _source(request, FillRequest, fill.MAX_SOURCE_BYTES)
    raw = _native_call(fill.receipt_bytes, source.data, expected_source_sha256=source.expected_sha256)
    return _native_result("fill", raw, source)


def _receipt_pin(receipt: PinnedBytes) -> None:
    if type(receipt) is not PinnedBytes:
        _fail("invalid_request")
    if sha256(receipt.data) != _pin(receipt.expected_sha256):
        _fail("pin_mismatch")
    if len(receipt.data) > change.MAX_RECEIPT:
        _fail("source_bounds")


def _verify(receipt: PinnedBytes, result: ValidationResult) -> ValidationResult:
    _receipt_pin(receipt)
    if result.receipt != receipt.data or result.receipt_sha256 != receipt.expected_sha256:
        _fail("receipt_mismatch")
    return ValidationResult(result.family, result.result_kind, result.status, result.receipt,
                            result.receipt_sha256, "exact_recomputed_receipt_identity")


def verify_strategy(request: StrategyRequest, receipt: PinnedBytes) -> ValidationResult:
    _receipt_pin(receipt)
    return _verify(receipt, run_strategy(request))


def verify_forecast(request: ForecastRequest, receipt: PinnedBytes) -> ValidationResult:
    _receipt_pin(receipt)
    return _verify(receipt, run_forecast(request))


def verify_portfolio(request: PortfolioRequest, receipt: PinnedBytes) -> ValidationResult:
    _receipt_pin(receipt)
    return _verify(receipt, run_portfolio(request))


def verify_fill(request: FillRequest, receipt: PinnedBytes) -> ValidationResult:
    _receipt_pin(receipt)
    return _verify(receipt, run_fill(request))


def run_preflight(request: PreflightRequest) -> ValidationResult:
    if type(request) is not PreflightRequest or type(request.family) is not str or request.family not in preflight.FAMILIES:
        _fail("invalid_request")
    source = _source(request, PreflightRequest, preflight.FAMILIES[request.family][1])
    metadata = request.metadata
    if metadata is not None:
        if type(metadata) is not PinnedBytes:
            _fail("invalid_request")
        if not 0 < len(metadata.data) <= preflight.MAX_METADATA:
            _fail("source_bounds")
        if sha256(metadata.data) != _pin(metadata.expected_sha256):
            _fail("pin_mismatch")
    try:
        raw = preflight.receipt_bytes(
            source.data, expected_family=request.family, expected_source_sha256=source.expected_sha256,
            metadata=metadata.data if metadata else None,
            expected_metadata_sha256=metadata.expected_sha256 if metadata else None,
        )
        status = change.bounded_json(raw)["status"]
    except (ValueError, TypeError, KeyError, ArithmeticError):
        _fail("preflight_rejected")
    return ValidationResult(request.family, "parser_diagnostics_only", status, raw, sha256(raw),
                            "computed_locally_pinned_source")


def verify_preflight(request: PreflightRequest, receipt: PinnedBytes) -> ValidationResult:
    _receipt_pin(receipt)
    return _verify(receipt, run_preflight(request))


def run_change_control(request: ChangeControlRequest) -> ValidationResult:
    if type(request) is not ChangeControlRequest or not isinstance(request.prior_manifest, Path) or not isinstance(
        request.current_manifest, Path
    ):
        _fail("invalid_request")
    p1, p2 = _pin(request.prior_manifest_sha256), _pin(request.current_manifest_sha256)
    try:
        raw = change.receipt_bytes(request.prior_manifest, p1, request.current_manifest, p2)
    except (ValueError, TypeError, KeyError, OSError, ArithmeticError):
        _fail("change_control_rejected")
    return ValidationResult("four_family_governance", "revision_history_only", "history_packaged_no_pooled_decision",
                            raw, sha256(raw), "computed_from_pinned_revision_manifests")


def verify_change_control(request: ChangeControlRequest, receipt: PinnedBytes) -> ValidationResult:
    _receipt_pin(receipt)
    return _verify(receipt, run_change_control(request))


def _write(path: Path, raw: bytes) -> None:
    if not isinstance(path, Path):
        _fail("invalid_local_path")
    try:
        strategy.write_receipt(path, raw)
    except FileExistsError:
        _fail("destination_exists")
    except (ValueError, OSError, TypeError):
        _fail("invalid_local_path")


def _result(result: ValidationResult) -> None:
    if type(result) is not ValidationResult or type(result.receipt) is not bytes:
        _fail("invalid_request")
    allowed = {
        "native_descriptive_receipt": {
            "strategy": {"descriptive_support_present"},
            "forecast": {"descriptive_support_present", "support_withheld"},
            "portfolio": {"declared_snapshot_complete", "support_withheld"},
            "fill": {"declared_snapshots_match", "reconciliation_blocked"},
        },
        "parser_diagnostics_only": {kind: {
            "blocked", "rights_review_required", "preflight_ready_for_designated_native_validation"
        } for kind in preflight.FAMILIES},
        "revision_history_only": {"four_family_governance": {"history_packaged_no_pooled_decision"}},
    }
    if (type(result.result_kind) is not str or type(result.family) is not str or type(result.status) is not str
            or result.status not in allowed.get(result.result_kind, {}).get(result.family, set())
            or type(result.verification) is not str or result.verification not in {
                "computed_locally_pinned_source", "computed_from_pinned_revision_manifests",
                "exact_recomputed_receipt_identity",
            } or not 0 < len(result.receipt) <= change.MAX_RECEIPT):
        _fail("invalid_request")
    if sha256(result.receipt) != _pin(result.receipt_sha256):
        _fail("receipt_mismatch")
    try:
        if result.result_kind == "native_descriptive_receipt":
            facts = change.evidence("ledger" if result.family == "fill" else result.family,
                                    result.receipt, result.receipt_sha256)
            if facts["support"] != result.status:
                raise ValueError("inconsistent status")
        else:
            doc = change.bounded_json(result.receipt)
            if result.result_kind == "parser_diagnostics_only":
                checksum = "body_sha256"
                if (doc["schema"] != preflight.RESULT or doc["expected_family"] != result.family
                        or doc["status"] != result.status):
                    raise ValueError("inconsistent status")
            else:
                checksum = "content_sha256"
                if doc["schema"] != change.RECEIPT:
                    raise ValueError("inconsistent schema")
            body = doc.copy()
            claimed = body.pop(checksum)
            if sha256(canonical(body)) != claimed or canonical(doc) + b"\n" != result.receipt:
                raise ValueError("inconsistent receipt")
    except (ValueError, TypeError, KeyError, ArithmeticError):
        _fail("native_receipt_invalid")


def save_private_receipt(result: ValidationResult, path: Path) -> None:
    """Explicit opt-in; native aggregate bytes may be financially sensitive."""
    _result(result)
    _write(path, result.receipt)


def save_redacted_summary(result: ValidationResult, path: Path) -> None:
    """Explicit opt-in, no overwrite. Digest commitments can remain identifiable."""
    _result(result)
    _write(path, result.redacted_summary())
