import json

import pytest

from quantai.research import generated_evaluator_challenges as c


@pytest.fixture
def source(tmp_path):
    root=tmp_path/"journey"
    jp=c.journey.create(root)["completion_sha256"]
    report=tmp_path/"overview.html"
    rp=c.overview.create(root,jp,report)["report_sha256"]
    return root,jp,report,rp


def test_actual_eight_controls_and_source_unchanged(source,tmp_path):
    before=c.journey.inventory(source[0],True)
    result=c.create(*source,tmp_path/"out")
    out=tmp_path/"out"
    doc=json.loads((out/c.JSON).read_bytes())
    assert doc["technical_gates_completed"]==8
    assert [r["id"] for r in doc["gates"]]==[x[0] for x in c.GATES]
    assert all(r["outcome"]=="passed_generated_technical_control" for r in doc["gates"])
    assert doc["observed_human_evaluations"]==0 and doc["measured_customer_time"] is None
    assert doc["actual_buyer_acceptance"]=="not_established"
    assert not any(doc["authorization"].values())
    assert not result["external_sharing_cleared"]
    assert c.journey.inventory(source[0],True)==before
    assert c.paths._sha(source[2].read_bytes())==source[3]


def test_repeat_and_optional_private_proof(source,tmp_path):
    a,b=tmp_path/"a",tmp_path/"b"
    r=c.create(*source,a)
    assert c.create(*source,b,True)["result_sha256"]==r["result_sha256"]
    assert (a/c.JSON).read_bytes()==(b/c.JSON).read_bytes()
    assert (a/c.HTML).read_bytes()==(b/c.HTML).read_bytes()
    assert set(x.name for x in a.iterdir())=={c.JSON,c.HTML}
    proof=json.loads((b/c.PROOF).read_bytes())
    assert proof["source_completion_sha256"]==source[1] and proof["overview_sha256"]==source[3]
    for n in (c.JSON,c.HTML):
        raw=(a/n).read_bytes()
        assert source[1].encode() not in raw and source[3].encode() not in raw
        assert b"2026-01-02" not in raw and b"0.019494" not in raw
    assert c.verify(*source,a,r["result_sha256"])["verified"]
    assert c.verify(*source,b,r["result_sha256"],True)["verified"]
    with pytest.raises(ValueError):
        c.verify(*source,b,r["result_sha256"],False)
    with pytest.raises(FileExistsError):
        c.create(*source,a)


@pytest.mark.parametrize("rel", ["inputs/ledger.txt","status/jobs-status.csv","backup.zip","restored/job-run.json"])
def test_original_mutation_not_accepted(source,tmp_path,rel):
    file=source[0]/rel
    file.write_bytes(file.read_bytes()+b"mutated")
    out=tmp_path/"refused"
    with pytest.raises(ValueError):
        c.create(*source,out)
    assert not out.exists()


def test_wrong_source_report_and_report_tamper(source,tmp_path):
    out=tmp_path/"refused"
    with pytest.raises(ValueError):
        c.create(source[0],"0"*64,*source[2:],out)
    with pytest.raises(ValueError):
        c.create(*source[:3],"0"*64,out)
    source[2].write_bytes(source[2].read_bytes()+b"mutated")
    with pytest.raises(ValueError):
        c.create(*source,out)
    assert not out.exists()


def test_unexpected_negative_control_success_refused(source,tmp_path,monkeypatch):
    original=c.journey.archive.inspect

    def accept_modified(path,pin,**kw):
        if path.name=="damaged.zip":
            return {}
        return original(path,pin,**kw)

    monkeypatch.setattr(c.journey.archive,"inspect",accept_modified)
    out=tmp_path/"never"
    with pytest.raises(ValueError,match="unexpectedly accepted"):
        c.create(*source,out)
    assert not out.exists()


def test_negative_control_crash_not_counted():
    def wrong_failure():
        raise ValueError("unrelated failure")

    def io_failure():
        raise OSError("unrelated failure")

    with pytest.raises(ValueError,match="wrong rejection"):
        c.reject(wrong_failure,"expected")
    with pytest.raises(OSError):
        c.reject(io_failure,"expected")
    with pytest.raises(ValueError,match="unexpectedly accepted"):
        c.reject(lambda: None,"expected")


def test_report_inventory_tamper_and_wrong_result_pin(source,tmp_path):
    out=tmp_path/"out"
    r=c.create(*source,out)
    with pytest.raises(ValueError):
        c.verify(*source,out,"0"*64)
    (out/c.HTML).write_bytes(b"tampered")
    with pytest.raises(ValueError):
        c.verify(*source,out,r["result_sha256"])


def test_output_inside_source_refusal(source):
    with pytest.raises(ValueError):
        c.create(*source,source[0]/"forbidden")
