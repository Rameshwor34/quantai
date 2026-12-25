"""Admit only explicitly scoped skips in a complete test-selection receipt."""
from __future__ import annotations

import hashlib
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

from quantai.research.evidence_bundle import FINGERPRINT, _strict_json
from quantai.research.test_selection import digest, identity_summary
from quantai.research.test_validation_receipt import MAX_XML, verify_receipt

PLATFORMS = {"linux", "win32", "darwin"}
NODE_REASON = "Node/TypeScript dependency not installed"
POLICY = {
    ("tests.test_btcx_data", "test_synthetic_graph_schema_and_counts"): (
        "synthetic BTC-X data not built (run scripts/build_demo_data.py)",
        "optional-generated-graph", PLATFORMS),
    ("tests.test_extension_web_v3", "test_typescript_python_forecast_parity"): (
        NODE_REASON, "optional-node-parity", PLATFORMS),
    ("tests.test_extension_web_v4", "test_browser_operating_cost_and_lagged_backend_parity"): (
        NODE_REASON, "optional-node-parity", PLATFORMS),
    ("tests.test_extension_web_v5", "test_browser_execution_matches_python_ledger"): (
        NODE_REASON, "optional-node-parity", PLATFORMS),
    ("tests.test_extension_store_content", "test_links_rejected_and_optional_absence"): (
        "local environment does not permit symlinks", "windows-symlink-privilege", {"win32"}),
    ("tests.test_extension_result_archive", "test_symlink_entry_refused"): (
        "local symlink creation privilege unavailable", "windows-symlink-privilege", {"win32"}),
}


def _sha(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def _pinned_bytes(path, expected, limit):
    p = Path(path)
    if not isinstance(expected, str) or not FINGERPRINT.fullmatch(expected):
        raise ValueError("require independently pinned lowercase SHA-256")
    if not p.is_file() or p.is_symlink() or not 0 < p.stat().st_size <= limit:
        raise ValueError("invalid pinned skip-policy input")
    blob = p.read_bytes()
    if not 0 < len(blob) <= limit or _sha(blob) != expected:
        raise ValueError("pinned skip-policy input differs")
    return blob


def _checked_xml(blob, profile, platform):
    if b"<!DOCTYPE" in blob.upper() or b"<!ENTITY" in blob.upper():
        raise ValueError("unsafe JUnit XML")
    root = ET.fromstring(blob)
    cases = list(root.iter("testcase"))
    identities = [(c.attrib.get("classname", ""), c.attrib.get("name", "")) for c in cases]
    summary = identity_summary(identities)
    counts = Counter()
    skipped = []
    for case, identity in zip(cases, identities, strict=True):
        nodes = case.findall("skipped")
        if not nodes:
            continue
        if len(nodes) != 1 or profile != "unit":
            raise ValueError("ambiguous or mandatory leakage skip")
        approved = POLICY.get(identity)
        if (approved is None or nodes[0].attrib.get("type") != "pytest.skip"
                or nodes[0].attrib.get("message") != approved[0] or platform not in approved[2]):
            raise ValueError("unapproved test skip identity, reason, type or platform")
        counts[approved[1]] += 1
        skipped.append(identity)
    return summary, dict(sorted(counts.items())), skipped


def admit_skips(validation, selection, unit_xml, leakage_xml, *, platform,
                expected_validation_sha256, expected_selection_sha256):
    """Recheck exact XML digests/identities against both pinned aggregate receipts.

    Admits only named optional tests/reasons on an explicit platform. The supplied
    platform is a runner assertion, not independently attested OS provenance.
    A skip is never a pass; optional Node coverage belongs in a separate job.
    """
    if platform not in PLATFORMS:
        raise ValueError("unsupported declared runner platform")
    raw_validation = _pinned_bytes(validation, expected_validation_sha256, 1024 * 1024)
    val = _strict_json(raw_validation)
    verified = verify_receipt(Path(validation), expected_sha256=expected_validation_sha256,
                              unit=Path(unit_xml), leakage=Path(leakage_xml))
    if verified["declared_profile"] != "full-ci":
        raise ValueError("skip admission requires full-ci profile")
    sel = _strict_json(_pinned_bytes(selection, expected_selection_sha256, 16_384))
    claim = sel.pop("content_sha256", None)
    keys = {"schema", "revision", "validation_receipt_sha256", "profiles", "total_reported",
            "passed", "skipped", "selection_matches_junit", "scope"}
    if (set(sel) != keys or digest(sel) != claim or sel["schema"] != "quantai-selection-reconciliation-v1"
            or sel["revision"] != verified["revision"]
            or sel["validation_receipt_sha256"] != expected_validation_sha256
            or sel["selection_matches_junit"] is not True
            or any(type(sel[k]) is not int for k in ("total_reported", "passed", "skipped"))
            or (sel["total_reported"], sel["passed"], sel["skipped"])
            != (verified["tests"], verified["passed"], verified["skipped"])
            or set(sel["profiles"]) != {"unit", "leakage"}):
        raise ValueError("selection reconciliation identity differs")
    categories = Counter()
    skipped = []
    for profile, xml in (("unit", unit_xml), ("leakage", leakage_xml)):
        row = val["suites"][profile]
        blob = _pinned_bytes(xml, row["junit_sha256"], MAX_XML)
        summary, found, ids = _checked_xml(blob, profile, platform)
        reconciled = sel["profiles"][profile]
        if (set(reconciled) != {"count", "identity_sha256", "selection_file_sha256"}
                or type(reconciled["count"]) is not int
                or not isinstance(reconciled["selection_file_sha256"], str)
                or not FINGERPRINT.fullmatch(reconciled["selection_file_sha256"])
                or any(reconciled[k] != summary[k] for k in summary)
                or summary["count"] != row["tests"] or len(ids) != row["skipped"]):
            raise ValueError("skip audit differs from reconciled selection")
        categories.update(found)
        skipped.extend(ids)
    if len(skipped) != verified["skipped"]:
        raise ValueError("skip total mismatch")
    body = {
        "schema": "quantai-test-skip-policy-v1", "revision": verified["revision"],
        "declared_platform": platform, "validation_receipt_sha256": expected_validation_sha256,
        "selection_reconciliation_sha256": expected_selection_sha256,
        "total_reported": verified["tests"], "passed": verified["passed"],
        "admitted_skips": len(skipped), "skip_category_counts": dict(sorted(categories.items())),
        "skip_identity_sha256": digest(sorted(skipped)), "mandatory_leakage_skips": 0,
        "policy_sha256": digest(sorted((list(k), v[0], v[1], sorted(v[2])) for k, v in POLICY.items())),
        "scope": "exact allowlisted skip reports, not proof of execution, OS or missing prerequisites",
        "admitted": True,
    }
    return body | {"content_sha256": digest(body)}
