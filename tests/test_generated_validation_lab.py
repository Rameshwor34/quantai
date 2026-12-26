import io
import json
import zipfile
from html.parser import HTMLParser
from pathlib import Path

import pytest

from quantai.research import generated_validation_lab as lab


@pytest.fixture
def generated(tmp_path):
    root=tmp_path/"artifacts"
    root.mkdir()
    src=root/"journey"
    j=lab.journey.create(src)["completion_sha256"]
    o=lab.overview.create(src,j,root/"overview.html")["report_sha256"]
    source=lab.journey.inventory(src,True)
    return root,{"journey_sha256":j,"overview_sha256":o},source


def test_actual_six_failure_probes_and_clean_baseline(generated):
    root,complete,original=generated
    b=lab.probes(root,complete,original)
    assert b["strategy_compounded_percent"]=="1.949400"
    assert b["benchmark_compounded_percent"]=="0.796686"
    assert b["observations"]==4 and b["nominal_weekdays_omitted"]==1
    assert b["cost_scenarios"]==5 and b["native_same_receipt_reverified"]
    assert lab.journey.inventory(root/"journey",True)==original


def test_negative_control_cannot_count_wrong_reason():
    with pytest.raises(ValueError,match="unexpectedly accepted"):
        lab.rejected(lambda:None,"required")

    def wrong():
        raise ValueError("unrelated")

    with pytest.raises(ValueError,match="wrong reason"):
        lab.rejected(wrong,"expected")
    with pytest.raises(ValueError,match="unexpected SDK"):
        lab.rejected(wrong,"expected",code="pin_mismatch")


def test_actual_numeric_negative_control_failure_is_detected(generated,monkeypatch):
    root,complete,original=generated
    prior=lab.native.parse_paired_csv

    def bad(raw,**kw):
        if b"NaN" in raw:
            return None
        return prior(raw,**kw)

    monkeypatch.setattr(lab.native,"parse_paired_csv",bad)
    with pytest.raises(ValueError,match="unexpectedly accepted"):
        lab.probes(root,complete,original)


def test_exact_source_function_references(monkeypatch):
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w") as z:
        for name,module,_ in lab.REFS:
            z.writestr(name,Path(module.__file__).read_bytes().replace(b"\r\n",b"\n"))
    monkeypatch.setattr(lab.bundle,"verified_bytes",lambda *a:out.getvalue())
    refs=lab.source_refs(None,None,None,None)
    assert len(refs)==6 and all(v["first_line"]<v["last_line"] for v in refs)
    assert refs[0]["function"]=="PinnedBytes.__post_init__"


def test_changed_source_refuses_loaded_control_identity(monkeypatch):
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w") as z:
        for name,module,_ in lab.REFS:
            z.writestr(name,Path(module.__file__).read_bytes()+b"# changed")
    monkeypatch.setattr(lab.bundle,"verified_bytes",lambda *a:out.getvalue())
    with pytest.raises(ValueError,match="differs"):
        lab.source_refs(None,None,None,None)


def fixture_doc():
    refs=[{"file":n,"function":f,"first_line":1,"last_line":2} for n,_,f in lab.REFS]
    return {"schema":lab.SCHEMA,"source_revision":"a"*40,
            "baseline":{"observations":4,"nominal_weekdays_omitted":1,"strategy_compounded_percent":"1.949400",
                        "benchmark_compounded_percent":"0.796686","cost_scenarios":5},
            "controls":[{"id":i,"title":t,"mutation":m,"observed_refusal":r,"scope_limit":limit,
                         "code_reference":ref,"outcome":"observed_expected_refusal"} for
                        (i,t,m,r,_,limit),ref in zip(lab.CASES,refs,strict=True)],
            "authorization":dict(lab.AUTH)}


class Audit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags=[]
    def handle_starttag(self,tag,attrs):
        self.tags.append((tag,dict(attrs)))


def test_accessible_offline_reveal_structure():
    raw=lab.render(fixture_doc())
    parser=Audit()
    parser.feed(raw.decode())
    tags=[t for t,_ in parser.tags]
    assert tags.count("details")==6 and tags.count("summary")==6 and tags.count("h1")==1
    assert tags.count("caption")==1 and "main" in tags
    assert not {"script","iframe","img","link","form","object","embed"} & set(tags)
    for t,attrs in parser.tags:
        assert not any(k.startswith("on") or k in ("src","srcset") for k in attrs)
        if t=="a":
            assert attrs["href"]=="#main"
    assert b"default-src 'none'" in raw and b"focus-visible" in raw


def test_output_exact_repeat_and_no_overwrite(tmp_path,monkeypatch):
    root=tmp_path/"extraction"
    root.mkdir()
    support=tmp_path/"support"
    support.mkdir()
    args=(tmp_path,"a"*40,tmp_path/"archive.zip","b"*64,root,"c"*64,support,"d"*64)
    monkeypatch.setattr(lab,"compose",lambda *a:fixture_doc())
    a,b=tmp_path/"a",tmp_path/"b"
    result=lab.create(*args,a)
    assert lab.create(*args,b)==result
    assert lab.verify(*args,a,result["lab_sha256"])["verified"]
    assert not any(json.loads((a/lab.JSON).read_bytes())["authorization"].values())
    with pytest.raises(FileExistsError):
        lab.create(*args,a)
    with pytest.raises(ValueError):
        lab.verify(*args,a,"0"*64)
    with pytest.raises(ValueError):
        lab.create(*args,root/"never")
    (a/lab.HTML).write_bytes(b"changed")
    with pytest.raises(ValueError):
        lab.verify(*args,a,result["lab_sha256"])


def test_partial_support_no_probes(monkeypatch):
    monkeypatch.setattr(lab.support,"verify",lambda *a:{"verified":True,"status":"partial_unverified"})
    monkeypatch.setattr(lab,"source_refs",lambda *a:pytest.fail("partial evidence not allowed"))
    with pytest.raises(ValueError,match="complete generated support"):
        lab.compose(None,None,None,None,None,None,None,None)
