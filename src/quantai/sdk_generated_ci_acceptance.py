"""Generated-only multi-scenario SDK CI acceptance, not a performance benchmark."""
from __future__ import annotations

import os
from pathlib import Path

from quantai import sdk_guarded_generated_run as guard
from quantai import sdk_local_jobs as jobs
from quantai import sdk_resource_budget as budget
from quantai.paper.model import canonical
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.validation_change_control import bounded_json, digest, fields, pin, pinned_read, require

SPEC = "quantai-sdk-generated-acceptance-suite-v1"
RESULT = "quantai-sdk-generated-acceptance-result-v1"
COMPLETE = "suite-review.json"
MAX_CASES = 6
MAX_SPEC = 32768
MAX_REPORT = 32768
MAX_TOTAL_JOBS = MAX_CASES*jobs.MAX_JOBS
MAX_TOTAL_RESERVATION = MAX_CASES*(1+3*jobs.MAX_JOBS)*jobs.MAX_OUTPUT
MAX_TOTAL_PAYLOAD = MAX_CASES*budget.LIMITS["max_total_referenced_input_bytes"]
NEGATIVE_CODES = {"aggregate_input_byte_budget_exceeded", "aggregate_primary_record_budget_exceeded",
                  "output_reservation_budget_exceeded"}


def _integer(value, low, high):
    require(type(value) is int and low <= value <= high, "bounded integer declaration required")
    return value


def _ref(value, parent, spec_name):
    ref = jobs._file_ref(value, spec_name, {"json"})
    return parent/ref["file"], ref["sha256"]


def _spec(path, expected):
    raw = pinned_read(path, expected, MAX_SPEC)
    obj = fields(bounded_json(raw), {"schema", "limits", "scenarios"})
    require(obj["schema"] == SPEC, "unsupported generated suite version")
    limits = fields(obj["limits"], {"max_total_jobs", "max_total_payload_bytes", "max_total_logical_output_bytes"})
    _integer(limits["max_total_jobs"], 1, MAX_TOTAL_JOBS)
    _integer(limits["max_total_payload_bytes"], 1, MAX_TOTAL_PAYLOAD)
    _integer(limits["max_total_logical_output_bytes"], MAX_REPORT, MAX_TOTAL_RESERVATION+MAX_REPORT)
    scenarios = obj["scenarios"]
    require(type(scenarios) is list and 2 <= len(scenarios) <= MAX_CASES, "bounded mixed acceptance suite required")
    rows = []
    seen = set()
    for row in scenarios:
        fields(row, {"case_id", "manifest", "budget", "admission", "expectation"})
        case_id = row["case_id"]
        require(type(case_id) is str and jobs.JOB_ID.fullmatch(case_id) and case_id.casefold() not in seen,
                "unique bounded suite case identifiers required")
        seen.add(case_id.casefold())
        refs = [_ref(row[key], path.parent, path.name) for key in ("manifest", "budget", "admission")]
        require(len({ref[0].name.casefold() for ref in refs}) == 3, "scenario input roles must be distinct")
        ex = row["expectation"]
        require(type(ex) is dict, "explicit scenario expectation required")
        if ex.get("kind") == "native_exact":
            fields(ex, {"kind", "job_run_sha256", "native_dispatch_attempts", "output_files"})
            pin(ex["job_run_sha256"])
            _integer(ex["native_dispatch_attempts"], 1, jobs.MAX_JOBS)
            _integer(ex["output_files"], 2, 1+3*jobs.MAX_JOBS)
        else:
            fields(ex, {"kind", "withhold_reason"})
            require(ex["kind"] == "resource_withheld" and type(ex["withhold_reason"]) is str
                    and ex["withhold_reason"] in NEGATIVE_CODES, "unsupported negative expectation")
        rows.append((refs, ex))
    require({ex["kind"] for _, ex in rows} == {"native_exact", "resource_withheld"},
            "suite requires both positive and resource-negative cases")
    return limits, rows


def _precheck(refs, ex):
    manifest, schedule = jobs._manifest(*refs[0])
    require(all((row["source"]["sha256"], row["metadata"]["sha256"]) == guard.FIXTURE_PINS[row["family"]]
                for row in schedule), "only exact reviewed generated fixture pairs permitted")
    budget_raw = pinned_read(*refs[1], budget.MAX_POLICY)
    admitted = pinned_read(*refs[2], budget.MAX_RECEIPT)
    current = budget.compose(manifest, refs[0][1], budget_raw, refs[1][1])
    require(current == admitted, "scenario reviewed admission replay mismatch")
    review = bounded_json(current)
    native = ex["kind"] == "native_exact"
    if native:
        require(review["status"] == "budget_and_preflight_admitted_review_required"
                and ex["native_dispatch_attempts"] == sum(row["mode"] == "preflight_then_native" for row in schedule)
                and ex["output_files"] <= review["maximum_output_artifact_slots"],
                "positive case resource or expectation mismatch")
    else:
        # Exact predefined known resource-negative case. Not any exception,
        # missing file, changed pin, unknown rights or arbitrary parser failure.
        reasons = set(review["batch_issues"])
        reason = ex["withhold_reason"]
        expected_reasons = {reason}
        if reason != "aggregate_primary_record_budget_exceeded":
            expected_reasons |= {"payload_reads_withheld_by_static_budget_or_inventory",
                                 "complete_primary_record_count_unavailable"}
        require(review["status"] == "resource_admission_withheld" and reasons == expected_reasons
                and all(not row["issues"] for row in review["jobs"]), "negative scenario reason mismatch")
        # Exercise the guard's actual dry refusal as a regression control. An
        # unrelated exception is not sufficient: the pinned reason was already
        # independently recomputed and this call must reject the known status.
        try:
            guard.guarded(manifest, refs[0][1], budget_raw, refs[1][1], admitted, refs[2][1])
        except ValueError as exc:
            require(str(exc) == "resource or parser admission withheld", "unexpected guard refusal")
        else:
            raise ValueError("guard accepted resource-withheld negative scenario")
    require(type(review["total_referenced_input_bytes"]) is int, "complete scenario payload inventory required")
    return review


def _prepare(spec, spec_pin):
    limits, scenarios = _spec(spec, spec_pin)
    reviews = [_precheck(refs, ex) for refs, ex in scenarios]
    # Charge every scenario's referenced payload size even if negative
    # static controls will not read it; no deduplication assumption.
    total_jobs = sum(r["job_count"] for r in reviews)
    total_payload = sum(r["total_referenced_input_bytes"] for r in reviews)
    reserve = MAX_REPORT + sum(r["maximum_logical_output_reservation_bytes"] for r, (_, ex) in
                               zip(reviews, scenarios, strict=True) if ex["kind"] == "native_exact")
    require(total_jobs <= limits["max_total_jobs"] and total_payload <= limits["max_total_payload_bytes"]
            and reserve <= limits["max_total_logical_output_bytes"], "suite aggregate capacity withheld")
    return limits, scenarios, reviews, total_jobs, total_payload, reserve


def _check_output(path, native, expected):
    completion = pinned_read(path/jobs.COMPLETE, native["job_run_sha256"], jobs.MAX_OUTPUT)
    doc = bounded_json(completion)
    inventory = {jobs.COMPLETE}
    total = len(completion)
    for row in doc["jobs"]:
        for item in row["artifacts"]:
            name = item["file"]
            stem = f"job-{row['ordinal']:04d}"
            require(name in {stem+"-preflight.json", stem+"-native-summary.json", stem+"-private-native.json"}
                    and name not in inventory, "invalid or duplicate native artifact role")
            raw = pinned_read(path/name, item["sha256"], jobs.MAX_OUTPUT)
            inventory.add(item["file"])
            total += len(raw)
    jobs._inventory(path, inventory)
    require(total == native["actual_logical_output_bytes"] and len(inventory) == native["output_files"],
            "native artifact inventory differs from guarded result")
    return (native["job_run_sha256"] == expected["job_run_sha256"]
            and native["output_files"] == expected["output_files"]
            and native["native_dispatch_attempt_count"] == expected["native_dispatch_attempts"])


def _suite_inventory(root, expected):
    with os.scandir(root) as scan:
        entries = {entry.name: entry for entry in scan}
    require(set(entries) == expected, "suite output inventory mismatch")
    for name, entry in entries.items():
        if name == COMPLETE:
            require(entry.is_file(follow_symlinks=False), "invalid suite completion marker")
        else:
            jobs._directory(root/name)


def run(spec: Path, spec_pin: str, *, execute=False, output: Path | None = None):
    """Validate all scenario preconditions, then explicitly evaluate generated cases."""
    require(type(execute) is bool and (output is not None) == execute,
            "explicit generated suite execution requires fresh output")
    if execute:
        output = jobs._output_path(output)
        if output.exists() or output.is_symlink():
            raise FileExistsError("suite output already exists")
    limits, scenarios, reviews, count, payload, reserve = _prepare(spec, spec_pin)
    rows = []
    stopped = False
    actual = 0
    emitted = set()
    if execute:
        output.mkdir()
    for ordinal, ((refs, ex), review) in enumerate(zip(scenarios, reviews, strict=True), 1):
        row = {"ordinal": ordinal, "kind": ex["kind"], "admission_status": review["status"],
               "status": "planned_only", "native_job_run": None,
               "withhold_reason": ex.get("withhold_reason")}
        rows.append(row)
        if not execute:
            continue
        if stopped:
            row["status"] = "not_run_after_failed_case"
            continue
        if ex["kind"] == "resource_withheld":
            row["status"] = "expected_resource_withholding_no_dispatch"
            continue
        name = f"case-{ordinal:04d}"
        target = output/name
        try:
            raw = guard.guarded_paths(*refs[0], *refs[1], *refs[2], execute=True, output=target)
            body = bounded_json(raw)
            native = body["native_job_run"]
            row["native_job_run"] = native
            actual += native["actual_logical_output_bytes"]
            emitted.add(name)
            require(actual + MAX_REPORT <= reserve, "suite actual logical output exceeds reservation")
            if _check_output(target, native, ex):
                row["status"] = "exact_native_acceptance_matched"
            else:
                row["status"] = "native_expectation_mismatch"
                stopped = True
        except (OSError, ValueError, TypeError, OverflowError, RecursionError, KeyError):
            # No raw exception, manifest names or input values in report.
            row["status"] = "generated_case_execution_or_inventory_refused"
            stopped = True
            if target.exists() or target.is_symlink():
                emitted.add(name)
    status = "plan_ready_execution_not_requested" if not execute else (
        "suite_acceptance_failed" if stopped else "suite_acceptance_passed")
    assertion = {"actual_customer_data_used": False, "source_rights_verified": False,
                 "actual_independent_validation": False, "memory_or_runtime_measured": False,
                 "disk_space_reserved": False, "trade_authorized": False, "deployment_authorized": False}
    body = {"schema": RESULT, "scope": "fixed_generated_sdk_ci_acceptance_only", "suite_sha256": spec_pin,
            "status": status, "explicit_generated_execution_requested": execute, "limits": limits,
            "scenario_count": len(scenarios), "referenced_jobs": count, "referenced_payload_bytes": payload,
            "maximum_logical_suite_output_reservation_bytes": reserve,
            "actual_known_native_logical_output_bytes": actual if execute and not stopped else None,
            "cases": rows, "assertions": assertion}
    report = canonical({**body, "content_sha256": digest(canonical(body))})+b"\n"
    require(len(report) <= MAX_REPORT, "suite report limit exceeded")
    if execute:
        # Report is last. A failure review is never a passing completion.
        _suite_inventory(output, emitted)
        write_receipt(output/COMPLETE, report)
        _suite_inventory(output, emitted|{COMPLETE})
        require(pinned_read(output/COMPLETE, digest(report), MAX_REPORT) == report, "suite receipt readback mismatch")
    return report
