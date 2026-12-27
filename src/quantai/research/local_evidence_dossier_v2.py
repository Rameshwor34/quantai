"""Four-kind local evidence dossier v2; v1 is untouched and version-specific."""
from __future__ import annotations

from pathlib import Path

from quantai.multicurrency.replay import MAX_RECEIPT_BYTES as VAL_MAX_RECEIPT
from quantai.paper.journal import _checked_local_path, read_bounded
from quantai.paper.model import canonical
from quantai.research.commercial_sources import POLICY_SHA256, assess_lineage, load_policy
from quantai.research.dossier_v2_receipt_checks import (
    FORECAST_SCHEMA,
    VALUATION_SCHEMA,
    verify_forecast,
    verify_valuation,
)
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.local_evidence_dossier import (
    EXTERNAL_SCHEMA,
    MAX_DOSSIER_BYTES,
    MAX_ITEMS,
    MAX_MANIFEST_BYTES,
    MAX_RECEIPT_BYTES,
    PAPER_SCHEMA,
    ROOT_NODE,
    UNKNOWN_DOSSIER,
    _checked_json,
    _class_counts,
    _fields,
    _hash,
    _id,
    _name,
    _reachable,
    _read_pin,
    _sha,
    verify_external,
    verify_paper,
)

MANIFEST_SCHEMA = "quantai-local-evidence-manifest-v2"
DOSSIER_SCHEMA = "quantai-local-evidence-dossier-v2"
KINDS = {
    "external-strategy-receipt": (EXTERNAL_SCHEMA, 64 * 1024),
    "offline-paper-receipt": (PAPER_SCHEMA, MAX_RECEIPT_BYTES),
    "external-forecast-receipt": (FORECAST_SCHEMA, 128 * 1024),
    "offline-valuation-receipt": (VALUATION_SCHEMA, VAL_MAX_RECEIPT),
}
SOURCE_PINS = {
    "research/local_evidence_dossier.py": "cd9d3746203a3fe0f950ba05cc17ef228e1058869e4f47cbab3fc3f6a51d9d42",
    "research/external_strategy_validation.py": "b3442eff4c52592a837aa3db20a6b942b08a25ec22f17e7a41284efba4308418",
    # Explicit portability review: fixed high-precision log loss over the
    # exact clipped binary64 input. Historical producer pin remains in the
    # prior revision; this pin admits only the reviewed corrected bytes.
    "research/external_forecast_validation.py": "c47b70f160281659b006078225f3bb3de676a0d0c3f1497b34e149320815662b",
    # Explicit policy-identity review: direct lineage assessment now rechecks
    # the exact registered parsed policy, not a mutable caller declaration.
    # Historical v2 receipts retain their historical source commitments.
    "research/commercial_sources.py": "1c82b29a64f14790c47034aeaca644b6ac37a0329dc6c0f5b50ac48b74480900",
    "paper/replay.py": "a9444e005b96bd4061f7f97840d48476cd8ebf81c75353303eb20e69aa69fe3a",
    "multicurrency/replay.py": "e99c52bd53486590bae385ea4c9d7630cb93a474f1fd770c9351dfdc78cac2a3",
    "multicurrency/model.py": "d495aae94492928d1356e03bdc365abf9e0d26b412f3438bf2d29a49e8daa923",
    "multicurrency/fx.py": "0cc90610f052e81b6742eaa49236074b86de300b7ced81d35b617f61629faaaf",
    "multicurrency/valuation.py": "5a6eeda1667ffed7d1630fc39ffe3418eada364f3d8fc7100bbb5df3022ab210",
    "multicurrency/scenario.py": "ee59d846086ddb6032b91cd72775a2b090c1fedabb348d9b6b0bdcf6e5e4a5ff",
}
LIMITATIONS = (
    "Each input is a native aggregate receipt only. No raw inputs, original clocks, or source receipt computations are authenticated.",
    "Descriptive return support, binary forecast support, paper events and valuation snapshots are different units; never pooled or ranked across kinds.",
    "Forecast arithmetic and valuation summary reconciliation are not prospective skill, fill quality, executable price, model-risk, or valuation certification.",
    "Lineage is entirely declared; source classes and hashes are not ownership, licensing, security, regulatory or investment approval.",
    "Source producer pins cover selected reviewed source files with CRLF-to-LF normalization, not a complete environment or independent execution proof.",
)


def _source_pins() -> dict:
    root = Path(__file__).absolute().parents[1]
    for rel, expected in SOURCE_PINS.items():
        data = read_bounded(root / rel, 128 * 1024).replace(b"\r\n", b"\n")
        if _sha(data) != expected:
            raise ValueError("reviewed producer source contract changed; v2 requires explicit review")
    return dict(SOURCE_PINS)


def _manifest_v2(raw: bytes) -> tuple[list[dict], dict[str, tuple[str, ...]]]:
    m = _fields(_checked_json(raw), {"schema", "items", "lineage"})
    if m["schema"] != MANIFEST_SCHEMA or type(m["items"]) is not list or not 1 <= len(m["items"]) <= MAX_ITEMS:
        raise ValueError("invalid bounded v2 manifest")
    if type(m["lineage"]) is not dict or not 1 <= len(m["lineage"]) <= 127:
        raise ValueError("invalid bounded declared lineage")
    ids, names, pins = set(), set(), set()
    for item in m["items"]:
        row = _fields(item, {"id", "kind", "schema", "file", "sha256"})
        target, file, sha = _id(row["id"]), _name(row["file"]), _hash(row["sha256"])
        if type(row["kind"]) is not str or row["kind"] not in KINDS or KINDS[row["kind"]][0] != row["schema"]:
            raise ValueError("unrecognized native v2 evidence kind/schema")
        if target in ids or file.casefold() in names or sha in pins:
            raise ValueError("duplicate item, file or source digest")
        ids.add(target)
        names.add(file.casefold())
        pins.add(sha)
    nodes = {}
    for key, value in m["lineage"].items():
        name = _id(key)
        if type(value) is not list or len(value) > 64:
            raise ValueError("lineage children must be bounded arrays")
        nodes[name] = tuple(_id(v) for v in value)
    if any(item not in nodes or not nodes[item] for item in ids):
        raise ValueError("each receipt must declare nonempty lineage")
    return sorted(m["items"], key=lambda item: item["id"]), {**nodes, ROOT_NODE: tuple(sorted(ids))}


def _facts(kind: str, raw: bytes) -> dict:
    if kind == "external-forecast-receipt":
        return verify_forecast(raw)
    if kind == "offline-valuation-receipt":
        return verify_valuation(raw)
    if kind == "external-strategy-receipt":
        r, unit = verify_external(raw), "paired_return_observations"
    elif kind == "offline-paper-receipt":
        r, unit = verify_paper(raw), "paper_events"
    else:
        raise ValueError("unsupported v2 receipt kind")
    return {**r, "reported_unit": unit, "reported_units": r["observations_reported"]}


def build_dossier_v2(manifest: Path, pin: str, policy_path: Path) -> dict:
    manifest = _checked_local_path(manifest, exists=True)
    _name(manifest.name)
    raw = _read_pin(manifest, pin, MAX_MANIFEST_BYTES)
    items, nodes = _manifest_v2(raw)
    source_pins = _source_pins()
    policy_path = _checked_local_path(policy_path, exists=True)
    _read_pin(policy_path, POLICY_SHA256, 65536)
    policy = load_policy(policy_path, POLICY_SHA256)
    combined = assess_lineage(policy, nodes, ROOT_NODE)
    reports = []
    for ordinal, item in enumerate(items, 1):
        if item["file"].casefold() == manifest.name.casefold():
            raise ValueError("manifest cannot be evidence")
        evidence = _read_pin(manifest.parent / item["file"], item["sha256"], KINDS[item["kind"]][1])
        facts = _facts(item["kind"], evidence)
        facts.pop("observations_reported", None)
        gate = assess_lineage(policy, _reachable(nodes, item["id"]), item["id"])
        reports.append({
            "ordinal": ordinal, "receipt_schema": item["schema"], "receipt_file_sha256": item["sha256"],
            "receipt_bytes": len(evidence), **facts, "declared_source_classes": _class_counts(gate),
            "declared_synthetic_lineage_only": gate["synthetic_demo_candidate_only"],
            "commercial_release_cleared": False,
        })
    body = {
        "schema": DOSSIER_SCHEMA,
        "scope": "Aggregate native receipt identity, bounded summary identities and declared lineage; no source replay.",
        "manifest_sha256": pin,
        "source_policy_sha256": POLICY_SHA256,
        "reviewed_producer_source_pins": source_pins,
        "source_pin_semantics": "SHA-256 after CRLF-to-LF normalization; selected source files only",
        "items": reports,
        "counts": {
            "items": len(reports),
            "descriptive_return_receipts": sum(r["receipt_schema"] == EXTERNAL_SCHEMA for r in reports),
            "descriptive_forecast_receipts": sum(r["receipt_schema"] == FORECAST_SCHEMA for r in reports),
            "declared_paper_receipts": sum(r["receipt_schema"] == PAPER_SCHEMA for r in reports),
            "declared_valuation_receipts": sum(r["receipt_schema"] == VALUATION_SCHEMA for r in reports),
            "sources_recomputed": 0,
        },
        "declared_unique_source_classes": _class_counts(combined),
        "declared_synthetic_lineage_only": combined["synthetic_demo_candidate_only"],
        "unknown": [*UNKNOWN_DOSSIER, "market_mark_and_fx_quote_authenticity", "forecast_target_definition_and_label_accuracy"],
        "limitations": list(LIMITATIONS),
        "authorization": {
            "commercial_release": False, "model_performance": False, "security_clearance": False,
            "actual_orders": False, "data_redistribution": False, "valuation": False,
        },
    }
    return {**body, "dossier_content_sha256": _sha(canonical(body))}


def dossier_v2_bytes(manifest: Path, pin: str, policy: Path) -> bytes:
    raw = canonical(build_dossier_v2(manifest, pin, policy)) + b"\n"
    if len(raw) > MAX_DOSSIER_BYTES:
        raise ValueError("dossier v2 exceeds byte bound")
    return raw


def write_dossier_v2(path: Path, manifest: Path, pin: str, policy: Path) -> bytes:
    path = _checked_local_path(path, exists=False)
    _name(path.name)
    if path.parent != manifest.absolute().parent:
        raise ValueError("output must be a fresh sibling in local evidence directory")
    blob = dossier_v2_bytes(manifest, pin, policy)
    write_receipt(path, blob)
    return blob


def verify_dossier_v2(receipt: Path, receipt_pin: str, manifest: Path, pin: str, policy: Path) -> dict:
    raw = _read_pin(receipt, receipt_pin, MAX_DOSSIER_BYTES)
    if raw != dossier_v2_bytes(manifest, pin, policy):
        raise ValueError("dossier v2 differs from recomposition")
    return {"verified": True, "dossier_sha256": receipt_pin,
            "scope": "exact local v2 dossier recomposition only", "commercial_release_cleared": False}
