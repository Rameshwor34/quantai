"""Deterministic local archive/restore of completed SDK-job output, not raw sources."""
from __future__ import annotations

import io
import os
import re
import zipfile
from pathlib import Path

from quantai import local_validation_sdk as sdk
from quantai import sdk_local_jobs as jobs
from quantai.paper.journal import _checked_local_path, read_bounded
from quantai.paper.model import canonical
from quantai.research import cross_family_preflight as schema_preflight
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.intake_validation_handoff import inspect_preflight
from quantai.research.private_validation_project import _directory, _inventory, _output_path
from quantai.research.validation_change_control import bounded_json, digest, evidence, fields, pin, require

SCHEMA = "quantai-sdk-job-archive-index-v1"
INDEX = "archive-index.json"
STAMP = (1980, 1, 1, 0, 0, 0)
ATTR = 0o100600 << 16
MAX_FILES = 1 + jobs.MAX_JOBS*3
MAX_TOTAL = MAX_FILES*jobs.MAX_OUTPUT
MAX_ARCHIVE = MAX_TOTAL + 128*1024
ARCHIVE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,80}\.zip\Z")
DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])\Z", re.I)
NATIVE_STATUS = {
    "strategy": {"descriptive_support_present"},
    "forecast": {"descriptive_support_present", "support_withheld"},
    "portfolio": {"declared_snapshot_complete", "support_withheld"},
    "fill": {"declared_snapshots_match", "reconciliation_blocked"},
}
ROW_STATUS = {
    "preflight_blocked", "rights_review_required", "preflight_only_completed",
    "native_result_withheld_or_mismatch", "native_descriptive_receipt_completed", "job_refused",
}
PREFLIGHT_STATUS = {"blocked", "rights_review_required", "preflight_ready_for_designated_native_validation"}


def _enum(value, values):
    require(type(value) is str and value in values, "invalid categorical job output")
    return value


def _frame(raw: bytes, checksum: str, keys: set[str]) -> dict:
    require(type(raw) is bytes and 0 < len(raw) <= jobs.MAX_OUTPUT, "bounded artifact required")
    obj = fields(bounded_json(raw), keys | {checksum})
    body = {k: v for k, v in obj.items() if k != checksum}
    require(digest(canonical(body)) == pin(obj[checksum]) and canonical(obj)+b"\n" == raw,
            "artifact frame digest or canonical bytes mismatch")
    return body


def _completion(raw: bytes, expected: str) -> tuple[dict, dict[str, tuple[str, str, str]]]:
    require(digest(raw) == pin(expected), "independent job completion pin mismatch")
    doc = _frame(raw, "content_sha256", {
        "schema", "manifest_sha256", "scope", "job_count", "jobs", "assertions", "limitations",
    })
    require(doc["schema"] == jobs.COMPLETION_SCHEMA and doc["scope"] == "local_explicit_independent_sdk_jobs_only",
            "unsupported SDK completion schema")
    pin(doc["manifest_sha256"])
    assertions = fields(doc["assertions"], {
        "source_rights_verified", "actual_independent_validation", "portfolio_valuation_certified",
        "model_performance_established", "customer_traction_inferred", "trade_authorized",
    })
    require(all(v is False for v in assertions.values()), "invalid completion claims")
    require(type(doc["jobs"]) is list and type(doc["job_count"]) is int
            and 1 <= doc["job_count"] == len(doc["jobs"]) <= jobs.MAX_JOBS, "bounded job count invalid")
    artifacts = {}
    for ordinal, row in enumerate(doc["jobs"], 1):
        row = fields(row, {
            "ordinal", "family", "mode", "output", "status", "preflight_status", "native_status",
            "preflight_receipt_sha256", "native_receipt_sha256", "failure", "native_dispatch_attempted", "artifacts",
        })
        require(type(row["ordinal"]) is int and row["ordinal"] == ordinal and type(row["native_dispatch_attempted"]) is bool,
                "job ordinal/dispatch declaration invalid")
        family = _enum(row["family"], jobs.FAMILIES)
        mode = _enum(row["mode"], jobs.MODES)
        output = _enum(row["output"], jobs.OUTPUTS)
        status = _enum(row["status"], ROW_STATUS)
        if status == "job_refused":
            failure = fields(row["failure"], {"code", "remediation"})
            code = _enum(failure["code"], sdk.ERRORS)
            require(failure["remediation"] == sdk.ERRORS[code], "invalid categorical failure")
        else:
            require(row["failure"] is None, "unexpected failure")
        pre_hash, native_hash = row["preflight_receipt_sha256"], row["native_receipt_sha256"]
        pre_status, native_status = row["preflight_status"], row["native_status"]
        if pre_hash is not None:
            pin(pre_hash)
            _enum(pre_status, PREFLIGHT_STATUS)
        else:
            require(pre_status is None and status == "job_refused" and not row["native_dispatch_attempted"],
                    "missing preflight receipt incompatible with job state")
        if native_hash is not None:
            pin(native_hash)
            _enum(native_status, NATIVE_STATUS[family])
            require(mode == "preflight_then_native" and row["native_dispatch_attempted"] and pre_status ==
                    "preflight_ready_for_designated_native_validation", "native receipt lacks explicit ready dispatch")
            require(status == ("native_result_withheld_or_mismatch" if native_status in
                              ("support_withheld", "reconciliation_blocked") else "native_descriptive_receipt_completed"),
                    "native receipt status mismatch")
        else:
            require(native_status is None and status not in {
                "native_result_withheld_or_mismatch", "native_descriptive_receipt_completed",
            }, "missing native receipt incompatible with job state")
        if mode == "preflight_only":
            require(output == "redacted_only" and not row["native_dispatch_attempted"], "invalid preflight-only mode")
        if status == "preflight_only_completed":
            require(mode == "preflight_only" and pre_status == "preflight_ready_for_designated_native_validation",
                    "invalid preflight-only completion")
        if status in ("preflight_blocked", "rights_review_required"):
            require(not row["native_dispatch_attempted"] and pre_status ==
                    ("blocked" if status == "preflight_blocked" else "rights_review_required"),
                    "invalid withheld preflight state")

        stem = f"job-{ordinal:04d}"
        required = {}
        if pre_hash is not None:
            required[stem+"-preflight.json"] = ("preflight", pre_hash)
        if native_hash is not None:
            required[stem+"-native-summary.json"] = ("summary", None)
            if output == "private_native_and_redacted":
                required[stem+"-private-native.json"] = ("private_native", native_hash)
        require(type(row["artifacts"]) is list and len(row["artifacts"]) == len(required),
                "job artifact count mismatch")
        for artifact in row["artifacts"]:
            artifact = fields(artifact, {"file", "sha256"})
            name = artifact["file"]
            require(type(name) is str and name in required and name not in artifacts, "unexpected artifact role/name")
            sha = pin(artifact["sha256"])
            role, expected_hash = required[name]
            require(expected_hash is None or sha == expected_hash, "job artifact digest mismatch")
            artifacts[name] = (sha, family, role)
    return doc, artifacts


def _preflight_redaction(report: dict) -> None:
    # The archive is never public-cleared, but avoid accepting a forged
    # redacted role containing arbitrary field names or free diagnostic text.
    require(report["detected_family"] in {*schema_preflight.FAMILIES, "unknown"}
            and report["detected_format"] in ("unknown", "csv", "json")
            and report["expected_format"] in ("csv", "json"), "unknown preflight family or format")
    sections = {
        "source", "source_format", "source_header", "source_records", "metadata", "metadata_declarations",
        "native_parser", "currencies", "cash", "positions", "fx_quotes", "position_mark", "embedded_declarations",
        "instruments", "opening", "closing", "opening_inventory", "closing_inventory", "fills",
    }
    known = (schema_preflight.METADATA_FIELDS | schema_preflight.PORT_FIELDS | schema_preflight.FILL_FIELDS
             | schema_preflight.MARK_FIELDS | schema_preflight.SNAP_FIELDS | schema_preflight.FILL_ROW
             | set(schema_preflight.fill.DECLARATIONS))
    for values in schema_preflight.DECL_FIELDS.values():
        known |= values
    for values, _ in schema_preflight.PORT_ROWS.values():
        known |= values
    for header in schema_preflight.CSV_HEADERS:
        known |= set(header.split(","))
    for diag in report["diagnostics"]:
        require(diag["section"] in sections and all(type(k) is str and k in known for k in diag["known_fields"]),
                "unknown redacted diagnostic role or field")
    require(report["limitations"] == [
        "preflight_is_not_strategy_or_forecast_scoring_portfolio_valuation_or_fill_reconciliation",
        "native_parser_admission_does_not_establish_performance_valuation_or_authenticity",
        "only_known_schema_field_names_and_counts_no_raw_values_unknown_keys_paths_or_source_hashes",
        "rights_are_user_declared_not_verified_no_automatic_family_switch_or_data_repair",
    ], "unknown preflight limitations")

def _verify_artifacts(completion: bytes, completion_pin: str, files: dict[str, bytes], allow_private: bool) -> dict:
    require(type(allow_private) is bool, "explicit private native permission required")
    doc, artifacts = _completion(completion, completion_pin)
    require(set(files) == set(artifacts), "archive artifact set mismatch")
    private = any(role == "private_native" for _, _, role in artifacts.values())
    require(not private or allow_private, "private native artifacts require explicit local opt-in")
    for row in doc["jobs"]:
        for entry in row["artifacts"]:
            name = entry["file"]
            sha, family, role = artifacts[name]
            raw = files[name]
            require(type(raw) is bytes and 0 < len(raw) <= jobs.MAX_OUTPUT and digest(raw) == sha,
                    "bounded artifact or digest mismatch")
            if role == "preflight":
                report = inspect_preflight(raw, family)
                _preflight_redaction(report)
                require(report["status"] == row["preflight_status"], "preflight status mismatch")
            elif role == "summary":
                report = _frame(raw, "content_sha256", {
                    "schema", "family", "result_kind", "status", "receipt_sha256",
                    "verification", "claims", "limitations",
                })
                require(report["schema"] == sdk.REDACTED_SCHEMA and report["family"] == family
                        and report["result_kind"] == "native_descriptive_receipt"
                        and report["status"] == row["native_status"]
                        and report["receipt_sha256"] == row["native_receipt_sha256"],
                        "native summary identity/status mismatch")
                claims = fields(report["claims"], {
                    "source_authenticity", "independent_validation", "model_performance", "valuation_certification",
                    "rights_verified", "review_approval", "trade_authorized",
                })
                require(all(v is False for v in claims.values()), "invalid native summary claims")
                require(report["verification"] == "computed_locally_pinned_source" and report["limitations"] == [
                    "Local native descriptive or diagnostics status only, not actual independent validation.",
                    "Receipt digests can be identifying; redacted output is not automatically cleared for publication.",
                ], "unknown native summary contract")
            else:
                facts = evidence("ledger" if family == "fill" else family, raw, sha)
                require(facts["support"] == row["native_status"], "private native status mismatch")
    return {
        "schema": SCHEMA, "scope": "exact_sdk_job_output_backup_only_no_source_replay",
        "completion_sha256": completion_pin, "file_count": len(files)+1,
        "private_native_present": private,
        "entries": [{"file": name, "sha256": digest(raw), "bytes": len(raw)}
                    for name, raw in sorted({**files, jobs.COMPLETE: completion}.items())],
        "container_timestamp_semantics": "fixed_1980_for_determinism_not_evidence_or_capture_time",
        "source_replayed": False, "public_sharing_cleared": False,
    }


def _archive_bytes(index: dict, files: dict[str, bytes]) -> bytes:
    contents = {**files, INDEX: canonical({**index, "content_sha256": digest(canonical(index))})+b"\n"}
    require(len(contents) <= MAX_FILES+1 and sum(map(len, contents.values())) <= MAX_TOTAL+jobs.MAX_OUTPUT,
            "archive size or member count bound")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
        for name, raw in sorted(contents.items()):
            info = zipfile.ZipInfo(name, date_time=STAMP)
            info.compress_type = zipfile.ZIP_STORED
            info.create_system = 3
            info.external_attr = ATTR
            archive.writestr(info, raw)
    blob = out.getvalue()
    require(len(blob) <= MAX_ARCHIVE, "archive byte bound")
    return blob


def pack_bytes(source: Path, completion_pin: str, *, allow_private: bool = False) -> bytes:
    require(type(allow_private) is bool, "explicit private native permission required")
    source = _output_path(source)
    info = _directory(source)
    completion = read_bounded(source/jobs.COMPLETE, jobs.MAX_OUTPUT)
    _, artifacts = _completion(completion, completion_pin)
    require(allow_private or not any(role == "private_native" for _, _, role in artifacts.values()),
            "private native artifacts require explicit local opt-in")
    inventory = set(artifacts) | {jobs.COMPLETE}
    _inventory(source, inventory)
    files = {name: read_bounded(source/name, jobs.MAX_OUTPUT) for name in sorted(artifacts)}
    index = _verify_artifacts(completion, completion_pin, files, allow_private)
    _inventory(source, inventory)
    require(read_bounded(source/jobs.COMPLETE, jobs.MAX_OUTPUT) == completion,
            "completion changed during archive")
    require(os.path.samestat(info, _directory(source)), "source directory changed during archive")
    return _archive_bytes(index, {**files, jobs.COMPLETE: completion})


def _open(raw: bytes, archive_pin: str, allow_private: bool) -> tuple[dict, dict[str, bytes]]:
    require(type(raw) is bytes and 0 < len(raw) <= MAX_ARCHIVE and digest(raw) == pin(archive_pin),
            "independent archive pin or byte bound")
    require(type(allow_private) is bool, "explicit private native permission required")
    try:
        with zipfile.ZipFile(io.BytesIO(raw), "r") as archive:
            entries = archive.infolist()
            require(2 <= len(entries) <= MAX_FILES+1 and archive.comment == b"", "archive inventory bound")
            names = set()
            total = 0
            for item in entries:
                name = item.filename
                require(name != "" and name not in names and not item.is_dir()
                        and (name in (INDEX, jobs.COMPLETE) or re.fullmatch(
                            r"job-[0-9]{4}-(?:preflight|native-summary|private-native)\.json", name)),
                        "unsafe or duplicate archive member")
                require(item.compress_type == zipfile.ZIP_STORED and item.flag_bits == 0
                        and item.external_attr == ATTR and item.create_system == 3 and item.date_time == STAMP
                        and item.extra == b"" and item.comment == b"" and 0 < item.file_size <= jobs.MAX_OUTPUT
                        and item.compress_size == item.file_size, "noncanonical or unsafe archive metadata")
                names.add(name)
                total += item.file_size
            require(total <= MAX_TOTAL+jobs.MAX_OUTPUT and INDEX in names and jobs.COMPLETE in names,
                    "archive total bounds or missing required files")
            index_raw = archive.read(INDEX)
            supplied = _frame(index_raw, "content_sha256", {
                "schema", "scope", "completion_sha256", "file_count", "private_native_present",
                "entries", "container_timestamp_semantics", "source_replayed", "public_sharing_cleared",
            })
            require(type(supplied["private_native_present"]) is bool
                    and (allow_private or not supplied["private_native_present"])
                    and (allow_private or not any(n.endswith("-private-native.json") for n in names)),
                    "private native archive requires explicit local opt-in")
            completion = archive.read(jobs.COMPLETE)
            _, refs = _completion(completion, supplied["completion_sha256"])
            require(names == set(refs) | {INDEX, jobs.COMPLETE}, "archive differs from completed job inventory")
            files = {name: archive.read(name) for name in sorted(refs)}
    except (zipfile.BadZipFile, RuntimeError, OSError, KeyError):
        raise ValueError("invalid bounded SDK archive") from None
    computed = _verify_artifacts(completion, supplied["completion_sha256"], files, allow_private)
    require(canonical(computed) == canonical(supplied), "archive index mismatch")
    all_files = {**files, jobs.COMPLETE: completion}
    require(_archive_bytes(computed, all_files) == raw, "noncanonical archive container")
    return computed, all_files


def _archive_path(path: Path, exists: bool) -> Path:
    path = _checked_local_path(path, exists=exists)
    require(ARCHIVE_NAME.fullmatch(path.name) is not None and DEVICE.fullmatch(path.stem) is None,
            "safe local archive basename required")
    return path


def pack(source: Path, completion_pin: str, output: Path, *, allow_private: bool = False) -> dict:
    output = _archive_path(output, False)
    if output.exists() or output.is_symlink():
        raise FileExistsError("archive destination already exists")
    raw = pack_bytes(source, completion_pin, allow_private=allow_private)
    info, _ = _open(raw, digest(raw), allow_private)
    write_receipt(output, raw)
    require(read_bounded(output, MAX_ARCHIVE) == raw, "archive write readback mismatch")
    return _summary(info, digest(raw))


def _summary(index: dict, archive_pin: str) -> dict:
    return {
        "archive_sha256": archive_pin, "completion_sha256": index["completion_sha256"],
        "file_count": index["file_count"], "private_native_present": index["private_native_present"],
        "exact_archive_identity_checked": True, "source_replayed": False, "public_sharing_cleared": False,
    }


def inspect(path: Path, archive_pin: str, *, allow_private: bool = False) -> dict:
    raw = read_bounded(_archive_path(path, True), MAX_ARCHIVE)
    index, _ = _open(raw, archive_pin, allow_private)
    return _summary(index, archive_pin)


def restore(path: Path, archive_pin: str, output: Path, *, allow_private: bool = False) -> dict:
    output = _output_path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError("restored directory already exists")
    raw = read_bounded(_archive_path(path, True), MAX_ARCHIVE)
    index, files = _open(raw, archive_pin, allow_private)
    completion = files.pop(jobs.COMPLETE)
    output.mkdir()
    for name, data in sorted(files.items()):
        write_receipt(output/name, data)
    jobs._readback(output, files)
    write_receipt(output/jobs.COMPLETE, completion)
    jobs._readback(output, files, completion)
    return {**_summary(index, archive_pin), "exact_restored_inventory_checked": True}
