"""Versioned local tabular exchange for completed SDK job status only.

No native receipt bytes, source data, original labels, paths, metrics, scoring,
network transport, or source replay. Completion claims remain declared.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from quantai import sdk_local_jobs as jobs
from quantai.paper.journal import _checked_local_path
from quantai.paper.model import canonical
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.private_validation_project import _output_path
from quantai.research.validation_change_control import bounded_json, digest, fields, pin, pinned_read, require
from quantai.sdk_job_archive import _completion

SOURCE_SCHEMA = "quantai-sdk-job-status-exchange-source-v1"
SCHEMA = "quantai-sdk-job-status-exchange-v1"
CSV = "jobs-status.csv"
CONTRACT = "exchange-contract.json"
MAX_RUNS = 8
# Freeze v1 vocabulary rather than widening it if future SDK enums grow.
MAX_JOBS = 12
FAMILIES = {"strategy", "forecast", "portfolio", "fill"}
MODES = {"preflight_only", "preflight_then_native"}
OUTPUTS = {"redacted_only", "private_native_and_redacted"}
ROW_STATUS = {"preflight_blocked", "rights_review_required", "preflight_only_completed",
              "native_result_withheld_or_mismatch", "native_descriptive_receipt_completed", "job_refused"}
PREFLIGHT_STATUS = {"blocked", "rights_review_required", "preflight_ready_for_designated_native_validation"}
NATIVE_STATUS = {
    "strategy": {"descriptive_support_present"}, "forecast": {"descriptive_support_present", "support_withheld"},
    "portfolio": {"declared_snapshot_complete", "support_withheld"},
    "fill": {"declared_snapshots_match", "reconciliation_blocked"},
}
ERROR_CODES = {
    "invalid_request", "source_bounds", "pin_mismatch", "invalid_declarations", "native_rejected",
    "native_receipt_invalid", "receipt_mismatch", "invalid_local_path", "destination_exists",
    "preflight_rejected", "change_control_rejected",
}
MAX_INDEX = 16384
MAX_CSV = 65536
MAX_CONTRACT = 32768
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,80}\.json\Z")
DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])\Z", re.I)
REF = re.compile(r"sha256:[0-9a-f]{64}\Z")
INTEGER = re.compile(r"(?:0|[1-9][0-9]{0,2})\Z")
COLUMN_SPEC = (
    ("run_ref", "sha256_reference", "completion_identity_commitment"),
    ("ordinal", "integer", "one_based_job_index"),
    ("family", "enum", "declared_native_family"),
    ("mode", "enum", "declared_local_action"),
    ("output_retention", "enum", "declared_output_class"),
    ("status", "enum", "declared_local_process_status_not_quality"),
    ("preflight_status", "enum", "declared_parser_status_or_not_run"),
    ("native_status", "enum", "declared_native_support_category_or_not_run"),
    ("native_dispatch_attempted", "boolean", "declared_attempt_not_approval"),
    ("failure_code", "enum", "categorical_sdk_error_or_none"),
    ("artifact_count", "integer", "declared_output_files_not_verified"),
    ("private_native_retained", "boolean", "declared_private_native_file_present_not_verified"),
)
HEADER = ",".join(v[0] for v in COLUMN_SPEC)
LIMITATIONS = [
    "Completion envelope and caller-supplied pins are checked, not native artifact bytes or original source inputs.",
    "Job status, retention and file count are declared process facts, not confirmed economic outcomes or quality.",
    "No actual execution/capture timestamp is present; no timestamp is inferred.",
    "Run digest references and job states can still identify a collection; share deliberately.",
]


@dataclass(frozen=True, slots=True)
class StatusRow:
    run_ref: str
    ordinal: int
    family: str
    mode: str
    output_retention: str
    status: str
    preflight_status: str
    native_status: str
    native_dispatch_attempted: bool
    failure_code: str
    artifact_count: int
    private_native_retained: bool

    def cells(self) -> tuple[str, ...]:
        return (
            self.run_ref, str(self.ordinal), self.family, self.mode, self.output_retention, self.status,
            self.preflight_status, self.native_status, str(self.native_dispatch_attempted).lower(), self.failure_code,
            str(self.artifact_count), str(self.private_native_retained).lower(),
        )


def _enum(value, allowed):
    require(type(value) is str and value in allowed, "unsupported exchange categorical value")
    return value


def _integer(text: str, low: int, high: int) -> int:
    require(type(text) is str and INTEGER.fullmatch(text) is not None, "exact integer cell required")
    value = int(text)
    require(low <= value <= high, "exchange integer bound")
    return value


def _boolean(value: str) -> bool:
    return _enum(value, {"true", "false"}) == "true"


def _ref(value: str) -> str:
    require(type(value) is str and REF.fullmatch(value) is not None, "exact completion reference required")
    return value


def _parse_row(cells: list[str]) -> StatusRow:
    require(len(cells) == len(COLUMN_SPEC), "unexpected exchange column count")
    row = StatusRow(
        _ref(cells[0]), _integer(cells[1], 1, MAX_JOBS), _enum(cells[2], FAMILIES),
        _enum(cells[3], MODES), _enum(cells[4], OUTPUTS), _enum(cells[5], ROW_STATUS),
        _enum(cells[6], PREFLIGHT_STATUS | {"not_run"}),
        _enum(cells[7], NATIVE_STATUS[cells[2]] | {"not_run"}),
        _boolean(cells[8]), _enum(cells[9], ERROR_CODES | {"none"}),
        _integer(cells[10], 0, 3), _boolean(cells[11]),
    )
    _validate_row(row)
    return row


def _validate_row(row: StatusRow) -> None:
    if row.mode == "preflight_only":
        require(row.output_retention == "redacted_only" and not row.native_dispatch_attempted,
                "invalid preflight-only exchange state")
    require((row.failure_code != "none") == (row.status == "job_refused"), "failure status mismatch")
    if row.preflight_status == "not_run":
        require(row.status == "job_refused" and row.native_status == "not_run"
                and not row.native_dispatch_attempted and row.artifact_count == 0 and not row.private_native_retained,
                "invalid not-run exchange state")
        return
    if row.preflight_status in {"blocked", "rights_review_required"}:
        require(row.status == ("preflight_blocked" if row.preflight_status == "blocked" else "rights_review_required")
                and row.native_status == "not_run" and not row.native_dispatch_attempted
                and row.artifact_count == 1 and not row.private_native_retained, "invalid blocked exchange state")
        return
    if row.mode == "preflight_only":
        require(row.status == "preflight_only_completed" and row.native_status == "not_run"
                and row.artifact_count == 1 and not row.private_native_retained, "invalid parser-only exchange result")
        return
    require(row.native_dispatch_attempted, "native phase was not explicitly attempted")
    if row.native_status == "not_run":
        require(row.status == "job_refused" and row.artifact_count == 1 and not row.private_native_retained,
                "invalid native refusal exchange state")
        return
    expected_status = ("native_result_withheld_or_mismatch" if row.native_status in
                       ("support_withheld", "reconciliation_blocked") else "native_descriptive_receipt_completed")
    private = row.output_retention == "private_native_and_redacted"
    require(row.status == expected_status and row.private_native_retained == private
            and row.artifact_count == (3 if private else 2), "invalid native output exchange state")


def _from_completion(raw: bytes, expected: str) -> tuple[StatusRow, ...]:
    doc, _ = _completion(raw, expected)
    require(doc["schema"] == "quantai-sdk-local-job-run-v1", "unsupported completion producer version")
    rows = []
    for item in doc["jobs"]:
        row = StatusRow(
            "sha256:"+expected, item["ordinal"], item["family"], item["mode"], item["output"], item["status"],
            item["preflight_status"] or "not_run", item["native_status"] or "not_run",
            item["native_dispatch_attempted"], item["failure"]["code"] if item["failure"] else "none",
            len(item["artifacts"]), any(a["file"].endswith("-private-native.json") for a in item["artifacts"]),
        )
        # Same strict exchange contract applies to export and import.
        rows.append(_parse_row(list(row.cells())))
    return tuple(rows)


def _source_index(path: Path, expected: str) -> tuple[tuple[StatusRow, ...], list[dict]]:
    path = _checked_local_path(path, exists=True)
    require(NAME.fullmatch(path.name) is not None and DEVICE.fullmatch(path.stem) is None,
            "safe source index basename required")
    index = fields(bounded_json(pinned_read(path, expected, MAX_INDEX)), {"schema", "runs"})
    require(index["schema"] == SOURCE_SCHEMA and type(index["runs"]) is list
            and 1 <= len(index["runs"]) <= MAX_RUNS, "bounded source run references required")
    seen_pins, seen_names = set(), {path.name.casefold()}
    rows = []
    for item in index["runs"]:
        item = fields(item, {"file", "completion_sha256"})
        name = item["file"]
        require(type(name) is str and NAME.fullmatch(name) is not None and DEVICE.fullmatch(name[:-5]) is None
                and name.casefold() not in seen_names, "unsafe or duplicate completion filename")
        sha = pin(item["completion_sha256"])
        require(sha not in seen_pins, "duplicate completion identity")
        seen_pins.add(sha)
        seen_names.add(name.casefold())
        raw = pinned_read(_checked_local_path(path.parent/name, exists=True), sha, jobs.MAX_OUTPUT)
        rows.extend(_from_completion(raw, sha))
    ordered = tuple(sorted(rows, key=lambda row: (row.run_ref, row.ordinal)))
    inventory = []
    for ref in sorted({r.run_ref for r in ordered}):
        inventory.append({"run_ref": ref, "declared_jobs": sum(r.run_ref == ref for r in ordered)})
    return ordered, inventory


def _csv(rows: tuple[StatusRow, ...]) -> bytes:
    return (HEADER+"\n"+"\n".join(",".join(r.cells()) for r in rows)+"\n").encode("ascii")


def _columns() -> list[dict]:
    return [{"name": name, "type": kind, "meaning_or_unit": unit} for name, kind, unit in COLUMN_SPEC]


def compose(index: Path, expected: str) -> tuple[bytes, bytes]:
    rows, inventory = _source_index(index, expected)
    raw = _csv(rows)
    require(0 < len(raw) <= MAX_CSV, "exchange CSV byte bound")
    body = {
        "schema": SCHEMA, "schema_version": 1, "encoding": "ascii_lf_unquoted_fixed_fields",
        "source_index_sha256": expected, "csv_sha256": digest(raw), "csv_bytes": len(raw),
        "columns": _columns(), "runs": inventory, "row_count": len(rows),
        "scope": "declared_completed_sdk_job_status_only",
        "assertions": {
            "artifact_bytes_verified": False, "source_replayed": False, "actual_independent_validation": False,
            "financial_values_exported": False, "public_sharing_cleared": False, "trade_authorized": False,
        },
        "limitations": list(LIMITATIONS),
    }
    contract = canonical({**body, "content_sha256": digest(canonical(body))})+b"\n"
    require(len(contract) <= MAX_CONTRACT, "exchange contract byte bound")
    return raw, contract


def import_rows(raw: bytes, csv_pin: str, contract: bytes, contract_pin: str) -> tuple[StatusRow, ...]:
    require(type(raw) is bytes and 0 < len(raw) <= MAX_CSV and digest(raw) == pin(csv_pin),
            "CSV independent pin or byte bound")
    require(type(contract) is bytes and 0 < len(contract) <= MAX_CONTRACT and digest(contract) == pin(contract_pin),
            "contract independent pin or byte bound")
    obj = fields(bounded_json(contract), {
        "schema", "schema_version", "encoding", "source_index_sha256", "csv_sha256", "csv_bytes", "columns",
        "runs", "row_count", "scope", "assertions", "limitations", "content_sha256",
    })
    body = {k: v for k, v in obj.items() if k != "content_sha256"}
    require(digest(canonical(body)) == pin(obj["content_sha256"]) and canonical(obj)+b"\n" == contract,
            "contract frame mismatch")
    require(obj["schema"] == SCHEMA and type(obj["schema_version"]) is int and obj["schema_version"] == 1
            and obj["encoding"] == "ascii_lf_unquoted_fixed_fields"
            and obj["scope"] == "declared_completed_sdk_job_status_only"
            and obj["columns"] == _columns() and obj["limitations"] == LIMITATIONS,
            "unsupported exchange version or column contract")
    pin(obj["source_index_sha256"])
    require(obj["csv_sha256"] == csv_pin and type(obj["csv_bytes"]) is int and obj["csv_bytes"] == len(raw),
            "contract CSV identity mismatch")
    claim = fields(obj["assertions"], {
        "artifact_bytes_verified", "source_replayed", "actual_independent_validation",
        "financial_values_exported", "public_sharing_cleared", "trade_authorized",
    })
    require(all(v is False for v in claim.values()), "unsupported asserted exchange claims")
    try:
        text = raw.decode("ascii")
    except UnicodeError:
        raise ValueError("exchange CSV must be ASCII") from None
    lines = text.split("\n")
    require(lines[0] == HEADER and lines[-1] == "" and "\r" not in text
            and 1 <= len(lines)-2 <= MAX_RUNS*MAX_JOBS, "CSV frame or row bound")
    require(type(obj["row_count"]) is int and obj["row_count"] == len(lines)-2, "row count mismatch")
    rows = tuple(_parse_row(line.split(",")) for line in lines[1:-1])
    require(_csv(rows) == raw, "noncanonical exchange CSV")
    require(list(rows) == sorted(rows, key=lambda row: (row.run_ref, row.ordinal)), "exchange row order mismatch")
    require(type(obj["runs"]) is list and 1 <= len(obj["runs"]) <= MAX_RUNS, "run count bound")
    expected_refs = sorted({r.run_ref for r in rows})
    declared = []
    for item in obj["runs"]:
        item = fields(item, {"run_ref", "declared_jobs"})
        ref = _ref(item["run_ref"])
        count = item["declared_jobs"]
        ordinals = [r.ordinal for r in rows if r.run_ref == ref]
        require(type(count) is int and 1 <= count <= MAX_JOBS and ordinals == list(range(1, count+1)),
                "missing, repeated or extra job ordinal")
        declared.append(ref)
    require(declared == expected_refs, "run inventory mismatch")
    return rows


def _read(path: Path, expected: str, cap: int) -> bytes:
    return pinned_read(_checked_local_path(path, exists=True), expected, cap)


def _summary(rows: tuple[StatusRow, ...], csv_pin: str, contract_pin: str) -> dict:
    return {
        "schema": SCHEMA, "csv_sha256": csv_pin, "contract_sha256": contract_pin,
        "run_count": len({r.run_ref for r in rows}), "job_count": len(rows),
        "artifact_bytes_verified": False, "source_replayed": False, "public_sharing_cleared": False,
    }


def export(index: Path, expected: str, output: Path) -> dict:
    output = _output_path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError("exchange output already exists")
    raw, contract = compose(index, expected)
    cp, jp = digest(raw), digest(contract)
    rows = import_rows(raw, cp, contract, jp)
    output.mkdir()
    write_receipt(output/CSV, raw)
    jobs._readback(output, {CSV: raw})
    write_receipt(output/CONTRACT, contract)
    jobs._readback(output, {CSV: raw, CONTRACT: contract})
    return _summary(rows, cp, jp)


def inspect(csv: Path, csv_pin: str, contract: Path, contract_pin: str) -> tuple[StatusRow, ...]:
    return import_rows(_read(csv, csv_pin, MAX_CSV), csv_pin, _read(contract, contract_pin, MAX_CONTRACT), contract_pin)


def verify(index: Path, expected: str, csv: Path, csv_pin: str, contract: Path, contract_pin: str) -> dict:
    observed_csv, observed_contract = _read(csv, csv_pin, MAX_CSV), _read(contract, contract_pin, MAX_CONTRACT)
    rows = import_rows(observed_csv, csv_pin, observed_contract, contract_pin)
    require((observed_csv, observed_contract) == compose(index, expected), "exchange differs from exact completion recomposition")
    return {**_summary(rows, csv_pin, contract_pin), "exact_completion_recomposition": True}
