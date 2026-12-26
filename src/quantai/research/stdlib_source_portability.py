"""Exact reviewed corrected source-package stdlib-only generated portability."""
from __future__ import annotations

import sys
from pathlib import Path

from quantai import sdk_local_jobs as jobs
from quantai import sdk_offline_ci_runner as ci
from quantai.paper.journal import _checked_local_path
from quantai.paper.model import canonical
from quantai.research import forecast_numerical_portability as num
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.public_source_extraction import extract_verified, verify_extracted
from quantai.research.public_source_package import verify_package
from quantai.research.validation_change_control import bounded_json, digest, pin, pinned_read, require

REV = "1666b76a1ddc6c335d3f6688782925d2750afbb0"
ARCHIVE = "25a6ddcdf25d0125961ba9f4b637061986bb91592aef61b187fba058b715263e"
INVENTORY = "1b8b1d16dd57d946793152067ac8abc954f9df5596643ab592781a6e569331fd"
SOURCE_COUNT = 2099
SOURCE_BYTES = 23188246
ARCHIVE_BYTES = 23831953
MARKER = "36a680688b3b65a8e3a87f3826fdaa9ec5770a300da20adf0750f1d680a813fc"
OBS = "quantai-reviewed-source-stdlib-portability-observation-v1"
REVIEW = "quantai-reviewed-source-stdlib-portability-review-v1"
MAX_RECEIPT = 16384
COMPLETE = "package-stdlib-review.json"
RUNTIMES = {"Windows": ("AMD64", [3,12,10], "664397bc9046aa641a4d541ffab7247d2caed13a3601d8dd07b7aebaeb9870bb"),
            "Linux": ("x86_64", [3,12,16], "7af04a573026ae1ba7e2f76c6e5ed96096958e55ce2113531829765a9a3b5566")}
ASSERTIONS = {"cold_dependency_install_tested": False, "dependency_distribution_bytes_verified": False,
              "general_package_runtime_equivalence_established": False, "runtime_identity_authenticated": False,
              "source_publisher_authenticated": False, "actual_customer_data_used": False,
              "network_isolation_proven": False, "actual_independent_validation": False,
              "commercial_clearance_established": False, "trade_authorized": False}
SCRIPTS = {"prepare_sdk_generated_acceptance.py", "run_sdk_generated_acceptance.py",
           "review_forecast_numerical_portability.py"}


def _runtime_expected(runtime):
    num._check_runtime(runtime)
    machine, version, expected_pin = RUNTIMES[runtime["system"]]
    require(runtime["machine"] == machine and runtime["python_version"] == version,
            "unreviewed exact package smoke runtime")
    return expected_pin


def _archive(archive, revision, archive_pin, inventory_pin):
    require((revision, archive_pin, inventory_pin) == (REV, ARCHIVE, INVENTORY),
            "only explicitly reviewed corrected source package admitted")
    path = _checked_local_path(archive, exists=True)
    require(path.stat().st_size == ARCHIVE_BYTES, "reviewed source archive size differs")
    info = verify_package(path, archive_pin)
    require(info["revision"] == REV and info["source_inventory_sha256"] == INVENTORY
            and info["source_file_count"] == SOURCE_COUNT and info["source_total_bytes"] == SOURCE_BYTES,
            "reviewed corrected package inventory differs")
    return info


def _source(source):
    marker = verify_extracted(source, expected_inventory_sha256=INVENTORY, expected_archive_sha256=ARCHIVE)
    require(marker["revision"] == REV and marker["content_sha256"] == MARKER and marker["complete"] is True
            and marker["source_file_count"] == SOURCE_COUNT and marker["source_total_bytes"] == SOURCE_BYTES
            and not (source/".git").exists(), "reviewed no-Git extraction differs")
    pinned_read(source/"src/quantai/research/external_forecast_validation.py", num.PRODUCER, 65536)
    pinned_read(source/"tests/fixtures/external_forecasts_synthetic.txt", num.FIXTURE, 65536)
    pinned_read(source/"tests/fixtures"/ci.RECIPE_NAME, ci.RECIPE, ci.STDOUT_LIMIT)
    return marker


ORIGIN = """
import json,sys
from pathlib import Path
root=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(root/"src"))
import quantai
print(json.dumps({"source_origin":Path(quantai.__file__).resolve()==root/"src/quantai/__init__.py",
"isolated":sys.flags.isolated==1,"no_site":sys.flags.no_site==1,
"no_site_paths":not any("site-packages" in p or "dist-packages" in p for p in sys.path),
"no_bytecode":sys.flags.dont_write_bytecode==1},sort_keys=True))
"""
ORIGIN_EXPECTED = {"source_origin": True, "isolated": True, "no_site": True, "no_site_paths": True, "no_bytecode": True}


def _origin(source):
    raw = ci._capture([sys.executable, "-I", "-S", "-B", "-c", ORIGIN, str(source)], source, 20)
    require(bounded_json(raw) == ORIGIN_EXPECTED, "stdlib child origin or flags differ")
    return ORIGIN_EXPECTED.copy()


def _child(source, name, args):
    require(name in SCRIPTS, "unsupported fixed extracted stdlib entrypoint")
    script = _checked_local_path(source/"scripts"/name, exists=True)
    return ci._capture([sys.executable, "-I", "-S", "-B", str(script), *args], source, 30)


def _generated(source, work, numeric_pin):
    inputs, output, observation = work/"inputs", work/"suite", work/"numerical.json"
    raw = _child(source, "prepare_sdk_generated_acceptance.py", ["--output", str(inputs)])
    require(bounded_json(raw) == {"suite_sha256": ci.SUITE, "expected_report_sha256": ci.PASSED,
                                 "materialized_files": 19, "native_scoring_run": False}, "materialization mismatch")
    spec = ci._verify_inputs(source, inputs)
    common = ["--suite", str(inputs/"suite.json"), "--suite-sha256", ci.SUITE]
    dry = _child(source, "run_sdk_generated_acceptance.py", common+["--expected-report-sha256", ci.DRY])
    require(digest(dry) == ci.DRY, "stdlib dry plan pin differs")
    executed = _child(source, "run_sdk_generated_acceptance.py",
                      common+["--execute-generated-suite", "--output", str(output),
                              "--expected-report-sha256", ci.PASSED])
    require(digest(executed) == ci.PASSED, "stdlib suite pin differs")
    raw = _child(source, "review_forecast_numerical_portability.py",
                 ["capture", "--fixture", str(source/"tests/fixtures/external_forecasts_synthetic.txt"),
                  "--write-observation", str(observation)])
    require(digest(raw) == numeric_pin and pinned_read(observation, numeric_pin, num.MAX_BYTES) == raw,
            "stdlib numerical observation differs")
    num._observation(raw, numeric_pin)
    require(ci._verify_inputs(source, inputs) == spec, "materialized inputs changed")
    return ci._verify_outputs(spec, output)


def _expected_result():
    return {"native_files":19, "native_logical_bytes":28519, "native_dispatch_attempts":7,
            "positive_cases":2, "suite_review_sha256":ci.PASSED}


def _seal(doc):
    raw = canonical({**doc, "content_sha256": digest(canonical(doc))})+b"\n"
    require(len(raw) <= MAX_RECEIPT, "source stdlib receipt bound")
    return raw


def _observation_doc(runtime):
    numeric_pin = _runtime_expected(runtime)
    return {"schema": OBS, "scope": "reviewed_corrected_source_stdlib_only_generated_smoke",
            "status": "source_stdlib_smoke_passed", "revision": REV, "archive_sha256": ARCHIVE,
            "source_inventory_sha256": INVENTORY, "source_count": SOURCE_COUNT, "source_bytes": SOURCE_BYTES,
            "archive_bytes": ARCHIVE_BYTES, "extraction_marker_sha256": MARKER,
            "runtime": runtime, "origin_and_isolated_flags": ORIGIN_EXPECTED,
            "all_fixed_children_invoked_with_no_site": True, "source_verified_before_and_after": True,
            "frozen_recipe_sha256": ci.RECIPE, "frozen_dry_sha256": ci.DRY,
            "frozen_suite_sha256": ci.PASSED, "numeric_observation_sha256": numeric_pin,
            "numeric_oracle_sha256": num.ORACLE, "numeric_label_cases": 208,
            "independent_generated_output_readback": _expected_result(), "assertions": ASSERTIONS}


def observe(archive: Path, revision: str, archive_pin: str, inventory_pin: str, work: Path, *, execute=False):
    require(execute is True, "explicit reviewed generated source smoke required")
    info = _archive(archive, revision, archive_pin, inventory_pin)
    runtime = num._runtime()
    numeric_pin = _runtime_expected(runtime)
    root = jobs._output_path(work)
    if root.exists() or root.is_symlink():
        raise FileExistsError("fresh source stdlib workdir required")
    root.mkdir()
    source = root/"source"
    marker = extract_verified(archive, archive_pin, source)
    require(_source(source) == marker, "source extraction mismatch")
    require(_origin(source) == ORIGIN_EXPECTED, "stdlib child origin refusal")
    result = _generated(source, root, numeric_pin)
    require(result == _expected_result(), "generated output inventory differs")
    require(_source(source) == marker and _archive(archive, revision, archive_pin, inventory_pin) == info,
            "archive or extraction changed during stdlib smoke")
    ci._root_inventory(root, {"source", "inputs", "suite"}, {"numerical.json"})
    raw = _seal(_observation_doc(runtime))
    write_receipt(root/COMPLETE, raw)
    require(pinned_read(root/COMPLETE, digest(raw), MAX_RECEIPT) == raw, "source stdlib observation write mismatch")
    return raw


def _decode(raw, expected):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_RECEIPT and digest(raw) == pin(expected),
            "independently pinned bounded package observation required")
    doc = bounded_json(raw)
    require(raw == _seal(_observation_doc(doc["runtime"])), "package observation exact scope/commitments differ")
    return doc


def compare(left: bytes, left_pin: str, right: bytes, right_pin: str):
    a, b = _decode(left, left_pin), _decode(right, right_pin)
    require({a["runtime"]["system"], b["runtime"]["system"]} == {"Windows","Linux"},
            "distinct declared supported package runtimes required")
    by_system = {row["runtime"]["system"]:(row,sha) for row,sha in ((a,left_pin),(b,right_pin))}
    return _seal({"schema": REVIEW, "scope": "reviewed_corrected_source_stdlib_only_generated_smoke",
                  "status": "exact_declared_package_stdlib_cross_platform_match", "revision": REV,
                  "archive_sha256": ARCHIVE, "source_inventory_sha256": INVENTORY,
                  "source_count": SOURCE_COUNT, "source_bytes": SOURCE_BYTES,
                  "extraction_marker_sha256": MARKER, "frozen_dry_sha256": ci.DRY,
                  "frozen_suite_sha256": ci.PASSED, "numeric_oracle_sha256": num.ORACLE,
                  "numeric_label_cases": 208, "native_generated_output_readback": _expected_result(),
                  "observations": [{"runtime": by_system[k][0]["runtime"],
                                    "numeric_observation_sha256": by_system[k][0]["numeric_observation_sha256"],
                                    "package_observation_sha256": by_system[k][1]} for k in ("Windows","Linux")],
                  "assertions": ASSERTIONS})


def compare_paths(left,left_pin,right,right_pin):
    return compare(pinned_read(left,left_pin,MAX_RECEIPT),left_pin,
                   pinned_read(right,right_pin,MAX_RECEIPT),right_pin)


def persist(path, data):
    write_receipt(_checked_local_path(path, exists=False), data)
