"""Synthetic paired receipt stress-review and hostile summary controls."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.multicurrency import intake, private_stress, stress_review
from quantai.multicurrency.model import canonical, sha

ROOT = Path(__file__).resolve().parents[1]
P = (ROOT/"scripts/fixtures/private_portfolio_intake_demo.json").read_bytes()
S = (ROOT/"scripts/fixtures/private_portfolio_stress_demo.json").read_bytes()


def receipts(portfolio=P, scenarios=S):
    return intake.receipt_bytes(portfolio), private_stress.receipt_bytes(portfolio,scenarios)


def options(a,b,**extra):
    return dict(expected_portfolio_receipt_sha256=stress_review.digest(a),
                expected_stress_receipt_sha256=stress_review.digest(b),
                portfolio_source_class="synthetic-fixture",
                scenario_source_class="synthetic-fixture",**extra)


def build(a,b,**extra):
    return stress_review.build_review(a,b,**options(a,b,**extra))


def seal(obj):
    return canonical({**obj,"content_sha256":sha({k:v for k,v in obj.items() if k!="content_sha256"})})+b"\n"


def mutate(raw,path,value):
    doc=json.loads(raw)
    root=doc
    for key in path[:-1]:
        root=root[key]
    root[path[-1]]=value
    return seal(doc)


def ratio(n,d=1):
    return {"numerator":str(n),"denominator":str(d)}


def test_aggregate_review_direction_and_redaction():
    a,b=receipts()
    result=build(a,b)
    assert result["mode"]=="aggregate_only_summary_review"
    assert result["baseline"]["status"]=="complete_descriptive"
    assert result["scenario_count"]==3
    assert all(v is False for v in result["authorization"].values())
    rows=result["scenario_reviews"]
    assert set(rows[0]["attribution_directions"].values())=={"zero"}
    assert rows[1]["instrument_price_overlay_count"]==2
    assert rows[1]["attribution_directions"]["price_fx_interaction_base_minor"]=="decrease"
    assert rows[1]["attribution_directions"]["total_change_base_minor"]=="decrease"
    assert rows[2]["attribution_directions"]["total_change_base_minor"]=="increase"
    raw=stress_review.review_bytes(a,b,format="json",**options(a,b))
    markup=stress_review.review_bytes(a,b,format="html",**options(a,b))
    for token in (b"SYN-EU",b"2026-01-02T",b'"currency":"USD"',b'"base_currency"',b'203143',b"20700",b'"numerator"'):
        assert token not in raw and token not in markup
    assert b"USD" not in markup and b"GBP" not in markup
    assert stress_review.digest(a).encode() not in markup
    assert stress_review.digest(P).encode() not in markup
    assert b"<script" not in markup and b"http://" not in markup and b"https://" not in markup
    assert b"Aggregate-only summary review" in markup


def test_original_source_recompute_and_review_byte_pin():
    a,b=receipts()
    originals=(P,S,stress_review.digest(P),stress_review.digest(S))
    kwargs=options(a,b,originals=originals)
    obj=stress_review.build_review(a,b,**kwargs)
    assert obj["mode"]=="original_pinned_sources_recomputed"
    for format in ("json","html"):
        raw=stress_review.review_bytes(a,b,format=format,**kwargs)
        assert raw==stress_review.review_bytes(a,b,format=format,**kwargs)
        assert stress_review.verify_review(raw,a,b,format=format,expected_review_sha256=stress_review.digest(raw),**kwargs)["verified"]
        with pytest.raises(ValueError,match="recomposition"):
            stress_review.verify_review(raw,a,b,format=format,expected_review_sha256=stress_review.digest(raw),**options(a,b))


def test_source_free_not_an_original_source_verification():
    altered=json.loads(S)
    altered["scenarios"][1]["fx_shocks"][0]["percent"]="-20"
    s2=canonical(altered)
    a,b=receipts(P,s2)
    assert build(a,b)["mode"]=="aggregate_only_summary_review"
    # A materially changed but internally coherent scenario receipt may pass
    # aggregate-only review. Original source recompute under the true pin does not.
    with pytest.raises(ValueError,match="recomputation"):
        build(a,b,originals=(P,S,stress_review.digest(P),stress_review.digest(S)))


def test_bad_original_pins_and_lineage_classes():
    a,b=receipts()
    with pytest.raises(ValueError,match="independent"):
        build(a,b,originals=(P,S,"0"*64,stress_review.digest(S)))
    with pytest.raises(ValueError,match="both original"):
        build(a,b,originals=(P,S))
    args=options(a,b)
    args["portfolio_source_class"]="completely-commercial-approved"
    with pytest.raises(ValueError,match="source class"):
        stress_review.build_review(a,b,**args)
    args["portfolio_source_class"]="customer-rights-required"
    result=stress_review.build_review(a,b,**args)
    assert result["declared_lineage"]["actual_source_rights_verified"] is False


def test_bad_receipt_pin_and_noncanonical_frame():
    a,b=receipts()
    args=options(a,b)
    args["expected_stress_receipt_sha256"]="0"*64
    with pytest.raises(ValueError,match="independently"):
        stress_review.build_review(a,b,**args)
    with pytest.raises(ValueError,match="canonical"):
        build(a,b.rstrip()+b" \n")
    with pytest.raises(ValueError):
        build(a,b'{"schema":1,"schema":2}')


@pytest.mark.parametrize("path,value",[
    (("inputs","portfolio","sha256"),"0"*64),
    (("inputs","portfolio","bytes"),1),
    (("inputs","scenarios","bytes"),False),
    (("inputs","scenarios","sha256"),"bad"),
    (("baseline","valuation_at"),"2026-01-01T16:30:00Z"),
    (("baseline","base_currency"),"EUR"),
    (("baseline","base_minor_digits"),3),
    (("baseline","nav_complete"),False),
    (("baseline","nav_base_minor"),ratio(20701)),
    (("baseline","position_count"),4),
    (("baseline","active_currency_count"),3),
    (("baseline","absent_mark_count"),1),
    (("baseline","stale_mark_count"),1),
    (("baseline","stale_fx_quote_count"),1),
    (("baseline","active_missing_fx_currency_count"),1),
    (("scenario_declarations","fx_direction"),"local_per_base"),
    (("limitations","price"),"Guaranteed sale profit"),
    (("scenarios",0,"scenario_id"),2),
    (("scenarios",0,"complete"),False),
    (("scenarios",0,"status"),"approved"),
    (("scenarios",0,"native_currency_only_reconciled"),False),
    (("scenarios",1,"currency_price_shock_count"),0),
    (("scenarios",1,"instrument_price_shock_count"),0),
    (("scenarios",1,"fx_shock_count"),0),
    (("scenarios",1,"currency_contributions",0,"currency"),"USD"),
    (("scenarios",1,"currency_contributions",0,"active"),True),
    (("scenarios",1,"currency_contributions",0,"fx_conversion_multiplier"),ratio(2)),
    (("scenarios",1,"currency_contributions",4,"fx_conversion_multiplier"),ratio(2)),
    (("scenarios",1,"currency_contributions",4,"currency_price_multiplier"),ratio(2)),
    (("scenarios",1,"currency_contributions",1,"currency_price_multiplier"),ratio(7)),
    (("scenarios",1,"currency_contributions",1,"currency_price_multiplier"),ratio(1,1000000000)),
    (("scenarios",1,"currency_contributions",1,"currency_price_multiplier"),ratio(2,2)),
    (("scenarios",1,"currency_contributions",1,"instrument_overlay_count"),2),
    (("scenarios",1,"currency_contributions",1,"baseline_cash_base_minor"),ratio(2401)),
    (("scenarios",1,"currency_contributions",1,"instrument_price_overlay_effect_base_minor"),ratio(1000000)),
    (("scenarios",1,"currency_contributions",1,"price_fx_interaction_base_minor"),ratio(0)),
    (("scenarios",1,"currency_contributions",1,"cash_fx_effect_base_minor"),ratio(0)),
    (("scenarios",1,"currency_contributions",1,"reconciliation_residual_base_minor"),ratio(1)),
    (("scenarios",1,"stressed_cash_base_minor"),ratio(13106)),
    (("scenarios",1,"total_change_fraction_of_baseline_nav"),ratio(0)),
])
def test_resigned_hostile_stress_summary_rejected(path,value):
    a,b=receipts()
    with pytest.raises((ValueError,ArithmeticError)):
        build(a,mutate(b,path,value))


def test_resigned_baseline_cash_split_and_base_identity_refusal():
    a,b=receipts()
    changed=json.loads(a)
    changed["complete_portfolio"]["cash_base_minor"]=ratio(13151)
    changed["complete_portfolio"]["position_base_minor"]=ratio(7549)
    with pytest.raises(ValueError,match="cash/position base split"):
        build(seal(changed),b)
    with pytest.raises(ValueError):
        build(mutate(a,("input","bytes"),0),b)


@pytest.mark.parametrize("kind",["absent_mark","stale_mark","missing_fx"])
def test_incomplete_review_withholds_every_direction_and_rejects_partial(kind):
    p=json.loads(P)
    if kind=="absent_mark":
        p["positions"][0]["mark"]=None
    elif kind=="stale_mark":
        p["positions"][0]["mark"]["event_at"]="2026-01-02T15:00:00Z"
    else:
        p["fx_quotes"].pop(0)
    a,b=receipts(canonical(p),S)
    result=build(a,b)
    assert result["baseline"]["status"]=="incomplete_withheld"
    assert all(set(r["attribution_directions"].values())=={"withheld"} for r in result["scenario_reviews"])
    with pytest.raises(ValueError,match="partial"):
        build(a,mutate(b,("scenarios",0,"currency_contributions",4,"baseline_cash_base_minor"),ratio(10000)))
    with pytest.raises(ValueError,match="whole"):
        build(a,mutate(b,("scenarios",0,"total_change_base_minor"),ratio(0)))


def test_zero_declared_shocks_are_not_false_count_failure():
    s=json.loads(S)
    s["scenarios"][0]["currency_price_shocks"]=[{"currency":"EUR","percent":"0"}]
    s["scenarios"][0]["fx_shocks"]=[{"currency":"EUR","percent":"0"}]
    s["scenarios"][0]["instrument_price_shocks"]=[{"instrument":"SYN-EU","percent":"0"}]
    a,b=receipts(P,canonical(s))
    row=build(a,b)["scenario_reviews"][0]
    assert row["currency_price_shock_count"]==1
    assert row["fx_shock_count"]==1
    assert row["instrument_price_overlay_count"]==1
    assert set(row["attribution_directions"].values())=={"zero"}


def test_maximum_scenario_and_currency_shape_source_free():
    p=json.loads(P)
    codes=["USD","EUR",*[f"AA{chr(65+i)}" for i in range(14)]]
    p["currencies"]=[{"code":ccy,"minor_digits":2} for ccy in codes]
    p["cash"]=[{"currency":ccy,"amount_major":"1"} for ccy in codes]
    p["positions"]=[]
    p["fx_quotes"]=[{"from_currency":ccy,"to_currency":"USD","to_major_per_from_major":"1",
                     "event_at":"2026-01-02T16:05:00Z","observed_at":"2026-01-02T16:20:00Z"} for ccy in codes[1:]]
    s=json.loads(S)
    s["scenarios"]=[{"scenario_id":i,"currency_price_shocks":[],"instrument_price_shocks":[],"fx_shocks":[]}
                    for i in range(1,17)]
    a,b=receipts(canonical(p),canonical(s))
    result=build(a,b)
    assert result["scenario_count"]==16
    assert result["baseline"]["currency_count"]==16


def test_cli_isolated_create_verify_no_overwrite_and_no_originals_partial(tmp_path):
    a,b=receipts()
    p,s=tmp_path/"PRIVATE-VAL-file.json",tmp_path/"PRIVATE-STRESS-file.json"
    p.write_bytes(a)
    s.write_bytes(b)
    script=ROOT/"scripts/review_private_portfolio_stress.py"
    cmd=[sys.executable,"-I","-S","-B",str(script)]
    args=["--portfolio-receipt",str(p),"--stress-receipt",str(s),
          "--expected-portfolio-receipt-sha256",stress_review.digest(a),"--expected-stress-receipt-sha256",stress_review.digest(b),
          "--portfolio-source-class","synthetic-fixture","--scenario-source-class","synthetic-fixture",
          "--format","html"]
    out=tmp_path/"review.html"
    success=subprocess.run(cmd+["create",*args,"--out",str(out)],capture_output=True,check=True)
    content=out.read_bytes()
    assert json.loads(success.stdout)["review_sha256"]==stress_review.digest(content)
    assert b"PRIVATE-VAL" not in content and b"PRIVATE-STRESS" not in content
    checked=subprocess.run(cmd+["verify",*args,"--review",str(out),"--expected-review-sha256",
                                  stress_review.digest(content)],capture_output=True,check=True)
    assert json.loads(checked.stdout)["verified"]
    denied=subprocess.run(cmd+["create",*args,"--out",str(out)],capture_output=True,check=False)
    assert denied.returncode==2
    assert out.read_bytes()==content
    partial=tmp_path/"partial.html"
    denied=subprocess.run(cmd+["create",*args,"--original-portfolio",str(p),
                                "--out",str(partial)],capture_output=True,check=False)
    assert denied.returncode==2 and not partial.exists()
    assert b"PRIVATE-VAL" not in denied.stderr


def test_cli_original_source_mode_and_html_verification(tmp_path):
    a,b=receipts()
    portfolio_receipt,stress_receipt,portfolio_source,scenario_source = [tmp_path/name for name in ("a.json","b.json","p.json","s.json")]
    for path,raw in ((portfolio_receipt,a),(stress_receipt,b),(portfolio_source,P),(scenario_source,S)):
        path.write_bytes(raw)
    script=ROOT/"scripts/review_private_portfolio_stress.py"
    cmd=[sys.executable,"-I","-S","-B",str(script)]
    args=["--portfolio-receipt",str(portfolio_receipt),"--stress-receipt",str(stress_receipt),
          "--expected-portfolio-receipt-sha256",stress_review.digest(a),"--expected-stress-receipt-sha256",stress_review.digest(b),
          "--portfolio-source-class","synthetic-fixture","--scenario-source-class","synthetic-fixture","--format","html",
          "--original-portfolio",str(portfolio_source),"--original-scenarios",str(scenario_source),
          "--expected-original-portfolio-sha256",stress_review.digest(P),"--expected-original-scenarios-sha256",stress_review.digest(S)]
    out=tmp_path/"source-review.html"
    subprocess.run(cmd+["create",*args,"--out",str(out)],capture_output=True,check=True)
    assert b"Original pinned sources recomputed" in out.read_bytes()
    verified=subprocess.run(cmd+["verify",*args,"--review",str(out),"--expected-review-sha256",
                                  stress_review.digest(out.read_bytes())],capture_output=True,check=True)
    assert json.loads(verified.stdout)["verified"]
