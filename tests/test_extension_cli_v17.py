"""New installed read-only verification commands and explicit trust boundaries."""
import hashlib
import json
from pathlib import Path

import pytest

from quantai.cli import main

ROOT=Path(__file__).resolve().parents[1]
GRAPH_SHA="f8f948f786ffddf24a85958f932f2c6161e834bc75f43d41874539613af82460"
INVENTORY_SHA="e02996b00f8691a64b61b0a4594db6c6b37a1daf855e137ee3415419cf15dfc0"
REV="8864f559d0917a9b36efa428c5119e7454697f35"


def test_packaged_graph_and_inventory_verification(capsys):
    assert main(["verify-graph-summary",str(ROOT/"reports/registered_graph_replay_summary.json"),"--expected-sha256",GRAPH_SHA])==0
    graph=json.loads(capsys.readouterr().out)
    assert graph["registered_pairs"]==30 and not graph["h3"]["post_drift"]["rejected_h3"]
    assert main(["verify-dependency-inventory",str(ROOT/"reports/dependency_inventory_cdx.json"),"--repo",str(ROOT),"--expected-sha256",INVENTORY_SHA])==0
    inventory=json.loads(capsys.readouterr().out)
    assert inventory["verified_exact_source_reproduction"] and inventory["python_components"]==112
    assert not inventory["formal_schema_validation"]


def test_packaged_npm_declared_lock_no_observation(capsys):
    assert main(["audit-npm-lock","--repo",str(ROOT),"--revision",REV])==0
    r=json.loads(capsys.readouterr().out)
    assert r["package_count"]==122 and r["observed_counts"] is None and r["edge_counts"]["lock_path_found"]==166


def test_packaged_synthetic_receipt_verify_without_raw_junit(tmp_path,capsys):
    def suite(n):
        return {"tests":n,"passed":n,"failures":0,"errors":0,"skipped":0,
                "suite_count":1,"duration_seconds":0.1,"junit_sha256":"a"*64,"junit_bytes":50}
    body={"schema":"quantai-test-validation-v1","revision":"b"*40,"declared_profile":"targeted-smoke","passing_report":True,
          "scope":"synthetic fixture only","suites":{"unit":2,"leakage":6},"total_tests":8,"total_passed":8,"total_skipped":0}
    body["suites"]={k:suite(n) for k,n in body["suites"].items()}
    body["content_sha256"]=hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
    p=tmp_path/"synthetic.json"
    p.write_text(json.dumps(body),encoding="utf-8")
    digest=hashlib.sha256(p.read_bytes()).hexdigest()
    assert main(["verify-test-receipt",str(p),"--expected-sha256",digest])==0
    r=json.loads(capsys.readouterr().out)
    assert r["verified"] and not r["unit_xml_verified"] and not r["leakage_xml_verified"]
    with pytest.raises(ValueError,match="pinned validation"):
        main(["verify-test-receipt",str(p),"--expected-sha256","0"*64])


@pytest.mark.parametrize("argv",[["verify-graph-summary","a"],["verify-test-receipt","a"],["verify-dependency-inventory","a","--expected-sha256","0"*64],["audit-npm-lock","--repo","a"],["audit-npm-lock","--repo","a","--revision",REV,"--observe"]])
def test_new_commands_require_explicit_safe_arguments(argv):
    with pytest.raises(SystemExit) as exc:
        main(argv)
    assert exc.value.code==2


def test_pinned_graph_digest_failure(capsys):
    with pytest.raises(ValueError,match="digest differs"):
        main(["verify-graph-summary",str(ROOT/"reports/registered_graph_replay_summary.json"),"--expected-sha256","0"*64])
    assert capsys.readouterr().out==""
