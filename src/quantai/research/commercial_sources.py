"""Conservative commercial-source routing, never a license determination."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

POLICY_SHA256 = "aafd67994331e2ce2934cb2ade27deeb730b2e0bdedadd3bf63debdf4693207e"
# Independently reviewed canonical parsed identity of the same exact raw
# registered policy. A caller-supplied hash of other bytes cannot promote a
# source to synthetic status; direct mutable dictionary callers are rechecked.
POLICY_CONTENT_SHA256 = "4a1f45d7a9ef54b99571821ff221d27184ccf799a8aeed46f19fae981e1563c4"
MAX_POLICY = 65536
CLASSES = {
    "synthetic-fixture", "conditional-review", "research-only", "access-blocked",
    "customer-rights-required", "unverified",
}
SOURCE_ID = re.compile(r"[a-z][a-z0-9-]{0,63}\Z")
PIN = re.compile(r"[0-9a-f]{64}\Z")


def _unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate policy key")
        out[key] = value
    return out


def _canonical_policy(policy):
    return json.dumps(policy, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def _validate_policy(policy):
    # Validate bounded shallow fields before serialization; take a copy so
    # subsequent ordinary caller mutation cannot alter the assessed policy.
    if (type(policy) is not dict or set(policy) != {"schema", "checked_on", "scope", "sources"}
            or policy["schema"] != "quantai-commercial-source-policy-v1"
            or any(type(policy[k]) is not str or not 0 < len(policy[k]) <= 2048 for k in ("schema","checked_on","scope"))
            or type(policy["sources"]) is not list or not 1 <= len(policy["sources"]) <= 64):
        raise ValueError("unexpected source policy schema")
    snapshot = {k:policy[k] for k in ("schema","checked_on","scope")}
    rows = []
    ids = []
    for row in policy["sources"]:
        if (type(row) is not dict or set(row) != {"id", "class", "source", "terms", "reason"}
                or any(type(v) is not str or not 0 < len(v) <= 2048 for v in row.values())
                or not SOURCE_ID.fullmatch(row["id"]) or row["class"] not in CLASSES
                or not all(row[k].startswith("https://") for k in ("source", "terms"))):
            raise ValueError("invalid source policy row")
        clean = dict(row)
        rows.append(clean)
        ids.append(clean["id"])
    if ids != sorted(set(ids)):
        raise ValueError("source IDs must be unique and sorted")
    snapshot["sources"] = rows
    if len(_canonical_policy(snapshot)) > MAX_POLICY:
        raise ValueError("bounded canonical policy required")
    return snapshot


def load_policy(path: Path, expected_sha256: str = POLICY_SHA256) -> dict:
    if (type(expected_sha256) is not str or not PIN.fullmatch(expected_sha256)
            or path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_POLICY):
        raise ValueError("bounded regular policy file and exact SHA-256 required")
    with path.open("rb") as stream:
        raw = stream.read(MAX_POLICY+1)
    if len(raw)>MAX_POLICY or hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("policy digest mismatch")
    policy = json.loads(raw, object_pairs_hook=_unique)
    # Alternate pins describe local inspection only. The assessment boundary
    # below independently requires the exact registered semantic identity.
    return _validate_policy(policy)


def assess_lineage(policy: dict, nodes: dict[str, tuple[str, ...]], target: str) -> dict:
    """Expand declared transitive data lineage using the registered policy only.

    A node that names a registered source must be a leaf. Every derived node
    must declare nonempty parents. No declaration verifies actual provenance.
    """
    verified = _validate_policy(policy)
    if hashlib.sha256(_canonical_policy(verified)).hexdigest() != POLICY_CONTENT_SHA256:
        raise ValueError("registered source policy content identity mismatch")
    if (type(nodes) is not dict or not 1 <= len(nodes) <= 128 or type(target) is not str
            or target not in nodes):
        raise ValueError("bounded explicit target graph required")
    rows = {r["id"]: r for r in verified["sources"]}
    for name, parents in nodes.items():
        if (type(name) is not str or not SOURCE_ID.fullmatch(name) or type(parents) is not tuple
                or len(parents) > 64 or any(type(p) is not str or p not in nodes for p in parents)
                or len(set(parents)) != len(parents) or (name in rows and parents)):
            raise ValueError("invalid or unregistered lineage edge")
    done = {}
    active = set()

    def visit(name):
        if name in active:
            raise ValueError("lineage cycle")
        if name in done:
            return done[name]
        active.add(name)
        parents = nodes[name]
        leaves = {name} if not parents else set().union(*(visit(p) for p in parents))
        active.remove(name)
        done[name] = leaves
        return leaves

    leaves = sorted(visit(target))
    if set(done) != set(nodes):
        raise ValueError("unreferenced declared graph nodes")
    results = []
    for name in leaves:
        row = rows.get(name)
        cls = row["class"] if row else "unknown-source"
        results.append({"source_id": name, "class": cls,
                        "commercial_candidate": cls == "synthetic-fixture",
                        "reason": row["reason"] if row else "No pinned source review; block commercial use."})
    candidate = all(r["commercial_candidate"] for r in results)
    return {"schema": "quantai-commercial-source-assessment-v1", "target": target,
            "declared_sources": results,
            "synthetic_demo_candidate_only": candidate,
            "commercial_release_cleared": False,
            "scope": "Declared lineage routing only; no ownership, actual provenance, legal or investment clearance."}
