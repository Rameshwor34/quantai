"""Generated-only paired NAV importer controls; no external customer data."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.research import external_strategy_validation as native
from quantai.research.equity_curve_intake import (
    Intake,
    intake,
    receipt_bytes,
    verify_receipt,
    write_normalized,
)

FIXTURES=Path(__file__).parent/"fixtures"
CSV=(FIXTURES/"paired_equity_curve_synthetic.txt").read_bytes()
CONFIG=(FIXTURES/"paired_equity_curve_config_synthetic.json").read_bytes()
JSON=(FIXTURES/"paired_equity_curve_synthetic.json").read_bytes()


def _csv(source=CSV,config=CONFIG):
    return intake(source,source_format="csv",config_blob=config)


def _json(obj):
    return intake(json.dumps(obj).encode(),source_format="json")


def test_hand_ratio_weekend_anchor_and_native_parity():
    result=_csv()
    assert result.receipt["status"]=="validated_local_arithmetic"
    assert result.receipt["coverage"]["paired_nav_observations"]==4
    assert result.receipt["coverage"]["candidate_return_intervals"]==3
    assert result.receipt["coverage"]["gap_intervals"]==0
    rows=native.parse_paired_csv(result.normalized,clock="business_daily")
    assert rows.strategy==pytest.approx((0.1,-0.2,0.05))
    assert rows.benchmark==pytest.approx((0.02,-0.01,0))
    assert rows.turnover==(0.5,1,0.25)
    assert rows.dates[0].isoformat()=="2024-01-05" and rows.dates[1].isoformat()=="2024-01-08"
    native_result=native.validate_csv(result.normalized,basis="gross",clock="business_daily")
    assert native_result==result.receipt["native_validation"]
    assert native_result["strategy"]["total_return"]==pytest.approx(Fraction(924,1000)-1)
    assert native_result["benchmark"]["total_return"]==pytest.approx(Fraction(10098,10000)-1)
    assert result.receipt["normalization"]["exact_endpoint_total_returns"]=={"strategy":"-19/250","benchmark":"49/5000"}
    assert abs(result.receipt["normalization"]["native_compounded_minus_exact_endpoint"]["strategy"])<1e-14
    assert result.receipt["normalization"]["native_receipt_sha256"]==hashlib.sha256(native.receipt_bytes(result.normalized,basis="gross",clock="business_daily")).hexdigest()


def test_json_and_csv_roundtrip_same_normalized_bytes_and_canonical_config():
    csv_result=_csv()
    json_result=intake(JSON,source_format="json")
    assert csv_result.normalized==json_result.normalized
    assert csv_result.receipt["source"]["declaration_canonical_sha256"]==json_result.receipt["source"]["declaration_canonical_sha256"]
    assert csv_result.receipt["source"]["sha256"]!=json_result.receipt["source"]["sha256"]
    assert json_result.receipt["source"]["declaration_source_sha256"] is None


@pytest.mark.parametrize("field,value",[("strategy_currency","EUR"),("benchmark_basis","net"),("nav_units","percent"),
    ("external_cash_flows","unknown"),("source_authorization","unverified"),("clock","automatic"),
    ("observation_time_utc","bogus"),("turnover","estimate")])
def test_declaration_ambiguity_rejected(field,value):
    obj=json.loads(JSON)
    obj["declarations"][field]=value
    with pytest.raises(ValueError):
        _json(obj)


@pytest.mark.parametrize("field,value",[("strategy_nav","0"),("benchmark_nav","-1"),("strategy_nav","1e3"),
    ("strategy_nav",1000),("strategy_nav","NaN"),("strategy_nav","=SUM(A1)"),
    ("strategy_external_flow","50"),("benchmark_external_flow","-10"),
    ("benchmark_timestamp","2024-01-05T21:00:00Z"),("strategy_timestamp","2024-01-04T20:00:00Z"),
    ("strategy_timestamp","2024-01-04T21:00:00+00:00"),("strategy_turnover","0")])
def test_first_anchor_and_row_rejections(field,value):
    obj=json.loads(JSON)
    obj["rows"][0][field]=value
    with pytest.raises(ValueError):
        _json(obj)


def test_offsetting_flows_still_contaminated():
    obj=json.loads(JSON)
    obj["rows"][1]["strategy_external_flow"]="10"
    obj["rows"][1]["benchmark_external_flow"]="-10"
    with pytest.raises(ValueError,match="external flow"):
        _json(obj)


def test_missing_same_label_timestamp_or_duplicate_rejected():
    obj=json.loads(JSON)
    obj["rows"][1]["strategy_timestamp"]=obj["rows"][0]["strategy_timestamp"]
    obj["rows"][1]["benchmark_timestamp"]=obj["rows"][0]["benchmark_timestamp"]
    with pytest.raises(ValueError,match="strictly increasing"):
        _json(obj)
    obj=json.loads(JSON)
    del obj["rows"][1]["benchmark_timestamp"]
    with pytest.raises(ValueError,match="row keys"):
        _json(obj)


def test_gap_blocks_entire_series_no_rollup_or_gap_returns(tmp_path):
    obj=json.loads(JSON)
    del obj["rows"][2]
    result=_json(obj)
    assert result.normalized is None
    assert result.receipt["status"]=="blocked_nominal_gap"
    assert result.receipt["coverage"]["gap_intervals"]==1
    assert result.receipt["coverage"]["missing_nominal_observation_slots"]==1
    assert result.receipt["native_validation"] is None
    p=tmp_path/"blocked.csv"
    with pytest.raises(ValueError):
        write_normalized(p,result)
    assert not p.exists()
    obj=json.loads(JSON)
    obj["declarations"]["clock"]="calendar_daily"
    assert _json(obj).receipt["coverage"]["missing_nominal_observation_slots"]==2


def test_net_and_turnover_absence_never_apply_model_costs():
    obj=json.loads(JSON)
    obj["declarations"]["strategy_basis"]=obj["declarations"]["benchmark_basis"]="net"
    assert _json(obj).receipt["native_validation"]["cost_sensitivity"]["status"]=="withheld_reported_net"
    obj=json.loads(JSON)
    obj["declarations"]["turnover"]="not_provided"
    for row in obj["rows"]:
        del row["strategy_turnover"]
    result=_json(obj)
    assert native.parse_paired_csv(result.normalized,clock="business_daily").turnover is None
    assert result.receipt["native_validation"]["cost_sensitivity"]["status"]=="withheld_missing_turnover"
    obj["rows"][0]["strategy_turnover"]=None
    with pytest.raises(ValueError):
        _json(obj)


def test_missing_turnover_noninitial_or_over_limit_rejected():
    for t in (None,"","10.01","-1"):
        obj=json.loads(JSON)
        obj["rows"][1]["strategy_turnover"]=t
        with pytest.raises(ValueError):
            _json(obj)


def test_near_minus_one_rounding_and_exact_domain_rejected():
    obj=json.loads(JSON)
    obj["rows"][0]["strategy_nav"]="999999999999999"
    obj["rows"][1]["strategy_nav"]="0.000000001"
    with pytest.raises(ValueError,match="rounded native"):
        _json(obj)
    obj=json.loads(JSON)
    obj["rows"][1]["strategy_nav"]="11001"
    with pytest.raises(ValueError,match="exact interval"):
        _json(obj)


def test_duplicate_json_key_and_unsupported_format_rejected():
    with pytest.raises(ValueError,match="duplicate"):
        intake(JSON.replace(b'"rows": [',b'"rows": [], "rows": [',1),source_format="json")
    with pytest.raises(ValueError):
        intake(JSON,source_format="json",config_blob=CONFIG)
    with pytest.raises(ValueError):
        intake(CSV,source_format="csv")
    with pytest.raises(ValueError):
        _csv(CSV.replace(b"\n",b"\r",1))


def test_recomputation_and_atomic_opt_in_no_overwrite(tmp_path):
    result=_csv()
    receipt=receipt_bytes(result)
    pin=hashlib.sha256(receipt).hexdigest()
    assert verify_receipt(receipt,CSV,expected_sha256=pin,source_format="csv",config_blob=CONFIG)["verified"]
    with pytest.raises(ValueError):
        verify_receipt(receipt,CSV,expected_sha256="0"*64,source_format="csv",config_blob=CONFIG)
    with pytest.raises(ValueError):
        verify_receipt(receipt,CSV.replace(b"1100",b"1101"),expected_sha256=pin,source_format="csv",config_blob=CONFIG)
    path=tmp_path/"normalized.csv"
    write_normalized(path,result)
    assert path.read_bytes()==result.normalized
    with pytest.raises(FileExistsError):
        write_normalized(path,result)
    assert path.read_bytes()==result.normalized


def test_cli_no_default_writes_and_explicit_new_normalized_path(tmp_path):
    script=Path(__file__).resolve().parents[1]/"scripts"/"intake_equity_curve.py"
    path=tmp_path/"out.csv"
    args=[sys.executable,"-I","-B",str(script),"--source",str(FIXTURES/"paired_equity_curve_synthetic.json"),"--format","json"]
    default=subprocess.run(args,capture_output=True,check=True)
    assert json.loads(default.stdout)["status"]=="validated_local_arithmetic" and not path.exists()
    assert default.stdout==receipt_bytes(intake(JSON,source_format="json"))
    written=subprocess.run([*args,"--write-normalized",str(path)],capture_output=True,check=True)
    assert written.stdout==default.stdout and path.read_bytes()==intake(JSON,source_format="json").normalized
    blocked=subprocess.run([*args,"--write-normalized",str(path)],capture_output=True)
    assert blocked.returncode==2 and path.read_bytes()==intake(JSON,source_format="json").normalized



def test_tampered_normalized_content_not_written(tmp_path):
    result=_csv()
    path=tmp_path/"out.csv"
    with pytest.raises(ValueError,match="content digest mismatch"):
        write_normalized(path,Intake(result.receipt,result.normalized+b"\n"))
    assert not path.exists()


def test_cli_receipt_verification_uses_exact_pinned_source(tmp_path):
    script=Path(__file__).resolve().parents[1]/"scripts"/"intake_equity_curve.py"
    receipt=subprocess.run([sys.executable,"-I","-B",str(script),"--source",str(FIXTURES/"paired_equity_curve_synthetic.json"),
                            "--format","json"],capture_output=True,check=True).stdout
    assert receipt==receipt_bytes(intake(JSON,source_format="json"))
    pin=hashlib.sha256(receipt).hexdigest()
    path=tmp_path/"receipt.json"
    path.write_bytes(receipt)
    base=[sys.executable,"-I","-B",str(script),"--source",str(FIXTURES/"paired_equity_curve_synthetic.json"),
          "--format","json","--verify-receipt",str(path),"--expected-receipt-sha256"]
    ok=subprocess.run([*base,pin],capture_output=True,check=True)
    assert json.loads(ok.stdout)["verified"]
    bad=subprocess.run([*base,"0"*64],capture_output=True)
    assert bad.returncode==2
    assert path.read_bytes()==receipt
