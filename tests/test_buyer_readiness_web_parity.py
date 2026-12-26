"""Native fixed readiness matrix/HTML parity for synthetic pass and withheld review states."""
from __future__ import annotations

import base64
import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from quantai.paper.model import canonical
from quantai.research import buyer_readiness_review as native

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("withheld", [False, True])
def test_buyer_readiness_browser_native_matrix_parity(tmp_path, withheld):
    # This is a synthetic native matrix/frame witness only, not an acceptance rerun.
    status = {
        "paired_nav": "blocked_nominal_gap" if withheld else "validated_local_arithmetic",
        "executed_ledger": "snapshot_mismatch" if withheld else "matched_declared_snapshots",
        "valuation": "incomplete_withheld" if withheld else "complete_descriptive",
        "stress": "incomplete_withheld" if withheld else "complete_descriptive_sensitivity",
        "stress_reviewer": "original_pinned_sources_recomputed",
    }
    body = {
        "schema": native.SCHEMA, "acceptance_source_mode": "local_user_asserted_sources",
        "technical_acceptance": "withheld_or_mismatch" if withheld else "supported_arithmetic_pass",
        "buyer_readiness": "not_established", "criteria": native._matrix(status),
        "evidence_commitments": {"acceptance_sha256": "1"*64, "archive_sha256": "2"*64,
                                 "rehearsal_sha256": "3"*64, "kit_revision": "4"*40},
        "authorization": native.AUTHORIZATION, "limitations": native.SCOPE,
    }
    body["html_sha256"] = hashlib.sha256(native._html(body)).hexdigest()
    data = canonical({**body, "content_sha256": hashlib.sha256(canonical(body)).hexdigest()}) + b"\n"
    path = tmp_path / "synthetic-native-matrix.json"
    path.write_bytes(data)
    node = subprocess.run(["node", "tests/extension-web-v39.cjs", "--parity", str(path)],
                          cwd=ROOT / "apps/web", check=True, capture_output=True,
                          encoding="utf-8", timeout=60)
    w = json.loads(node.stdout)
    fixture = base64.b64decode(w["native"], validate=True)
    demo = json.loads(fixture)
    assert demo["criteria"] == native._matrix({
        "paired_nav": "validated_local_arithmetic", "executed_ledger": "matched_declared_snapshots",
        "valuation": "complete_descriptive", "stress": "complete_descriptive_sensitivity",
        "stress_reviewer": "original_pinned_sources_recomputed",
    })
    assert demo["html_sha256"] == hashlib.sha256(native._html(demo)).hexdigest()
    assert w["summary"]["criteria"] == demo["criteria"]
    assert w["withheld"]["criteria"] == body["criteria"]
    assert w["withheld"]["technical_acceptance"] == body["technical_acceptance"]
    assert w["withheld"]["counts"] == {"engineering_pass": 3 if withheld else 7,
                                       "engineering_withheld": 4 if withheld else 0,
                                       "generated_rehearsal": 2, "external_missing": 10}
    assert not any(w["withheld"]["authorization"].values())
    assert w["withheld"]["original_sources_recomputed"] is False
