"""Data manifest with the SHA-256 admission gate.

Admission gate (guide p.2): a named source, a usable licence, timestamps that allow
point-in-time joins, measured coverage, and a SHA-256 recorded in data/manifest.yaml.
"""

from __future__ import annotations

import hashlib
import os
import tempfile
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from quantai.config import DATA_DIR, MANIFEST_PATH

REQUIRED_GATE_FIELDS = (
    "named_source",
    "usable_licence",
    "point_in_time_timestamps",
    "measured_coverage",
    "sha256",
)


def sha256_file(path: str | Path) -> str:
    """Return the hex SHA-256 of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class _UniqueKeyLoader(yaml.SafeLoader):
    """Reject duplicate YAML keys rather than letting a later row hide an earlier one."""


def _unique_mapping(loader, node):
    loader.flatten_mapping(node)
    mapping = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node)
        try:
            duplicate = key in mapping
        except TypeError as exc:
            raise ValueError("manifest keys must be hashable") from exc
        if duplicate:
            raise ValueError(f"duplicate manifest key: {key!r}")
        mapping[key] = loader.construct_object(value_node)
    return mapping


_UniqueKeyLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _unique_mapping)


def load_manifest(path: str | Path | None = None) -> dict[str, Any]:
    p = Path(path) if path is not None else MANIFEST_PATH
    if not p.exists():
        return {"version": 1, "generated_at": None, "datasets": {}, "register": []}
    with open(p, encoding="utf-8") as fh:
        data = yaml.load(fh, Loader=_UniqueKeyLoader)
    if not isinstance(data, dict) or not isinstance(data.get("datasets"), dict):
        raise ValueError("manifest must contain a datasets mapping")
    data.setdefault("version", 1)
    data.setdefault("datasets", {})
    data.setdefault("register", [])
    return data


def save_manifest(manifest: dict[str, Any], path: str | Path | None = None) -> Path:
    p = Path(path) if path is not None else MANIFEST_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    manifest = dict(manifest)
    manifest["generated_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    # Write in the same directory and replace only after a durable complete serialization.
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=p.parent, prefix=p.name + ".",
                                         suffix=".tmp", delete=False) as fh:
            temp = Path(fh.name)
            yaml.safe_dump(manifest, fh, sort_keys=False, allow_unicode=True)
            fh.flush()
            os.fsync(fh.fileno())
        temp.replace(p)
    finally:
        if temp is not None and temp.exists():
            temp.unlink()
    return p


def admission_gate(entry: dict[str, Any]) -> dict[str, bool]:
    """Check the five admission-gate conditions for one dataset entry."""
    def named_text(value: Any) -> bool:
        return isinstance(value, str) and value.strip().lower() not in {"", "unknown", "none", "null", "tbd"}

    lic = entry.get("licence")
    coverage = entry.get("coverage") or {}
    checks = {
        "named_source": named_text(entry.get("source")),
        "usable_licence": named_text(lic) and lic.strip().lower() != "proprietary",
        "point_in_time_timestamps": entry.get("timestamps") is True,
        "measured_coverage": bool(isinstance(coverage, dict) and len(coverage) > 0),
        "sha256": _valid_sha256(entry.get("sha256", "")),
    }
    return checks


def _valid_sha256(value: Any) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def register_dataset(
    manifest: dict[str, Any],
    name: str,
    *,
    source: str,
    licence: str,
    path: str | Path,
    timestamps: bool = True,
    coverage: dict[str, Any] | None = None,
    rows: int | None = None,
    synthetic: bool = False,
    notes: str = "",
    base_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Hash a file, apply the admission gate and record it in the manifest.

    Raises ValueError when the gate fails.
    """
    base = Path(base_dir) if base_dir is not None else DATA_DIR
    p = Path(path)
    if not p.is_absolute():
        p = base / p
    if not p.is_file():
        raise FileNotFoundError(f"dataset file missing or not a regular file: {p}")
    entry: dict[str, Any] = {
        "source": source,
        "licence": licence,
        "path": str(Path(path)).replace("\\", "/") if not Path(path).is_absolute() else str(p),
        "sha256": sha256_file(p),
        "bytes": p.stat().st_size,
        "rows": rows,
        "timestamps": timestamps,
        "coverage": coverage or {},
        "synthetic": bool(synthetic),
        "notes": notes,
        "registered_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    checks = admission_gate(entry)
    entry["admission"] = checks
    failed = [k for k, ok in checks.items() if not ok]
    if failed:
        raise ValueError(f"dataset {name!r} failed admission gate: {failed}")
    manifest.setdefault("datasets", {})[name] = entry
    return entry


def verify_manifest(
    manifest: dict[str, Any] | None = None,
    base_dir: str | Path | None = None,
    *,
    names: Iterable[str] | None = None,
) -> list[str]:
    """Verify recorded datasets: file exists, hash matches, gate passes.

    ``names`` limits the check to those dataset keys (default: every dataset). Returns a list of
    problem strings (empty means all good).
    """
    m = manifest if manifest is not None else load_manifest()
    base = Path(base_dir) if base_dir is not None else DATA_DIR
    wanted = set(names) if names is not None else None
    problems: list[str] = []
    datasets = m.get("datasets")
    if not isinstance(datasets, dict):
        return ["manifest: datasets must be a mapping"]
    if wanted is not None:
        problems.extend(f"{name}: dataset not registered" for name in sorted(wanted - datasets.keys()))
    for name, entry in sorted(datasets.items(), key=lambda item: str(item[0])):
        if wanted is not None and name not in wanted:
            continue
        if not isinstance(entry, dict):
            problems.append(f"{name}: invalid manifest entry")
            continue
        if "rows" in entry and entry["rows"] is not None and (type(entry["rows"]) is not int or entry["rows"] < 0):
            problems.append(f"{name}: invalid row count")
        if "synthetic" in entry and type(entry["synthetic"]) is not bool:
            problems.append(f"{name}: invalid synthetic flag")
        checks = admission_gate(entry)
        for k in REQUIRED_GATE_FIELDS:
            if not checks.get(k, False):
                problems.append(f"{name}: admission gate failed on {k}")
        raw_path = entry.get("path")
        if not isinstance(raw_path, str) or not raw_path.strip():
            problems.append(f"{name}: invalid file path")
            continue
        p = Path(raw_path)
        if not p.is_absolute():
            p = base / p
        if not p.is_file():
            problems.append(f"{name}: file missing or not a regular file ({p})")
            continue
        try:
            if sha256_file(p) != entry.get("sha256"):
                problems.append(f"{name}: SHA-256 mismatch")
            elif "bytes" in entry and (type(entry["bytes"]) is not int or entry["bytes"] != p.stat().st_size):
                problems.append(f"{name}: invalid or mismatched byte count")
        except OSError:
            problems.append(f"{name}: file unreadable")
    return problems
