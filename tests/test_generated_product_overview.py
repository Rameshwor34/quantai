from html.parser import HTMLParser

import pytest

from quantai.research import generated_product_overview as overview
from quantai.research import generated_return_journey as journey


@pytest.fixture
def source(tmp_path):
    folder = tmp_path/"journey"
    result = journey.create(folder)
    return folder, result["completion_sha256"]


class Audit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.attrs = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attrs.append((tag, dict(attrs)))


def test_native_generated_report_and_no_raw_source(source):
    body = overview.render(*source)
    for expected in (b"1.949400%", b"0.796686%", b"2.000000%", b"1.720829%",
                     b"33-file", b"generated data only", b"Do not send"):
        assert expected in body
    for forbidden in (b"2026-01-02", b"daily_simple_return", b"strategy.txt", b"0.01,0.1",
                      source[1].encode(), b"http://", b"https://"):
        assert forbidden not in body


def test_accessible_native_navigation_and_offline_structure(source):
    body = overview.render(*source).decode()
    audit = Audit()
    audit.feed(body)
    assert audit.tags.count("main")==1 and audit.tags.count("h1")==1
    assert audit.tags.count("summary")==3 and audit.tags.count("details")==3
    assert audit.tags.count("caption")==1 and audit.tags.count("th")==7
    assert not {"script","iframe","img","link","form","object","embed","video","audio"} & set(audit.tags)
    ids = {a["id"] for _,a in audit.attrs if "id" in a}
    for tag, attrs in audit.attrs:
        assert not any(k.startswith("on") for k in attrs)
        assert not any(k in attrs for k in ("src","srcset","action"))
        if tag=="a":
            assert attrs["href"].startswith("#") and attrs["href"][1:] in ids
        if "aria-labelledby" in attrs:
            assert attrs["aria-labelledby"] in ids
    assert ("html", {"lang":"en"}) in audit.attrs
    assert "default-src 'none'" in body
    assert "focus-visible" in body and "min(100%" in body
    assert "url(" not in overview.CSS and "@import" not in overview.CSS


def test_exact_replay_and_no_overwrite(source,tmp_path):
    output = tmp_path/"a.html"
    result = overview.create(*source,output)
    assert result==overview.create(*source,tmp_path/"b.html")
    assert overview.verify(*source,output,result["report_sha256"])["verified"]
    assert not result["external_sharing_cleared"]
    with pytest.raises(FileExistsError):
        overview.create(*source,output)
    with pytest.raises(ValueError):
        overview.verify(*source,output,"0"*64)
    output.write_bytes(output.read_bytes()+b"changed")
    with pytest.raises(ValueError):
        overview.verify(*source,output,result["report_sha256"])


@pytest.mark.parametrize("relative", ["direct/PRIVATE-native-strategy-receipt.json", "status/jobs-status.csv",
                                      "restored/job-run.json", "inputs/strategy.txt", "backup.zip"])
def test_tampered_source_blocks_report(source,tmp_path,relative):
    p=source[0]/relative
    p.write_bytes(p.read_bytes()+b"changed")
    out=tmp_path/"new.html"
    with pytest.raises(ValueError):
        overview.create(*source,out)
    assert not out.exists()


def test_wrong_journey_pin_and_inside_source_refusal(source,tmp_path):
    out=tmp_path/"bad.html"
    with pytest.raises(ValueError):
        overview.create(source[0],"0"*64,out)
    assert not out.exists()
    with pytest.raises(ValueError):
        overview.create(*source,source[0]/"new.html")
    with pytest.raises(ValueError):
        overview.create(*source,tmp_path/"unsafe.json")


def test_numeric_finite_and_strict_type():
    for v in (True,float("nan"),float("inf"),"0.1"):
        with pytest.raises(ValueError):
            overview._number(v)
