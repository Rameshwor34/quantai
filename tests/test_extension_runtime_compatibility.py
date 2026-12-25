"""Runtime release comparison: bounded exact-source and metadata regression."""
from __future__ import annotations

import copy
import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from quantai_api import recipe_cli
from quantai_api import runtime_compatibility as rc
from quantai_api.offline_client import ClientContractError


def fixture():
    counts = (858, 33, 680, 111, 0)
    statuses = (200, 200, 200, 422, 304)
    rows = []
    for i, case in enumerate(rc._CASES):
        digest = hashlib.sha256(str(i).encode()).hexdigest() if i != 4 else rc._sha(b"")
        rows.append({
            "case": case, "state": "verified", "status": statuses[i], "body_sha256": digest,
            "body_bytes": counts[i], "stable_metadata_sha256": "1"*64,
            "evidence_level": "no_body" if i == 4 else "typed_known_fields",
            "etag": '"' + digest + '"' if i == 0 else None,
        })
    rows[4]["etag"] = rows[0]["etag"]
    return {
        "commit": "a"*40, "source_sha256": "1"*64, "source_file_count": 2,
        "source_bytes": 10, "fixture_sha256": "2"*64, "fixture_bytes": 20,
        "schema_sha256": "3"*64, "dependencies": {name:"1.2" for name in (
            "fastapi","starlette","pydantic","httpx","numpy","pandas","scipy","mangum")},
        "python_version":"3.12.10", "observations":rows,
    }


def test_exact_metadata_comparison_and_drift():
    prior = fixture()
    current = copy.deepcopy(prior)
    current.update(commit="b"*40, source_sha256="5"*64)
    report = rc.compare_captures(prior, current)
    assert report["counts"] == {"unchanged":5,"difference":0,"unavailable":0}
    assert report["all_expected_statuses_met"]
    assert report["drift"]["source_sha256"] and not report["drift"]["fixture_sha256"]
    result = rc.verify_runtime_report(report)
    assert result["metadata_integrity_verified"] and not result["raw_response_reverified"]
    assert not result["execution_authenticity_verified"]
    assert report == rc.compare_captures(prior, current)


def test_differing_bytes_and_header_metadata_are_not_equivalent():
    prior = fixture()
    current = copy.deepcopy(prior)
    current["observations"][1]["body_sha256"] = "6"*64
    current["observations"][1]["stable_metadata_sha256"] = "7"*64
    report = rc.compare_captures(prior, current)
    assert report["counts"] == {"unchanged":4,"difference":1,"unavailable":0}
    assert report["comparisons"][1]["changed_fields"] == ["body_sha256","stable_metadata_sha256"]


def test_unavailable_is_not_equal_even_on_both_sides():
    prior = fixture()
    prior["observations"][2] = {"case": "operating_cost", "state":"unavailable"}
    report = rc.compare_captures(prior, prior)
    assert report["counts"] == {"unchanged":4,"difference":0,"unavailable":1}
    assert not report["all_expected_statuses_met"]


def test_equal_unexpected_errors_fail_expected_status_gate():
    source = fixture()
    source["observations"][1]["status"] = 503
    result = rc.compare_captures(source, source)
    assert result["counts"]["unchanged"] == 5
    assert not result["all_expected_statuses_met"]


def test_dependencies_incomparable():
    a = fixture()
    b = copy.deepcopy(a)
    b["dependencies"]["httpx"] = "9.0"
    assert rc.compare_captures(a,b)["counts"]["unavailable"] == 5


@pytest.mark.parametrize("mutation", [
    lambda x:x.update(commit="HEAD"),
    lambda x:x.update(source_sha256="not-digest"),
    lambda x:x.update(source_file_count=True),
    lambda x:x["observations"][4].update(etag='"'+"a"*64+'"'),
    lambda x:x["observations"][4].update(body_bytes=3),
    lambda x:x["observations"][1].update(raw_response="unsafe"),
    lambda x:x["observations"][1].update(body_bytes=rc.MAX_WITNESS_BYTES+1),
    lambda x:x["observations"].reverse(),
    lambda x:x["dependencies"].update(secret="private"),
])
def test_capture_malformed(mutation):
    bad = fixture()
    mutation(bad)
    with pytest.raises(ClientContractError):
        rc.compare_captures(bad, fixture())


def test_report_tamper():
    report = rc.compare_captures(fixture(), fixture())
    report["counts"]["unchanged"] = 4
    with pytest.raises(ClientContractError):
        rc.verify_runtime_report(report)


def test_source_admission_rejects_arbitrary_revision(tmp_path):
    with pytest.raises(ClientContractError):
        rc._extract(tmp_path, "HEAD", tmp_path)


def test_exact_blob_extraction_of_local_head(tmp_path):
    repo = Path(__file__).resolve().parents[1]
    def git(*args):
        return subprocess.check_output(["git","-C",str(repo),*args], timeout=60)
    try:
        commit = git("rev-parse","HEAD").decode().strip()
    except (OSError, subprocess.SubprocessError):
        pytest.skip("local Git object store unavailable")
    provenance = rc._extract(repo, commit, tmp_path)
    for path in rc._FIXTURES:
        assert (tmp_path/path).read_bytes() == git("show",f"{commit}:{path}")
    assert provenance["source_file_count"] > 5
    assert provenance["commit"] == commit


def test_cli_requires_flag_and_verifies_aggregate(monkeypatch, tmp_path, capsys):
    def forbidden(*args):
        pytest.fail("execution without explicit action")
    monkeypatch.setattr(recipe_cli, "compare_releases", forbidden)
    assert recipe_cli.main(["runtime-release-compare","--prior","a"*40,"--current","b"*40]) == 2
    capsys.readouterr()
    report = rc.compare_captures(fixture(), fixture())
    path = tmp_path/"report.json"
    path.write_text(json.dumps(report))
    assert recipe_cli.main(["runtime-release-verify","--input",str(path)]) == 0
    assert json.loads(capsys.readouterr().out)["metadata_integrity_verified"]
