"""Bounded same-host CLI startup comparison, with exact baseline source."""
from __future__ import annotations

import hashlib
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from quantai.research.release_preflight import _batch_blobs, inspect_tree

BASELINE = "e4ef87a616287e380884b8195add51f40a999598"
SCRIPTS = (
    "run_execution_study.py", "audit_aggregate_risk.py", "audit_risk_family.py",
    "run_checkpoint_study.py", "audit_btcx_baselines.py", "audit_btcx_campaign.py",
    "audit_btcx_policy.py",
)
PANEL = "apps/web/public/data/returns/crypto_majors.json"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def _run(root, script, args, *, no_site=False):
    command = [sys.executable, "-I", "-B"]
    if no_site:
        command.append("-S")
    env = os.environ.copy()
    env.update(OMP_NUM_THREADS="2", MKL_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2",
               QUANTAI_DATA_DIR=str(root / "no-local-data"),
               QUANTAI_ARTIFACTS_DIR=str(root / "local-output"))
    start = time.perf_counter()
    proc = subprocess.run([*command, str(root / "scripts" / script), *args], cwd=root,
                          env=env, capture_output=True, timeout=90, check=True)
    elapsed = time.perf_counter() - start
    if not 0 < len(proc.stdout) <= 1024 * 1024:
        raise ValueError("startup witness stdout exceeds bounded size")
    return proc.stdout, elapsed


def audit_startup(repo: Path, *, repeats=2):
    """Exact historical package used in both roots; only the seven CLI files differ.

    No market data, external service or registered work. Timing is descriptive
    local wall time, not deterministic, hardware-independent, or a CI limit.
    """
    if type(repeats) is not int or not 1 <= repeats <= 3:
        raise ValueError("repeat count must be 1 to 3")
    tree = inspect_tree(repo, BASELINE)
    selected = {p: row for p, row in tree.items() if p.startswith("src/quantai/")}
    selected.update({p: tree[p] for p in (PANEL, *("scripts/" + n for n in SCRIPTS))})
    old = _batch_blobs(repo, selected)
    new = dict(old)
    for name in SCRIPTS:
        relative = "scripts/" + name
        p = repo / relative
        if not p.is_file() or p.is_symlink() or not 0 < p.stat().st_size < 65536:
            raise ValueError("unsafe candidate CLI source")
        new[relative] = p.read_bytes()
    rows = {}
    with tempfile.TemporaryDirectory(prefix="quantai-cli-help-audit-") as directory:
        roots = {k: Path(directory) / k for k in ("baseline", "candidate")}
        for k, blobs in (("baseline", old), ("candidate", new)):
            for name, raw in blobs.items():
                p = roots[k] / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(raw)
        for script in SCRIPTS:
            output = {"baseline": [], "candidate": []}
            hashes = set()
            for i in range(repeats):
                order = ("baseline", "candidate") if i % 2 == 0 else ("candidate", "baseline")
                for k in order:
                    raw, elapsed = _run(roots[k], script, ["--help"])
                    if b"usage:" not in raw:
                        raise ValueError("missing CLI help output")
                    output[k].append(elapsed)
                    hashes.add(digest(raw))
            raw, no_site_seconds = _run(roots["candidate"], script, ["--help"], no_site=True)
            hashes.add(digest(raw))
            if len(hashes) != 1:
                raise ValueError(f"CLI help bytes differ: {script}")
            path = "scripts/" + script
            rows[script] = {"baseline_source_sha256": digest(old[path]),
                            "candidate_source_sha256": digest(new[path]),
                            "help_stdout_sha256": next(iter(hashes)),
                            "baseline_seconds": output["baseline"], "candidate_seconds": output["candidate"],
                            "baseline_median_seconds": statistics.median(output["baseline"]),
                            "candidate_median_seconds": statistics.median(output["candidate"]),
                            "stdlib_only_help_seconds": no_site_seconds}
        parity = {}
        for script in ("audit_btcx_baselines.py", "audit_btcx_campaign.py", "run_checkpoint_study.py"):
            outputs = {}
            for k, root in roots.items():
                args = (["--checkpoint", str(root / "local-output" / "checkpoint.json"),
                         "--max-new-units", "1", "--panels", "crypto_majors"]
                        if script == "run_checkpoint_study.py" else ["--dataset", "elliptic"])
                raw, _ = _run(root, script, args)
                obj = json.loads(raw)
                if script != "run_checkpoint_study.py" and obj["elliptic"]["status"] != "unavailable":
                    raise ValueError("unexpected local data access")
                if script == "run_checkpoint_study.py" and not (root / "local-output" / "checkpoint.json").is_file():
                    raise ValueError("checkpoint computation did not run")
                outputs[k] = digest(raw)
            if len(set(outputs.values())) != 1:
                raise ValueError(f"representative valid CLI output differs: {script}")
            parity[script] = outputs["candidate"]
    return {
        "schema": "quantai-cli-startup-audit-v1", "baseline": BASELINE,
        "repeats": repeats, "scripts": rows, "same_host_valid_path_stdout_sha256": parity,
        "baseline_total_median_seconds": sum(r["baseline_median_seconds"] for r in rows.values()),
        "candidate_total_median_seconds": sum(r["candidate_median_seconds"] for r in rows.values()),
        "scope": "same-host exact help bytes and representative valid-path output parity; no site-packages needed for help; wall times descriptive, not deadline guarantees",
    }
