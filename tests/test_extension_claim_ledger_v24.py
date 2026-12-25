"""Exact extension source anchors, replay admission and independent digest checks."""
import json
from pathlib import Path

import pytest

from quantai.research.claim_ledger import encode, sha
from quantai.research.extension_claim_ledger import PIN, build_registry, verify_registry

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "reports/research_extension_claim_registry.json"
EXPECTED = "88044af54581565880d2a6dbe1234edf4178bdfc1218860d6f13e92f2285c941"


def test_exact_later_registry_and_no_local_data_default_execution():
    out = verify_registry(ROOT, REGISTRY, EXPECTED)
    assert out["verified"] and out["revision"] == PIN
    assert out["claims"] == 19 and out["explicit_synthetic_commands"] == 12 and out["source_reports"] == 5
    rows = json.loads(REGISTRY.read_bytes())["claims"]
    for r in rows:
        replay = r["replay"]
        assert replay["help_command"] == ["python", replay["entrypoint"]["path"], "--help"]
        if replay["mode"] == "synthetic-default":
            assert replay["fixed_default_command"] == ["python", replay["entrypoint"]["path"]]
        else:
            assert replay["fixed_default_command"] is None
        assert r["limitation"] and r["anchor"]["line"] > 0


@pytest.mark.parametrize("field", ["classification", "command", "source", "receipt"])
def test_resealed_replay_or_claim_tampering(tmp_path, field):
    body = json.loads(REGISTRY.read_bytes())
    body.pop("content_sha256")
    row = body["claims"][0]
    if field == "classification":
        row["evidence_class"] = "real_forecast"
    elif field == "command":
        row["replay"]["fixed_default_command"] = ["python", "scripts/audit_crypto_joint_rank_availability.py"]
    elif field == "source":
        row["replay"]["module"]["sha256"] = "0" * 64
    else:
        row["reported_aggregate_sha256"] = "0" * 64
    wire = encode(body | {"content_sha256": sha(encode(body))})
    p = tmp_path / "wrong.json"
    p.write_bytes(wire)
    with pytest.raises(ValueError, match="independent"):
        verify_registry(ROOT, p, EXPECTED)
    with pytest.raises(ValueError, match="differs"):
        verify_registry(ROOT, p, sha(wire))


def test_wrong_revision_refused():
    with pytest.raises(ValueError, match="fixed published"):
        build_registry(ROOT, "a" * 40)
