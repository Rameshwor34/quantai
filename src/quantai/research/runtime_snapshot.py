"""Create a reproducible local observed-version inventory, not a portable resolved lock."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from packaging.markers import default_environment
from packaging.version import Version

from quantai.research.dependency_audit import audit_lock, parse_exact_lock
from quantai.research.evidence_bundle import _strict_json

REQUIREMENTS = "requirements-observed.txt"
RECEIPT = "observed-receipt.json"


def sha256(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def make_runtime_snapshot(lock: Path, project: Path, *, audit=audit_lock) -> tuple[bytes, dict]:
    """Snapshot actual compatible installed pins; do not conceal deviations from universal lock."""
    inventory = audit(lock, project)
    blocking = [i for i in inventory["issues"] if i["kind"] != "version_drift"]
    if blocking or any(row["installed"] is None for row in inventory["components"]):
        raise ValueError("incomplete or unsatisfied installed dependency metadata; no usable observed snapshot")
    if not inventory["components"] or inventory["active_pins"] != len(inventory["components"]):
        raise ValueError("invalid inventory coverage")
    actual = {}
    for row in inventory["components"]:
        name = row["name"]
        if name in actual:
            raise ValueError("duplicate observed package")
        actual[name] = str(Version(row["installed"]))
    lines = [
        "# QuantAI observed local dependency versions; not a portable resolved lock or installation guarantee.",
        f"# Platform: {inventory['platform']} {inventory['machine']} Python {inventory['python_full_version']}",
        f"# Original universal lock SHA-256: {inventory['lock_sha256']}",
        "# Includes active transitive/dev pins; platform markers evaluated on measured host.",
        "# No indexes, URLs, credentials or wheel hashes are supplied. Local build tags may require special wheels.",
        *[f"{name}=={version}" for name, version in sorted(actual.items())],
    ]
    payload = ("\n".join(lines)+"\n").encode("utf-8")
    receipt = {"schema": "quantai-observed-runtime-v1",
               "scope": "same-host observed package metadata; not a portable resolved lock or security attestation",
               "platform": inventory["platform"], "machine": inventory["machine"],
               "python_full_version": inventory["python_full_version"],
               "source_lock_sha256": inventory["lock_sha256"],
               "source_project_sha256": inventory["project_sha256"],
               "inventory_sha256": inventory["inventory_sha256"],
               "requirements_sha256": sha256(payload), "pin_count": len(actual),
               "version_counts": inventory["component_counts"],
               "observed_versions": actual,
               "lock_drift": [row for row in inventory["components"] if row["status"] != "exact"],
               "limitations": ["No packages installed, no index or vulnerability scan.",
                               "Observed metadata does not establish wheel availability, authenticity or ABI parity.",
                               "The exact universal lock remains unchanged; this is a host-specific inventory."]}
    return payload, receipt


def write_runtime_snapshot(lock: Path, project: Path, out: Path) -> dict:
    data, receipt = make_runtime_snapshot(lock, project)
    out.mkdir(parents=True, exist_ok=False)
    # A receipt appears only after successful exclusive creation of the version list.
    with (out / REQUIREMENTS).open("xb") as stream:
        stream.write(data)
    canonical = json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False).encode()+b"\n"
    with (out / RECEIPT).open("xb") as stream:
        stream.write(canonical)
    return verify_runtime_snapshot(out)


def verify_runtime_snapshot(folder: Path, *, expected_receipt_sha256: str | None = None) -> dict:
    receipt_path, req_path = folder/RECEIPT, folder/REQUIREMENTS
    if any(not p.is_file() or p.is_symlink() or p.stat().st_size > 2*1024*1024 for p in (receipt_path, req_path)):
        raise ValueError("missing, unsafe or oversized runtime snapshot")
    receipt_bytes, req_bytes = receipt_path.read_bytes(), req_path.read_bytes()
    receipt_digest = sha256(receipt_bytes)
    if expected_receipt_sha256 is not None and expected_receipt_sha256 != receipt_digest:
        raise ValueError("independent observed snapshot receipt digest mismatch")
    r = _strict_json(receipt_bytes)
    if r["schema"] != "quantai-observed-runtime-v1" or r["requirements_sha256"] != sha256(req_bytes):
        raise ValueError("runtime snapshot receipt/version mismatch")
    pins, inactive = parse_exact_lock(req_bytes.decode(), default_environment())
    versions = {name: str(Version(next(iter(req.specifier)).version)) for name, req in pins.items()}
    if inactive or versions != r["observed_versions"] or len(versions) != r["pin_count"]:
        raise ValueError("observed snapshot pin inventory mismatch")
    return {"verified": True, "receipt_sha256": receipt_digest, "requirements_sha256": sha256(req_bytes),
            "inventory_sha256": r["inventory_sha256"], "pin_count": len(versions),
            "version_counts": r["version_counts"], "platform": r["platform"],
            "python_full_version": r["python_full_version"], "scope": r["scope"]}
