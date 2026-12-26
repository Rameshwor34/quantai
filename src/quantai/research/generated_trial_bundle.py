"""Minimal, generated-only local trial handoff; not permission to distribute."""
from __future__ import annotations

import io
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from quantai.paper.model import strict_json
from quantai.research import buyer_evaluation_kit as buyer
from quantai.research import private_validation_project as paths
from quantai.research import static_package_acceptance as static
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.public_source_package import _write_member, canonical, safe_source_path, sha

SCHEMA = "quantai-generated-trial-handoff-v1"
MANIFEST = "_trial_manifest.json"
EVIDENCE = "TRIAL_EVIDENCE.json"
README = "START_HERE.md"
START = "START_TRIAL.py"
MAX_ARCHIVE = 2 * 1024 * 1024
MAX_FILE = 512 * 1024
EXTRA = frozenset({
    "src/quantai/research/buyer_pilot_scorecard.py",
    "scripts/run_buyer_pilot_scorecard.py",
    "tests/fixtures/external_forecasts_synthetic.txt",
    "reports/independent_quant_pilot_scorecard_guide.md",
})
ALLOW = buyer.SOURCE_ALLOWLIST | EXTRA
AUTH = dict.fromkeys(("commercial_release", "external_sharing", "deployment", "customer_acceptance",
                      "customer_savings", "market_performance", "actual_orders", "license_grant"), False)
README_BYTES = b"""# Generated-only local QuantAI trial

No permission to ship or use commercially is granted. This is a local
rehearsal of independent validation, not a production service, financial
advice, proof of actual clients or profitable strategies. Establish trust
and rights independently; do not run untrusted code because a hash matches.

After a trusted copy is extracted into a new directory, use Python 3.12+
and run exactly one command from that folder. No pip install, account,
network call, market feed or real customer data is required:

    python -I -S -B START_TRIAL.py

The fixed command creates artifacts/trial and does not overwrite it on a
second run. It performs the native generated four-workflow acceptance and
three-task generated scorecard, locally recomputes both receipts, and writes
the completion marker last. A partial folder is not acceptance. For a fresh
repeat use a newly verified extraction. Read the two native guides for scope.

TRIAL_EVIDENCE.json binds same-runtime generated references and separately
checked local static package path evidence for the committed scope. It is
historical evidence of the assembly runtime, not a cross-platform required
hash of your fresh trial or evidence the static app is packaged. Static
export paths/bytes were checked locally; no browser execution or deployment.
No historical market records, static build, customer records, model weights,
installed dependencies, credentials or repository history are included.

Source metadata lacks an admitted root license grant; no external sharing
or commercial distribution is authorized. The included source policy does
not establish rights. Confirm ownership, source and data rights separately.
"""
START_BYTES = rb'''"""Run the fixed generated-only trial, never arbitrary customer inputs."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from quantai.paper.model import canonical
from quantai.research import buyer_pilot_scorecard as score
from quantai.research import design_partner_acceptance as acceptance
from quantai.research.external_strategy_validation import write_receipt

def main():
    if len(sys.argv) != 1:
        raise ValueError("no arguments admitted")
    artifacts = ROOT / "artifacts"
    artifacts.mkdir()
    out = artifacts / "trial"
    out.mkdir()
    a = acceptance.run(out / "native")
    av = acceptance.verify(out / "native", a["completion_sha256"])
    if av["completion_sha256"] != a["completion_sha256"] or not av["verified"]:
        raise ValueError("native acceptance verification failed")
    demo = out / "score-inputs"
    p = score.prepare_demo(demo)
    args = (demo / "protocol.json", p["protocol_sha256"],
            demo / "observations.json", p["observations_sha256"])
    b = score.create(out / "score", *args)
    bv = score.verify(out / "score", b["scorecard_sha256"], *args)
    if bv != b or not bv["verified"]:
        raise ValueError("scorecard verification failed")
    result = {"schema": "quantai-generated-trial-completion-v1",
              "mode": "generated_only_no_human",
              "native_completion_sha256": a["completion_sha256"],
              "scorecard_sha256": b["scorecard_sha256"],
              "verified": True, "commercial_release": False,
              "actual_customer_acceptance": False, "actual_orders": 0}
    write_receipt(out / "trial-complete.json", canonical(result) + b"\n")
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, ArithmeticError, TypeError, KeyError, RecursionError):
        print('{"error":"generated_trial_rejected"}', file=sys.stderr)
        raise SystemExit(2)
'''


def _must(ok, message):
    if not ok:
        raise ValueError(message)


def sources(repo, revision):
    base = buyer.git_sources(repo, revision)
    records = buyer._git(repo, "ls-tree", "-rlz", revision, "--", *sorted(EXTRA))
    extra = {}
    for record in records.split(b"\0"):
        if not record:
            continue
        info, name = record.split(b"\t", 1)
        mode, kind, oid, size = info.decode().split()
        name = name.decode()
        _must(name in EXTRA and name not in extra and mode == "100644" and kind == "blob"
              and 0 < int(size) <= MAX_FILE, "unexpected trial source record")
        safe_source_path(name)
        raw = buyer._git(repo, "cat-file", "blob", oid)
        _must(len(raw) == int(size), "trial source length mismatch")
        extra[name] = raw
    _must(set(extra) == EXTRA, "trial source allowlist mismatch")
    return {**base, **extra}


def _trial_reference(files):
    # Existing acceptance reference independently verifies exact hand oracles.
    trusted = {k: files[k] for k in buyer.SOURCE_ALLOWLIST}
    source_pin, _ = buyer._native_reference(trusted)
    with tempfile.TemporaryDirectory(prefix="quantai-generated-trial-") as temp:
        root = Path(temp)
        for name, raw in {**files, START: START_BYTES}.items():
            dest = root / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            write_receipt(dest, raw)
        result = subprocess.run([sys.executable, "-I", "-S", "-B", str(root/START)], cwd=root,
                                timeout=60, capture_output=True, check=True)
        observed = strict_json(result.stdout)
        _must(observed["native_completion_sha256"] == source_pin and observed["verified"] is True
              and observed["actual_customer_acceptance"] is False and observed["actual_orders"] == 0
              and observed["commercial_release"] is False, "generated native acceptance mismatch")
        out = root/"artifacts/trial"
        _must(paths.read_bounded(out/"trial-complete.json", MAX_FILE) == canonical(observed)+b"\n",
              "trial marker mismatch")
        scorecard = strict_json(paths._read_pin(out/"score/pilot-scorecard.json", observed["scorecard_sha256"],
                                               MAX_FILE))
        _must(scorecard["mode"] == "generated_exercise" and scorecard["actual_buyer_acceptance"] == "not_established"
              and not any(scorecard["authorization"].values()), "non-generated scorecard evidence")
        tasks = scorecard["task_results"]
        _must(set(tasks) == {"strategy", "forecast", "ledger"}
              and all(row["technical_status"] == "native_criteria_met"
                      and row["local_pilot_task_acceptance"] == "not_established" for row in tasks.values())
              and tasks["forecast"]["time_status"] == "not_proven_missing_elapsed"
              and all(tasks[k]["time_status"] == "synthetic_assigned_within_budget_not_human"
                      for k in ("strategy", "ledger")), "generated scorecard hand oracle mismatch")
        return {"native_completion_sha256": source_pin, "scorecard_sha256": observed["scorecard_sha256"],
                "trial_completion_sha256": sha(canonical(observed)+b"\n"),
                "generated_native_criteria_met": 3, "human_acceptance_established": False,
                "missing_generated_elapsed_tasks": 1, "scope": "same_runtime_generated_only"}


def compose(repo, revision, static_root, static_file, static_pin, base_path):
    files = sources(repo, revision)
    static.verify(static_file, static_pin, static_root, repo, revision, base_path)
    raw = paths._read_pin(static_file, static_pin, static.MAX_RECEIPT)
    observed = strict_json(raw)
    _must(observed["schema"] == static.SCHEMA and observed["committed_scope"]["revision"] == revision
          and not any(observed["authorization"].values()), "unexpected static evidence scope")
    evidence = {"schema": "quantai-generated-trial-evidence-v1", "revision": revision,
                "generated": _trial_reference(files),
                "static_scope": {"receipt_sha256": static_pin, "scope": observed["scope"],
                                 "file_count": observed["file_count"],
                                 "route_count": len(observed["route_html"]),
                                 "exact_loopback_gets": observed["loopback"]["exact_get_checks"],
                                 "static_bytes_included": False, "source_build_provenance_established": False},
                "authorization": dict(AUTH)}
    _must(sources(repo, revision) == files and paths._read_pin(static_file, static_pin, static.MAX_RECEIPT) == raw,
          "source evidence changed")
    return {**files, START: START_BYTES, README: README_BYTES, EVIDENCE: canonical(evidence)+b"\n"}


def archive_bytes(revision, files):
    buyer._revision(revision)
    _must(set(files) == ALLOW | {START, README, EVIDENCE}
          and all(type(x) is bytes and 0 < len(x) <= MAX_FILE for x in files.values()), "fixed payload mismatch")
    _must(files[START] == START_BYTES and files[README] == README_BYTES, "fixed trial instructions changed")
    evidence = strict_json(files[EVIDENCE])
    _must(evidence["schema"] == "quantai-generated-trial-evidence-v1"
          and evidence["revision"] == revision and evidence["authorization"] == AUTH
          and evidence["generated"]["scope"] == "same_runtime_generated_only"
          and evidence["generated"]["human_acceptance_established"] is False
          and evidence["static_scope"]["static_bytes_included"] is False
          and evidence["static_scope"]["source_build_provenance_established"] is False, "evidence scope mismatch")
    manifest = {"schema": SCHEMA, "revision": revision, "fixture_scope": "generated_only",
                "historical_data_included": False, "customer_data_included": False,
                "entries": {name: {"bytes": len(raw), "sha256": sha(raw)} for name, raw in sorted(files.items())},
                "authorization": dict(AUTH)}
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as z:
        _write_member(z, MANIFEST, canonical(manifest)+b"\n", 0o100644)
        for name, raw in sorted(files.items()):
            _write_member(z, name, raw, 0o100644)
    raw = stream.getvalue()
    _must(len(raw) <= MAX_ARCHIVE, "trial archive exceeds bound")
    return raw


def _result(raw):
    return {"verified": True, "archive_sha256": sha(raw), "archive_bytes": len(raw),
            "source_file_count": len(ALLOW), "commercial_release_cleared": False}


def build(output, *args):
    output = buyer._checked_archive(output, False)
    _must(not output.exists() and not output.is_symlink(), "fresh archive required")
    raw = archive_bytes(args[1], compose(*args))
    write_receipt(output, raw)
    _must(paths.read_bounded(output, MAX_ARCHIVE) == raw, "archive readback mismatch")
    return _result(raw)


def verify(output, expected, *args):
    output = buyer._checked_archive(output, True)
    raw = paths._read_pin(output, expected, MAX_ARCHIVE)
    _must(raw == archive_bytes(args[1], compose(*args)), "archive differs from trusted source/evidence")
    return _result(raw)


def extract(directory, archive, expected, *args):
    directory = paths._output_path(directory)
    _must(not directory.exists() and not directory.is_symlink(), "fresh extraction required")
    archive = buyer._checked_archive(archive, True)
    observed = paths._read_pin(archive, expected, MAX_ARCHIVE)
    files = compose(*args)
    _must(observed == archive_bytes(args[1], files), "archive differs from trusted source/evidence")
    with zipfile.ZipFile(io.BytesIO(observed)) as z:
        members = {name: z.read(name) for name in [MANIFEST, *sorted(files)]}
    directory.mkdir()
    for name, raw in members.items():
        p = directory/name
        p.parent.mkdir(parents=True, exist_ok=True)
        write_receipt(p, raw)
    buyer._inventory(directory, members)
    return _result(observed)
