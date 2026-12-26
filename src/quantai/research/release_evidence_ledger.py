"""Append one exact, previously reported release-test evidence entry; no release authority."""
from __future__ import annotations

import re
from pathlib import Path

from quantai.paper.journal import _checked_local_path
from quantai.paper.model import canonical
from quantai.research import release_test_handoff as h
from quantai.research.evidence_bundle import REVISION
from quantai.research.private_validation_project import _directory
from quantai.research.release_preflight import _git
from quantai.research.validation_change_control import bounded_json, digest, fields, pin, pinned_read, require

RECIPE = "quantai-release-evidence-ledger-input-v1"
SCHEMA = "quantai-release-evidence-ledger-v1"
MAX_RECIPE = 65536
MAX_REPORT = 131072
MAX_ENTRIES = 8
MAX_GAP = 64
COMPONENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\Z")
DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])(?:\..*)?\Z", re.I)
ENTRY = {"revision", "archive", "archive_sha256", "inventory_sha256", "evidence_dir",
         "evidence_pins", "platform", "handoff", "handoff_sha256"}
ASSERTIONS = {"current_tests_established": False, "release_authorized": False,
              "test_execution_authenticated": False, "runner_attested": False,
              "independent_test_runs_proven": False, "full_hosted_workflow_passed": False,
              "commercial_clearance": False, "trade_authorized": False,
              "globally_append_only_log_proven": False}


def _safe_directory(path):
    path = Path(path).absolute()
    require(not str(path).startswith(("\\\\", "//")) and ".." not in path.parts,
            "explicit local directory required")
    for part in (path, *path.parents):
        _directory(part)
    return path


def _local(base, name, *, directory=False):
    require(type(name) is str and 0 < len(name) <= 500, "bounded relative path required")
    parts = name.split("/")
    require(all(COMPONENT.fullmatch(p) and not DEVICE.fullmatch(p) and not p.endswith(".")
                for p in parts), "unsafe relative path")
    path = base.joinpath(*parts)
    if directory:
        return _safe_directory(path)
    return _checked_local_path(path, exists=True)


def _recipe(base, path, expected):
    raw = pinned_read(path, expected, MAX_RECIPE)
    doc = fields(bounded_json(raw), {"schema", "entries"})
    require(doc["schema"] == RECIPE and type(doc["entries"]) is list
            and 1 <= len(doc["entries"]) <= MAX_ENTRIES, "invalid bounded ledger recipe")
    entries = []
    for record in doc["entries"]:
        row = fields(record, ENTRY)
        revision = row["revision"]
        require(type(revision) is str and REVISION.fullmatch(revision), "exact full Git revision required")
        for name in ("archive_sha256", "inventory_sha256", "handoff_sha256"):
            pin(row[name])
        fields(row["evidence_pins"], set(h.ROLES))
        for value in row["evidence_pins"].values():
            pin(value)
        require(type(row["platform"]) is str and row["platform"] in h.skips.PLATFORMS,
                "explicit runner platform required")
        entries.append({**row, "archive": _local(base, row["archive"]),
                        "evidence_dir": _local(base, row["evidence_dir"], directory=True),
                        "handoff": _local(base, row["handoff"])})
    for key in ("revision", "archive_sha256", "inventory_sha256", "handoff_sha256"):
        require(len({r[key] for r in entries}) == len(entries), "duplicate source or handoff identity")
    require(len({digest(canonical(r["evidence_pins"])) for r in entries}) == len(entries),
            "duplicate complete evidence pin set")
    return entries


def _ancestry(repo, previous, revision):
    # Bound before requesting detailed lineage. No merge, fork or reverse
    # ordering may be silently admitted to a linear historical ledger.
    count = int(_git(repo, "rev-list", "--count", f"{previous}..{revision}"))
    require(0 < count <= MAX_GAP, "bounded forward linear ancestry required")
    lines = _git(repo, "rev-list", "--parents", "--reverse",
                 f"{previous}..{revision}").decode("ascii").splitlines()
    require(len(lines) == count, "ancestry count changed")
    prior = previous
    commits = []
    for line in lines:
        values = line.split()
        require(len(values) == 2 and values[1] == prior and REVISION.fullmatch(values[0]),
                "nonlinear divergent or reverse source ancestry")
        prior = values[0]
        commits.append(prior)
    require(prior == revision, "ancestry end mismatch")
    return {"previous_revision": previous, "commit_count": count,
            "ordered_revisions_sha256": digest(canonical(commits))}


def _entry(repo, row, previous):
    rev = row["revision"]
    relation = _ancestry(repo, previous["tested_revision"], rev) if previous else None
    args = (repo, rev, row["archive"], row["archive_sha256"], row["inventory_sha256"],
            row["evidence_dir"], row["evidence_pins"], row["platform"], row["handoff"], row["handoff_sha256"])
    status = h.verify(*args)
    require(status["verified"] is True and status["release_authorized"] is False, "handoff not verified")
    doc = bounded_json(pinned_read(row["handoff"], row["handoff_sha256"], h.MAX_REPORT))
    require(doc["tested_revision"] == rev and doc["schema"] == h.SCHEMA
            and doc["archive_sha256"] == row["archive_sha256"]
            and doc["source_inventory_sha256"] == row["inventory_sha256"]
            and doc["independent_evidence_role_pins"] == row["evidence_pins"]
            and doc["declared_runner_platform"] == row["platform"]
            and doc["full_release_validation_required"] is True,
            "handoff scope differs")
    result = {"ordinal": previous["ordinal"] + 1 if previous else 1,
              "previous_entry_sha256": previous["entry_sha256"] if previous else None,
              "tested_revision": rev, "handoff_sha256": row["handoff_sha256"],
              "source_inventory_sha256": row["inventory_sha256"], "archive_sha256": row["archive_sha256"],
              "source_file_count": doc["source_file_count"], "source_total_bytes": doc["source_total_bytes"],
              "declared_platform": row["platform"], "declared_profile": doc["declared_test_profile"],
              "reported_suites": doc["reported_suites"], "admitted_skips_not_passes": doc["admitted_skips_not_passes"],
              "evidence_role_pins": row["evidence_pins"], "linear_ancestry_from_prior": relation}
    return {**result, "entry_sha256": digest(canonical(result))}


def _seal(entries):
    result = {"schema": SCHEMA, "scope": "exact_prior_source_test_handoff_history_only",
              "status": "historical_handoffs_recomputed_full_release_validation_required",
              "entry_count": len(entries), "entries": entries,
              "terminal_entry_sha256": entries[-1]["entry_sha256"], "full_release_validation_required": True,
              "assertions": ASSERTIONS,
              "limitations": ["No pooled test count or independent repeated execution claim.",
                              "Only exact prior source and reported evidence; no current HEAD or release claim.",
                              "Append-only is relative to the externally pinned predecessor, not global history or signer proof."]}
    raw = canonical({**result, "content_sha256": digest(canonical(result))}) + b"\n"
    require(len(raw) <= MAX_REPORT, "ledger receipt bound")
    return raw


def _recompute(repo, base, recipe, recipe_sha):
    base = _safe_directory(base)
    rows = _recipe(base, recipe, recipe_sha)
    entries = []
    for row in rows:
        entries.append(_entry(repo, row, entries[-1] if entries else None))
    # Re-read the exact recipe to guard ordinary edits across multi-step review.
    pinned_read(recipe, recipe_sha, MAX_RECIPE)
    return entries


def build(repo, base, recipe, recipe_sha, *, predecessor=None, predecessor_pin=None):
    """Genesis exactly one entry; append exactly one to independently pinned prefix."""
    require((predecessor is None) == (predecessor_pin is None), "complete predecessor pin required")
    entries = _recompute(repo, base, recipe, recipe_sha)
    if predecessor is None:
        require(len(entries) == 1, "genesis must contain exactly one entry")
    else:
        require(len(entries) >= 2, "append requires at least two entries")
        prior = pinned_read(predecessor, predecessor_pin, MAX_REPORT)
        require(prior == _seal(entries[:-1]), "predecessor exact history differs; append exactly one")
    return _seal(entries)


def verify(repo, base, recipe, recipe_sha, receipt, receipt_pin, *, predecessor=None, predecessor_pin=None):
    actual = pinned_read(receipt, receipt_pin, MAX_REPORT)
    require(actual == build(repo, base, recipe, recipe_sha, predecessor=predecessor,
                            predecessor_pin=predecessor_pin), "ledger replay differs")
    return {"verified": True, "ledger_sha256": digest(actual), "current_tests_established": False,
            "release_authorized": False}


persist = h.persist
