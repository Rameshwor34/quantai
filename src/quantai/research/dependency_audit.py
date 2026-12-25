"""Offline, marker-aware dependency provenance and reproducibility audit.

Reports metadata only. This is not a vulnerability scan, lock resolver or installer.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import tomllib
from collections import Counter
from pathlib import Path

from packaging.markers import default_environment
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version


def active_requirement(req: Requirement, env: dict, *, extra: str = "") -> bool:
    return req.marker is None or req.marker.evaluate(environment={**env, "extra": extra})


def parse_exact_lock(text: str, env: dict) -> tuple[dict[str, Requirement], list[str]]:
    active = {}
    inactive = []
    for line in text.splitlines():
        raw = line.strip()
        if not raw or raw.startswith("#"):
            continue
        if raw.startswith(("-", "http:","https:")) or raw.endswith("\\") or raw.startswith("."):
            raise ValueError("lock must contain only exact named version requirements")
        req = Requirement(raw)
        names = {s.version for s in req.specifier if s.operator == "==" and "*" not in s.version}
        if req.url or req.extras or len(names) != 1 or len(list(req.specifier)) != 1:
            raise ValueError("lock contains URL, extra, wildcard or non-exact pin")
        pinned = next(iter(names))
        Version(pinned)
        name = canonicalize_name(req.name)
        if active_requirement(req, env):
            if name in active:
                raise ValueError("multiple active lock pins for one package")
            active[name] = req
        else:
            inactive.append(name)
    if not active:
        raise ValueError("no active lock pins for this platform")
    return active, sorted(set(inactive))


def compare_pin(req: Requirement, installed: str | None) -> str:
    if installed is None:
        return "missing"
    actual = Version(installed)
    expected = Version(next(iter(req.specifier)).version)
    if actual == expected:
        return "exact"
    if req.specifier.contains(actual, prereleases=True):
        return "compatible_local_or_normalized"
    return "version_drift"


def audit_lock(lock: Path, project: Path, *, include_dev: bool = True, env: dict | None = None,
               get_distribution=importlib.metadata.distribution) -> dict:
    env = default_environment() if env is None else dict(env)
    source, config = lock.read_bytes(), project.read_bytes()
    pins, inactive = parse_exact_lock(source.decode("utf-8-sig"), env)
    metadata = tomllib.loads(config.decode("utf-8-sig"))["project"]
    direct = [Requirement(r) for r in metadata["dependencies"]]
    if include_dev:
        direct.extend(Requirement(r) for r in metadata["optional-dependencies"]["dev"])
    direct = [r for r in direct if active_requirement(r, env)]
    direct_names = {canonicalize_name(r.name) for r in direct}
    versions, distros = {}, {}
    for name in pins:
        try:
            dist = get_distribution(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
        else:
            versions[name] = dist.version
            distros[name] = dist
    components = []
    issues = []
    edges = []
    for name, req in sorted(pins.items()):
        expected = next(iter(req.specifier)).version
        installed = versions[name]
        status = compare_pin(req, installed)
        components.append({"name": name, "pinned": expected, "installed": installed,
                           "status": status, "direct": name in direct_names})
        if status in {"missing", "version_drift"}:
            issues.append({"kind": status, "package": name})
    for req in direct:
        name = canonicalize_name(req.name)
        installed = versions.get(name)
        if name not in pins:
            issues.append({"kind": "direct_missing_lock", "package": name})
        elif installed is None or not req.specifier.contains(installed, prereleases=True):
            issues.append({"kind": "direct_unsatisfied", "package": name})
    # Metadata edges for active default dependencies only; this does not reconstruct
    # optional extras requested transitively or prove dependency source authenticity.
    for name, dist in sorted(distros.items()):
        for raw in dist.requires or []:
            req = Requirement(raw)
            if not active_requirement(req, env):
                continue
            dep = canonicalize_name(req.name)
            installed = versions.get(dep)
            state = ("unverified_direct_url" if req.url else "missing_lock" if dep not in pins else "missing"
                     if installed is None else "compatible"
                     if req.specifier.contains(installed, prereleases=True) else "unsatisfied")
            edges.append({"from": name, "to": dep, "requirement": str(req.specifier), "status": state})
            if state != "compatible":
                issues.append({"kind": "metadata_" + state, "package": name, "dependency": dep})
    result = {"schema": "quantai-lock-inventory-v1", "scope": "offline metadata version/coverage audit; not a vulnerability scan or source attestation",
              "python_full_version": env.get("python_full_version"), "platform": env.get("sys_platform"),
              "machine": env.get("platform_machine"), "lock_sha256": hashlib.sha256(source).hexdigest(),
              "project_sha256": hashlib.sha256(config).hexdigest(), "include_dev": include_dev,
              "active_pins": len(pins), "inactive_marker_packages": inactive,
              "component_counts": dict(sorted(Counter(r["status"] for r in components).items())),
              "components": components, "active_default_metadata_edges": sorted(edges, key=lambda e: (e["from"], e["to"], e["requirement"])),
              "issues": sorted(issues, key=lambda e: (e["kind"], e["package"], e.get("dependency", ""))),
              "limitations": ["Default dependency metadata edges only; extras beyond direct dev are not recursively resolved.",
                              "Compatible local build tags are reported separately; exact wheels/ABI and supply-chain authenticity are not verified.",
                              "No packages installed or changed and no vulnerability database queried."]}
    payload = json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    result["inventory_sha256"] = hashlib.sha256(payload).hexdigest()
    return result
