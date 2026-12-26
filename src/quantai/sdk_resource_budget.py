"""Pre-execution resource admission for existing, independently pinned local SDK jobs."""
from __future__ import annotations

import os
from pathlib import Path

from quantai import sdk_local_jobs as jobs
from quantai.paper.journal import _checked_local_path, read_bounded
from quantai.paper.model import canonical
from quantai.research import cross_family_preflight as preflight
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.validation_change_control import bounded_json, digest, fields, pin, pinned_read, require

POLICY = "quantai-sdk-local-resource-budget-v1"
RECEIPT = "quantai-sdk-local-resource-admission-v1"
MAX_POLICY = 4096
MAX_RECEIPT = 32768
LIMITS = {
    "max_jobs": jobs.MAX_JOBS,
    "max_job_input_bytes": max(limit for _, limit in preflight.FAMILIES.values()) + preflight.MAX_METADATA,
    "max_total_referenced_input_bytes": jobs.MAX_JOBS * (
        max(limit for _, limit in preflight.FAMILIES.values()) + preflight.MAX_METADATA),
    "max_primary_records_per_job": 200000,
    "max_total_primary_records": 2400000,
    "max_output_artifact_slots": 1 + 3*jobs.MAX_JOBS,
    "max_output_reservation_bytes": (1 + 3*jobs.MAX_JOBS)*jobs.MAX_OUTPUT,
}


def _budget(raw, expected, manifest_pin):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_POLICY and digest(raw) == pin(expected),
            "bounded independently pinned budget required")
    obj = fields(bounded_json(raw), {"schema", "manifest_sha256", *LIMITS})
    require(obj["schema"] == POLICY and obj["manifest_sha256"] == pin(manifest_pin),
            "budget must bind this exact job manifest")
    result = {}
    for key, limit in LIMITS.items():
        val = obj[key]
        require(type(val) is int and 1 <= val <= limit, "invalid bounded resource policy")
        result[key] = val
    return result


def _snapshot(parent, ref, role_limit):
    path = _checked_local_path(parent / ref["file"], exists=True)
    stat = path.lstat()
    require(0 < stat.st_size <= role_limit, "source role byte limit")
    return path, stat, ref["sha256"]


def _check_snapshot(snapshot):
    path, old, _ = snapshot
    _checked_local_path(path, exists=True)
    now = path.lstat()
    require(os.path.samestat(old, now) and old.st_size == now.st_size and old.st_mtime_ns == now.st_mtime_ns,
            "source changed after budget inventory")


def _read(snapshot):
    path, old, expected = snapshot
    _check_snapshot(snapshot)
    raw = read_bounded(path, old.st_size)
    _check_snapshot(snapshot)
    require(len(raw) == old.st_size and digest(raw) == expected, "source size or independent pin changed")
    return raw


def _slots(row):
    return 1 + int(row["mode"] == "preflight_then_native") + int(row["output"] == "private_native_and_redacted")


def _check_preflight(row, source, metadata):
    # Existing syntax/parser admission only; never jobs._job, jobs.compose,
    # sdk.run_strategy/forecast/portfolio/fill or native result generation.
    report = preflight.inspect_source(source, expected_family=row["family"], metadata=metadata,
                                      expected_source_sha256=row["source"]["sha256"],
                                      expected_metadata_sha256=row["metadata"]["sha256"])
    return report["status"], report["source"]["record_count"]


def compose(manifest_path: Path, manifest_pin: str, budget_raw: bytes, budget_pin: str) -> bytes:
    """Sequential budget inventory and parser-only diagnostics, no execution authority."""
    limits = _budget(budget_raw, budget_pin, manifest_pin)
    manifest, schedule = jobs._manifest(manifest_path, manifest_pin)
    rows, snapshots, batch_codes = [], [], []
    slots = 1 + sum(_slots(row) for row in schedule)
    reservation = slots*jobs.MAX_OUTPUT
    if len(schedule) > limits["max_jobs"]:
        batch_codes.append("job_count_budget_exceeded")
    if slots > limits["max_output_artifact_slots"]:
        batch_codes.append("output_artifact_slots_budget_exceeded")
    if reservation > limits["max_output_reservation_bytes"]:
        batch_codes.append("output_reservation_budget_exceeded")
    # Metadata and source references billed each time scheduled, including
    # repeated paths. No deduplication savings are assumed by this policy.
    for ordinal, row in enumerate(schedule, 1):
        entry = {"ordinal": ordinal, "family": row["family"], "mode": row["mode"],
                 "output": row["output"], "maximum_output_slots": _slots(row),
                 "source_bytes": None, "metadata_bytes": None, "input_bytes": None,
                 "pins_verified": False, "primary_records": None, "preflight_status": None,
                 "issues": []}
        rows.append(entry)
        try:
            source = _snapshot(manifest.parent, row["source"], preflight.FAMILIES[row["family"]][1])
            entry["source_bytes"] = source[1].st_size
            meta = _snapshot(manifest.parent, row["metadata"], preflight.MAX_METADATA)
            entry["metadata_bytes"] = meta[1].st_size
            entry["input_bytes"] = source[1].st_size + meta[1].st_size
            snapshots.append((source, meta))
            if entry["input_bytes"] > limits["max_job_input_bytes"]:
                entry["issues"].append("per_job_input_byte_budget_exceeded")
        except (OSError, ValueError, TypeError):
            entry["issues"].append("unsafe_missing_or_oversize_input")
            snapshots.append(None)
    total_input = (sum(entry["input_bytes"] for entry in rows)
                   if all(entry["input_bytes"] is not None for entry in rows) else None)
    if total_input is None:
        batch_codes.append("complete_input_byte_inventory_unavailable")
    elif total_input > limits["max_total_referenced_input_bytes"]:
        batch_codes.append("aggregate_input_byte_budget_exceeded")
    # Fail before reading payload bytes on any static failure; no partial admission.
    static_ok = not batch_codes and not any(row["issues"] for row in rows)
    if static_ok:
        for entry, row, pair in zip(rows, schedule, snapshots, strict=True):
            try:
                source, metadata = (_read(snap) for snap in pair)
                entry["pins_verified"] = True
                status, count = _check_preflight(row, source, metadata)
                entry["preflight_status"] = status
                # Count only validated shape/native parser admission; malformed
                # wrong-family and incomplete counts are not promoted.
                if status == "preflight_ready_for_designated_native_validation":
                    require(type(count) is int and count >= 0, "primary count withheld")
                    entry["primary_records"] = count
                    if count > limits["max_primary_records_per_job"]:
                        entry["issues"].append("per_job_primary_record_budget_exceeded")
                else:
                    entry["issues"].append("source_preflight_not_ready")
            except (OSError, ValueError, TypeError, OverflowError, RecursionError):
                entry["issues"].append("input_pin_read_or_parser_failure")
            finally:
                # No retained collection of raw source payloads; release references.
                source = metadata = None
        # Catch ordinary changes occurring after a prior role was checked. This
        # is not a lock, snapshot filesystem or hostile writer guarantee.
        for entry, pair in zip(rows, snapshots, strict=True):
            try:
                for snap in pair:
                    _check_snapshot(snap)
            except (OSError, ValueError, TypeError):
                entry["pins_verified"] = False
                entry["primary_records"] = None
                entry["issues"].append("source_inventory_changed")
        require(jobs._manifest(manifest_path, manifest_pin)[1] == schedule,
                "manifest changed during resource admission")
    else:
        batch_codes.append("payload_reads_withheld_by_static_budget_or_inventory")
    total_records = (sum(entry["primary_records"] for entry in rows)
                     if all(entry["primary_records"] is not None for entry in rows) else None)
    if total_records is None:
        batch_codes.append("complete_primary_record_count_unavailable")
    elif total_records > limits["max_total_primary_records"]:
        batch_codes.append("aggregate_primary_record_budget_exceeded")
    admitted = not batch_codes and not any(row["issues"] for row in rows)
    body = {
        "schema": RECEIPT, "scope": "local_sdk_pre_execution_resource_admission_only",
        "manifest_sha256": manifest_pin, "budget_sha256": budget_pin,
        "status": "budget_and_preflight_admitted_review_required" if admitted else "resource_admission_withheld",
        "limits": limits, "job_count": len(schedule), "total_referenced_input_bytes": total_input,
        "maximum_output_artifact_slots": slots, "maximum_logical_output_reservation_bytes": reservation,
        "total_primary_records": total_records, "payload_reads_admitted_by_static_budget": static_ok,
        "batch_issues": batch_codes, "jobs": rows,
        "assertions": {"native_validation_run": False, "memory_or_runtime_measured": False,
                       "disk_space_reserved": False, "future_execution_authorized": False,
                       "source_rights_verified": False, "physical_allocation_bound_established": False},
        "limits_of_review": [
            "Primary records are CSV data rows, forecast rows, positions or fills; ancillary JSON rows are not included.",
            "Role byte limits and max total referenced bytes gate reads; record limits gate admission after bounded parser-only preflight.",
            "Repeated roles are charged every scheduled use; manifest/budget bytes excluded from payload count but independently bounded.",
            "Every possible output uses existing per-artifact maximum, including completion; not physical disk usage or actual output size.",
            "No scoring, valuation, fill replay, execution, memory or time guarantee; original SDK may still refuse.",
            "Inputs can change after preflight; rerun with exact independent pins before any separate explicitly authorized operation.",
        ],
    }
    raw = canonical({**body, "content_sha256": digest(canonical(body))})+b"\n"
    require(len(raw) <= MAX_RECEIPT, "bounded resource receipt required")
    return raw


def compose_paths(manifest: Path, manifest_pin: str, budget: Path, budget_pin: str) -> bytes:
    return compose(manifest, manifest_pin, pinned_read(budget, budget_pin, MAX_POLICY), budget_pin)


def persist(path: Path, blob: bytes):
    write_receipt(_checked_local_path(path, exists=False), blob)
