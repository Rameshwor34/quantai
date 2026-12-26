import io
import json
import zipfile

import pytest

from quantai.research import return_trial_support as c

REV="a"*40
AP="b"*64


@pytest.fixture
def case(tmp_path,monkeypatch):
    members={"START_RETURN_TRIAL.py":b"# generated test fixture\n","src/quantai/__init__.py":b"# source\n"}
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w") as z:
        for n,v in members.items():
            z.writestr(n,v)
    archive=tmp_path/"archive.zip"
    archive.write_bytes(stream.getvalue())
    monkeypatch.setattr(c.bundle,"verified_bytes",lambda *a:stream.getvalue())
    monkeypatch.setattr(c,"runtime",lambda:{"python_version":[3,12,10],"platform":"win32",
        "minimum_final_runtime_met":True,"isolated_stdlib_probe":"isolated_stdlib_probe_pass",
        "installed_or_changed":False})
    root=tmp_path/"extraction"
    return (tmp_path,REV,archive,AP,root),members


def populate(case):
    args,members=case
    root=args[-1]
    root.mkdir()
    for n,v in members.items():
        p=root/n
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(v)
    return root


def completed(case,monkeypatch):
    root=populate(case)
    data={"artifacts/trial-complete.json":b'{"synthetic":"completion"}\n',
          "artifacts/overview.html":b"<p>generated local fixture</p>"}
    for n,v in data.items():
        p=root/n
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(v)
    pin=c.paths._sha(data["artifacts/trial-complete.json"])
    monkeypatch.setattr(c,"fresh_reference",lambda members:({"completion_sha256":pin},data))
    return root,pin


def test_archive_untrusted_never_uses_source(case,monkeypatch):
    args,_=case
    def refused(*a):
        raise ValueError("capture pin mismatch")
    monkeypatch.setattr(c.bundle,"verified_bytes",refused)
    monkeypatch.setattr(c,"source_tree",lambda *a:pytest.fail("source touched"))
    result=c.inspect(*args)
    assert result["status"]=="archive_untrusted" and not result["archive_exact_committed_verified"]


def test_not_extracted_then_ready_then_partial(case,monkeypatch):
    args,_=case
    monkeypatch.setattr(c,"fresh_reference",lambda *a:pytest.fail("premature replay"))
    assert c.inspect(*args)["status"]=="not_extracted"
    root=populate(case)
    assert c.inspect(*args)["status"]=="ready_not_run"
    (root/"artifacts").mkdir()
    assert c.inspect(*args)["status"]=="partial_unverified"


def test_changed_source_never_replayed(case,monkeypatch):
    args,_=case
    root=populate(case)
    (root/"START_RETURN_TRIAL.py").write_bytes(b"untrusted")
    monkeypatch.setattr(c,"fresh_reference",lambda *a:pytest.fail("changed retained code ran"))
    assert c.inspect(*args)["status"]=="source_mismatch"


def test_unknown_source_file_refused(case):
    args,_=case
    root=populate(case)
    (root/"unexpected").write_bytes(b"extra")
    assert c.inspect(*args)["status"]=="source_mismatch"


def test_ready_runtime_failure_distinct(case,monkeypatch):
    args,_=case
    populate(case)
    r=c.runtime()
    r["isolated_stdlib_probe"]="isolated_stdlib_probe_failed"
    monkeypatch.setattr(c,"runtime",lambda:r)
    assert c.inspect(*args)["status"]=="runtime_unavailable"


def test_pinned_complete_and_default_redaction(case,monkeypatch,tmp_path):
    args,_=case
    _,pin=completed(case,monkeypatch)
    assert c.inspect(*args)["status"]=="completion_unpinned"
    assert c.inspect(*args,"0"*64)["status"]=="completion_pin_mismatch"
    result=c.inspect(*args,pin)
    assert result["status"]=="completed_reverified"
    assert result["trusted_fresh_replay_executed"] and result["retained_output_exact_reverified"]
    assert not any(result["authorization"].values())
    a,b=tmp_path/"a",tmp_path/"b"
    x=c.create(*args,pin,a)
    y=c.create(*args,pin,b,True)
    assert x["support_sha256"]==y["support_sha256"]
    assert c.verify(*args,pin,a,x["support_sha256"])["verified"]
    assert c.verify(*args,pin,b,y["support_sha256"],True)["verified"]
    for n in (c.JSON,c.HTML):
        raw=(a/n).read_bytes()
        assert REV.encode() not in raw and AP.encode() not in raw and pin.encode() not in raw
        assert b"overview.html" not in raw and b"synthetic" not in raw
    assert json.loads((b/c.PROOF).read_bytes())["declared_completion_pin"]==pin
    with pytest.raises(FileExistsError):
        c.create(*args,pin,a)


def test_output_mismatch_despite_valid_marker(case,monkeypatch):
    args,_=case
    root,pin=completed(case,monkeypatch)
    (root/"artifacts/overview.html").write_bytes(b"tampered")
    result=c.inspect(*args,pin)
    assert result["status"]=="retained_output_mismatch"
    assert result["trusted_fresh_replay_executed"] and not result["retained_output_exact_reverified"]


def test_unavailable_replay_not_tamper_verdict(case,monkeypatch):
    args,_=case
    _,pin=completed(case,monkeypatch)
    def unavailable(*a):
        raise ValueError("trusted subprocess failed")
    monkeypatch.setattr(c,"fresh_reference",unavailable)
    result=c.inspect(*args,pin)
    assert result["status"]=="replay_unavailable"
    assert not result["trusted_fresh_replay_executed"]


def test_extra_retained_output_refusal(case,monkeypatch):
    args,_=case
    root,pin=completed(case,monkeypatch)
    (root/"artifacts/extra.txt").write_bytes(b"unrecognized")
    assert c.inspect(*args,pin)["status"]=="retained_output_mismatch"


def test_support_state_change_requires_new_report(case,monkeypatch,tmp_path):
    args,_=case
    root,pin=completed(case,monkeypatch)
    out=tmp_path/"report"
    result=c.create(*args,pin,out)
    (root/"artifacts/overview.html").write_bytes(b"changed")
    with pytest.raises(ValueError,match="support state"):
        c.verify(*args,pin,out,result["support_sha256"])


def test_actual_runtime_import_probe():
    result=c.runtime()
    assert result["installed_or_changed"] is False
    assert len(result["python_version"])==3


def test_support_output_inside_extraction_refused(case):
    args,_=case
    root=populate(case)
    with pytest.raises(ValueError):
        c.create(*args,None,root/"new-support")
