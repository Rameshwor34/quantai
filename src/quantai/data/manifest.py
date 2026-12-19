"""Data manifest with the SHA-256 admission gate.

Admission gate (guide p.2): a named source, a usable licence, timestamps that allow
point-in-time joins, measured coverage, and a SHA-256 recorded in data/manifest.yaml.
"""

from __future__ import annotations

import hashlib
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


def load_manifest(path: str | Path | None = None) -> dict[str, Any]:
    p = Path(path) if path is not None else MANIFEST_PATH
    if not p.exists():
        return {"version": 1, "generated_at": None, "datasets": {}, "register": []}
    with open(p, encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    data.setdefault("version", 1)
    data.setdefault("datasets", {})
    data.setdefault("register", [])
    return data


def save_manifest(manifest: dict[str, Any], path: str | Path | None = None) -> Path:
    p = Path(path) if path is not None else MANIFEST_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    manifest = dict(manifest)
    manifest["generated_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    with open(p, "w", encoding="utf-8") as fh:
        yaml.safe_dump(manifest, fh, sort_keys=False, allow_unicode=True)
    return p


def admission_gate(entry: dict[str, Any]) -> dict[str, bool]:
    """Check the five admission-gate conditions for one dataset entry."""
    lic = str(entry.get("licence", "")).strip()
    coverage = entry.get("coverage") or {}
    checks = {
        "named_source": bool(str(entry.get("source", "")).strip()),
        "usable_licence": bool(lic) and lic.lower() not in {"unknown", "none", "tbd", "proprietary"},
        "point_in_time_timestamps": bool(entry.get("timestamps", False)),
        "measured_coverage": bool(isinstance(coverage, dict) and len(coverage) > 0),
        "sha256": _valid_sha256(entry.get("sha256", "")),
    }
    return checks


def _valid_sha256(value: Any) -> bool:
    s = str(value)
    return len(s) == 64 and all(c in "0123456789abcdef" for c in s)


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
    if not p.exists():
        raise FileNotFoundError(f"dataset file not found: {p}")
    entry: dict[str, Any] = {
        "source": source,
        "licence": licence,
        "path": str(Path(path)).replace("\\", "/") if not Path(path).is_absolute() else str(p),
        "sha256": sha256_file(p),
        "bytes": p.stat().st_size,
        "rows": rows,
        "timestamps": bool(timestamps),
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
    for name, entry in (m.get("datasets") or {}).items():
        if wanted is not None and name not in wanted:
            continue
        checks = admission_gate(entry)
        for k in REQUIRED_GATE_FIELDS:
            if not checks.get(k, False):
                problems.append(f"{name}: admission gate failed on {k}")
        p = Path(entry.get("path", ""))
        if not p.is_absolute():
            p = base / p
        if not p.exists():
            problems.append(f"{name}: file missing ({p})")
            continue
        if sha256_file(p) != entry.get("sha256"):
            problems.append(f"{name}: SHA-256 mismatch")
    return problems
