"""Generated independently pinned endpoint snapshots and exact attribution controls."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.multicurrency import table_intake
from quantai.multicurrency.snapshot_bridge import PinnedSnapshot, bridge, receipt_bytes, verify_receipt

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT/"tests/fixtures"
PRIOR = FIX/"private_portfolio_table_native_synthetic.json"
PRIOR_CONFIG = FIX/"private_portfolio_table_config_synthetic.json"
CURRENT = FIX/"private_portfolio_snapshot_current_synthetic.json"
CURRENT_CONFIG = FIX/"private_portfolio_snapshot_current_config_synthetic.json"


def pin(blob):
    return hashlib.sha256(blob).hexdigest()


def snap(raw, config, fmt="native_json"):
    inputs = {"native_json":raw} if fmt=="native_json" else raw
    return PinnedSnapshot(inputs,config,fmt,{k:pin(v) for k,v in inputs.items()},pin(config))


def prior():
    return snap(PRIOR.read_bytes(),PRIOR_CONFIG.read_bytes())


def current(doc=None, config=None):
    return snap(CURRENT.read_bytes() if doc is None else json.dumps(doc).encode(),
                CURRENT_CONFIG.read_bytes() if config is None else json.dumps(config).encode())


def frac(value):
    return Fraction(int(value["numerator"]),int(value["denominator"]))


def test_exact_prior_current_and_independent_attribution():
    result = bridge(prior(),current())
    assert result["status"] == "complete_endpoint_bridge"
    assert not result["withheld_reasons"] and all(result["checks"].values())
    assert result["declarations"]["intra_period_flows_verified"] is False
    expected = {"prior_nav_base_minor":20700,"current_nav_base_minor":23700,
                "local_price_base_minor":385,"cash_fx_base_minor":850,
                "opening_position_fx_base_minor":Fraction(4900,3),"pure_fx_base_minor":Fraction(7450,3),
                "price_fx_interaction_base_minor":Fraction(395,3),"total_change_base_minor":3000,
                "reconciliation_residual_base_minor":0}
    assert {k:frac(v) for k,v in result["attribution"].items()} == expected
    by_currency = {x["currency"]:x for x in result["currency_attribution"]}
    assert frac(by_currency["EUR"]["total_change_base_minor"]) == 1500
    assert frac(by_currency["JPY"]["total_change_base_minor"]) == 1450
    assert frac(by_currency["GBP"]["total_change_base_minor"]) == 50
    assert frac(by_currency["CAD"]["total_change_base_minor"]) == 0
    assert frac(by_currency["USD"]["total_change_base_minor"]) == 0
    assert b"SYN-EU" not in receipt_bytes(prior(),current())


def test_mixed_csv_json_native_receipt_identity():
    inputs = {k:(FIX/f"private_portfolio_table_{k}_synthetic.txt").read_bytes() for k in table_intake.HEADERS}
    result = bridge(snap(inputs,PRIOR_CONFIG.read_bytes(),"csv_tables"),current())
    other = bridge(prior(),current())
    assert result["attribution"] == other["attribution"]
    assert result["currency_attribution"] == other["currency_attribution"]
    assert result["prior"]["normalized"] == other["prior"]["normalized"]
    assert result["prior"]["native_receipt_sha256"] == other["prior"]["native_receipt_sha256"]
    assert result["prior"]["adapter_receipt_sha256"] != other["prior"]["adapter_receipt_sha256"]


@pytest.mark.parametrize("kind",["missing","stale","missing_fx","cash","new_asset","currency",
                               "quantity","lot","basis","precision","base","freshness","reverse_clock"])
def test_incomplete_or_changed_scope_withholds_all_monetary_amounts(kind):
    doc = json.loads(CURRENT.read_bytes())
    config = json.loads(CURRENT_CONFIG.read_bytes())
    if kind=="missing":
        doc["positions"][0]["mark"]=None
    elif kind=="stale":
        doc["positions"][0]["mark"]["event_at"]="2026-01-03T15:29:59Z"
    elif kind=="missing_fx":
        doc["fx_quotes"]=[x for x in doc["fx_quotes"] if x["to_currency"]!="GBP"]
    elif kind=="cash":
        doc["cash"][1]["amount_major"]="21.00"
    elif kind=="new_asset":
        doc["positions"][0]["instrument"]="NEW-ASSET"
    elif kind=="currency":
        doc["positions"][0]["currency"]="USD"
        doc["positions"][0]["mark"]["currency"]="USD"
    elif kind=="quantity":
        doc["positions"][0]["quantity_units"]="2"
    elif kind=="lot":
        doc["positions"][0]["quantity_units"]="3"
        doc["positions"][0]["units_per_lot"]="1"
    elif kind=="basis":
        doc["positions"][0]["quote_basis"]="major_per_lot"
        doc["positions"][0]["mark"]["price_basis"]="major_per_lot"
    elif kind=="precision":
        doc["currencies"][0]["minor_digits"]=3
    elif kind=="base":
        doc["base_currency"]=config["base_currency"]="GBP"
    elif kind=="freshness":
        doc["max_mark_age_seconds"]=config["max_mark_age_seconds"]=7200
    else:
        doc=json.loads(PRIOR.read_bytes())
        config=json.loads(PRIOR_CONFIG.read_bytes())
    result=bridge(prior(),current(doc,config))
    assert result["status"]=="withheld_incompatible_or_incomplete_endpoints"
    assert result["withheld_reasons"] and not any(result["checks"].values())
    assert all(v is None for v in result["attribution"].values())
    assert not result["currency_attribution"]


def test_exact_endpoint_equivalent_decimal_text_and_zero_mark_change():
    doc=json.loads(CURRENT.read_bytes())
    doc["positions"][0]["quantity_units"]="1.500"
    doc["positions"][0]["units_per_lot"]="0.50"
    doc["cash"][1]["amount_major"]="20"
    assert bridge(prior(),current(doc))["attribution"]==bridge(prior(),current())["attribution"]
    doc=json.loads(PRIOR.read_bytes())
    config=json.loads(CURRENT_CONFIG.read_bytes())
    doc["valuation_at"]=doc["holdings_at"]=config["valuation_at"]
    for row in doc["positions"]:
        for k in ("event_at","observed_at"):
            row["mark"][k]=row["mark"][k].replace("2026-01-02","2026-01-03")
    for row in doc["fx_quotes"]:
        for k in ("event_at","observed_at"):
            row[k]=row[k].replace("2026-01-02","2026-01-03")
    result=bridge(prior(),current(doc,config))
    assert frac(result["attribution"]["prior_nav_base_minor"])==20700
    assert frac(result["attribution"]["current_nav_base_minor"])==20700
    assert all(frac(v)==0 for k,v in result["attribution"].items() if k not in ("prior_nav_base_minor","current_nav_base_minor"))


def test_route_label_change_disclosed_without_new_quote_inference():
    doc=json.loads(CURRENT.read_bytes())
    doc["fx_quotes"].append({"from_currency":"JPY","to_currency":"USD","to_major_per_from_major":"0.01",
                             "event_at":"2026-01-03T16:05:00Z","observed_at":"2026-01-03T16:20:00Z"})
    result=bridge(prior(),current(doc))
    jpy=next(x for x in result["currency_attribution"] if x["currency"]=="JPY")
    assert jpy["prior_fx_route"]=="fixed-anchor" and jpy["current_fx_route"]=="direct"
    assert jpy["fx_route_label_changed"]
    assert result["attribution"]==bridge(prior(),current())["attribution"]


def test_independent_pins_and_pinned_receipt_verification():
    a,b=prior(),current()
    receipt=receipt_bytes(a,b)
    assert receipt==receipt_bytes(a,b)
    assert verify_receipt(receipt,a,b,expected_receipt_sha256=pin(receipt))["verified"]
    with pytest.raises(ValueError):
        bridge(PinnedSnapshot(a.inputs,a.config,a.source_format,{"native_json":"0"*64},a.expected_config_sha256),b)
    with pytest.raises(ValueError):
        bridge(a,PinnedSnapshot(b.inputs,b.config,b.source_format,b.expected_input_sha256,"0"*64))
    with pytest.raises(ValueError):
        verify_receipt(receipt+b" ",a,b,expected_receipt_sha256=pin(receipt+b" "))


def test_cli_receipt_no_overwrite_and_exact_verify(tmp_path):
    args=[sys.executable,"-B",str(ROOT/"scripts/audit_private_portfolio_snapshot_bridge.py")]
    for side,source,config in (("prior",PRIOR,PRIOR_CONFIG),("current",CURRENT,CURRENT_CONFIG)):
        args += ["--"+side+"-format","native_json","--"+side+"-native-json",str(source),
                 "--"+side+"-expected-native-json-sha256",pin(source.read_bytes()),
                 "--"+side+"-config",str(config),"--"+side+"-expected-config-sha256",pin(config.read_bytes())]
    dest=tmp_path/"private.json"
    a=subprocess.run(args+["--write-receipt",str(dest)],capture_output=True,check=True)
    b=subprocess.run(args,capture_output=True,check=True)
    assert a.stdout==b.stdout==dest.read_bytes()
    assert subprocess.run(args+["--write-receipt",str(dest)],capture_output=True).returncode==2
    checked=subprocess.run(args+["--verify-receipt",str(dest),"--expected-receipt-sha256",pin(a.stdout)],
                           capture_output=True,check=True)
    assert json.loads(checked.stdout)["verified"]


@pytest.mark.parametrize("new_price",["8.00","10.00","12.00"])
@pytest.mark.parametrize("new_fx",["0.9","1.2","1.5"])
def test_exact_signed_price_fx_interaction_matrix(new_price,new_fx):
    doc=json.loads(CURRENT.read_bytes())
    next(x for x in doc["positions"] if x["instrument"]=="SYN-EU")["mark"]["price_major"]=new_price
    next(x for x in doc["fx_quotes"] if x["from_currency"]=="EUR" and x["to_currency"]=="USD")["to_major_per_from_major"]=new_fx
    result=bridge(prior(),current(doc))
    eur=next(x for x in result["currency_attribution"] if x["currency"]=="EUR")
    delta_price=Fraction(new_price)*Fraction(3,2)*100-1500
    delta_fx=Fraction(new_fx)-Fraction(6,5)
    assert frac(eur["local_price_base_minor"])==delta_price*Fraction(6,5)
    assert frac(eur["cash_fx_base_minor"])==2000*delta_fx
    assert frac(eur["opening_position_fx_base_minor"])==1500*delta_fx
    assert frac(eur["price_fx_interaction_base_minor"])==delta_price*delta_fx
    assert frac(eur["reconciliation_residual_base_minor"])==0
    assert frac(result["attribution"]["reconciliation_residual_base_minor"])==0
