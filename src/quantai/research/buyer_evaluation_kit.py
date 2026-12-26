"""Deterministic narrow buyer evaluation kit, synthetic rehearsal only.

Build exact committed files from a fixed allowlist. No repository history,
historical data, weights, dependencies or commercial license grant.
"""
from __future__ import annotations

import io
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from quantai.paper.journal import _checked_local_path, read_bounded
from quantai.paper.model import strict_json
from quantai.research import private_validation_project as paths
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.public_source_package import _write_member, canonical, safe_source_path, sha

SCHEMA = "quantai-buyer-evaluation-kit-v1"
MANIFEST = "_evaluation_manifest.json"
NOTICE = "EVALUATION_SCOPE.md"
REHEARSAL = "rehearsal-complete.json"
REVISION = re.compile(r"[0-9a-f]{40}\Z")
MAX_FILE = 512 * 1024
MAX_ARCHIVE = 2 * 1024 * 1024
# Historical Windows v1 evidence pin retained to preserve existing archive bytes.
EXPECTED_DEMO = "eee51d3de0b02fa79cf5e7d9b11fab511637a6a2e1ce2ce985523caf45f37dec"
MODULES = (
    "__init__", "multicurrency/__init__", "multicurrency/fx", "multicurrency/intake",
    "multicurrency/model", "multicurrency/private_stress", "multicurrency/replay",
    "multicurrency/scenario", "multicurrency/stress_review", "multicurrency/valuation",
    "paper/__init__", "paper/adapter", "paper/journal", "paper/ledger", "paper/model",
    "paper/orders", "paper/replay", "paper/risk", "paper/simulator", "research/__init__",
    "research/commercial_sources", "research/design_partner_acceptance", "research/dossier_v2_receipt_checks",
    "research/equity_curve_intake", "research/executed_fill_intake", "research/external_forecast_validation",
    "research/external_strategy_validation", "research/local_evidence_dossier",
    "research/private_project_html_review", "research/private_validation_project",
)
SOURCE_ALLOWLIST = frozenset({f"src/quantai/{name}.py" for name in MODULES} | {
    "scripts/run_design_partner_acceptance.py",
    "tests/fixtures/paired_equity_curve_synthetic.json",
    "tests/fixtures/executed_fill_ledger_synthetic.json",
    "scripts/fixtures/private_portfolio_intake_demo.json",
    "scripts/fixtures/private_portfolio_stress_demo.json",
    "reports/design_partner_acceptance_guide.md",
    "reports/commercial_source_policy.json",
})
NOTICE_BYTES = b"""# Offline prospective buyer evaluation kit

This is a local synthetic functional rehearsal, not commercial clearance or
an offer of a production service. No root software license file was admitted
from the pinned source snapshot. Absence of a license is not permission to
use, distribute or sell the code. Obtain separate copyright/rights review
and permission before external distribution, licensing or production use.
The source policy is a conservative routing document, not legal clearance.
No third-party historical records, customer records, market data, model
weights, installed dependencies or credentials are included.

On Python 3.12+ with standard library only, create a fresh artifacts directory
and run this fixed generated command from the extracted root:

    python -I -S -B scripts/run_design_partner_acceptance.py run --generated-demo --directory artifacts/demo

Record the completion SHA-256. Verify with the same fixed script:

    python -I -S -B scripts/run_design_partner_acceptance.py verify --generated-demo --directory artifacts/demo --expected-completion-sha256 <recorded-pin>

The reference receipt is for the checked-in generated fixtures and compatible
numerical runtime only. There is no historical performance, source ownership,
customer adoption, willingness-to-pay, savings, SLA or actual order claim.
Local aggregate outputs may contain amounts even in a generated demo.
Do not run untrusted code based solely on an archive hash supplied by an
untrusted party. Independently establish provenance and trust first.
"""


def _must(condition, message):
    if not condition:
        raise ValueError(message)


def _revision(value):
    _must(type(value) is str and REVISION.fullmatch(value), "exact lowercase Git commit required")
    return value


def _git(repo: Path, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, timeout=30, check=True).stdout


def git_sources(repo: Path, revision: str) -> dict[str, bytes]:
    revision = _revision(revision)
    _must(_git(repo, "cat-file", "-t", revision) == b"commit\n", "commit object required")
    root_entries = _git(repo, "ls-tree", "--name-only", revision).decode().splitlines()
    _must(not any(n.upper().startswith(("LICENSE", "COPYING", "NOTICE")) for n in root_entries),
          "root rights/notice material changed; review and update this fixed kit policy")
    records = _git(repo, "ls-tree", "-rlz", revision, "--", *sorted(SOURCE_ALLOWLIST))
    files = {}
    for record in records.split(b"\0"):
        if not record:
            continue
        info, name = record.split(b"\t", 1)
        mode, kind, oid, size = info.decode().split()
        path = name.decode()
        _must(path in SOURCE_ALLOWLIST and path not in files and mode == "100644" and kind == "blob"
              and 0 < int(size) <= MAX_FILE, "allowlist entry missing, wrong type, mode or size")
        safe_source_path(path)
        blob = _git(repo, "cat-file", "blob", oid)
        _must(len(blob) == int(size), "Git blob length mismatch")
        files[path] = blob
    _must(set(files) == SOURCE_ALLOWLIST, "fixed source inventory mismatch")
    return files


def _manifest(revision, files):
    _revision(revision)
    _must(set(files) == SOURCE_ALLOWLIST and all(type(b) is bytes and 0 < len(b) <= MAX_FILE
                                                 for b in files.values()), "invalid fixed source inventory")
    entries = {name: {"bytes": len(blob), "sha256": sha(blob), "origin": "exact_git_blob"}
               for name, blob in sorted(files.items())}
    entries[NOTICE] = {"bytes": len(NOTICE_BYTES), "sha256": sha(NOTICE_BYTES), "origin": "fixed_scope_notice"}
    body = {"schema": SCHEMA, "revision": revision, "entries": entries,
            "exact_source_file_count": len(files), "total_payload_bytes": sum(v["bytes"] for v in entries.values()),
            "fixture_scope": "checked_in_synthetic_only", "expected_generated_completion_sha256": EXPECTED_DEMO,
            "commercial_clearance": False, "license_assigned": False, "root_license_file_admitted": False,
            "historical_market_data_included": False, "customer_data_included": False,
            "scope": "local narrow synthetic acceptance source evaluation; not full repository or wheel",
            "verification": "archive pin and deterministic fixed inventory are not independent proof of Git provenance"}
    return {**body, "content_sha256": sha(canonical(body))}


def archive_bytes(revision: str, files: dict[str, bytes]) -> bytes:
    manifest = _manifest(revision, files)
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as z:
        _write_member(z, MANIFEST, canonical(manifest)+b"\n", 0o100644)
        for name, raw in sorted({**files, NOTICE: NOTICE_BYTES}.items()):
            _write_member(z, name, raw, 0o100644)
    raw = stream.getvalue()
    _must(len(raw) <= MAX_ARCHIVE, "evaluation archive exceeds bound")
    return raw


def _checked_archive(path: Path, exists: bool):
    path = _checked_local_path(path, exists=exists)
    _must(path.suffix == ".zip", "explicit ZIP filename required")
    paths._filename(path.stem+".json", {"json"})
    return path


def build(repo: Path, revision: str, output: Path) -> dict:
    output = _checked_archive(output, False)
    if output.exists() or output.is_symlink():
        raise FileExistsError("fresh archive path required")
    sources = git_sources(repo, revision)
    raw = archive_bytes(revision, sources)
    write_receipt(output, raw)
    _must(read_bounded(output, MAX_ARCHIVE) == raw, "archive readback mismatch")
    return verify(output, sha(raw))


def _read(path, expected):
    path = _checked_archive(path, True)
    raw = paths._read_pin(path, expected, MAX_ARCHIVE)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info = z.infolist()
        names = [m.filename for m in info]
        allowed = SOURCE_ALLOWLIST | {NOTICE, MANIFEST}
        _must(len(names) == len(allowed) and set(names) == allowed, "unexpected archive inventory")
        _must(all(not m.is_dir() and 0 < m.file_size <= MAX_FILE
                  and m.compress_type == zipfile.ZIP_STORED and m.compress_size == m.file_size
                  for m in info), "unexpected archive member framing")
        members = {m.filename: z.read(m) for m in info}
    manifest = strict_json(members.pop(MANIFEST))
    _must(type(manifest) is dict and members.pop(NOTICE) == NOTICE_BYTES, "wrong manifest or scope notice")
    revision = manifest.get("revision")
    # Exact reconstruction rejects any noncanonical timestamp, order, ZIP mode,
    # extra fields, local-header mismatch, prefix/suffix, or resealed manifest.
    _must(raw == archive_bytes(revision, members), "archive differs from canonical fixed evaluation package")
    return manifest, members


def verify(path: Path, expected: str) -> dict:
    manifest, _ = _read(path, expected)
    return {"verified": True, "sha256": expected, "revision": manifest["revision"],
            "source_file_count": manifest["exact_source_file_count"],
            "payload_bytes": manifest["total_payload_bytes"], "commercial_release_cleared": False,
            "source_commit_provenance_verified": False}


def _inventory(directory: Path, files: dict[str, bytes]) -> None:
    prior = paths._directory(directory)
    parents = {str(Path(name).parent).replace("\\", "/") for name in files}
    expected_dirs = {p for name in parents for p in [name, *[str(x).replace("\\", "/") for x in Path(name).parents]]
                     if p != "."}
    actual_dirs = set()
    actual_files = set()
    for base, dirs, names in os.walk(directory, followlinks=False):
        for name in dirs:
            child = Path(base)/name
            paths._directory(child)
            actual_dirs.add(child.relative_to(directory).as_posix())
            _must(len(actual_dirs) <= len(expected_dirs), "unexpected directory")
        for name in names:
            child = Path(base)/name
            rel = child.relative_to(directory).as_posix()
            _must(rel in files and len(actual_files) < len(files), "unexpected rehearsal file")
            _must(read_bounded(child, MAX_FILE) == files[rel], "rehearsal file readback mismatch")
            actual_files.add(rel)
    _must(actual_files == set(files) and actual_dirs == expected_dirs
          and os.path.samestat(prior, paths._directory(directory)), "rehearsal tree incomplete or changed")


def _demo_run(root, directory, expected_demo):
    script = root/"scripts/run_design_partner_acceptance.py"
    args = [sys.executable, "-I", "-S", "-B", str(script)]
    for command in (["run", "--generated-demo", "--directory", str(directory)],
                    ["verify", "--generated-demo", "--directory", str(directory),
                     "--expected-completion-sha256", expected_demo]):
        result = subprocess.run([*args, *command], cwd=root, capture_output=True, timeout=30, check=True)
        obj = strict_json(result.stdout)
        _must(obj.get("verified") is True and obj.get("completion_sha256") == expected_demo
              and obj.get("workflow_acceptance") == "supported_arithmetic_pass"
              and obj.get("actual_orders") == 0 and obj.get("commercial_release_cleared") is False,
              "extracted generated acceptance failed")


DEMO_NAMES = {"acceptance-complete.json", "ledger-receipt.json", "nav-receipt.json", "portfolio-receipt.json",
              "stress-receipt.json", "stress-review.html", "stress-review.json"}


def _hand_oracle(output):
    """Independent exact fixture identities, excluding platform libm bytes."""
    nav, ledger, portfolio, stress, completion = [strict_json(output[name]) for name in (
        "nav-receipt.json", "ledger-receipt.json", "portfolio-receipt.json", "stress-receipt.json",
        "acceptance-complete.json")]
    _must(nav["normalization"]["exact_endpoint_total_returns"] == {"strategy": "-19/250", "benchmark": "49/5000"}
          and ledger["cash"]["computed_closing"] == "9647/10" and ledger["inventory"]["matching_count"] == 3
          and portfolio["complete_portfolio"]["nav_base_minor"] == {"numerator": "20700", "denominator": "1"}
          and [x["total_change_base_minor"] for x in stress["scenarios"]] == [
              {"numerator": "0", "denominator": "1"}, {"numerator": "-3857", "denominator": "10"},
              {"numerator": "11650", "denominator": "1"}]
          and completion["mode"] == "generated_fixture_rehearsal"
          and completion["workflow_acceptance"] == "supported_arithmetic_pass"
          and not any(completion["authorization"].values()), "independent generated arithmetic oracle differs")


def _native_reference(trusted_files):
    """Independently replay exact trusted Git blobs in a separate scratch tree.

    The archived v1 reference is the historical Windows witness. Native log1p
    and expm1 bytes are compatible-runtime evidence, so do not demand that
    historic hash across different platform libm implementations.
    """
    with tempfile.TemporaryDirectory(prefix="quantai-buyer-reference-") as scratch:
        root = Path(scratch)
        for name, raw in trusted_files.items():
            dest = root/name
            dest.parent.mkdir(parents=True, exist_ok=True)
            write_receipt(dest, raw)
        _inventory(root, trusted_files)
        (root/"artifacts").mkdir()
        output = root/"artifacts"/"reference"
        args = [sys.executable, "-I", "-S", "-B", str(root/"scripts/run_design_partner_acceptance.py")]
        run = subprocess.run([*args, "run", "--generated-demo", "--directory", str(output)],
                             cwd=root, capture_output=True, timeout=30, check=True)
        result = strict_json(run.stdout)
        paths._inventory(output, DEMO_NAMES)
        observed = {name: read_bounded(output/name, MAX_FILE) for name in DEMO_NAMES}
        digest = sha(observed["acceptance-complete.json"])
        _must(result.get("verified") is True and result.get("completion_sha256") == digest
              and result.get("workflow_acceptance") == "supported_arithmetic_pass"
              and result.get("actual_orders") == 0 and result.get("commercial_release_cleared") is False,
              "independent native reference run failed")
        check = subprocess.run([*args, "verify", "--generated-demo", "--directory", str(output),
                                "--expected-completion-sha256", digest],
                               cwd=root, capture_output=True, timeout=30, check=True)
        confirmation = strict_json(check.stdout)
        _must(confirmation.get("verified") is True and confirmation.get("completion_sha256") == digest
              and confirmation.get("workflow_acceptance") == "supported_arithmetic_pass",
              "independent native reference verify failed")
        paths._inventory(output, DEMO_NAMES)
        _must(all(read_bounded(output/name, MAX_FILE) == raw for name, raw in observed.items()),
              "independent native reference readback differs")
        _hand_oracle(observed)
        return digest, observed


def rehearse(path: Path, expected: str, repo: Path, revision: str, directory: Path) -> dict:
    """Run only after exact parity to the caller's independently trusted local commit."""
    manifest, files = _read(path, expected)
    trusted_files = git_sources(repo, revision)
    _must(manifest["revision"] == _revision(revision) and trusted_files == files,
          "archive source differs from trusted local commit; never execute")
    directory = paths._output_path(directory)
    if directory.exists() or directory.is_symlink():
        raise FileExistsError("fresh rehearsal directory required")
    reference_pin, reference_files = _native_reference(trusted_files)
    payload = {**files, NOTICE: NOTICE_BYTES, MANIFEST: canonical(manifest)+b"\n"}
    directory.mkdir()
    for name, blob in payload.items():
        target = directory/name
        target.parent.mkdir(parents=True, exist_ok=True)
        write_receipt(target, blob)
    _inventory(directory, payload)
    (directory/"artifacts").mkdir()
    outputs = {}
    for leaf in ("demo-a", "demo-b"):
        dest = directory/"artifacts"/leaf
        _demo_run(directory, dest, reference_pin)
        names = DEMO_NAMES
        paths._inventory(dest, names)
        output = {name: read_bounded(dest/name, MAX_FILE) for name in names}
        _must(output == reference_files, "extracted output differs from independent native reference")
        if outputs:
            _must(output == outputs, "extracted repeat differs")
        outputs = output
        payload.update({f"artifacts/{leaf}/{name}": blob for name, blob in output.items()})
    _inventory(directory, payload)
    body = {"schema": "quantai-buyer-evaluation-rehearsal-v1", "archive_sha256": expected,
            "revision": revision, "source_commit_provenance_verified": True,
            "generated_completion_sha256": reference_pin, "repeat_files": len(outputs),
            "repeat_byte_identical": True, "stdlib_isolated_run_and_verify_count": 4,
            "actual_orders": 0, "commercial_release_cleared": False,
            "output_commitments": {name: {"bytes": len(blob), "sha256": sha(blob)} for name, blob in outputs.items()}}
    completion = canonical(body)+b"\n"
    write_receipt(directory/REHEARSAL, completion)
    _inventory(directory, {**payload, REHEARSAL: completion})
    return body | {"rehearsal_sha256": sha(completion)}


def verify_rehearsal(path: Path, expected: str, repo: Path, revision: str,
                     directory: Path, expected_rehearsal: str) -> dict:
    """Recompute trusted Git reference, then verify extracted bytes without executing extracted code."""
    manifest, files = _read(path, expected)
    trusted_files = git_sources(repo, revision)
    _must(manifest["revision"] == _revision(revision) and trusted_files == files,
          "archive source differs from trusted local commit")
    directory = paths._output_path(directory)
    paths._directory(directory)
    receipt = paths._read_pin(directory/REHEARSAL, expected_rehearsal, MAX_FILE)
    reference_pin, reference_files = _native_reference(trusted_files)
    payload = {**files, NOTICE: NOTICE_BYTES, MANIFEST: canonical(manifest)+b"\n", REHEARSAL: receipt}
    outputs = {}
    for leaf in ("demo-a", "demo-b"):
        dest = directory/"artifacts"/leaf
        completion = paths._read_pin(dest/"acceptance-complete.json", reference_pin, MAX_FILE)
        declarations = strict_json(completion)
        commitments = declarations["files"]
        names = set(commitments) | {"acceptance-complete.json"}
        paths._inventory(dest, names)
        output = {"acceptance-complete.json": completion}
        for name, item in commitments.items():
            blob = paths._read_pin(dest/name, item["sha256"], MAX_FILE)
            _must(len(blob) == item["bytes"], "native output length mismatch")
            output[name] = blob
        _must(output == reference_files, "extracted output differs from independent native reference")
        if outputs:
            _must(output == outputs, "extracted repeat differs")
        outputs = output
        payload.update({f"artifacts/{leaf}/{name}": blob for name, blob in output.items()})
    body = {"schema": "quantai-buyer-evaluation-rehearsal-v1", "archive_sha256": expected,
            "revision": revision, "source_commit_provenance_verified": True,
            "generated_completion_sha256": reference_pin, "repeat_files": len(outputs),
            "repeat_byte_identical": True, "stdlib_isolated_run_and_verify_count": 4,
            "actual_orders": 0, "commercial_release_cleared": False,
            "output_commitments": {name: {"bytes": len(blob), "sha256": sha(blob)} for name, blob in outputs.items()}}
    _must(canonical(body)+b"\n" == receipt, "rehearsal completion differs")
    _inventory(directory, payload)
    return body | {"rehearsal_sha256": expected_rehearsal, "verified": True,
                   "verification_scope": "exact tree and receipt parity; historic execution not independently observed"}
