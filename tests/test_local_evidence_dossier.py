"""Synthetic native-receipt dossier admission, lineage and privacy tests."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.paper.model import canonical
from quantai.paper.replay import load_fixture
from quantai.paper.replay import receipt_bytes as paper_receipt
from quantai.research.commercial_sources import POLICY_SHA256
from quantai.research.external_strategy_validation import receipt_bytes as external_receipt
from quantai.research.local_evidence_dossier import (
    DOSSIER_SCHEMA,
    EXTERNAL_SCHEMA,
    MANIFEST_SCHEMA,
    PAPER_SCHEMA,
    build_dossier,
    dossier_bytes,
    verify_dossier,
    verify_external,
    verify_paper,
    write_dossier,
)

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "reports/commercial_source_policy.json"
PAPER = ROOT / "scripts/fixtures/paper_demo.json"
PAPER_PIN = "fb7d33f640822765698316d6fa080d3ca1e7ea7cefc819e7606229a9455e8e8a"
CSV = b"date,strategy_return,benchmark_return,turnover\n2024-01-02,.02,.01,.5\n".replace(b",.", b",0.") + b"2024-01-03,-0.01,0,1\n"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_manifest(directory, obj):
    p = directory / "manifest.json"
    raw = canonical(obj) + b"\n"
    p.write_bytes(raw)
    return p, sha(raw)


@pytest.fixture
def witness(tmp_path):
    ext = external_receipt(CSV, basis="gross", clock="business_daily")
    paper = paper_receipt(load_fixture(PAPER, PAPER_PIN))
    (tmp_path / "sensitive-strategy.json").write_bytes(ext)
    (tmp_path / "sensitive-simulation.json").write_bytes(paper)
    data = {
        "schema": MANIFEST_SCHEMA,
        "items": [
            {"id": "private-strategy", "kind": "external-strategy-receipt", "schema": EXTERNAL_SCHEMA,
             "file": "sensitive-strategy.json", "sha256": sha(ext)},
            {"id": "private-simulation", "kind": "offline-paper-receipt", "schema": PAPER_SCHEMA,
             "file": "sensitive-simulation.json", "sha256": sha(paper)},
        ],
        "lineage": {
            "private-strategy": ["derived-input"],
            "derived-input": ["binance-vision", "secret-unknown"],
            "binance-vision": [],
            "secret-unknown": [],
            "private-simulation": ["synthetic-fixture"],
            "synthetic-fixture": [],
        },
    }
    return tmp_path, data, ext, paper


def reseal(raw, digest, mutator):
    value = json.loads(raw)
    value.pop(digest)
    mutator(value)
    value[digest] = sha(canonical(value))
    return canonical(value) + b"\n"


def test_native_receipts_and_exact_summary_classification(witness):
    p, obj, ext, paper = witness
    manifest, digest = write_manifest(p, obj)
    evidence = build_dossier(manifest, digest, POLICY)
    assert evidence["schema"] == DOSSIER_SCHEMA
    assert evidence["counts"] == {
        "items": 2, "descriptive_receipts": 1, "declared_fixture_receipts": 1, "sources_recomputed": 0,
    }
    assert evidence["source_policy_sha256"] == POLICY_SHA256
    assert evidence["declared_unique_source_classes"] == {
        "research-only": 1, "unknown-source": 1, "synthetic-fixture": 1,
    }
    assert not evidence["declared_synthetic_lineage_only"]
    assert not any(evidence["authorization"].values())
    assert verify_external(ext)["observations_reported"] == 2
    assert verify_paper(paper)["observations_reported"] == 18
    assert evidence["items"][0]["declared_synthetic_lineage_only"] is True
    assert evidence["items"][1]["declared_synthetic_lineage_only"] is False
    compact = canonical(evidence)
    for forbidden in (b"sensitive-strategy", b"private-simulation", b"secret-unknown", b"2024-01-02",
                      b"total_return", b"2026-01-01T09:", b"ending_cash_cents", b"trajectory"):
        assert forbidden not in compact


def test_deterministic_no_overwrite_and_recomposition(witness):
    p, obj, _, _ = witness
    manifest, digest = write_manifest(p, obj)
    raw = dossier_bytes(manifest, digest, POLICY)
    target = p / "dossier.json"
    assert write_dossier(target, manifest, digest, POLICY) == raw == target.read_bytes()
    assert dossier_bytes(manifest, digest, POLICY) == raw
    assert verify_dossier(target, sha(raw), manifest, digest, POLICY)["verified"]
    with pytest.raises(FileExistsError):
        write_dossier(target, manifest, digest, POLICY)
    with pytest.raises(ValueError, match="sibling"):
        write_dossier(p.parent / "other-dossier.json", manifest, digest, POLICY)
    with pytest.raises(ValueError, match="pin"):
        verify_dossier(target, "0" * 64, manifest, digest, POLICY)
    forged = reseal(raw, "dossier_content_sha256", lambda v: v["authorization"].update({"actual_orders": True}))
    target.write_bytes(forged)
    with pytest.raises(ValueError, match="recomposition"):
        verify_dossier(target, sha(forged), manifest, digest, POLICY)


def test_file_and_manifest_tamper(witness):
    p, obj, ext, _ = witness
    manifest, digest = write_manifest(p, obj)
    with pytest.raises(ValueError, match="pin"):
        build_dossier(manifest, "0" * 64, POLICY)
    path = p / "sensitive-strategy.json"
    path.write_bytes(ext + b" ")
    with pytest.raises(ValueError, match="pin"):
        build_dossier(manifest, digest, POLICY)
    with pytest.raises(ValueError, match="pin"):
        build_dossier(manifest, digest, manifest)


@pytest.mark.parametrize("name", [
    "../raw.json", "raw/data.json", "C:\\raw.json", "evil.json:stream",
    "NUL.json", "COM1.json", "raw.csv", "bad.json ", "a..json",
])
def test_reject_unsafe_paths(witness, name):
    p, obj, _, _ = witness
    obj["items"][0]["file"] = name
    manifest, digest = write_manifest(p, obj)
    with pytest.raises(ValueError, match="basename"):
        build_dossier(manifest, digest, POLICY)


def test_duplicate_identity_file_sha_and_item_limit(witness):
    p, obj, _, _ = witness
    second = obj["items"][1].copy()
    for key in ("id", "file", "sha256"):
        row = {**second, key: obj["items"][0][key]}
        if key == "file":
            row[key] = row[key].upper().replace(".JSON", ".json")
        obj["items"][1] = row
        manifest, digest = write_manifest(p, obj)
        with pytest.raises(ValueError, match="duplicate"):
            build_dossier(manifest, digest, POLICY)
    obj["items"] = [second] * 6
    manifest, digest = write_manifest(p, obj)
    with pytest.raises(ValueError, match="bounded"):
        build_dossier(manifest, digest, POLICY)


def test_lineage_transitive_cycle_unreachable_and_known_leaf(witness):
    p, obj, _, _ = witness
    for delta, message in [
        ({"derived-input": ["private-strategy"]}, "cycle"),
        ({"orphan-node": []}, "unreferenced"),
        ({"synthetic-fixture": ["binance-vision"]}, "edge"),
        ({"private-strategy": []}, "nonempty"),
        ({"derived-input": ["missing"]}, "edge"),
    ]:
        orig = obj["lineage"]
        obj["lineage"] = {**orig, **delta}
        manifest, digest = write_manifest(p, obj)
        with pytest.raises(ValueError, match=message):
            build_dossier(manifest, digest, POLICY)
        obj["lineage"] = orig


def test_declared_synthetic_only_does_not_clear_any_claims(witness):
    p, obj, _, _ = witness
    obj["lineage"] = {
        "private-strategy": ["synthetic-fixture"], "private-simulation": ["synthetic-fixture"], "synthetic-fixture": [],
    }
    manifest, digest = write_manifest(p, obj)
    result = build_dossier(manifest, digest, POLICY)
    assert result["declared_synthetic_lineage_only"] is True
    assert result["declared_unique_source_classes"] == {"synthetic-fixture": 1}
    assert result["unknown"]
    assert not any(result["authorization"].values())


@pytest.mark.parametrize("mutator", [
    lambda v: v.update(scope="commercial_clearance"),
    lambda v: v["coverage"].update(unobserved_nominal_slots=100),
    lambda v: v["strategy"].update(max_drawdown=1.5),
    lambda v: v["cost_sensitivity"]["scenarios"][0]["strategy"].update(total_return=0.5),
    lambda v: v["provenance"].update(independent_validation="proven"),
    lambda v: v.update(raw_rows=["x"]),
])
def test_resealed_external_negative_contracts(witness, mutator):
    _, _, ext, _ = witness
    with pytest.raises(ValueError):
        verify_external(reseal(ext, "content_sha256", mutator))


@pytest.mark.parametrize("mutator", [
    lambda v: v.update(mode="live"),
    lambda v: v["summary"].update(requested_lots=10000),
    lambda v: v["summary"].update(ending_cash_cents=10000),
    lambda v: v["trajectory"][-1].update(cash_cents=99),
    lambda v: v["summary"].update(all_held_marks_fresh=False),
    lambda v: v.update(events=[{"raw": "x"}]),
])
def test_resealed_paper_negative_contracts(witness, mutator):
    _, _, _, paper = witness
    with pytest.raises(ValueError):
        verify_paper(reseal(paper, "receipt_sha256", mutator))


def test_frame_canonical_tamper_and_browser_envelope(witness):
    _, _, ext, _ = witness
    with pytest.raises(ValueError, match="digest"):
        verify_external(ext.replace(b'"descriptive_only"', b'"descriptive_xxx"'))
    with pytest.raises(ValueError, match="noncanonical"):
        verify_external(ext.replace(b"{", b"{ ", 1))
    with pytest.raises(ValueError, match="fields"):
        verify_external(b'{"schema":"quantai-browser-external-receipt","raw_rows":[]}\n')
    with pytest.raises(ValueError, match="duplicate"):
        verify_external(b'{"a":1,"a":2}')


def test_cli_exact_opt_in_and_no_path_leak(witness):
    p, obj, _, _ = witness
    manifest, digest = write_manifest(p, obj)
    target = p / "cli-dossier.json"
    base = [sys.executable, "-I", "-B", str(ROOT / "scripts/build_local_evidence_dossier.py")]
    flags = ["--manifest", str(manifest), "--expected-manifest-sha256", digest, "--policy", str(POLICY)]
    res = subprocess.run(base + ["create", *flags, "--out", str(target)], capture_output=True, check=True)
    info = json.loads(res.stdout)
    assert info["dossier_sha256"] == sha(target.read_bytes())
    verification = subprocess.run(
        base + ["verify", *flags, "--receipt", str(target), "--expected-receipt-sha256", info["dossier_sha256"]],
        capture_output=True, check=True,
    )
    assert json.loads(verification.stdout)["verified"]
    duplicate = subprocess.run(base + ["create", *flags, "--out", str(target)], capture_output=True, check=False)
    assert duplicate.returncode == 2
    assert duplicate.stderr.strip() == b'{"error":"local_dossier_rejected"}'
    assert str(p).encode() not in duplicate.stderr
