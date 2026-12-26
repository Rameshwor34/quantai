"""Generated exact cross-family preflight diagnostics, never actual validation."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.research import cross_family_preflight as p

ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"tests/fixtures"
SOURCES={"strategy":FIX/"import_preflight_strategy_synthetic.txt",
         "forecast":FIX/"external_forecasts_synthetic.txt",
         "portfolio":FIX/"private_portfolio_table_native_synthetic.json",
         "fill":FIX/"executed_fill_ledger_synthetic.json"}


def pin(b):
    return hashlib.sha256(b).hexdigest()


def metadata(family):
    return (FIX/f"import_preflight_{family}_metadata_synthetic.json").read_bytes()


def run(family,source=None,meta=None):
    return p.inspect_source(SOURCES[family].read_bytes() if source is None else source,
                            expected_family=family,metadata=metadata(family) if meta is None else meta)


def codes(r):
    return {d["code"] for d in r["diagnostics"]}


@pytest.mark.parametrize("family",list(SOURCES))
def test_valid_generated_preflight_no_actual_validation(family,monkeypatch):
    monkeypatch.setattr(p.strategy,"validate_csv",lambda *a,**k:pytest.fail("strategy scoring called"))
    monkeypatch.setattr(p.forecast,"validate_forecasts",lambda *a,**k:pytest.fail("forecast scoring called"))
    monkeypatch.setattr(p.portfolio,"validate_portfolio",lambda *a,**k:pytest.fail("valuation called"))
    monkeypatch.setattr(p.fill,"reconcile",lambda *a,**k:pytest.fail("fill replay called"))
    r=run(family)
    assert r["status"]=="preflight_ready_for_designated_native_validation"
    assert r["shape_status"]=="admitted" and not r["actual_native_validation_run"]
    assert not r["source_rights_verified"]
    assert r["native_admission_status"]==("envelope_only_requires_reconciliation" if family=="fill" else "native_parser_admitted_not_validated")
    assert not r["diagnostics"]


@pytest.mark.parametrize(("expected","observed"),[
    ("strategy","forecast"),("strategy","portfolio"),("forecast","fill"),("portfolio","fill"),
    ("fill","strategy"),("portfolio","strategy"),("forecast","strategy"),("fill","portfolio"),
])
def test_detect_wrong_family_never_dispatch(expected,observed):
    r=run(expected,SOURCES[observed].read_bytes())
    assert r["status"]=="blocked" and r["detected_family"]==observed
    assert "wrong_family" in codes(r)
    assert r["native_admission_status"]=="not_run_shape_or_metadata_blocked"


def test_missing_columns_unknown_names_and_row_counts_are_redacted():
    private="SECRET_CUSTOMER_ACCOUNT"
    source=(f"date,strategy_return,{private}\n2026-01-02,0.01,SECRET_VALUE\n").encode()
    r=run("strategy",source)
    assert {"missing_fields","unknown_fields","row_count"}<=codes(r)
    missing=next(d for d in r["diagnostics"] if d["code"]=="missing_fields")
    assert missing["known_fields"]==["benchmark_return"]
    assert private not in json.dumps(r) and "SECRET_VALUE" not in json.dumps(r)
    assert all(d["remediation"] for d in r["diagnostics"])


@pytest.mark.parametrize(("source","code"),[
    (b"date,strategy_return,strategy_return\n2026-01-02,1,2\n2026-01-03,1,2\n","duplicate_field"),
    (b"strategy_return,date,benchmark_return\n1,2026-01-02,2\n1,2026-01-03,2\n","header_order"),
    (b"date,strategy_return,benchmark_return\n2026-01-02,0.1\n2026-01-03,0.1,0.2\n","row_width"),
    (b"date,strategy_return,benchmark_return\n2026-01-02,,0.1\n2026-01-03,0.01,0.2\n","empty_required_cell"),
    (b"date,strategy_return,benchmark_return\r\n2026-01-02,0.1,0.2\n2026-01-03,0.1,0.2\n","mixed_line_endings"),
    (b"\xef\xbb\xbfdate,strategy_return,benchmark_return\n","unsupported_ascii_encoding"),
])
def test_strategy_lexical_shape(source,code):
    r=run("strategy",source)
    assert code in codes(r) and r["shape_status"]=="blocked"


@pytest.mark.parametrize(("family","source","code"),[
    ("strategy",b"date,strategy_return,benchmark_return\n2026-01-02,NaN,0.01\n2026-01-03,0.01,0.02\n","native_numeric_rejected"),
    ("strategy",b"date,strategy_return,benchmark_return\n2026-02-30,0.01,0.02\n2026-03-01,0.01,0.02\n","native_date_or_time_rejected"),
    ("strategy",b"date,strategy_return,benchmark_return\n2026-01-02,0.01,0.02\n2026-01-02,0.01,0.02\n","native_order_or_duplicate_rejected"),
    ("forecast",b"instrument,issue_utc,target_utc,label_available_utc,label,model_probability,baseline_probability\nSECRET,2024-01-01T00:00:00Z,2024-01-01T02:00:00Z,,,0.1,0.2\n","native_clock_or_horizon_rejected"),
    ("forecast",b"instrument,issue_utc,target_utc,label_available_utc,label,model_probability,baseline_probability\nSECRET,2024-01-01T00:00:00Z,2024-01-01T01:00:00Z,,,2,0.2\n","native_label_or_probability_rejected"),
])
def test_native_parser_rejects_shape_admitted_values_without_echo(family,source,code):
    r=run(family,source)
    assert r["shape_status"]=="admitted" and r["native_admission_status"]=="native_parser_rejected"
    assert code in codes(r) and "SECRET" not in json.dumps(r)


def test_portfolio_nested_and_fill_inventory_shape_diagnostics():
    doc=json.loads(SOURCES["portfolio"].read_bytes())
    del doc["positions"][0]["mark"]["event_at"]
    doc["positions"][0]["mark"]["SECRET_CUSTOMER_FIELD"]="SECRET_VALUE"
    r=run("portfolio",json.dumps(doc).encode())
    assert {"missing_fields","unknown_fields"}<=codes(r)
    assert any(x["section"]=="position_mark" and x["known_fields"]==["event_at"] for x in r["diagnostics"])
    assert "SECRET" not in json.dumps(r)
    doc=json.loads(SOURCES["fill"].read_bytes())
    del doc["opening"]["inventory"][doc["instruments"][0]]
    del doc["fills"][0]["fee"]
    r=run("fill",json.dumps(doc).encode())
    assert {"inventory_support_mismatch","missing_fields"}<=codes(r)
    assert any(x["known_fields"]==["fee"] for x in r["diagnostics"])
    assert not any(x in json.dumps(r) for x in doc["instruments"])


@pytest.mark.parametrize("source,code",[(b'{"schema":null,"schema":null}',"duplicate_field"),
                                         (b'{"schema":NaN}',"json_noninteger_number"),
                                         (b'{"schema":1.0}',"json_noninteger_number"),
                                         (b'{"schema":',"malformed_json")])
def test_json_strict_preflight(source,code):
    assert code in codes(run("portfolio",source))


def test_metadata_and_rights_not_verified():
    source=SOURCES["strategy"].read_bytes()
    missing=p.inspect_source(source,expected_family="strategy")
    assert {"metadata_missing"}<=codes(missing) and missing["status"]=="blocked"
    d=json.loads(metadata("strategy"))
    d["source_authorization"]="unknown_or_not_verified"
    result=run("strategy",meta=json.dumps(d).encode())
    assert result["status"]=="rights_review_required" and not result["source_rights_verified"]
    assert result["native_admission_status"]=="native_parser_admitted_not_validated"
    d["declarations"]["clock"]="unknown"
    invalid=run("strategy",meta=json.dumps(d).encode())
    assert any(x["code"]=="metadata_declaration_invalid" and x["known_fields"]==["clock"] for x in invalid["diagnostics"])
    d=json.loads(metadata("forecast"))
    del d["declarations"]["horizon_minutes"]
    r=run("forecast",meta=json.dumps(d).encode())
    assert any(x["known_fields"]==["horizon_minutes"] for x in r["diagnostics"])


def test_fill_syntax_only_and_metadata_conflict():
    doc=json.loads(SOURCES["fill"].read_bytes())
    doc["fills"][0]["price"]=1.2
    # Floating JSON tokens rejected before any reconciliation; diagnostic no raw.
    r=run("fill",json.dumps(doc).encode())
    assert "json_noninteger_number" in codes(r)
    doc=json.loads(SOURCES["fill"].read_bytes())
    doc["fills"][0]["timestamp"]="bad-time"
    r=run("fill",json.dumps(doc).encode())
    assert "invalid_field_type_or_text" in codes(r)
    doc=json.loads(SOURCES["portfolio"].read_bytes())
    doc["holding_basis"]="wrong"
    r=run("portfolio",json.dumps(doc).encode())
    assert "metadata_source_conflict" in codes(r)


def test_independent_pins_and_receipt_replay():
    source=SOURCES["strategy"].read_bytes()
    meta=metadata("strategy")
    kwargs=dict(expected_family="strategy",metadata=meta,expected_source_sha256=pin(source),
                expected_metadata_sha256=pin(meta))
    r=p.inspect_source(source,**kwargs)
    assert r["source"]["pin_status"]==r["metadata"]["pin_status"]=="matched_byte_identity_only"
    receipt=p.receipt_bytes(source,**kwargs)
    assert receipt==p.receipt_bytes(source,**kwargs)
    assert pin(source).encode() not in receipt and pin(meta).encode() not in receipt
    assert p.verify_receipt(receipt,source,expected_receipt_sha256=pin(receipt),**kwargs)["verified"]
    r=p.inspect_source(source,**{**kwargs,"expected_source_sha256":"0"*64})
    assert "pin_invalid_or_mismatch" in codes(r) and r["detected_family"]=="unknown"
    assert "pin_invalid_or_mismatch" in codes(p.inspect_source(source,**{**kwargs,"expected_metadata_sha256":"0"*64}))
    with pytest.raises(ValueError):
        p.verify_receipt(receipt+b" ",source,expected_receipt_sha256=pin(receipt+b" "),**kwargs)


def test_cli_private_no_overwrite(tmp_path):
    f=SOURCES["strategy"]
    meta=FIX/"import_preflight_strategy_metadata_synthetic.json"
    cmd=[sys.executable,"-B",str(ROOT/"scripts/preflight_private_import.py"),"--family","strategy",
         "--source",str(f),"--metadata",str(meta),"--expected-source-sha256",pin(f.read_bytes()),
         "--expected-metadata-sha256",pin(meta.read_bytes())]
    dest=tmp_path/"private.json"
    one=subprocess.run(cmd+["--write-receipt",str(dest)],capture_output=True,check=True)
    two=subprocess.run(cmd,capture_output=True,check=True)
    assert one.stdout==two.stdout==dest.read_bytes()
    assert subprocess.run(cmd+["--write-receipt",str(dest)],capture_output=True).returncode==2
    verified=subprocess.run(cmd+["--verify-receipt",str(dest),"--expected-receipt-sha256",pin(one.stdout)],
                            capture_output=True,check=True)
    assert json.loads(verified.stdout)["verified"]


def test_fill_actionable_duplicate_sequence_and_window_without_replay(monkeypatch):
    monkeypatch.setattr(p.fill,"reconcile",lambda *a,**k:pytest.fail("unexpected replay"))
    doc=json.loads(SOURCES["fill"].read_bytes())
    doc["fills"][1]["fill_id"]=doc["fills"][0]["fill_id"]
    doc["fills"][1]["sequence"]=9
    doc["fills"][1]["timestamp"]=doc["opening"]["timestamp"]
    doc["instruments"].append(doc["instruments"][0])
    r=run("fill",json.dumps(doc).encode())
    assert {"duplicate_record_identity","fill_sequence_mismatch","fill_order_or_window"}<=codes(r)
    assert r["shape_status"]=="blocked"
    assert doc["fills"][0]["fill_id"] not in json.dumps(r)
