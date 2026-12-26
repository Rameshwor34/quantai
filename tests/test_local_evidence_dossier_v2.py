"""Four native kinds, independent summary checks, opaque local dossier v2."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from quantai.multicurrency.replay import load_fixture as val_fixture
from quantai.multicurrency.replay import receipt_bytes as val_receipt
from quantai.paper.model import canonical
from quantai.paper.replay import load_fixture as paper_fixture
from quantai.paper.replay import receipt_bytes as paper_receipt
from quantai.research.dossier_v2_receipt_checks import (
    FORECAST_SCHEMA,
    VALUATION_SCHEMA,
    verify_forecast,
    verify_valuation,
)
from quantai.research.external_forecast_validation import HEADER
from quantai.research.external_forecast_validation import receipt_bytes as fc_receipt
from quantai.research.external_strategy_validation import receipt_bytes as ext_receipt
from quantai.research.local_evidence_dossier import MANIFEST_SCHEMA as MANIFEST_V1
from quantai.research.local_evidence_dossier import build_dossier
from quantai.research.local_evidence_dossier_v2 import (
    DOSSIER_SCHEMA,
    EXTERNAL_SCHEMA,
    MANIFEST_SCHEMA,
    PAPER_SCHEMA,
    SOURCE_PINS,
    build_dossier_v2,
    dossier_v2_bytes,
    verify_dossier_v2,
    write_dossier_v2,
)

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "reports/commercial_source_policy.json"
PIN_P = "fb7d33f640822765698316d6fa080d3ca1e7ea7cefc819e7606229a9455e8e8a"
PIN_V = "5827a3d3dc4c35b97af172615a239da5fea6a299100c71287dff5c4ec1431ad3"
HAND = (
    HEADER+"\n"
    "SYN_A,2024-01-01T00:00:00Z,2024-01-01T01:00:00Z,2024-01-01T01:00:00Z,1,0.8,0.5\n"
    "SYN_B,2024-01-01T00:00:00Z,2024-01-01T01:00:00Z,2024-01-01T01:00:00Z,0,0.3,0.4\n"
    "SYN_A,2024-01-01T02:00:00Z,2024-01-01T03:00:00Z,2024-01-01T05:00:00Z,1,0.9,0.1\n"
    "SYN_A,2024-01-01T03:00:00Z,2024-01-01T04:00:00Z,2024-01-01T04:00:00Z,0,,0.8\n"
    "SYN_A,2024-01-01T04:00:00Z,2024-01-01T05:00:00Z,,,0.4,\n"
).encode()
CSV = b"date,strategy_return,benchmark_return,turnover\n2024-01-02,0.02,0.01,0.5\n2024-01-03,-0.01,0,1\n"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def forecast(blob=HAND, cutoff="2024-01-01T04:00:00Z", block=2):
    return fc_receipt(blob, horizon_minutes=60, as_of=cutoff, block_length=block)


def valuation():
    return val_fixture(ROOT/"scripts/fixtures/multicurrency_demo.json", PIN_V)


def reseal(raw, digest, mutate):
    obj=json.loads(raw)
    obj.pop(digest)
    mutate(obj)
    obj[digest]=sha(canonical(obj))
    return canonical(obj)+b"\n"


def write_manifest(path, obj):
    raw=canonical(obj)+b"\n"
    path.write_bytes(raw)
    return sha(raw)


@pytest.fixture
def witness(tmp_path):
    e=ext_receipt(CSV,basis="gross",clock="business_daily")
    f=forecast()
    p=paper_receipt(paper_fixture(ROOT/"scripts/fixtures/paper_demo.json",PIN_P))
    v=val_receipt(valuation())
    definitions = [
        ("private-return","external-strategy-receipt",EXTERNAL_SCHEMA,e),
        ("private-forecast","external-forecast-receipt",FORECAST_SCHEMA,f),
        ("private-paper","offline-paper-receipt",PAPER_SCHEMA,p),
        ("private-valuation","offline-valuation-receipt",VALUATION_SCHEMA,v),
    ]
    items=[]
    for name,kind,schema,raw in definitions:
        file=name+".json"
        (tmp_path/file).write_bytes(raw)
        items.append({"id":name,"kind":kind,"schema":schema,"file":file,"sha256":sha(raw)})
    manifest={"schema":MANIFEST_SCHEMA,"items":items,"lineage":{
        "private-return":["raw-customer"],"raw-customer":["customer-authorized-data","private-unknown"],
        "customer-authorized-data":[],"private-unknown":[],
        "private-forecast":["derived-forecast"],"derived-forecast":["binance-vision","customer-authorized-data"],
        "binance-vision":[],
        "private-paper":["synthetic-fixture"],"synthetic-fixture":[],
        "private-valuation":["ecb-fx-reference"],"ecb-fx-reference":[],
    }}
    return tmp_path,manifest,e,f,p,v


def test_four_kinds_transitive_classes_and_no_raw_metrics(witness):
    p,m,*_=witness
    path=p/"manifest.json"
    pin=write_manifest(path,m)
    doc=build_dossier_v2(path,pin,POLICY)
    assert doc["schema"]==DOSSIER_SCHEMA
    assert doc["counts"]=={"items":4,"descriptive_return_receipts":1,"descriptive_forecast_receipts":1,
                           "declared_paper_receipts":1,"declared_valuation_receipts":1,"sources_recomputed":0}
    assert doc["declared_unique_source_classes"]=={"research-only":1,"customer-rights-required":1,
                                                 "unknown-source":1,"conditional-review":1,"synthetic-fixture":1}
    assert doc["reviewed_producer_source_pins"]==SOURCE_PINS
    assert not any(doc["authorization"].values())
    assert {r["reported_unit"] for r in doc["items"]}=={
        "paired_return_observations","issued_forecast_rows","paper_events","valuation_snapshots"}
    assert not doc["declared_synthetic_lineage_only"]
    raw=canonical(doc)
    for secret in (b"private-return",b"private-unknown",b"SYN_A",b"2024-01-01T",b"USD",b"calibration_bins",
                   b"nav_base_minor",b"cash_cents",b"brier_gap_interval",b"total_return",b"numerator"):
        assert secret not in raw


def test_version_separation_and_v1_retained(witness):
    p,m,*_=witness
    path=p/"manifest.json"
    v2=write_manifest(path,m)
    with pytest.raises(ValueError):
        build_dossier(path,v2,POLICY)
    m["schema"]=MANIFEST_V1
    m["items"]=[r for r in m["items"] if r["kind"] in ("external-strategy-receipt","offline-paper-receipt")]
    m["lineage"]={k:v for k,v in m["lineage"].items() if k not in (
        "private-forecast","derived-forecast","binance-vision","private-valuation","ecb-fx-reference")}
    v1=write_manifest(path,m)
    assert build_dossier(path,v1,POLICY)["schema"]=="quantai-local-evidence-dossier-v1"
    with pytest.raises(ValueError):
        build_dossier_v2(path,v1,POLICY)


def test_roundtrip_no_overwrite_tamper_and_private_paths(witness):
    p,m,*_=witness
    path=p/"manifest.json"
    pin=write_manifest(path,m)
    out=p/"v2.json"
    raw=write_dossier_v2(out,path,pin,POLICY)
    assert raw==dossier_v2_bytes(path,pin,POLICY)
    assert verify_dossier_v2(out,sha(raw),path,pin,POLICY)["verified"]
    with pytest.raises(FileExistsError):
        write_dossier_v2(out,path,pin,POLICY)
    with pytest.raises(ValueError):
        write_dossier_v2(p.parent/"elsewhere.json",path,pin,POLICY)
    with pytest.raises(ValueError):
        verify_dossier_v2(out,"0"*64,path,pin,POLICY)
    forged=reseal(raw,"dossier_content_sha256",lambda v:v["authorization"].update(valuation=True))
    out.write_bytes(forged)
    with pytest.raises(ValueError,match="recomposition"):
        verify_dossier_v2(out,sha(forged),path,pin,POLICY)
    with pytest.raises(ValueError,match="pin"):
        build_dossier_v2(path,"0"*64,POLICY)


def test_source_producer_pin_guard(witness, monkeypatch):
    p,m,*_=witness
    path=p/"manifest.json"
    pin=write_manifest(path,m)
    key=next(iter(SOURCE_PINS))
    monkeypatch.setitem(SOURCE_PINS,key,"0"*64)
    with pytest.raises(ValueError,match="producer source"):
        build_dossier_v2(path,pin,POLICY)


@pytest.mark.parametrize("action",[
    lambda m:m["items"][1].update(file="../raw.json"),
    lambda m:m["items"][1].update(schema=PAPER_SCHEMA),
    lambda m:m["items"][1].update(sha256=m["items"][0]["sha256"]),
    lambda m:m["lineage"].update({"derived-forecast":["private-forecast"]}),
    lambda m:m["lineage"].update({"unused-secret":[]}),
])
def test_manifest_negative_controls(witness,action):
    p,m,*_=witness
    action(m)
    path=p/"manifest.json"
    pin=write_manifest(path,m)
    with pytest.raises(ValueError):
        build_dossier_v2(path,pin,POLICY)


def test_forecast_empty_and_full_bootstrap_support():
    assert verify_forecast(forecast())["joint_support_count"]==2
    no_support=HAND.replace(b",1,0.8,0.5",b",1,,0.5").replace(b",0,0.3,0.4",b",0,,0.4")
    assert verify_forecast(forecast(no_support))["joint_support_count"]==0
    t=datetime(2024,1,1,tzinfo=UTC)
    def stamp(s):
        return s.strftime("%Y-%m-%dT%H:%M:%SZ")
    rows=[]
    for i in range(16):
        issue=t+timedelta(hours=i)
        target=issue+timedelta(hours=1)
        rows.append(f"A,{stamp(issue)},{stamp(target)},{stamp(target)},{i%2},0.6,0.5")
    blob=(HEADER+"\n"+"\n".join(rows)+"\n").encode()
    raw=forecast(blob,cutoff=stamp(t+timedelta(hours=18)))
    assert json.loads(raw)["uncertainty"]["status"]=="descriptive_percentile_only"
    assert verify_forecast(raw)["joint_support_count"]==16


@pytest.mark.parametrize("mutate",[
    lambda v:v["coverage"].update(matured_targets=1),
    lambda v:v["coverage"]["eligible_label_support"].update(joint=0),
    lambda v:v["model"]["calibration_bins"][0].update(count=2),
    lambda v:v["paired"].update(brier_gap_model_minus_baseline=0.5),
    lambda v:v["uncertainty"].update(status="descriptive_percentile_only"),
    lambda v:v["provenance"].update(timing_and_labels="verified"),
    lambda v:v.update(orders=["not-admitted"]),
])
def test_forecast_resealed_summary_negatives(mutate):
    with pytest.raises(ValueError):
        verify_forecast(reseal(forecast(),"content_sha256",mutate))


def test_valuation_incomplete_native_and_exact_fixture():
    raw=val_receipt(valuation())
    assert verify_valuation(raw)["scenario_count"]==3
    incomplete=val_receipt(replace(valuation(),max_mark_age_seconds=1,max_fx_age_seconds=1))
    assert not json.loads(incomplete)["closing"]["nav_complete"]
    assert verify_valuation(incomplete)["reported_units"]==2


@pytest.mark.parametrize("mutate",[
    lambda v:v["closing"].update(nav_complete=False),
    lambda v:v["opening"].update(nav_base_minor={"numerator":"999","denominator":"1"}),
    lambda v:v["opening"]["currencies"][0].update(cash_minor={"numerator":"2","denominator":"2"}),
    lambda v:v["attribution"].update(total_change_base_minor={"numerator":"0","denominator":"1"}),
    lambda v:v["scenarios"][0].update(change_base_minor={"numerator":"999","denominator":"1"}),
    lambda v:v.update(mode="live"),
    lambda v:v["opening"]["currencies"][0]["fx"].update(route="hindsight-arbitrary-graph"),
    lambda v:v.update(raw_positions=["unsafe"]),
])
def test_valuation_resealed_exact_summary_negatives(mutate):
    with pytest.raises(ValueError):
        verify_valuation(reseal(val_receipt(valuation()),"receipt_sha256",mutate))


def test_cli_roundtrip_and_redaction(witness):
    p,m,*_=witness
    manifest=p/"manifest.json"
    pin=write_manifest(manifest,m)
    base=[sys.executable,"-I","-B",str(ROOT/"scripts/build_local_evidence_dossier_v2.py")]
    flags=["--manifest",str(manifest),"--expected-manifest-sha256",pin,"--policy",str(POLICY)]
    target=p/"receipt.json"
    r=subprocess.run(base+["create",*flags,"--out",str(target)],capture_output=True,check=True)
    info=json.loads(r.stdout)
    v=subprocess.run(base+["verify",*flags,"--receipt",str(target),"--expected-receipt-sha256",
                           info["dossier_sha256"]],capture_output=True,check=True)
    assert json.loads(v.stdout)["verified"]
    duplicate=subprocess.run(base+["create",*flags,"--out",str(target)],capture_output=True,check=False)
    assert duplicate.returncode==2
    assert duplicate.stderr.strip()==b'{"error":"local_dossier_v2_rejected"}'
