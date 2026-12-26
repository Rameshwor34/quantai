"""Offline CI orchestration for the fixed, previously frozen generated SDK suite."""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from quantai import sdk_guarded_generated_run as guard
from quantai import sdk_local_jobs as jobs
from quantai.paper.journal import _checked_local_path
from quantai.paper.model import canonical
from quantai.research import cross_family_preflight as preflight
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.validation_change_control import bounded_json, digest, fields, pinned_read, require

RECIPE = "fb4c3b957c66d06db331ea948d5dfe8f70e1e1d38b68bd402a2f12d612d8fdd3"
SUITE = "4011d3eacf004f2559a6ec4a4fdda45f5eaff0742ef801d1a6b05bbfad3c4496"
DRY = "0e9b542949536c8c982aaba3840535d8a4ba183c4734d8121e79bdcc4f215a72"
PASSED = "354ee3b850025b9b6717be9ec28d60941fb9888f0439ecf3ff04c2eef17361e2"
SCHEMA = "quantai-sdk-offline-generated-ci-v1"
RECIPE_NAME = "generated_sdk_acceptance_recipe_v1.json"
COMPLETE = "ci-review.json"
STAGES = ("materialize", "independent_dry_plan", "execute_generated_suite", "independent_artifact_readback")
STDOUT_LIMIT = 32768
STDERR_LIMIT = 16384
REVIEW_LIMIT = 16384
SOURCE_NAMES = {"strategy": "import_preflight_strategy_synthetic.txt", "forecast": "external_forecasts_synthetic.txt",
                "portfolio": "private_portfolio_table_native_synthetic.json", "fill": "executed_fill_ledger_synthetic.json"}
RECIPE_FILES = {"manifest-a.json", "manifest-b.json", "suite.json"} | {
    f"{name}-{role}.json" for name in ("first-positive", "second-positive", "byte-negative", "row-negative")
    for role in ("budget", "admission")}


class Refused(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _environment():
    # Do not forward arbitrary API keys, Python path injection or proxy variables.
    # Existing interpreter and local packages are used; no package install.
    retained = {"systemroot", "windir", "systemdrive", "path", "pathext", "temp", "tmp", "tmpdir",
                "home", "userprofile", "localappdata", "appdata", "lang", "lc_all", "lc_ctype"}
    return {key: value for key, value in os.environ.items() if key.casefold() in retained}


def _bounded_child(root: Path, script: str, args: list[str], seconds: float) -> bytes:
    require(script in {"prepare_sdk_generated_acceptance.py", "run_sdk_generated_acceptance.py"},
            "unsupported fixed local child operation")
    path = _checked_local_path(root/"scripts"/script, exists=True)
    return _capture([sys.executable, "-I", "-B", str(path), *args], root, seconds)


def _capture(command, cwd, seconds):
    """Bound both streams and direct child lifetime, no shell; no process-tree sandbox."""
    if seconds <= 0:
        raise Refused("timeout")
    buffers = (bytearray(), bytearray())
    overflow = threading.Event()
    failed = threading.Event()
    start = time.monotonic()
    process = subprocess.Popen(command, cwd=cwd, env=_environment(), stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=False,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    threads = []
    try:
        def reader(stream, buffer, limit):
            try:
                while True:
                    block = stream.read(4096)
                    if not block:
                        return
                    if len(buffer)+len(block) > limit:
                        overflow.set()
                        return
                    buffer.extend(block)
            except (ValueError, OSError):
                failed.set()
        threads = [threading.Thread(target=reader, args=(stream, buffer, limit), daemon=True)
                   for stream, buffer, limit in zip((process.stdout, process.stderr), buffers,
                                                     (STDOUT_LIMIT, STDERR_LIMIT), strict=True)]
        for thread in threads:
            thread.start()
        reason = None
        while process.poll() is None:
            if overflow.is_set():
                reason = "child_output_bound_exceeded"
                break
            if failed.is_set():
                reason = "child_capture_failed"
                break
            if time.monotonic()-start >= seconds:
                reason = "timeout"
                break
            time.sleep(0.01)
        if reason is not None and process.poll() is None:
            process.kill()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired as exc:
            raise Refused("child_termination_refused") from exc
        for thread in threads:
            thread.join(timeout=1)
        if reason:
            raise Refused(reason)
        if overflow.is_set():
            raise Refused("child_output_bound_exceeded")
        if failed.is_set() or any(t.is_alive() for t in threads):
            raise Refused("child_capture_failed")
        if time.monotonic()-start > seconds:
            raise Refused("timeout")
        if process.returncode != 0:
            raise Refused("child_nonzero_exit")
        return bytes(buffers[0])
    finally:
        # Avoid Popen context-manager's unconditional final wait. Even failed
        # termination has only bounded cleanup waits; no descendant guarantee.
        if process.poll() is None:
            try:
                process.kill()
                process.wait(timeout=0.5)
            except (OSError, subprocess.TimeoutExpired):
                pass
        for thread, stream in zip(threads, (process.stdout, process.stderr), strict=False):
            if not thread.is_alive():
                stream.close()


def _root_inventory(path, expected_dirs, expected_files):
    jobs._directory(path)
    with os.scandir(path) as scan:
        entries = {entry.name: entry for entry in scan}
    require(set(entries) == set(expected_dirs)|set(expected_files), "offline CI inventory mismatch")
    for name in expected_dirs:
        jobs._directory(path/name)
    for name in expected_files:
        _checked_local_path(path/name, exists=True)


def _verify_inputs(root, materialized):
    fixture = root/"tests"/"fixtures"
    doc = fields(bounded_json(pinned_read(fixture/RECIPE_NAME, RECIPE, STDOUT_LIMIT)), {"schema", "files"})
    require(doc["schema"] == "quantai-sdk-generated-acceptance-recipe-v1" and len(doc["files"]) == len(RECIPE_FILES),
            "frozen recipe mismatch")
    seen = set()
    for row in doc["files"]:
        fields(row, {"file", "sha256", "utf8"})
        name = row["file"]
        require(name in RECIPE_FILES and name not in seen, "frozen recipe role mismatch")
        seen.add(name)
        raw = row["utf8"].encode("utf8")
        require(pinned_read(materialized/name, row["sha256"], STDOUT_LIMIT) == raw, "materialized recipe differs")
    require(seen == RECIPE_FILES, "frozen recipe completeness mismatch")
    expected = seen.copy()
    for family, name in SOURCE_NAMES.items():
        source_pin, metadata_pin = guard.FIXTURE_PINS[family]
        src = f"{family}-data.{name.rsplit('.', 1)[1]}"
        meta = f"{family}-meta.json"
        require(pinned_read(materialized/src, source_pin, preflight.FAMILIES[family][1])
                == pinned_read(fixture/name, source_pin, preflight.FAMILIES[family][1]), "materialized source differs")
        require(pinned_read(materialized/meta, metadata_pin, preflight.MAX_METADATA)
                == pinned_read(fixture/f"import_preflight_{family}_metadata_synthetic.json",
                               metadata_pin, preflight.MAX_METADATA), "materialized metadata differs")
        expected.update((src, meta))
    jobs._inventory(materialized, expected)
    return bounded_json(pinned_read(materialized/"suite.json", SUITE, STDOUT_LIMIT))


def _verify_outputs(spec, output):
    raw = pinned_read(output/"suite-review.json", PASSED, STDOUT_LIMIT)
    doc = bounded_json(raw)
    require(doc["suite_sha256"] == SUITE and doc["status"] == "suite_acceptance_passed"
            and doc["explicit_generated_execution_requested"] is True, "suite receipt scope mismatch")
    expected_dirs = set()
    total_files = total_bytes = total_dispatch = 0
    for ordinal, (scenario, result) in enumerate(zip(spec["scenarios"], doc["cases"], strict=True), 1):
        expected = scenario["expectation"]
        require(result["ordinal"] == ordinal and result["kind"] == expected["kind"], "case identity mismatch")
        if expected["kind"] == "resource_withheld":
            require(result["status"] == "expected_resource_withholding_no_dispatch"
                    and result["native_job_run"] is None and result["withhold_reason"] == expected["withhold_reason"],
                    "negative case not exact")
            continue
        name = f"case-{ordinal:04d}"
        expected_dirs.add(name)
        native = result["native_job_run"]
        require(result["status"] == "exact_native_acceptance_matched"
                and native["job_run_sha256"] == expected["job_run_sha256"], "positive completion mismatch")
        target = output/name
        jobs._directory(target)
        completion = pinned_read(target/jobs.COMPLETE, expected["job_run_sha256"], jobs.MAX_OUTPUT)
        content = bounded_json(completion)
        require(content["manifest_sha256"] == scenario["manifest"]["sha256"], "native manifest mismatch")
        names = {jobs.COMPLETE}
        case_bytes = len(completion)
        dispatch = 0
        for index, row in enumerate(content["jobs"], 1):
            require(row["ordinal"] == index and type(row["native_dispatch_attempted"]) is bool,
                    "native job identity mismatch")
            dispatch += row["native_dispatch_attempted"]
            stem = f"job-{index:04d}"
            for item in row["artifacts"]:
                filename = item["file"]
                require(filename in {stem+"-preflight.json", stem+"-native-summary.json", stem+"-private-native.json"}
                        and filename not in names, "invalid native artifact role")
                case_bytes += len(pinned_read(target/filename, item["sha256"], jobs.MAX_OUTPUT))
                names.add(filename)
        jobs._inventory(target, names)
        require(len(names) == expected["output_files"] == native["output_files"]
                and dispatch == expected["native_dispatch_attempts"] == native["native_dispatch_attempt_count"]
                and case_bytes == native["actual_logical_output_bytes"], "native output totals mismatch")
        total_files += len(names)
        total_bytes += case_bytes
        total_dispatch += dispatch
    _root_inventory(output, expected_dirs, {"suite-review.json"})
    require(total_bytes == doc["actual_known_native_logical_output_bytes"], "suite output total mismatch")
    return {"native_files": total_files, "native_logical_bytes": total_bytes,
            "native_dispatch_attempts": total_dispatch, "positive_cases": len(expected_dirs),
            "suite_review_sha256": PASSED}


def _policy(stage_timeout, total_timeout):
    require(type(stage_timeout) is int and 1 <= stage_timeout <= 120 and type(total_timeout) is int
            and stage_timeout <= total_timeout <= 360, "bounded explicit process deadlines required")
    return {"stage_timeout_seconds": stage_timeout, "total_timeout_seconds": total_timeout,
            "stdout_limit_bytes": STDOUT_LIMIT, "stderr_limit_bytes": STDERR_LIMIT}


def _report(policy, rows, result):
    body = {"schema": SCHEMA, "scope": "source_checkout_fixed_generated_offline_ci_only",
            "status": "offline_generated_ci_passed" if result is not None else "offline_generated_ci_failed",
            "recipe_sha256": RECIPE, "suite_sha256": SUITE, "expected_dry_sha256": DRY,
            "expected_suite_review_sha256": PASSED, "policy": policy, "stages": rows,
            "independent_artifact_readback": result,
            "assertions": {"actual_customer_data_used": False, "memory_or_runtime_measured": False,
                           "network_isolation_proven": False, "process_tree_sandbox_established": False,
                           "actual_independent_validation": False, "trade_authorized": False,
                           "deployment_authorized": False}}
    data = canonical({**body, "content_sha256": digest(canonical(body))})+b"\n"
    require(len(data) <= REVIEW_LIMIT, "CI receipt bound")
    return data


def run(root: Path, work: Path, *, execute=False, stage_timeout=30, total_timeout=120):
    require(execute is True, "explicit fixed-generated CI execution required")
    policy = _policy(stage_timeout, total_timeout)
    # Pin the frozen recipe before creating output or launching children.
    pinned_read(root/"tests"/"fixtures"/RECIPE_NAME, RECIPE, STDOUT_LIMIT)
    work = jobs._output_path(work)
    if work.exists() or work.is_symlink():
        raise FileExistsError("offline generated CI workdir exists")
    work.mkdir()
    inputs, output = work/"inputs", work/"outputs"
    start = time.monotonic()
    rows = [{"stage": name, "status": "not_run_after_failure"} for name in STAGES]
    result = None

    def remaining():
        available = total_timeout-(time.monotonic()-start)
        if available <= 0:
            raise Refused("timeout")
        return min(stage_timeout, available)

    common = ["--suite", str(inputs/"suite.json"), "--suite-sha256", SUITE]
    position = 0
    try:
        raw = _bounded_child(root, "prepare_sdk_generated_acceptance.py", ["--output", str(inputs)], remaining())
        require(bounded_json(raw) == {"suite_sha256": SUITE, "expected_report_sha256": PASSED,
                                     "materialized_files": 19, "native_scoring_run": False},
                "materialization receipt mismatch")
        spec = _verify_inputs(root, inputs)
        rows[position]["status"] = "passed"
        position += 1
        dry = _bounded_child(root, "run_sdk_generated_acceptance.py",
                             common+["--expected-report-sha256", DRY], remaining())
        require(digest(dry) == DRY and bounded_json(dry)["status"] == "plan_ready_execution_not_requested",
                "independent frozen dry gate mismatch")
        rows[position]["status"] = "passed"
        position += 1
        executed = _bounded_child(root, "run_sdk_generated_acceptance.py", common+
                                  ["--execute-generated-suite", "--output", str(output),
                                   "--expected-report-sha256", PASSED], remaining())
        require(digest(executed) == PASSED and bounded_json(executed)["status"] == "suite_acceptance_passed",
                "exact frozen suite gate mismatch")
        rows[position]["status"] = "passed"
        position += 1
        remaining()
        require(_verify_inputs(root, inputs) == spec, "input inventory changed")
        checked = _verify_outputs(spec, output)
        _root_inventory(work, {"inputs", "outputs"}, set())
        remaining()
        result = checked
        rows[position]["status"] = "passed"
    except Refused as exc:
        rows[position]["status"] = exc.code
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
        rows[position]["status"] = "receipt_or_inventory_refused"
    data = _report(policy, rows, result)
    write_receipt(work/COMPLETE, data)
    require(pinned_read(work/COMPLETE, digest(data), REVIEW_LIMIT) == data, "CI receipt readback mismatch")
    return data


def verify(root: Path, work: Path, review_pin: str):
    """Byte and artifact verification only; no execution, no process-history authentication."""
    work = jobs._output_path(work)
    raw = pinned_read(work/COMPLETE, review_pin, REVIEW_LIMIT)
    doc = bounded_json(raw)
    policy = _policy(doc["policy"]["stage_timeout_seconds"], doc["policy"]["total_timeout_seconds"])
    spec = _verify_inputs(root, work/"inputs")
    checked = _verify_outputs(spec, work/"outputs")
    _root_inventory(work, {"inputs", "outputs"}, {COMPLETE})
    expected = _report(policy, [{"stage": name, "status": "passed"} for name in STAGES], checked)
    require(raw == expected, "CI receipt does not match exact successful artifact readback")
    return {"verified": True, "ci_review_sha256": digest(raw), "native_files": checked["native_files"],
            "process_history_authenticated": False, "native_scoring_run": False}
