"""Pinned Git release checks and fail-closed handling of raw/changed artifacts."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.research.evidence_bundle import FIXED_DOCS
from quantai.research.release_preflight import REQUIRED_CLI, inspect_tree, release_preflight


def commit(repo):
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                    "commit", "-qm", "fixture"], cwd=repo, check=True)
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()


def put(root, name, content):
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(content)


@pytest.fixture
def tree(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    for p in FIXED_DOCS:
        put(tmp_path, p, b"public documentation")
    for p in REQUIRED_CLI:
        put(tmp_path, p, b"import argparse\nargparse.ArgumentParser().parse_args()\n")
    payload = b'{"synthetic":true}'
    put(tmp_path, "apps/web/public/data/index.json", payload)
    entries = {"index.json": {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}}
    digest = hashlib.sha256(json.dumps(entries, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    put(tmp_path, "reports/public_artifact_receipt.json", json.dumps({
        "snapshot_sha256": digest, "files": entries, "file_count": 1}).encode())
    put(tmp_path, "reports/extension_40_milestones.md",
        b"\n".join(f"| M{i:02} | deliverable | value |".encode() for i in range(1, 41)))
    return tmp_path, commit(tmp_path)


def test_preflight_reads_git_bytes_not_dirty_tree(tree):
    repo, revision = tree
    put(repo, "apps/web/public/data/index.json", b"modified checkout")
    result = release_preflight(repo, revision)
    assert result["public_artifacts"]["file_count"] == 1
    assert result["documented_milestones"] == 40
    assert not result["license_file_present"]
    assert result["release_warnings"]
    with pytest.raises(ValueError, match="clean matching"):
        release_preflight(repo, revision, smoke=True)


@pytest.mark.parametrize("path", ["data/raw/prices.json", "artifacts/result.json", ".env", "src/model.pkl"])
def test_forbidden_tracked_files(tree, path):
    repo, _ = tree
    put(repo, path, b"test only")
    with pytest.raises(ValueError, match="unexpected raw"):
        inspect_tree(repo, commit(repo))


def test_committed_public_byte_mismatch(tree):
    repo, _ = tree
    put(repo, "apps/web/public/data/index.json", b"modified")
    with pytest.raises(ValueError, match="public artifact bytes"):
        release_preflight(repo, commit(repo))


def test_snapshot_digest_mismatch(tree):
    repo, _ = tree
    p = repo / "reports/public_artifact_receipt.json"
    value = json.loads(p.read_bytes())
    value["snapshot_sha256"] = "0"*64
    p.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(ValueError, match="snapshot digest"):
        release_preflight(repo, commit(repo))


def test_cli_help_matches_pinned_clean_tree(tree):
    repo, revision = tree
    assert release_preflight(repo, revision, smoke=True)["offline_help_smoke"]["passed"] == len(REQUIRED_CLI)


@pytest.mark.parametrize("script", ["run_execution_study.py", "audit_aggregate_risk.py", "audit_risk_family.py", "run_checkpoint_study.py", "audit_btcx_baselines.py", "audit_btcx_campaign.py", "audit_btcx_policy.py"])
def test_real_new_cli_help_only(script):
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run([sys.executable, "-B", str(root / "scripts" / script), "--help"],
                            capture_output=True, text=True, cwd=root, timeout=30, check=True)
    assert "usage:" in result.stdout


def test_release_cli_manifest_has_unique_entrypoints():
    from quantai.research.release_preflight import ADDITIONAL_CLI, REQUIRED_CLI

    commands = REQUIRED_CLI + ADDITIONAL_CLI
    assert len(commands) == len(set(commands))
