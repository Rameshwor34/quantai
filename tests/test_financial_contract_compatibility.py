"""Local finance v1 compatibility and architecture inventory consistency."""
import json
from pathlib import Path

import pytest

from scripts.run_financial_audit import _OPTIONAL, audit
from tests.test_financial_audit_source_admission import synthetic_payload

ROOT=Path(__file__).resolve().parents[1]


def test_original_minimal_v1_input_still_takes_static_common_currency_path():
    p=synthetic_payload()
    for k in _OPTIONAL:
        p.pop(k,None)
    p["cost_model"]["impact_kappa"]=0.
    out=audit(p)
    assert out["schema"]=="financial-audit-report-v1"
    assert out["metrics"]["profile"]=="financial-audit-v1"
    assert out["metrics"]["returns_basis"]=="total_return"
    assert "currency_bridge" not in out and "cash_accrual" not in out
    assert out["rights_verified"] is False
    p["schema"]="financial-audit-input-v2"
    with pytest.raises(ValueError):
        audit(p)


def test_manifest_and_documented_next_inventory_match():
    manifest=json.loads((ROOT/"apps/web/package.json").read_text())
    lock=json.loads((ROOT/"apps/web/package-lock.json").read_text())
    version=manifest["dependencies"]["next"]
    assert lock["packages"]["node_modules/next"]["version"]==version
    assert f"Next.js {version} static export" in (ROOT/"README.md").read_text()
