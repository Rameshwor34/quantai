"""A cohesive synthetic local workflow; no real data or sharing."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from quantai.backtest.financial_report import financial_markdown
from quantai.backtest.source_admission import content_sha256
from scripts.run_financial_audit import audit, main
from tests.test_financial_audit_source_admission import synthetic_payload

ROOT=Path(__file__).resolve().parents[1]
FIXTURE=ROOT/"scripts/fixtures/financial_audit_synthetic.json"


def test_cli_both_formats_same_numerical_result_and_paired_costs(capsys):
    assert main(["--input",str(FIXTURE)])==0
    result=json.loads(capsys.readouterr().out)
    assert main(["--input",str(FIXTURE),"--format","markdown"])==0
    markdown=capsys.readouterr().out
    assert content_sha256(result) in markdown
    assert result["source_admission"]["input_canonical_sha256"] in markdown
    assert "SYNTHETIC EXAMPLE" in markdown and "Short sample" in markdown
    assert "Zero-friction counterfactual" in markdown and "Ledger identity checks: pass." in markdown
    assert "ACT/360" in markdown and "12 of 12 cells translated" in markdown
    nav=result["metrics"]["funded_ledger"]["terminal_nav"]
    assert f"{nav:,.2f}" in markdown
    assert "FICTIONAL_US" not in markdown and "FICTIONAL_EU" not in markdown
    assert "Withheld" in markdown and "not a relative wealth ratio" in markdown


def test_static_scope_distinct_and_source_declaration_escaped():
    p=synthetic_payload()
    p["benchmark_source"]="![x](https://example.com/tracker)\n<script>script</script>|foo"
    r=audit(p)
    md=financial_markdown(r)
    assert "Modeled gross" in md
    assert "not a currency total" in md
    assert "<script>" not in md and "![x](" not in md
    assert "Source record support" in md and "Publication unknown" in md


def test_real_declared_scope_never_certified_and_invalid_replay_not_rendered(capsys,tmp_path):
    p=synthetic_payload("locally_authorized_research","customer-authorized-data")
    r=audit(p)
    md=financial_markdown(r)
    assert "NOT independently verified" in md and "no independent rights/lineage certification" in md
    r["rights_verified"]=True
    with pytest.raises(ValueError,match="must not claim"):
        financial_markdown(r)
    p["benchmark_coverage"][0]=.8
    path=tmp_path/"invalid.json"
    path.write_text(json.dumps(p))
    with pytest.raises(SystemExit):
        main(["--input",str(path),"--format","markdown"])
    assert "# Financial audit" not in capsys.readouterr().out
