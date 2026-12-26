"""Static private report privacy, receipt integrity and semantic HTML contracts."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

from quantai.paper.model import canonical
from quantai.research.private_project_html_review import (
    render_review,
    verify_review,
    write_review,
)
from quantai.research.private_validation_project import INPUT_SCHEMA, run_project

ROOT=Path(__file__).resolve().parents[1]
FORECAST=ROOT/"tests/fixtures/external_forecasts_synthetic.txt"
PORTFOLIO=ROOT/"scripts/fixtures/private_portfolio_intake_demo.json"
RETURNS=b"date,strategy_return,benchmark_return,turnover\n2024-01-02,0.02,0.01,0.5\n2024-01-03,-0.01,0,1\n"


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def store_manifest(path,value):
    raw=canonical(value)+b"\n"
    path.write_bytes(raw)
    return sha(raw)


@pytest.fixture
def witness(tmp_path):
    rows=[
        ("secret-strategy","strategy","private-returns.csv",RETURNS,{"basis":"gross","clock":"business_daily"}),
        ("secret-forecast","forecast","private-forecast.csv",FORECAST.read_bytes(),
         {"horizon_minutes":60,"as_of_utc":"2024-01-17T02:00:00Z","block_length_issue_clusters":3}),
        ("secret-portfolio","portfolio","private-holdings.json",PORTFOLIO.read_bytes(),
         {"mode":"offline-valuation","holding_basis":"fixed_long_only_no_liabilities"}),
    ]
    items=[]
    for id_,kind,file,raw,dec in rows:
        (tmp_path/file).write_bytes(raw)
        items.append({"id":id_,"kind":kind,"file":file,"sha256":sha(raw),"declarations":dec})
    manifest={
        "schema":INPUT_SCHEMA,"items":items,"lineage":{
            "secret-strategy":["customer-authorized-data","unknown-private-feed"],
            "customer-authorized-data":[],"unknown-private-feed":[],
            "secret-forecast":["binance-vision"],"binance-vision":[],
            "secret-portfolio":["synthetic-fixture"],"synthetic-fixture":[],
        },
    }
    path=tmp_path/"private-manifest.json"
    pin=store_manifest(path,manifest)
    out=tmp_path/"result"
    run=run_project(path,pin,out)
    return tmp_path,path,pin,out,run["project_run_sha256"],manifest


class Inspect(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags=[]
        self.attrs=[]
        self.heading_text=[]
        self.current=None
        self.text=[]
    def handle_starttag(self,tag,attrs):
        self.tags.append(tag)
        self.attrs.extend((tag,k,v) for k,v in attrs)
        if tag in ("h1","h2","h3"):
            self.current=tag
    def handle_endtag(self,tag):
        if tag==self.current:
            self.current=None
    def handle_data(self,data):
        self.text.append(data)
        if self.current:
            self.heading_text.append((self.current,data))


def test_aggregate_default_static_semantics_privacy(witness):
    p,m,pin,out,run_pin,_=witness
    raw=render_review(out,run_pin)
    assert raw==render_review(out,run_pin)
    assert b"Aggregate-only integrity review" in raw
    assert b"it did not reread or recompute the original private inputs" in raw
    assert b"Privacy-reduced view" in raw
    for secret in (str(p).encode(),b"secret-strategy",b"private-holdings",b"unknown-private-feed",
                   b"2024-01",b"USD",b"SYN_A",b"0.3632407",b"20700",b"brier",pin.encode(),run_pin.encode()):
        assert secret not in raw
    h=Inspect()
    h.feed(raw.decode())
    assert h.tags.count("h1")==1
    assert ("h2","Returns validation") in h.heading_text
    assert ("h2","Probability forecast validation") in h.heading_text
    assert ("h2","Fixed-basket portfolio snapshot") in h.heading_text
    assert h.tags.count("caption")==h.tags.count("table")
    assert h.tags.count("thead")==h.tags.count("table")
    assert not set(h.tags)&{"script","link","iframe","img","object","embed","form"}
    assert not any(k in ("src","href","action","srcset") or k.startswith("on") for _,k,_ in h.attrs)
    assert ("html","lang","en") in h.attrs
    assert b"@media print" in raw and b"@media(max-width:36rem)" in raw
    assert b"default-src 'none'" in raw


def test_source_recomputation_mode_and_metrics_explicit(witness):
    _,m,pin,out,run_pin,_=witness
    raw=render_review(out,run_pin,original_manifest=m,original_pin=pin,include_metrics=True)
    assert b"Original pinned sources recomputed" in raw
    assert b"Sensitive metrics included by explicit opt-in" in raw
    assert b"Model Brier score" in raw and b"0.36324074" in raw
    assert b"Complete marked NAV (declared base minor units)" in raw and b">20700<" in raw
    assert b"secret-forecast" not in raw and pin.encode() not in raw
    with pytest.raises(ValueError):
        render_review(out,run_pin,original_manifest=m)
    with pytest.raises(ValueError):
        render_review(out,run_pin,original_pin=pin)
    with pytest.raises(ValueError):
        render_review(out,run_pin,include_metrics=1)


def test_original_sources_not_read_unless_opted_in(witness):
    p,m,pin,out,run_pin,_=witness
    default=render_review(out,run_pin)
    (p/"private-returns.csv").unlink()
    assert render_review(out,run_pin)==default
    with pytest.raises(OSError):
        render_review(out,run_pin,original_manifest=m,original_pin=pin)


def test_exact_pin_no_overwrite_and_html_tamper(witness):
    p,m,pin,out,run_pin,_=witness
    dst=p/"report.html"
    result=write_review(dst,out,run_pin)
    assert result["verified"] and not result["financial_metrics_included"]
    data=dst.read_bytes()
    assert verify_review(dst,sha(data),out,run_pin)["verified"]
    with pytest.raises(FileExistsError):
        write_review(dst,out,run_pin)
    with pytest.raises(ValueError,match="outside"):
        write_review(out/"report.html",out,run_pin)
    with pytest.raises(ValueError,match="safe"):
        write_review(p/"bad.html.js",out,run_pin)
    with pytest.raises(ValueError,match="exact"):
        verify_review(dst,sha(data),out,run_pin,include_metrics=True)
    tampered=data.replace(b"<head>",b"<head><script>alert(1)</script>",1)
    dst.write_bytes(tampered)
    with pytest.raises(ValueError,match="exact"):
        verify_review(dst,sha(tampered),out,run_pin)


def reseal_completion(out,mutate):
    path=out/"project-run.json"
    value=json.loads(path.read_bytes())
    value.pop("project_run_content_sha256")
    mutate(value)
    value["project_run_content_sha256"]=sha(canonical(value))
    return store_manifest(path,value)


@pytest.mark.parametrize("mutate",[
    lambda v:v.update(scope='<img src="https://mal.invalid">'),
    lambda v:v["items"][0].update(receipt_file="../private-forecast.csv"),
    lambda v:v["items"][0]["withholding_or_scope_status"].update(uncertainty="<script>x</script>"),
    lambda v:v["items"][0]["counts"].update(count=100),
    lambda v:v["items"][0]["declared_source_classes"].update({"<a href='https://mal.invalid'>":1}),
    lambda v:v["authorization"].update(actual_orders=True),
    lambda v:v["items"][0].update(source_authenticity_verified=1),
    lambda v:v.update(declared_unique_source_classes={"synthetic-fixture":1}),
])
def test_resealed_manifest_injection_or_false_claim_rejected(witness,mutate):
    _,_,_,out,_,_=witness
    new=reseal_completion(out,mutate)
    with pytest.raises(ValueError):
        render_review(out,new)


def test_resealed_portfolio_native_metrics_inconsistent(witness):
    _,_,_,out,_,_=witness
    p=out/"portfolio-receipt.json"
    val=json.loads(p.read_bytes())
    val.pop("content_sha256")
    val["complete_portfolio"]["currency_value_hhi"]={"numerator":"1","denominator":"1"}
    val["content_sha256"]=sha(canonical(val))
    raw=canonical(val)+b"\n"
    p.write_bytes(raw)
    def mutate(v):
        r=next(x for x in v["items"] if x["kind"]=="portfolio")
        r.update(receipt_sha256=sha(raw),receipt_bytes=len(raw),internal_content_sha256=val["content_sha256"])
    run=reseal_completion(out,mutate)
    with pytest.raises(ValueError,match="arithmetic"):
        render_review(out,run,include_metrics=True)


def test_incomplete_portfolio_metrics_withheld(witness):
    p,m,_,_,_,manifest=witness
    manifest["items"]=[r for r in manifest["items"] if r["kind"]=="portfolio"]
    manifest["lineage"]={"secret-portfolio":["synthetic-fixture"],"synthetic-fixture":[]}
    f=p/"private-holdings.json"
    obj=json.loads(f.read_bytes())
    obj["positions"][0]["mark"]=None
    data=canonical(obj)+b"\n"
    f.write_bytes(data)
    manifest["items"][0]["sha256"]=sha(data)
    pin=store_manifest(m,manifest)
    out=p/"incomplete"
    run=run_project(m,pin,out)
    raw=render_review(out,run["project_run_sha256"],include_metrics=True)
    assert b"Incomplete snapshot: whole-portfolio value withheld" in raw
    assert raw.count(b"Withheld / undefined") == 2


def test_inventory_and_pin_fail_closed(witness):
    _,_,_,out,run_pin,_=witness
    with pytest.raises(ValueError,match="pin"):
        render_review(out,"0"*64)
    (out/"extra.html").write_text("unexpected")
    with pytest.raises(ValueError,match="inventory"):
        render_review(out,run_pin)


def test_cli_private_error_redaction(witness):
    p,m,pin,out,run_pin,_=witness
    base=[sys.executable,"-I","-S","-B",str(ROOT/"scripts/render_private_project_review.py")]
    flags=["--directory",str(out),"--expected-project-run-sha256",run_pin]
    dst=p/"report.html"
    res=subprocess.run(base+["create",*flags,"--out",str(dst)],capture_output=True,check=True)
    result=json.loads(res.stdout)
    check=subprocess.run(base+["verify",*flags,"--html",str(dst),"--expected-html-sha256",result["html_sha256"]],
                         capture_output=True,check=True)
    assert json.loads(check.stdout)["verified"]
    fail=subprocess.run(base+["create",*flags,"--out",str(dst)],capture_output=True,check=False)
    assert fail.returncode==2 and fail.stderr.strip()==b'{"error":"private_html_review_rejected"}'
