"""Offline, bounded review of the Pillow release candidate and LightGBM release status.

No network request, wheel download, installation, lock rewrite or security claim.
A separately captured official registry metadata response describes availability
at the supplied capture time; it is not an installed artifact or attestation.
"""
from __future__ import annotations

import json
import re
import tomllib
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet

from quantai.paper.journal import _checked_local_path
from quantai.paper.model import canonical
from quantai.research.validation_change_control import digest, fields, pin, pinned_read, require

CAPTURE = "quantai-dependency-candidate-capture-v1"
RECEIPT = "quantai-dependency-candidate-review-v1"
CANDIDATE = "13.1.0"
BASELINE = "13.0.0"
LIGHTGBM = "4.7.0"
PYTHON = "3.12.10"
EXACT_WHEEL = "pillow-13.1.0-cp312-cp312-win_amd64.whl"
MAX_RESPONSE = 1024 * 1024
MAX_WHEEL = 16 * 1024 * 1024
ENDPOINTS = {
    "pillow-candidate": "https://pypi.org/pypi/pillow/13.1.0/json",
    "pillow-baseline": "https://pypi.org/pypi/pillow/13.0.0/json",
    "lightgbm-current": "https://pypi.org/pypi/lightgbm/json",
}


def _json(raw: bytes):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_RESPONSE, "invalid bounded metadata")
    def pairs(entries):
        result = {}
        for k, v in entries:
            if k in result:
                raise ValueError("duplicate metadata key")
            result[k] = v
        return result
    def reject_constant(_):
        raise ValueError("nonfinite metadata")
    try:
        result = json.loads(raw, object_pairs_hook=pairs, parse_constant=reject_constant)
    except (ValueError, TypeError, RecursionError, UnicodeError):
        raise ValueError("invalid bounded registry metadata") from None
    stack = [(result, 0)]
    count = 0
    while stack:
        val, depth = stack.pop()
        count += 1
        require(count <= 200000 and depth <= 32, "registry metadata structure bound")
        if type(val) is dict:
            stack.extend((v, depth+1) for v in val.values())
        elif type(val) is list:
            stack.extend((v, depth+1) for v in val)
    require(type(result) is dict, "metadata object required")
    return result


def _clock(text):
    require(type(text) is str, "capture clock required")
    try:
        stamp = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError("invalid capture UTC clock") from None
    require(stamp.tzinfo is not None and stamp.utcoffset() == UTC.utcoffset(stamp),
            "capture time must be explicit UTC")


def declaration(pyproject: bytes, lock: bytes) -> dict:
    doc = tomllib.loads(pyproject.decode("utf-8"))
    names = {Requirement(v).name.lower() for v in doc["project"]["dependencies"]}
    text = lock.decode("utf-8")
    versions = {}
    for package, expected in (("pillow", BASELINE), ("lightgbm", LIGHTGBM)):
        matches = re.findall(rf"^{package}==([0-9.]+)\s*$", text, re.M | re.I)
        require(matches == [expected], "reviewed baseline lock changed")
        versions[package] = {"locked_version": expected,
                             "declared_direct_runtime": package in names}
    require("matplotlib" in names and "pillow" not in names and "lightgbm" in names,
            "reviewed root dependency role changed")
    return versions


def _candidate(status: int, obj: dict) -> dict:
    empty = {"compatible_wheel_filename": None, "compatible_wheel_sha256": None, "compatible_wheel_bytes": None}
    if status == 404 and obj == {"message": "Not Found"}:
        return {"status": "candidate_not_found_at_official_registry_capture", **empty}
    if status != 200:
        return {"status": "registry_review_withheld", **empty}
    info = obj.get("info")
    require(type(info) is dict and str(info.get("name", "")).lower() == "pillow"
            and info.get("version") == CANDIDATE and type(obj.get("urls")) is list,
            "candidate response identity mismatch")
    matches = [x for x in obj["urls"] if type(x) is dict and x.get("filename") == EXACT_WHEEL]
    if not matches:
        return {"status": "release_found_but_exact_wheel_not_found", **empty}
    require(len(matches) == 1, "duplicate exact candidate wheel")
    wheel = matches[0]
    url = urlsplit(wheel.get("url", ""))
    require(url.scheme == "https" and url.netloc == "files.pythonhosted.org" and not url.query
            and not url.fragment and url.path.endswith("/" + EXACT_WHEEL), "not official exact wheel URL")
    require(wheel.get("packagetype") == "bdist_wheel" and wheel.get("yanked") is False
            and type(wheel.get("size")) is int and 0 < wheel["size"] <= MAX_WHEEL,
            "candidate wheel unavailable or size bound")
    python_requires = wheel.get("requires_python") or info.get("requires_python")
    require(type(python_requires) is str and SpecifierSet(python_requires).contains(PYTHON),
            "candidate Python compatibility unverified")
    return {"status": "compatible_wheel_metadata_only_requires_isolated_testing",
            "compatible_wheel_filename": EXACT_WHEEL,
            "compatible_wheel_sha256": pin(wheel["digests"]["sha256"]), "compatible_wheel_bytes": wheel["size"]}


def review(repo: Path, pyproject_pin: str, lock_pin: str, capture: Path, capture_pin: str) -> dict:
    pyproject = pinned_read(_checked_local_path(repo/"pyproject.toml", exists=True), pyproject_pin, 65536)
    lock = pinned_read(_checked_local_path(repo/"requirements.lock", exists=True), lock_pin, 512*1024)
    versions = declaration(pyproject, lock)
    raw = pinned_read(_checked_local_path(capture, exists=True), capture_pin, 16384)
    manifest = fields(_json(raw), {"schema", "records"})
    require(manifest["schema"] == CAPTURE and type(manifest["records"]) is list
            and len(manifest["records"]) == len(ENDPOINTS), "exact capture coverage required")
    observations = {}
    candidate = None
    for row in manifest["records"]:
        row = fields(row, {"id", "url", "status", "bytes", "sha256", "observed_utc"})
        key = row["id"]
        require(type(key) is str and key in ENDPOINTS and key not in observations
                and row["url"] == ENDPOINTS[key] and type(row["status"]) is int
                and 100 <= row["status"] <= 599, "unknown registry capture identity")
        _clock(row["observed_utc"])
        payload = pinned_read(_checked_local_path(capture.parent/(key+".json"), exists=True),
                              row["sha256"], MAX_RESPONSE)
        require(type(row["bytes"]) is int and len(payload) == row["bytes"], "registry payload length mismatch")
        obj = _json(payload)
        item = {k: row[k] for k in ("status", "bytes", "sha256", "observed_utc")}
        if key == "pillow-candidate":
            candidate = _candidate(row["status"], obj)
        else:
            name, version = ("pillow", BASELINE) if key == "pillow-baseline" else ("lightgbm", LIGHTGBM)
            info = obj.get("info") if row["status"] == 200 else None
            # A newer LightGBM release must trigger fresh review, not falsely
            # imply a vendor-patched version or automatic install eligibility.
            require(type(info) is dict and str(info.get("name", "")).lower() == name
                    and type(info.get("version")) is str, "baseline/current registry identity unavailable")
            if key == "pillow-baseline":
                require(info["version"] == version, "baseline registry version mismatch")
            item["registry_version"] = info["version"]
        observations[key] = item
    require(candidate is not None and set(observations) == set(ENDPOINTS), "missing registry capture")
    body = {
        "schema": RECEIPT, "scope": "offline_registry_metadata_only",
        "pyproject_sha256": pyproject_pin, "requirements_lock_sha256": lock_pin, "capture_sha256": capture_pin,
        "declared_dependencies": versions, "registry_observations": observations,
        "pillow": {"vendor_advisory": "GHSA-rr9w-vmjp-9cg9", "vendor_candidate": CANDIDATE, **candidate,
                   "candidate_downloaded": False, "candidate_installed": False, "candidate_runtime_tested": False},
        "lightgbm": {"advisory": "GHSA-fhjh-xqqj-cjf5", "reviewed_affected_through": LIGHTGBM,
                     "vendor_patched_release_established": False, "untrusted_model_import_supported": False},
        "authorization": {"lock_update": False, "deployment": False, "security_clearance": False},
        "limitations": [
            "Capture status and clock are local observations; source completeness and freshness are not attested.",
            "Registry metadata is not a downloaded wheel or compatibility/security test.",
            "Direct runtime status is read from project requirements; no complete transitive installed graph is claimed.",
            "No advisory is proven unreachable or resolved by this receipt.",
        ],
    }
    return {**body, "content_sha256": digest(canonical(body))}
