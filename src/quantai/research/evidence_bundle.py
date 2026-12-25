"""Deterministic, aggregate-only research evidence bundles from a pinned Git tree.

This packages public documentation and a catalogue of checks, not raw data, models,
financial forecasts, secrets, or proof that the documented studies are scientifically valid.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import subprocess
import zipfile
from pathlib import Path

FIXED_DOCS = {
    "README.md", "DATASETS.md", "requirements.lock", "reports/preregistration.md",
    "reports/paper.md", "reports/public_artifact_receipt.json", "reports/statistical_input_integrity.md",
}
REPORT = re.compile(r"reports/extension_([1-9][0-9]*)_milestones\.md")
MILESTONE = re.compile(r"^\| M(\d+) \| (.+)$")
REVISION = re.compile(r"[0-9a-f]{40}")
FINGERPRINT = re.compile(r"[0-9a-f]{64}")
MANIFEST = "evidence_manifest.json"
MAX_ENTRY = 8 * 1024 * 1024
MAX_TOTAL = 30 * 1024 * 1024


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True).stdout


REGISTERED_GRAPH_SUMMARY = "reports/registered_graph_replay_summary.json"

def allowed_path(name: str) -> bool:
    return name in FIXED_DOCS or name == REGISTERED_GRAPH_SUMMARY or REPORT.fullmatch(name) is not None


def milestone_catalog(files: dict[str, bytes]) -> list[dict]:
    """Require consecutive, nonduplicated milestone IDs across every 40-item register.

    These are documented engineering milestones, not independently verified claims.
    """
    reports = sorted((int(REPORT.fullmatch(p).group(1)), p) for p in files if REPORT.fullmatch(p))
    if not reports or [n for n, _ in reports] != list(range(40, reports[-1][0]+1, 40)):
        raise ValueError("milestone register sequence must be consecutive multiples of 40")
    result = []
    for end, path in reports:
        rows = []
        for line in files[path].decode("utf-8-sig").splitlines():
            match = MILESTONE.match(line)
            if match:
                fields = [v.strip() for v in match.group(2).split("|")]
                if len(fields) < 3 or not fields[0] or not fields[1]:
                    raise ValueError("milestone row lacks deliverable or value")
                status = ("pending" if "**In progress" in line or "**Pending" in line else "documented")
                rows.append({"id": int(match.group(1)), "register": path,
                             "status": status, "deliverable": fields[0], "value": fields[1]})
        if [r["id"] for r in rows] != list(range(end-39, end+1)):
            raise ValueError(f"invalid milestone IDs in {path}")
        result.extend(rows)
    return result


def _load_git_docs(repo: Path, revision: str) -> dict[str, bytes]:
    if not REVISION.fullmatch(revision):
        raise ValueError("require full 40-character Git revision")
    if _git(repo, "rev-parse", f"{revision}^{{commit}}").decode().strip() != revision:
        raise ValueError("not an exact commit revision")
    paths = {}
    entries = _git(repo, "ls-tree", "-r", "-z", revision).split(b"\0")
    for entry in entries:
        if not entry:
            continue
        description, raw_path = entry.split(b"\t", 1)
        path = raw_path.decode("utf-8")
        if not allowed_path(path):
            continue
        mode, kind, sha = description.decode().split(" ")
        if mode not in {"100644", "100755"} or kind != "blob":
            raise ValueError(f"unsafe non-file evidence entry: {path}")
        size = int(_git(repo, "cat-file", "-s", sha))
        if not 0 < size <= MAX_ENTRY:
            raise ValueError(f"invalid evidence entry size: {path}")
        content = _git(repo, "cat-file", "blob", sha)
        if len(content) != size:
            raise ValueError("Git blob length mismatch")
        paths[path] = content
    if not FIXED_DOCS <= set(paths) or sum(map(len, paths.values())) > MAX_TOTAL:
        raise ValueError("required evidence docs missing or bundle exceeds resource bound")
    return paths


def _strict_json(content: bytes):
    def pairs(items):
        result = {}
        for k, v in items:
            if k in result:
                raise ValueError("duplicate JSON property")
            result[k] = v
        return result

    def invalid(value):
        raise ValueError(f"invalid JSON constant: {value}")

    return json.loads(content.decode("utf-8-sig"), object_pairs_hook=pairs, parse_constant=invalid)


def _manifest(revision: str, files: dict[str, bytes]) -> dict:
    catalogue = milestone_catalog(files)
    receipt = _strict_json(files["reports/public_artifact_receipt.json"])
    sha = receipt["snapshot_sha256"]
    if not FINGERPRINT.fullmatch(sha):
        raise ValueError("invalid public receipt fingerprint")
    result = {"schema": "quantai-research-evidence-v1", "revision": revision,
            "scope": "public documentation and engineering evidence catalogue; not verified scientific skill",
            "license_boundary": "No dataset rows, trained model weights, credentials or operational deployment; "
                                "consult DATASETS.md for source-specific commercial-use restrictions.",
            "public_artifact_snapshot_sha256": sha,
            "documented_milestones": sum(r["status"] == "documented" for r in catalogue),
            "pending_milestones": [r["id"] for r in catalogue if r["status"] == "pending"],
            "milestones": catalogue,
            "files": {p: {"bytes": len(c), "sha256": digest(c)} for p, c in sorted(files.items())}}
    if REGISTERED_GRAPH_SUMMARY in files:
        from quantai.research.registered_graph_summary import validate_summary
        validated = validate_summary(_strict_json(files[REGISTERED_GRAPH_SUMMARY]))
        result["registered_graph_summary"] = {"sha256": digest(files[REGISTERED_GRAPH_SUMMARY]),
                                              "content_sha256": validated["content_sha256"],
                                              "registered_pairs": validated["registered_pairs"]}
    return result


def build_bundle(repo: Path, revision: str) -> bytes:
    files = _load_git_docs(repo, revision)
    payload = json.dumps(_manifest(revision, files), indent=2, sort_keys=True, ensure_ascii=False,
                         allow_nan=False).encode("utf-8") + b"\n"
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, content in sorted({**files, MANIFEST: payload}.items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, content)
    return out.getvalue()


def verify_bundle(payload: bytes, *, expected_sha256: str | None = None) -> dict:
    sha = digest(payload)
    if expected_sha256 is not None and (not FINGERPRINT.fullmatch(expected_sha256) or sha != expected_sha256):
        raise ValueError("independently pinned bundle digest mismatch")
    if not 0 < len(payload) <= MAX_TOTAL + MAX_ENTRY:
        raise ValueError("invalid bundle size")
    with zipfile.ZipFile(io.BytesIO(payload), "r") as archive:
        items = archive.infolist()
        names = [i.filename for i in items]
        if (len(names) != len(set(names)) or MANIFEST not in names
                or not all(n == MANIFEST or allowed_path(n) for n in names)):
            raise ValueError("unsafe, duplicate or unexpected bundle entries")
        if (any(i.is_dir() or i.compress_type != zipfile.ZIP_STORED or i.file_size > MAX_ENTRY
                or i.file_size != i.compress_size or (i.external_attr >> 16) != 0o100644 for i in items)
                or sum(i.file_size for i in items) > MAX_TOTAL):
            raise ValueError("invalid bundle entry type or resource limit")
        manifest = _strict_json(archive.read(MANIFEST))
        files = {n: archive.read(n) for n in names if n != MANIFEST}
    if not FIXED_DOCS <= files.keys() or not REVISION.fullmatch(manifest["revision"]):
        raise ValueError("missing required docs or invalid revision")
    if manifest != _manifest(manifest["revision"], files):
        raise ValueError("bundle manifest does not match evidence files")
    return {"verified": True, "revision": manifest["revision"], "sha256": sha,
            "independently_pinned": expected_sha256 is not None,
            "documents": len(files), "documented_milestones": manifest["documented_milestones"],
            "pending_milestones": manifest["pending_milestones"],
            "public_artifact_snapshot_sha256": manifest["public_artifact_snapshot_sha256"],
            "scope": manifest["scope"]} | ({"registered_graph_summary": manifest["registered_graph_summary"]}
                                            if "registered_graph_summary" in manifest else {})
