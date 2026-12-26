"""Bounded explicitly scheduled local SDK jobs, not a project-level score."""
from __future__ import annotations

import os
import re
from pathlib import Path

from quantai import local_validation_sdk as sdk
from quantai.paper.journal import _checked_local_path, read_bounded
from quantai.paper.model import canonical
from quantai.research import cross_family_preflight as preflight
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.private_validation_project import _directory, _inventory, _output_path
from quantai.research.validation_change_control import bounded_json, digest, fields, pin, require
from quantai.research.validation_change_control import pinned_read as _pinned_read

SCHEMA = "quantai-sdk-local-job-spec-v1"
COMPLETION_SCHEMA = "quantai-sdk-local-job-run-v1"
MAX_JOBS = 12
MAX_MANIFEST = 32768
MAX_OUTPUT = 256 * 1024
COMPLETE = "job-run.json"
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,80}\.(csv|txt|json)\Z")
JOB_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])\Z", re.I)
FAMILIES = {"strategy", "forecast", "portfolio", "fill"}
MODES = {"preflight_only", "preflight_then_native"}
OUTPUTS = {"redacted_only", "private_native_and_redacted"}


def _enum(value, allowed: set[str]) -> str:
    require(type(value) is str and value in allowed, "unsupported explicit job declaration")
    return value


def _file_ref(item, manifest_name: str, extensions: set[str]) -> dict:
    item = fields(item, {"file", "sha256"})
    name = item["file"]
    require(type(name) is str and NAME.fullmatch(name) is not None, "unsafe file basename")
    stem, ext = name.rsplit(".", 1)
    require(ext in extensions and DEVICE.fullmatch(stem) is None and name.casefold() != manifest_name.casefold(),
            "unsupported file role or manifest self-reference")
    pin(item["sha256"])
    return item


def _manifest(path: Path, expected: str) -> tuple[Path, list[dict]]:
    path = _checked_local_path(path, exists=True)
    require(NAME.fullmatch(path.name) is not None and path.suffix == ".json"
            and DEVICE.fullmatch(path.stem) is None, "safe local manifest filename required")
    raw = _pinned_read(path, expected, MAX_MANIFEST)
    doc = fields(bounded_json(raw), {"schema", "jobs"})
    require(doc["schema"] == SCHEMA and type(doc["jobs"]) is list and 1 <= len(doc["jobs"]) <= MAX_JOBS,
            "bounded job spec required")
    seen = set()
    for row in doc["jobs"]:
        row = fields(row, {"job_id", "family", "mode", "output", "source", "metadata"})
        job_id = row["job_id"]
        require(type(job_id) is str and JOB_ID.fullmatch(job_id) is not None and job_id.casefold() not in seen,
                "unique bounded local job labels required")
        seen.add(job_id.casefold())
        family = _enum(row["family"], FAMILIES)
        _enum(row["mode"], MODES)
        _enum(row["output"], OUTPUTS)
        extensions = {"csv", "txt"} if family in ("strategy", "forecast") else {"json"}
        source = _file_ref(row["source"], path.name, extensions)
        metadata = _file_ref(row["metadata"], path.name, {"json"})
        require(source["file"].casefold() != metadata["file"].casefold(), "source and metadata roles must differ")
        if row["mode"] == "preflight_only":
            require(row["output"] == "redacted_only", "preflight-only may not request a native receipt")
    # Same file can be referenced by different jobs, with separate pins/settings;
    # this is intentional repeated-job support, not one collection per family.
    return path, doc["jobs"]


def _sdk_request(family: str, source: sdk.PinnedBytes, metadata: sdk.PinnedBytes):
    issues = preflight.Issues()
    declarations, _ = preflight._metadata(metadata.data, family, issues)
    if declarations is None or issues.has_block():
        raise sdk.LocalValidationError("invalid_declarations")
    # Explicit requested family, never content-based detection. The metadata
    # declarations already received native parser admission in preflight.
    if family == "strategy":
        return sdk.run_strategy(sdk.StrategyRequest(source, declarations["basis"], declarations["clock"]))
    if family == "forecast":
        return sdk.run_forecast(sdk.ForecastRequest(
            source, declarations["horizon_minutes"], declarations["as_of_utc"],
            declarations["block_length_issue_clusters"],
        ))
    if family == "portfolio":
        return sdk.run_portfolio(sdk.PortfolioRequest(source))
    if family == "fill":
        return sdk.run_fill(sdk.FillRequest(source))
    raise sdk.LocalValidationError("invalid_request")


def _job(parent: Path, job: dict, ordinal: int, *, captured=None) -> tuple[dict, dict[str, bytes]]:
    family, mode, output = job["family"], job["mode"], job["output"]
    stem = f"job-{ordinal:04d}"
    files = {}
    row = {
        "ordinal": ordinal, "family": family, "mode": mode, "output": output,
        "status": "not_run", "preflight_status": None, "native_status": None,
        "preflight_receipt_sha256": None, "native_receipt_sha256": None,
        "failure": None, "native_dispatch_attempted": False, "artifacts": [],
    }
    try:
        if captured is None:
            source = sdk.PinnedBytes.read(
                parent / job["source"]["file"], job["source"]["sha256"], limit=preflight.FAMILIES[family][1],
            )
            metadata = sdk.PinnedBytes.read(
                parent / job["metadata"]["file"], job["metadata"]["sha256"], limit=preflight.MAX_METADATA,
            )
        else:
            source, metadata = captured
            require(type(source) is sdk.PinnedBytes and type(metadata) is sdk.PinnedBytes,
                    "captured immutable pinned inputs required")
            require(source.expected_sha256 == job["source"]["sha256"]
                    and metadata.expected_sha256 == job["metadata"]["sha256"]
                    and len(source.data) <= preflight.FAMILIES[family][1]
                    and len(metadata.data) <= preflight.MAX_METADATA, "captured input binding mismatch")
        diagnostics = sdk.run_preflight(sdk.PreflightRequest(family, source, metadata))
        row["preflight_status"] = diagnostics.status
        row["preflight_receipt_sha256"] = diagnostics.receipt_sha256
        # Native preflight is already redacted by its contract. Keep the
        # diagnostic receipt even when the job is stopped before native execution.
        files[stem+"-preflight.json"] = diagnostics.receipt
        if diagnostics.status != "preflight_ready_for_designated_native_validation":
            row["status"] = "preflight_blocked" if diagnostics.status == "blocked" else "rights_review_required"
        elif mode == "preflight_only":
            row["status"] = "preflight_only_completed"
        else:
            row["native_dispatch_attempted"] = True
            result = _sdk_request(family, source, metadata)
            summary = result.redacted_summary()
            row["native_status"] = result.status
            row["native_receipt_sha256"] = result.receipt_sha256
            files[stem+"-native-summary.json"] = summary
            if output == "private_native_and_redacted":
                files[stem+"-private-native.json"] = result.receipt
            row["status"] = ("native_result_withheld_or_mismatch" if result.status in
                             ("support_withheld", "reconciliation_blocked") else "native_descriptive_receipt_completed")
    except sdk.LocalValidationError as exc:
        row["status"] = "job_refused"
        row["failure"] = {"code": exc.code, "remediation": exc.remediation}
    # Stable ordinal artifact names and digest commitments, not private job IDs,
    # source/metadata paths or native numeric metrics.
    row["artifacts"] = [{"file": name, "sha256": digest(raw)} for name, raw in sorted(files.items())]
    return row, files


def compose(path: Path, expected: str) -> tuple[dict[str, bytes], bytes]:
    path, schedule = _manifest(path, expected)
    return _compose_schedule(path.parent, schedule, expected)


def _compose_schedule(parent: Path, schedule: list[dict], expected: str, *, captured=None):
    if captured is not None:
        require(type(captured) is tuple and len(captured) == len(schedule), "complete captured schedule required")
    rows = []
    files = {}
    for ordinal, job in enumerate(schedule, 1):
        if captured is None:
            row, outputs = _job(parent, job, ordinal)
        else:
            row, outputs = _job(parent, job, ordinal, captured=captured[ordinal-1])
        rows.append(row)
        files.update(outputs)
    body = {
        "schema": COMPLETION_SCHEMA, "manifest_sha256": expected,
        "scope": "local_explicit_independent_sdk_jobs_only",
        "job_count": len(rows), "jobs": rows,
        "assertions": {
            "source_rights_verified": False, "actual_independent_validation": False,
            "portfolio_valuation_certified": False, "model_performance_established": False,
            "customer_traction_inferred": False, "trade_authorized": False,
        },
        "limitations": [
            "Native jobs are explicitly scheduled after their source/metadata pin and preflight declaration checks.",
            "A ready preflight records asserted authorization only; source rights and authenticity are not verified.",
            "Job status and receipt presence are per-job local process facts, not a pooled quality or performance score.",
            "Rejected jobs remain present with fixed categorical errors; all listed outputs replay independently.",
            "Exact recomputation requires original pinned manifest and files on a compatible local native runtime.",
            "A redacted-only job retains native receipt commitment but not its private aggregate bytes.",
            "Digest commitments and ordinal-level statuses can still identify a collection; share deliberately.",
        ],
    }
    completion = canonical({**body, "content_sha256": digest(canonical(body))}) + b"\n"
    require(len(completion) <= MAX_OUTPUT and all(len(raw) <= MAX_OUTPUT for raw in files.values()),
            "output limit exceeded")
    return files, completion


def _readback(output: Path, files: dict[str, bytes], completion: bytes | None = None) -> None:
    info = _directory(output)
    inventory = set(files) if completion is None else set(files) | {COMPLETE}
    _inventory(output, inventory)
    for name, raw in files.items():
        require(read_bounded(output/name, MAX_OUTPUT) == raw, "job artifact readback mismatch")
    if completion is not None:
        require(read_bounded(output/COMPLETE, MAX_OUTPUT) == completion, "job run completion mismatch")
    _inventory(output, inventory)
    require(os.path.samestat(info, _directory(output)), "output directory identity changed")


def run(path: Path, expected: str, output: Path) -> dict:
    """Fresh directory only. Completion marker last; partial write is not a run."""
    output = _output_path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError("job output already exists")
    files, completion = compose(path, expected)
    return _publish(output, files, completion)


def _publish(output: Path, files: dict[str, bytes], completion: bytes) -> dict:
    output = _output_path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError("job output already exists")
    output.mkdir()
    for name, raw in sorted(files.items()):
        write_receipt(output/name, raw)
    _readback(output, files)
    write_receipt(output/COMPLETE, completion)
    _readback(output, files, completion)
    return {"job_run_sha256": digest(completion), "output_files": len(files)+1,
            "exact_local_readback": True, "actual_independent_validation": False}


def verify(path: Path, expected: str, output: Path, completion_sha256: str) -> dict:
    output = _output_path(output)
    _directory(output)
    observed = _pinned_read(output/COMPLETE, completion_sha256, MAX_OUTPUT)
    files, completion = compose(path, expected)
    require(observed == completion, "job run completion differs from exact recomputation")
    _readback(output, files, completion)
    return {"job_run_sha256": completion_sha256, "output_files": len(files)+1,
            "exact_local_recomputation": True, "actual_independent_validation": False}
