"""First-run local preflight for the generated-only handoff; never installs."""
from __future__ import annotations

import ctypes
import importlib.metadata
import io
import re
import shutil
import subprocess
import sys
import tomllib
import zipfile
from html import escape
from pathlib import Path

from packaging.requirements import Requirement
from packaging.version import InvalidVersion, Version

from quantai.paper.model import canonical, strict_json
from quantai.research import generated_trial_bundle as bundle
from quantai.research import private_validation_project as paths
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.npm_lock_audit import git_blob

OBS = "installation-observations.json"
REPORT = "installation-readiness.json"
HTML = "installation-readiness.html"
SCHEMA = "quantai-trial-install-observations-v1"
MAX_BYTES = 128 * 1024
DISK_FLOOR = 256 * 1024**2
MEMORY_FLOOR = 512 * 1024**2
CATEGORIES = ("meets_heuristic_floor", "below_heuristic_floor", "unavailable")
STDLIB = "import csv,decimal,fractions,hashlib,json,math,pathlib,statistics,tempfile,zipfile"
AUTH = dict.fromkeys(("install_authorized", "spend_authorized", "network_authorized", "security_certification",
                      "commercial_release", "customer_acceptance", "external_sharing", "actual_orders"), False)
LIMITS = (
    "Snapshot of a local first-run probe. No packages installed, upgraded or fetched; no service, trial or browser started.",
    "The generated-only extracted trial requires Python 3.12+ and standard library; Node and project dependencies are optional, separate from this path.",
    "Disk and available-memory floors are conservative declared heuristics, not measured peak or system requirements. Only threshold categories are captured.",
    "Optional direct Python and npm metadata checks do not resolve the full lock, inspect ABI, audit security or guarantee runtime.",
    "Independent archive/Git identity and current extracted tree are checked; included static/generated historical evidence is not re-executed by this preflight.",
    "Observation receipt replay verifies categorical consistency, not current host state or authenticity of a supplied observation.",
    "No hostname, account, device ID, machine path, process list, exact free capacity or network identity is exported.",
)


def _must(ok, message):
    if not ok:
        raise ValueError(message)


def _capacity(value, floor):
    if type(value) is not int or value < 0:
        return "unavailable"
    return "meets_heuristic_floor" if value >= floor else "below_heuristic_floor"


def _memory():
    try:
        if sys.platform == "win32":
            class Memory(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong),
                            ("total", ctypes.c_ulonglong), ("available", ctypes.c_ulonglong),
                            ("page_total", ctypes.c_ulonglong), ("page_avail", ctypes.c_ulonglong),
                            ("virtual_total", ctypes.c_ulonglong), ("virtual_avail", ctypes.c_ulonglong),
                            ("extended_avail", ctypes.c_ulonglong)]
            state = Memory()
            state.length = ctypes.sizeof(state)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(state)):
                return int(state.available)
        elif sys.platform.startswith("linux"):
            with Path("/proc/meminfo").open("rb") as file:
                data = file.read(65536)
            match = re.search(rb"(?m)^MemAvailable:\s+(\d+) kB$", data)
            if match:
                return int(match[1])*1024
    except (OSError, AttributeError, ValueError):
        pass
    return None


def _stdlib():
    try:
        p = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", STDLIB], capture_output=True,
                           timeout=15, check=False)
        return "isolated_stdlib_imports_pass" if p.returncode == 0 else "isolated_stdlib_imports_failed"
    except (OSError, subprocess.SubprocessError):
        return "isolated_stdlib_probe_unavailable"


def _read_archive(archive, pin, repo, revision):
    archive = bundle.buyer._checked_archive(archive, True)
    raw = paths._read_pin(archive, pin, bundle.MAX_ARCHIVE)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        allowed = bundle.ALLOW | {bundle.START, bundle.README, bundle.EVIDENCE, bundle.MANIFEST}
        _must(len(infos) == len(allowed) and {x.filename for x in infos} == allowed
              and all(not x.is_dir() and x.compress_type == zipfile.ZIP_STORED
                      and 0 < x.file_size <= bundle.MAX_FILE for x in infos), "unexpected package inventory")
        all_files = {x.filename: z.read(x) for x in infos}
    files = {k: v for k, v in all_files.items() if k != bundle.MANIFEST}
    _must(raw == bundle.archive_bytes(revision, files), "archive differs from fixed canonical envelope")
    source = bundle.sources(repo, revision)
    _must(source == {k: files[k] for k in bundle.ALLOW}, "package differs from trusted Git source")
    return all_files


def _extraction(root, files):
    try:
        paths._directory(root)
    except (ValueError, OSError):
        return "missing_or_unsafe_extraction"
    # No traversal of prior output/customer content.
    if (root/"artifacts").exists() or (root/"artifacts").is_symlink():
        return "prior_artifacts_present_use_fresh_extraction"
    try:
        bundle.buyer._inventory(root, files)
    except (ValueError, OSError):
        return "extracted_tree_missing_changed_or_unexpected"
    return "fresh_exact_extraction"


def _node():
    exe = shutil.which("node")
    if exe is None:
        return None
    try:
        result = subprocess.run([exe, "--version"], capture_output=True, timeout=10, check=True)
        match = re.fullmatch(rb"v([0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,4})\r?\n", result.stdout)
        if match:
            return match[1].decode()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def _python_direct(project):
    metadata = tomllib.loads(project.decode("utf-8-sig"))["project"]
    rows = {}
    for item in metadata["dependencies"]:
        req = Requirement(item)
        _must(not req.url and not req.extras and req.marker is None and req.name not in rows,
              "unsupported direct requirement")
        try:
            version = importlib.metadata.version(req.name)
            rows[req.name] = ("declared_range_met" if req.specifier.contains(Version(version), prereleases=False)
                              else "declared_range_not_met")
        except importlib.metadata.PackageNotFoundError:
            rows[req.name] = "missing"
        except InvalidVersion:
            rows[req.name] = "unverified_metadata"
    return rows


def _node_direct(repo, project, lock):
    root = strict_json(project)
    packages = strict_json(lock)["packages"]
    rows = {}
    for name in root["dependencies"]:
        _must(re.fullmatch(r"(?:@[a-z0-9._-]+/)?[a-z0-9._-]+", name) is not None
              and ".." not in name, "unsupported npm direct dependency")
        expected = packages["node_modules/"+name]["version"]
        _must(type(expected) is str and len(expected) < 128, "unverified npm pin")
        p = repo/"apps/web/node_modules"/name/"package.json"
        try:
            if not p.exists():
                rows[name] = "missing"
            else:
                raw = paths.read_bounded(p, 256*1024)
                actual = strict_json(raw).get("version")
                rows[name] = "exact_lock_version" if actual == expected else "lock_version_mismatch"
        except (ValueError, OSError, TypeError, AttributeError):
            rows[name] = "unverified_metadata"
    return rows


def _full(repo, revision):
    project = git_blob(repo, revision, "apps/web/package.json")
    lock = git_blob(repo, revision, "apps/web/package-lock.json")
    next_requirement = strict_json(lock)["packages"]["node_modules/next"]["engines"]["node"]
    version = _node()
    match = re.fullmatch(r">=([0-9]+\.[0-9]+\.[0-9]+)", next_requirement)
    status = "unavailable_or_unsupported_engine_range"
    if version is not None and match:
        status = ("declared_minimum_met" if Version(version) >= Version(match[1])
                  else "declared_minimum_not_met")
    return {"node_version": version, "next_engine_minimum": match[1] if match else None,
            "node_engine_status": status,
            "python_direct": _python_direct(git_blob(repo, revision, "pyproject.toml")),
            "npm_direct": _node_direct(repo, project, lock)}


def observe(repo, revision, archive, pin, root, include_full):
    _must(type(include_full) is bool, "explicit optional stack scope required")
    files = _read_archive(archive, pin, repo, revision)
    root = paths._checked_local_path(root, exists=False)
    extraction = _extraction(root, files)
    try:
        disk = shutil.disk_usage(root if extraction != "missing_or_unsafe_extraction" else root.parent).free
    except OSError:
        disk = None
    return {"schema": SCHEMA, "revision": revision, "archive_sha256": pin,
            "python_version": ".".join(str(x) for x in sys.version_info[:3]),
            "python_final_release": sys.version_info.releaselevel == "final",
            "stdlib_probe": _stdlib(), "extraction": extraction,
            "disk": _capacity(disk, DISK_FLOOR), "memory": _capacity(_memory(), MEMORY_FLOOR),
            "optional_full_stack": _full(repo, revision) if include_full else None}


def _version(value):
    _must(type(value) is str and re.fullmatch(r"[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,4}", value) is not None,
          "bounded release version required")
    return tuple(map(int, value.split(".")))


def summarize(obs):
    obs = paths._fields(obs, {"schema", "revision", "archive_sha256", "python_version", "python_final_release",
                             "stdlib_probe", "extraction", "disk", "memory", "optional_full_stack"})
    bundle.buyer._revision(obs["revision"])
    paths._pin(obs["archive_sha256"])
    _must(obs["schema"] == SCHEMA and type(obs["python_final_release"]) is bool, "invalid observations")
    version = _version(obs["python_version"])
    _must(obs["stdlib_probe"] in ("isolated_stdlib_imports_pass", "isolated_stdlib_imports_failed",
                                 "isolated_stdlib_probe_unavailable")
          and obs["extraction"] in ("fresh_exact_extraction", "missing_or_unsafe_extraction",
                                    "prior_artifacts_present_use_fresh_extraction",
                                    "extracted_tree_missing_changed_or_unexpected")
          and obs["disk"] in CATEGORIES and obs["memory"] in CATEGORIES, "invalid observation categories")
    criteria = {
        "python_3_12_or_newer_final": version >= (3, 12, 0) and obs["python_final_release"],
        "isolated_stdlib_imports": obs["stdlib_probe"] == "isolated_stdlib_imports_pass",
        "fresh_exact_extraction": obs["extraction"] == "fresh_exact_extraction",
        "disk_headroom": obs["disk"] == CATEGORIES[0],
        "memory_headroom": obs["memory"] == CATEGORIES[0],
    }
    actions = {
        "python_3_12_or_newer_final": "Select an already installed Python 3.12+ final runtime; no installer is run.",
        "isolated_stdlib_imports": "Choose a functioning isolated Python standard library runtime.",
        "fresh_exact_extraction": "Use a new, independently verified local extraction; preserve prior outputs.",
        "disk_headroom": "Choose a local destination with at least the declared free-space floor; do not delete files.",
        "memory_headroom": "Wait for sufficient available memory or obtain a supported reading; close nothing automatically.",
    }
    full = obs["optional_full_stack"]
    if full is not None:
        full = paths._fields(full, {"node_version", "next_engine_minimum", "node_engine_status", "python_direct",
                                   "npm_direct"})
        v = _version(full["node_version"]) if full["node_version"] is not None else None
        m = _version(full["next_engine_minimum"]) if full["next_engine_minimum"] is not None else None
        expected = ("unavailable_or_unsupported_engine_range" if v is None or m is None else
                    "declared_minimum_met" if v >= m else "declared_minimum_not_met")
        _must(full["node_engine_status"] == expected, "inconsistent Node observation")
        for key, states in (("python_direct", {"declared_range_met", "declared_range_not_met", "missing",
                                               "unverified_metadata"}),
                            ("npm_direct", {"exact_lock_version", "lock_version_mismatch", "missing",
                                            "unverified_metadata"})):
            rows = full[key]
            _must(type(rows) is dict and 0 < len(rows) <= 100 and all(type(n) is str
                  and re.fullmatch(r"(?:@[A-Za-z0-9._-]+/)?[A-Za-z0-9._-]+", n) and ".." not in n
                  and type(s) is str and s in states for n, s in rows.items()), "invalid direct metadata summary")
    return {"schema": "quantai-trial-install-readiness-v1",
            "generated_trial_preflight": "heuristic_gates_met_not_execution" if all(criteria.values()) else "blocked",
            "criteria": criteria, "actions": [actions[k] for k, ok in criteria.items() if not ok],
            "python_version": obs["python_version"], "disk": obs["disk"], "memory": obs["memory"],
            "disk_floor_mib": DISK_FLOOR//1024**2, "memory_floor_mib": MEMORY_FLOOR//1024**2,
            "extraction": obs["extraction"], "optional_full_stack": full,
            "optional_full_stack_action": ("not_checked_not_required" if full is None else
                "Review absent/drifted direct dependencies with existing lock audit; no automatic installation."),
            "local_start_command": "python -I -S -B START_TRIAL.py" if all(criteria.values()) else None,
            "authorization": dict(AUTH), "limitations": list(LIMITS)}


def _files(obs):
    report = summarize(obs)
    body = canonical(report)+b"\n"
    text = ('<!doctype html><html lang="en"><meta charset="utf-8"><title>Trial installation readiness</title>'
            '<h1>Local generated trial installation readiness</h1><p>'+escape(report["generated_trial_preflight"])
            +'</p><h2>First-run gates</h2><ul>'
            +''.join('<li>'+escape(k)+': '+str(v)+'</li>' for k,v in report["criteria"].items())
            +'</ul><h2>Required actions</h2><ul>'
            +''.join('<li>'+escape(a)+'</li>' for a in report["actions"])+'</ul>'
            +'<p>'+escape(report["local_start_command"] or "No start command until blockers resolved.")+'</p>'
            +'<h2>Optional full stack (separate)</h2><p>'+escape(canonical(report["optional_full_stack"]).decode("utf-8"))
            +'</p><h2>Limitations</h2><ul>'+''.join('<li>'+escape(x)+'</li>' for x in LIMITS)
            +'</ul></html>\n').encode()
    return {OBS: canonical(obs)+b"\n", REPORT: body, HTML: text}


def _check(directory, files):
    paths._directory(directory)
    paths._inventory(directory, set(files))
    for name, raw in files.items():
        _must(paths.read_bounded(directory/name, MAX_BYTES) == raw, "readiness readback mismatch")


def _result(files):
    return {"verified": True, "observation_sha256": paths._sha(files[OBS]),
            "readiness_sha256": paths._sha(files[REPORT]), "commercial_release_cleared": False}


def create(directory, *args):
    directory = paths._output_path(directory)
    _must(not directory.exists() and not directory.is_symlink(), "fresh output required")
    files = _files(observe(*args))
    directory.mkdir()
    for name in (OBS, HTML, REPORT):
        write_receipt(directory/name, files[name])
    _check(directory, files)
    return _result(files)


def verify(directory, observation_pin, readiness_pin):
    directory = paths._output_path(directory)
    paths._directory(directory)
    obs = paths._read_pin(directory/OBS, observation_pin, MAX_BYTES)
    report = paths._read_pin(directory/REPORT, readiness_pin, MAX_BYTES)
    files = _files(paths._checked_json(obs))
    _must(report == files[REPORT] and obs == files[OBS], "readiness differs from recorded observations")
    _check(directory, files)
    return {**_result(files), "current_host_reobserved": False}
