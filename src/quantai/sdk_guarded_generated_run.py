"""Generated-only, explicitly executed resource-guarded local SDK jobs.

The original general local job API remains unchanged. This guard permits only
the four reviewed synthetic source/metadata pairs, not customer inputs.
"""
from __future__ import annotations

from pathlib import Path

from quantai import sdk_local_jobs as jobs
from quantai import sdk_resource_budget as budget
from quantai.paper.model import canonical
from quantai.research import cross_family_preflight as preflight
from quantai.research.validation_change_control import bounded_json, digest, pin, pinned_read, require

REVIEW = "quantai-sdk-generated-guarded-run-v1"
FIXTURE_PINS = {
    "strategy": ("320c006e742f342f555e2dcc6b74a80376d6eb29e0cd226a6b156a3d8e0f26fe",
                 "9bd04d831e786fd4f8aed127f97bbb0992ba2a2efb44452b71b45128e7a67a15"),
    "forecast": ("2f4e3253997e649729b2e9a40439a7fbce8de4eaeac094094a06026bca0940a4",
                 "a49554feacfbfbe1f9323211d8720b245a19a1802014733eca6b100ffd41d1f0"),
    "portfolio": ("44194616a9f9d6076eb279c1effe564a2883517d177434a28c1122359aa71342",
                  "487adf270c2dda0be3ccc0e89968072e578e8476beccf5e537936ed8d7bc4633"),
    "fill": ("7eaded3cf854d188dfdabd67779f43d729d0c5125afd8a5c50f587dd40a8099e",
             "21a969de74cca1634c8c3f245b6a78b2f93b1af74e17905bb6d081a22f32a177"),
}


def _admitted(manifest_path, manifest_pin, budget_raw, budget_pin, admission_raw, admission_pin):
    require(type(admission_raw) is bytes and 0 < len(admission_raw) <= budget.MAX_RECEIPT
            and digest(admission_raw) == pin(admission_pin), "independent bounded admission receipt required")
    manifest, schedule = jobs._manifest(manifest_path, manifest_pin)
    for row in schedule:
        require((row["source"]["sha256"], row["metadata"]["sha256"]) == FIXTURE_PINS[row["family"]],
                "only exact reviewed generated fixture pairs permitted")
    current = budget.compose(manifest, manifest_pin, budget_raw, budget_pin)
    require(current == admission_raw, "current resource admission differs from pinned reviewed receipt")
    review = bounded_json(current)
    require(review["status"] == "budget_and_preflight_admitted_review_required"
            and all(row["pins_verified"] and type(row["primary_records"]) is int
                    and row["preflight_status"] == "preflight_ready_for_designated_native_validation"
                    and not row["issues"] for row in review["jobs"]),
            "resource or parser admission withheld")
    return manifest, schedule, review


def _capture(manifest, manifest_pin, schedule, review):
    # Bounded aggregate payload capture (only fixed small generated fixtures).
    # All snapshots and pins verified before first native-dispatch attempt.
    snapshots = []
    for job, row in zip(schedule, review["jobs"], strict=True):
        source = budget._snapshot(manifest.parent, job["source"], preflight.FAMILIES[job["family"]][1])
        meta = budget._snapshot(manifest.parent, job["metadata"], preflight.MAX_METADATA)
        require(source[1].st_size == row["source_bytes"] and meta[1].st_size == row["metadata_bytes"],
                "source changed after admitted resource review")
        snapshots.append((source, meta))
    captured = []
    total = 0
    for job, row, pair in zip(schedule, review["jobs"], snapshots, strict=True):
        source, meta = (budget._read(snap) for snap in pair)
        total += len(source)+len(meta)
        require(len(source)+len(meta) == row["input_bytes"]
                and len(source)+len(meta) <= review["limits"]["max_job_input_bytes"]
                and total <= review["limits"]["max_total_referenced_input_bytes"],
                "captured payload exceeds pinned resource bounds")
        captured.append((jobs.sdk.PinnedBytes(source, job["source"]["sha256"]),
                         jobs.sdk.PinnedBytes(meta, job["metadata"]["sha256"])))
    require(total == review["total_referenced_input_bytes"], "captured payload count differs")
    for pair in snapshots:
        for snap in pair:
            budget._check_snapshot(snap)
    require(jobs._manifest(manifest, manifest_pin)[1] == schedule,
            "manifest changed before guarded execution")
    return tuple(captured)


def _summary(manifest_pin, budget_pin, admission_pin, review, *, executed, result=None):
    assertions = {
        "actual_customer_data_used": False, "source_rights_verified": False,
        "actual_independent_validation": False, "memory_or_runtime_measured": False,
        "physical_disk_allocation_guaranteed": False, "disk_space_reserved": False,
        "public_deployment_authorized": False, "trade_authorized": False,
    }
    body = {"schema": REVIEW, "scope": "fixed_reviewed_generated_fixture_local_sdk_only",
            "manifest_sha256": manifest_pin, "budget_sha256": budget_pin,
            "admission_sha256": admission_pin,
            "status": "generated_guarded_run_completed" if executed else "review_ready_execution_not_requested",
            "explicit_generated_execution_requested": executed, "job_count": review["job_count"],
            "admitted_payload_bytes": review["total_referenced_input_bytes"],
            "admitted_primary_records": review["total_primary_records"],
            "logical_output_reservation_bytes": review["maximum_logical_output_reservation_bytes"],
            "maximum_output_slots": review["maximum_output_artifact_slots"],
            "native_job_run": result, "assertions": assertions}
    return canonical({**body, "content_sha256": digest(canonical(body))})+b"\n"


def guarded(manifest: Path, manifest_pin: str, budget_raw: bytes, budget_pin: str,
            admission_raw: bytes, admission_pin: str, *, execute=False, output: Path | None = None) -> bytes:
    """Check current exact local generated admission; dispatch only on explicit opt-in."""
    require(type(execute) is bool and bool(output is not None) == execute,
            "explicit generated execution and fresh output must be requested together")
    if execute:
        output = jobs._output_path(output)
        if output.exists() or output.is_symlink():
            raise FileExistsError("generated job output already exists")
    manifest, schedule, review = _admitted(manifest, manifest_pin, budget_raw, budget_pin,
                                            admission_raw, admission_pin)
    if not execute:
        return _summary(manifest_pin, budget_pin, admission_pin, review, executed=False)
    captured = _capture(manifest, manifest_pin, schedule, review)
    files, completion = jobs._compose_schedule(manifest.parent, schedule, manifest_pin, captured=captured)
    # Logical output budget includes all native files and the completion marker.
    retained = len(files)+1
    total = len(completion)+sum(map(len, files.values()))
    require(retained <= min(review["maximum_output_artifact_slots"], review["limits"]["max_output_artifact_slots"])
            and total <= min(review["maximum_logical_output_reservation_bytes"],
                             review["limits"]["max_output_reservation_bytes"])
            and all(len(raw) <= jobs.MAX_OUTPUT for raw in [*files.values(), completion]),
            "generated outputs exceed admitted logical budget")
    observed = bounded_json(completion)
    require(observed["manifest_sha256"] == manifest_pin and observed["job_count"] == len(schedule),
            "native completion scope mismatch")
    result = jobs._publish(output, files, completion)
    result.update({"actual_logical_output_bytes": total,
                   "native_dispatch_attempt_count": sum(row["native_dispatch_attempted"] for row in observed["jobs"])})
    return _summary(manifest_pin, budget_pin, admission_pin, review, executed=True, result=result)


def guarded_paths(manifest, manifest_pin, budget_path, budget_pin, admission_path, admission_pin, **kwargs):
    return guarded(manifest, manifest_pin, pinned_read(budget_path, budget_pin, budget.MAX_POLICY), budget_pin,
                   pinned_read(admission_path, admission_pin, budget.MAX_RECEIPT), admission_pin, **kwargs)
