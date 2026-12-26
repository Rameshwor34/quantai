"""Generated pilot end-to-end inventory, pin and local-only contracts."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from dataclasses import replace

import pytest

from quantai.research import pilot_onboarding as pilot


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


@pytest.fixture(scope="module")
def composed():
    return pilot.compose()


def test_six_native_receipts_and_classifications(composed):
    files, manifest = composed
    decoded = json.loads(manifest)
    assert len(files) == decoded["workflow_count"] == 6
    assert decoded["schema"] == pilot.SCHEMA
    assert not any(decoded["authorization"].values())
    assert decoded["checklist"]["customer_workflow_acceptance"] == "not_run"
    assert decoded["checklist"]["commercial_eligibility_review"] == "not_run"
    rows = {r["demo"]: r for r in decoded["workflows"]}
    assert [rows[k]["counts"]["count"] for k in ("strategy", "forecast", "paper", "valuation", "portfolio", "quote")] == [6, 33, 18, 2, 3, 26]
    for demo in pilot.DEMOS:
        raw = files[demo.receipt_name]
        row = rows[demo.name]
        assert row["receipt_sha256"] == sha(raw)
        assert row["receipt_schema"] == demo.receipt_schema
        assert row["same_runtime_native_replay_verified"] is True
        assert row["generated_summary_checks_passed"] is True
        if demo.exact_reference_required:
            assert row["reference_bytes_match"] is True
    assert len({r["counts"]["count_unit"] for r in decoded["workflows"]}) == 6
    for private in (b"2024-01", b"2026-01", b"DEMO_CSV", b"event_at", b"ending_bid_nav_cents",
                    b"nav_base_minor", b"calibration_bins", b"brier", b"symbol", b"source_streams"):
        assert private not in manifest


def test_output_exact_and_recompute(tmp_path, composed):
    files, manifest = composed
    out = tmp_path/"fresh-pilot"
    result = pilot.run_pilot(out)
    assert result["verified"] and result["actual_orders"] == 0
    assert {p.name for p in out.iterdir()} == {*files, pilot.MANIFEST}
    assert (out/pilot.MANIFEST).read_bytes() == manifest
    for name, data in files.items():
        assert (out/name).read_bytes() == data
    assert pilot.verify_pilot(out,sha(manifest))["verified"]
    with pytest.raises(FileExistsError):
        pilot.run_pilot(out)
    with pytest.raises(ValueError,match="pin"):
        pilot.verify_pilot(out,"0"*64)


@pytest.mark.parametrize("alteration",["extra","missing","tamper","manifest-resealed","directory"])
def test_inventory_and_resealed_tamper(tmp_path, alteration):
    out=tmp_path/"pilot"
    result=pilot.run_pilot(out)
    manifest=out/pilot.MANIFEST
    pin=result["manifest_sha256"]
    if alteration=="extra":
        (out/"unrelated.json").write_text("{}")
    elif alteration=="missing":
        (out/"quote-receipt.json").unlink()
    elif alteration=="tamper":
        target=out/"forecast-receipt.json"
        target.write_bytes(target.read_bytes()+b" ")
    elif alteration=="manifest-resealed":
        value=json.loads(manifest.read_bytes())
        value.pop("manifest_content_sha256")
        value["authorization"]["actual_orders"]=True
        value["manifest_content_sha256"]=sha(pilot.canonical(value))
        raw=pilot.canonical(value)+b"\n"
        manifest.write_bytes(raw)
        pin=sha(raw)
    else:
        (out/"quote-receipt.json").unlink()
        (out/"quote-receipt.json").mkdir()
    with pytest.raises(ValueError):
        pilot.verify_pilot(out,pin)


def test_source_pin_mismatch_before_output(monkeypatch,tmp_path):
    demo=pilot.DEMOS[0]
    monkeypatch.setattr(pilot,"DEMOS",(replace(demo,input_sha256="0"*64),))
    out=tmp_path/"pilot"
    with pytest.raises(ValueError,match="source pin"):
        pilot.run_pilot(out)
    assert not out.exists()


def test_native_reference_and_float_policy(composed):
    files,_=composed
    strategy=pilot.DEMOS[0]
    # Known platform reference mismatch is disclosed, not equated to byte equality.
    row=pilot._inspect(replace(strategy,reference_sha256="0"*64),files[strategy.receipt_name])
    assert not row["reference_bytes_match"]
    assert row["generated_summary_checks_passed"]
    paper=pilot.DEMOS[2]
    with pytest.raises(ValueError,match="exact arithmetic"):
        pilot._inspect(replace(paper,reference_sha256="0"*64),files[paper.receipt_name])
    # Even a correctly re-sealed floating receipt must agree with summary anchors.
    value=json.loads(files[strategy.receipt_name])
    value.pop(strategy.digest_field)
    value["strategy"]["total_return"]=0.95
    value[strategy.digest_field]=sha(pilot.canonical(value))
    with pytest.raises(ValueError,match="oracle"):
        pilot._inspect(strategy,pilot.canonical(value)+b"\n")


def test_safe_output_and_partial_no_completion(tmp_path,monkeypatch):
    out=tmp_path/"exists"
    out.mkdir()
    sentinel=out/"untouched.txt"
    sentinel.write_text("keep")
    with pytest.raises(FileExistsError):
        pilot.run_pilot(out)
    assert sentinel.read_text()=="keep"
    with pytest.raises(ValueError,match="basename"):
        pilot.run_pilot(tmp_path/"COM1")
    with pytest.raises(ValueError,match="ignored artifacts"):
        pilot._output_path(pilot.ROOT/"scripts"/"new-publish-path")
    orig=pilot.write_receipt
    def fail_second(path,blob):
        if path.name=="forecast-receipt.json":
            raise OSError("simulated interrupted write")
        orig(path,blob)
    monkeypatch.setattr(pilot,"write_receipt",fail_second)
    partial=tmp_path/"partial"
    with pytest.raises(OSError):
        pilot.run_pilot(partial)
    assert partial.exists() and not (partial/pilot.MANIFEST).exists()
    assert (partial/"strategy-receipt.json").exists()
    with pytest.raises(ValueError):
        pilot.verify_pilot(partial,"0"*64)


def test_fixed_literal_admission_rejects_ambiguous_source(tmp_path,monkeypatch):
    demo=pilot.DEMOS[0]
    path=tmp_path/demo.source
    path.parent.mkdir(parents=True)
    shutil.copyfile(pilot.ROOT/demo.source,path)
    monkeypatch.setattr(pilot,"ROOT",tmp_path)
    old=path.read_bytes()
    path.write_bytes(old+b'\nexport const DEMO_CSV = "evil";\n')
    with pytest.raises(ValueError,match="uniquely"):
        pilot._input_bytes(demo)


def test_independent_replay_nondeterministic_fail_before_output(monkeypatch,tmp_path):
    original=pilot._execute
    count=0
    def mutate_second(demo):
        nonlocal count
        count+=1
        size,raw=original(demo)
        return size,raw+(b" " if count==2 else b"")
    monkeypatch.setattr(pilot,"_execute",mutate_second)
    out=tmp_path/"pilot"
    with pytest.raises(ValueError,match="re-execution"):
        pilot.run_pilot(out)
    assert not out.exists()


def test_cli_offline_run_verify_and_redacted_failure(tmp_path):
    out=tmp_path/"pilot"
    args=[sys.executable,"-I","-B",str(pilot.ROOT/"scripts/run_generated_onboarding_pilot.py")]
    run=subprocess.run(args+["run","--out",str(out)],capture_output=True,check=True)
    pin=json.loads(run.stdout)["manifest_sha256"]
    verify=subprocess.run(args+["verify","--directory",str(out),"--expected-manifest-sha256",pin],capture_output=True,check=True)
    assert json.loads(verify.stdout)["verified"]
    fail=subprocess.run(args+["run","--out",str(out)],capture_output=True,check=False)
    assert fail.returncode==2 and fail.stderr.strip()==b'{"error":"generated_pilot_rejected"}'
