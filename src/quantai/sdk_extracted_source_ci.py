"""Replay frozen generated CI from one reviewed, exact no-Git source package."""
from __future__ import annotations

import importlib.metadata as metadata
import platform
import struct
import sys
from pathlib import Path

from quantai import sdk_local_jobs as jobs
from quantai import sdk_offline_ci_runner as ci
from quantai.paper.journal import _checked_local_path
from quantai.paper.model import canonical
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.public_source_extraction import extract_verified, verify_extracted
from quantai.research.public_source_package import verify_package
from quantai.research.validation_change_control import bounded_json, digest, pinned_read, require

SCHEMA = "quantai-extracted-source-generated-ci-v1"
COMPLETE = "source-ci-review.json"
REVISION = "d9266192e87a26edd6c6c1d994b316c5222efa2a"
ARCHIVE = "c12c7f961bdbfe5efb2d261e89c4df3844b1e7cf817be81369ba523206252c89"
INVENTORY = "e3ed9f27b7e5bc14a3f82580edad70442a55ab6f99d0c76343e92afc5dbee966"
SOURCE_FILES = 2028
SOURCE_BYTES = 22782523
ARCHIVE_BYTES = 23404416
RUNTIME = "620590046d74037d1df491b5a03f30bdd0a13342eeb67f82e3173e54c91a1cf8"
LOCK = "98dea7803a5c0d4ae7a319c0e5f326636d6a6e0555476557cf7dd7de6a3b9065"
PROJECT = "1f2681d698fc5ea6e7a5346920496d7a06d4e6e49d6baf22db4c31190211b6e5"
RUNNER = "621f5c91151a068788fefd3fe76db690a59d47922a7b4f78c3ddc7dce025a06f"
MODULE = "1b5e021e8a3e74a29ec86d06be45f38e76a7cf348540bfcba7ab2d165afa83bc"
CI_REVIEW = "58593d0b0c3f933e835b3e91aae7fedebe34d6323761bcdd30343ead79e41138"
MAX_REVIEW = 16384
DISTRIBUTIONS = ("numpy", "scipy", "pandas", "scikit-learn", "quantai", "fastapi", "pydantic")


def profile():
    """Selected installed version metadata, not a hermetic dependency-byte fingerprint."""
    return {"implementation": sys.implementation.name, "python_version": list(sys.version_info[:3]),
            "cache_tag": sys.implementation.cache_tag, "system": platform.system(), "machine": platform.machine(),
            "pointer_bits": 8*struct.calcsize("P"),
            "selected_distribution_versions": {name: metadata.version(name) for name in DISTRIBUTIONS}}


def _admit(archive, revision, archive_pin, inventory_pin):
    require((revision, archive_pin, inventory_pin) == (REVISION, ARCHIVE, INVENTORY),
            "only explicitly reviewed source revision and archive inventory admitted")
    path = _checked_local_path(archive, exists=True)
    require(path.stat().st_size == ARCHIVE_BYTES, "reviewed archive size mismatch")
    info = verify_package(path, archive_pin)
    require(info["revision"] == revision and info["source_inventory_sha256"] == inventory_pin
            and info["source_file_count"] == SOURCE_FILES and info["source_total_bytes"] == SOURCE_BYTES,
            "reviewed package scope differs")
    return info


def _source_review(source):
    marker = verify_extracted(source, expected_inventory_sha256=INVENTORY, expected_archive_sha256=ARCHIVE)
    require(marker["revision"] == REVISION and marker["source_file_count"] == SOURCE_FILES
            and marker["source_total_bytes"] == SOURCE_BYTES and marker["complete"] is True
            and not (source/".git").exists(), "extracted source scope differs")
    for name, value in (("requirements.lock", LOCK), ("pyproject.toml", PROJECT),
                        ("scripts/run_sdk_acceptance_ci.py", RUNNER), ("src/quantai/sdk_offline_ci_runner.py", MODULE),
                        ("tests/fixtures/"+ci.RECIPE_NAME, ci.RECIPE)):
        pinned_read(source/name, value, 65536)
    return marker


# Fixed child code independently checks import origin using the extracted source
# path and selected distribution metadata, without echoing actual system paths.
ORIGIN_CODE = """
import hashlib,importlib.metadata as m,json,platform,struct,sys
from pathlib import Path
root=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(root/"src"))
import quantai
p={"implementation":sys.implementation.name,"python_version":list(sys.version_info[:3]),
"cache_tag":sys.implementation.cache_tag,"system":platform.system(),"machine":platform.machine(),
"pointer_bits":8*struct.calcsize("P"),"selected_distribution_versions":{n:m.version(n) for n in
("numpy","scipy","pandas","scikit-learn","quantai","fastapi","pydantic")}}
raw=json.dumps(p,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
print(json.dumps({"source_origin_verified":Path(quantai.__file__).resolve()==root/"src/quantai/__init__.py",
"runtime_profile_sha256":hashlib.sha256(raw).hexdigest()},sort_keys=True))
"""


def _origin(source):
    raw = ci._capture([sys.executable, "-I", "-B", "-c", ORIGIN_CODE, str(source)], source, 20)
    require(bounded_json(raw) == {"source_origin_verified": True, "runtime_profile_sha256": RUNTIME},
            "extracted source import origin or reviewed runtime differs")


def _execute(source, work):
    runner = _checked_local_path(source/"scripts/run_sdk_acceptance_ci.py", exists=True)
    # Outer child has a longer bound than the inner fixed CI limits plus
    # cleanup. No process-tree enclosure is claimed for nested subprocesses.
    raw = ci._capture([sys.executable, "-I", "-B", str(runner), "--workdir", str(work),
                       "--execute-generated-ci", "--expected-ci-sha256", CI_REVIEW], source, 150)
    require(digest(raw) == CI_REVIEW and raw == pinned_read(work/ci.COMPLETE, CI_REVIEW, ci.REVIEW_LIMIT),
            "extracted runner output differs from frozen CI receipt")


def _readback(source, work):
    result = ci.verify(source, work, CI_REVIEW)
    require(result == {"verified": True, "ci_review_sha256": CI_REVIEW, "native_files": 19,
                       "process_history_authenticated": False, "native_scoring_run": False},
            "independent extracted CI verification differs")
    return result


def _receipt(info, runtime, marker, readback, origin):
    body = {"schema": SCHEMA, "scope": "one_reviewed_public_source_archive_generated_ci_only",
            "status": "extracted_source_generated_ci_passed", "revision": REVISION,
            "source_archive_sha256": ARCHIVE, "source_inventory_sha256": INVENTORY,
            "source_file_count": info["source_file_count"], "source_total_bytes": info["source_total_bytes"],
            "source_archive_bytes": ARCHIVE_BYTES, "source_package_license_file_present": info["license_file_present"],
            "source_extraction_content_sha256": marker["content_sha256"],
            "requirements_lock_sha256": LOCK, "pyproject_sha256": PROJECT,
            "runner_script_sha256": RUNNER, "runner_module_sha256": MODULE, "runtime_profile_sha256": RUNTIME,
            "runtime_profile": runtime, "extracted_import_origin_checked_in_child": origin,
            "source_inventory_verified_before_and_after": True, "independent_ci_readback": readback,
            "assertions": {"cold_dependency_install_tested": False, "dependency_distribution_bytes_verified": False,
                           "cross_platform_equivalence_established": False, "source_publisher_authenticated": False,
                           "process_history_authenticated": False, "actual_customer_data_used": False,
                           "network_isolation_proven": False, "actual_independent_validation": False,
                           "commercial_clearance_established": False, "trade_authorized": False}}
    raw = canonical({**body, "content_sha256": digest(canonical(body))})+b"\n"
    require(len(raw) <= MAX_REVIEW, "source CI receipt bound")
    return raw


def run(archive: Path, revision: str, archive_pin: str, inventory_pin: str, work: Path, *, execute=False):
    require(execute is True, "explicit reviewed generated source CI execution required")
    info = _admit(archive, revision, archive_pin, inventory_pin)
    runtime = profile()
    require(digest(canonical(runtime)) == RUNTIME, "unreviewed runtime metadata; no automatic baseline refresh")
    work = jobs._output_path(work)
    if work.exists() or work.is_symlink():
        raise FileExistsError("source CI workdir exists")
    work.mkdir()
    source, out = work/"source", work/"ci"
    marker = extract_verified(archive, archive_pin, source)
    require(_source_review(source) == marker, "source extraction readback differs")
    _origin(source)
    _execute(source, out)
    checked = _readback(source, out)
    require(_source_review(source) == marker and _admit(archive, revision, archive_pin, inventory_pin) == info,
            "source or archive changed during extracted CI")
    ci._root_inventory(work, {"source", "ci"}, set())
    raw = _receipt(info, runtime, marker, checked, True)
    write_receipt(work/COMPLETE, raw)
    require(pinned_read(work/COMPLETE, digest(raw), MAX_REVIEW) == raw, "source CI receipt readback mismatch")
    return raw


def verify(archive: Path, revision: str, archive_pin: str, inventory_pin: str, work: Path, review_pin: str):
    """Verify committed-byte archive and output artifacts, not original process history."""
    info = _admit(archive, revision, archive_pin, inventory_pin)
    work = jobs._output_path(work)
    raw = pinned_read(work/COMPLETE, review_pin, MAX_REVIEW)
    doc = bounded_json(raw)
    runtime = doc["runtime_profile"]
    require(digest(canonical(runtime)) == RUNTIME, "recorded runtime metadata differs from reviewed profile")
    marker = _source_review(work/"source")
    checked = _readback(work/"source", work/"ci")
    ci._root_inventory(work, {"source", "ci"}, {COMPLETE})
    require(raw == _receipt(info, runtime, marker, checked, True), "source CI exact receipt mismatch")
    return {"verified": True, "source_ci_review_sha256": digest(raw), "revision": REVISION,
            "source_archive_sha256": ARCHIVE, "runtime_profile_sha256": RUNTIME,
            "native_scoring_run": False, "current_runtime_equivalence_established": False,
            "process_history_authenticated": False}
