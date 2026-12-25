"""Run frozen-commit research jobs in fresh, local, content-addressed artifact folders.

This orchestration does not train or download anything by itself. Executing a job
is explicit; output and input receipts distinguish rerun evidence from old results.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import math
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
MARKETS = {"equities", "crypto"}
RESULT_FILES = ("campaign_summary.json", "hypotheses.json", "holdout.json", "ladder.json",
                "btcx_metrics.json", "readings.json", "diagnostics.json")
RECEIPT = "replay_receipt.json"


@dataclass(frozen=True)
class ReplaySpec:
    kind: str
    data: str
    markets: tuple[str, ...] = ()
    prior_trials: int = 0
    holdout_reason: str = ""


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def file_record(root: Path, relative: str) -> dict:
    path = root / relative
    if not path.is_file() or root.resolve() not in path.resolve().parents or path.is_symlink():
        raise ValueError(f"missing or unsafe input: {relative}")
    return {"sha256": sha256_file(path), "bytes": path.stat().st_size}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True,
                          text=True, encoding="utf-8").stdout.strip()


def job_definition(spec: ReplaySpec) -> tuple[list[str], list[str]]:
    """Return an allowlisted script invocation and the exact local input files."""
    if spec.kind == "mine" and spec.data == "synthetic":
        if spec.markets or spec.prior_trials or spec.holdout_reason:
            raise ValueError("mine replay does not accept campaign options")
        return ["scripts/run_mine.py"], ["raw/synthetic/btc_monthly.parquet"]
    if spec.kind == "btcx" and spec.data in {"synthetic", "elliptic"}:
        if spec.markets or spec.prior_trials or spec.holdout_reason:
            raise ValueError("BTC-X replay does not accept campaign options")
        folder = "processed/elliptic_synthetic" if spec.data == "synthetic" else "raw/elliptic/parquet"
        return ["scripts/run_btcx.py", "--data", spec.data], [
            f"{folder}/elliptic_nodes.parquet", f"{folder}/elliptic_edges.parquet"]
    if spec.kind != "campaign" or spec.data not in {"synthetic", "real", "real_cm"}:
        raise ValueError("unsupported replay profile")
    if not spec.markets or len(set(spec.markets)) != len(spec.markets) or not set(spec.markets) <= MARKETS:
        raise ValueError("select unique equities and/or crypto markets")
    if spec.data == "real_cm" and spec.markets != ("crypto",):
        raise ValueError("Coin Metrics replay supports crypto only")
    if isinstance(spec.prior_trials, bool) or not isinstance(spec.prior_trials, int) or spec.prior_trials < 0:
        raise ValueError("prior_trials must be a nonnegative integer")
    if spec.data != "synthetic" and (spec.prior_trials <= 0 or not spec.holdout_reason.strip()):
        raise ValueError("real-data replay requires recorded prior trials and holdout-reopening reason")
    argv = ["scripts/run_campaign.py", "--data", spec.data, "--markets", ",".join(spec.markets),
            "--prior-trials", str(spec.prior_trials)]
    if spec.holdout_reason:
        argv.extend(["--holdout-reopened", spec.holdout_reason])
    inputs = [f"raw/{spec.data}/{m}_{kind}.parquet" for m in spec.markets for kind in ("panel", "membership")]
    return argv, inputs


def runtime_versions() -> dict:
    versions = {"python": sys.version.split()[0]}
    for package in ("numpy", "pandas", "scipy", "scikit-learn", "lightgbm", "torch", "torch-geometric", "cvxpy", "pyarrow"):
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = None
    return versions


def make_plan(repo: Path, data_dir: Path, spec: ReplaySpec) -> dict:
    argv, inputs = job_definition(spec)
    if _git(repo, "status", "--porcelain"):
        raise ValueError("replay requires a clean, frozen checkout")
    revision = _git(repo, "rev-parse", "HEAD")
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("unexpected Git revision")
    if not (repo / argv[0]).is_file():
        raise ValueError("replay entry point not found")
    return {"schema_version": 1, "kind": spec.kind, "data": spec.data, "markets": list(spec.markets),
            "revision": revision, "script_argv": argv, "dependency_lock": file_record(repo, "requirements.lock"),
            "runtime_versions": runtime_versions(),
            "inputs": {p: file_record(data_dir, p) for p in sorted(inputs)},
            "holdout_note": spec.holdout_reason or "no claim of new untouched holdout",
            "prior_trials": spec.prior_trials, "scope": "local research replay, not a new prospective study"}


def _output_inventory(folder: Path) -> dict:
    result = {}
    for path in sorted(folder.rglob("*")):
        if path.is_symlink() or path.is_junction():
            raise ValueError("links are not valid replay outputs")
        if path.is_file() and path.name != RECEIPT:
            relative = path.relative_to(folder).as_posix()
            result[relative] = file_record(folder, relative)
    return result


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + chr(10),
                    encoding="utf-8", newline=chr(10))


def execute_job(repo: Path, data_dir: Path, spec: ReplaySpec, job_id: str, *, timeout_seconds: int = 3600) -> tuple[Path, dict]:
    if not SAFE_ID.fullmatch(job_id) or timeout_seconds < 1:
        raise ValueError("invalid replay job ID or timeout")
    repo, data_dir = repo.resolve(), data_dir.resolve()
    plan = make_plan(repo, data_dir, spec)
    output_base = repo / "artifacts" / "research-replays"
    if repo not in output_base.resolve().parents:
        raise ValueError("replay output root escapes checkout")
    folder = output_base / job_id
    folder.mkdir(parents=True, exist_ok=False)
    _write_json(folder / "plan.json", plan)
    started = time.monotonic()
    # Existing local data only. Do not inherit credentials or change the source checkout.
    allowed_env = {"PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "TMPDIR", "HOME",
                   "USERPROFILE", "LOCALAPPDATA", "APPDATA", "SYSTEMDRIVE", "PATHEXT", "LANG", "LC_ALL",
                   "CUDA_VISIBLE_DEVICES", "OMP_NUM_THREADS", "MKL_NUM_THREADS"}
    env = {k: v for k, v in os.environ.items() if k.upper() in allowed_env}
    env.update(QUANTAI_DATA_DIR=str(data_dir), QUANTAI_ARTIFACTS_DIR=str(folder),
               PYTHONDONTWRITEBYTECODE="1", PYTHONUNBUFFERED="1")
    result = {"schema_version": 2, "plan": plan, "status": "failed", "returncode": None}
    try:
        with (folder / "run.log").open("wb") as log:
            proc = subprocess.run([sys.executable, "-B", *plan["script_argv"]], cwd=repo,
                                  env=env, stdout=log, stderr=subprocess.STDOUT, timeout=timeout_seconds,
                                  check=False)
        result["returncode"] = proc.returncode
        inputs = {p: file_record(data_dir, p) for p in plan["inputs"]}
        result["input_bytes_unchanged"] = inputs == plan["inputs"]
        result["source_unchanged"] = (
            not _git(repo, "status", "--porcelain")
            and _git(repo, "rev-parse", "HEAD") == plan["revision"]
            and file_record(repo, "requirements.lock") == plan["dependency_lock"]
        )
        if (proc.returncode == 0 and result["input_bytes_unchanged"] and result["source_unchanged"]
                and all((folder / name).is_file() for name in required_outputs(plan))):
            result["status"] = "complete"
    except subprocess.TimeoutExpired:
        result["error"] = "timeout; incomplete replay"
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        result["error"] = str(exc)
    result["elapsed_seconds"] = round(time.monotonic() - started, 3)
    result["outputs"] = _output_inventory(folder)
    _write_json(folder / RECEIPT, result)
    return folder, result


def required_outputs(plan: dict) -> set[str]:
    """Expected minimum files for a completed allowlisted research job."""
    if plan["kind"] == "mine":
        return {"readings.json"}
    if plan["kind"] == "btcx":
        return {"btcx_metrics.json"}
    if plan["kind"] != "campaign":
        raise ValueError("invalid replay kind")
    return {"campaign_summary.json", "hypotheses.json", "holdout.json", "ladder.json", "trials.jsonl"} | {
        f"trial_{kind}_{market}.parquet"
        for market in plan["markets"] for kind in ("net", "gross", "turnover")
    }


def verify_replay(folder: Path, *, expected_sha256: str | None = None,
                  data_dir: Path | None = None) -> dict:
    """Verify local evidence; an independently held digest is needed against coordinated tampering."""
    receipt_path = folder / RECEIPT
    if not receipt_path.is_file() or receipt_path.is_symlink() or receipt_path.is_junction():
        raise ValueError("missing or unsafe replay receipt")
    digest = sha256_file(receipt_path)
    if expected_sha256 is not None and (not re.fullmatch(r"[0-9a-f]{64}", expected_sha256)
                                       or digest != expected_sha256):
        raise ValueError("independently pinned receipt digest mismatch")
    receipt = _json_result(receipt_path)
    if receipt["schema_version"] not in (1, 2) or receipt["status"] not in ("complete", "failed"):
        raise ValueError("invalid replay receipt schema/status")
    plan = receipt["plan"]
    file_record(folder, "plan.json")
    if plan != _json_result(folder / "plan.json") or plan["schema_version"] != 1:
        raise ValueError("receipt plan does not match saved plan")
    if not re.fullmatch(r"[0-9a-f]{40}", plan["revision"]):
        raise ValueError("invalid replay revision")
    note = plan["holdout_note"]
    if note == "no claim of new untouched holdout":
        note = ""
    spec = ReplaySpec(plan["kind"], plan["data"], tuple(plan["markets"]), plan["prior_trials"], note)
    argv, inputs = job_definition(spec)
    if argv != plan["script_argv"] or set(inputs) != set(plan["inputs"]):
        raise ValueError("receipt plan differs from allowlisted profile")
    for row in [plan["dependency_lock"], *plan["inputs"].values()]:
        if (not re.fullmatch(r"[0-9a-f]{64}", row["sha256"])
                or type(row["bytes"]) is not int or row["bytes"] < 0):
            raise ValueError("invalid receipt file fingerprint")
    inventory = _output_inventory(folder)
    if receipt["outputs"] != inventory:
        raise ValueError("replay outputs do not match receipt")
    if receipt["status"] == "complete":
        if (type(receipt["returncode"]) is not int or receipt["returncode"] != 0
                or receipt.get("input_bytes_unchanged") is not True
                or (receipt["schema_version"] == 2 and receipt.get("source_unchanged") is not True)
                or not required_outputs(plan) <= set(inventory)):
            raise ValueError("inconsistent completed replay receipt")
    current_inputs_match = None
    if data_dir is not None:
        current_inputs_match = {p: file_record(data_dir, p) for p in plan["inputs"]} == plan["inputs"]
        if not current_inputs_match:
            raise ValueError("current input bytes differ from replay plan")
    return {"verified": True, "status": receipt["status"], "revision": plan["revision"],
            "outputs": len(inventory), "receipt_sha256": digest,
            "independently_pinned": expected_sha256 is not None,
            "current_inputs_match": current_inputs_match,
            "postrun_source_verified": receipt.get("source_unchanged") is True}

def _reject_constant(value: str):
    raise ValueError(f"invalid non-finite JSON constant {value}")


def _json_result(path: Path) -> dict:
    if path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("result JSON exceeds comparison limit")
    def unique(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"duplicate JSON property: {k}")
            out[k] = v
        return out
    return json.loads(path.read_text(encoding="utf-8"), parse_constant=_reject_constant, object_pairs_hook=unique)


def _scalar_fields(value: Any, prefix: str = "") -> dict:
    # Compare named scalar fields; lengthy per-observation arrays are not silently matched by position.
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key not in {"generated_at", "updated_at"}:
                out.update(_scalar_fields(item, f"{prefix}/{str(key).replace('~', '~0').replace('/', '~1')}"))
        return out
    if isinstance(value, list):
        return {prefix + "/@length": len(value)}
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("nonfinite result field")
    return {prefix: value}


def compare_results(before: Path, after: Path, *, max_examples: int = 40) -> dict:
    if not 1 <= max_examples <= 1000:
        raise ValueError("invalid comparison limit")
    for folder in (before, after):
        if (folder / RECEIPT).is_file():
            verify_replay(folder)
    old_files = {name for name in RESULT_FILES if (before / name).is_file()}
    new_files = {name for name in RESULT_FILES if (after / name).is_file()}
    details = {}
    for name in sorted(old_files & new_files):
        old, new = _scalar_fields(_json_result(before / name)), _scalar_fields(_json_result(after / name))
        numeric, decisions, other = [], [], []
        for key in sorted(old.keys() & new.keys()):
            a, b = old[key], new[key]
            if type(a) is type(b) and a == b:
                continue
            if isinstance(a, bool) and isinstance(b, bool):
                decisions.append({"field": key, "before": a, "after": b})
            elif type(a) in (int, float) and type(b) in (int, float):
                if not math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-12):
                    numeric.append({"field": key, "before": a, "after": b, "delta": b-a})
            else:
                other.append(key)
        details[name] = {"changed_numeric": len(numeric), "changed_decisions": len(decisions),
                         "changed_other": len(other), "added_fields": len(new.keys()-old.keys()),
                         "removed_fields": len(old.keys()-new.keys()),
                         "numeric_examples": numeric[:max_examples], "decision_examples": decisions[:max_examples]}
    return {"scope": "descriptive scalar differences only, not statistical significance",
            "baseline_receipted": (before / RECEIPT).is_file(), "new_receipted": (after / RECEIPT).is_file(),
            "missing_in_new": sorted(old_files-new_files), "new_result_files": sorted(new_files-old_files),
            "results": details}
