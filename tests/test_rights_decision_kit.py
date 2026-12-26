import json
import subprocess

import pytest

from quantai.paper.model import canonical
from quantai.research import rights_decision_kit as k
from quantai.research.release_preflight import FIXED_DOCS

REV = "a" * 40


def body(rev=REV, path="undecided", mode="owner_declared_review"):
    return {"schema": k.SCHEMA, "mode": mode, "revision": rev, "proposed_path": path,
            "gates": {name: {"state": "unknown", "private_evidence_sha256": None} for name in k.GATES}}


def exact(b):
    return k.parse(canonical(b), b["revision"])


def root(missing=True):
    return {"root_license_filename_status": "missing_root_license_file" if missing else "present_unreviewed",
            "root_notice_files": [], "python_project_license_declaration": "declared_legacy_text",
            "python_project_label": {"recognized_labels": ["MIT"]}, "npm_private_flag_declared": True}


def assert_withheld(result):
    assert all(v is False for v in result["authorization"].values())
    assert result["decision"].startswith("withheld")


@pytest.mark.parametrize("path", k.PLANS)
def test_all_paths_no_license(path):
    out = k.summarize(exact(body(path=path)), root())
    assert out["review_routes"]["root_license"]["decision_status"] == "missing_root_file_requires_resolution"
    assert out["independently_recomputed_git_facts"]["python_recognized_license_labels"] == ["MIT"]
    assert_withheld(out)


@pytest.mark.parametrize("mode", k.MODES)
def test_all_affirmative_not_clearance(mode):
    b = body(path="service_if_authorized", mode=mode)
    for name, row in b["gates"].items():
        row.update(state="owner_declaration" if name == "owner_decision" else "external_review_declared",
                   private_evidence_sha256="a"*64)
    out = k.summarize(exact(b), root())
    assert_withheld(out)
    assert out["review_routes"]["root_license"]["decision_status"] == "missing_root_file_requires_resolution"
    assert ("a"*64) not in k.html(out).decode()
    assert ("a"*64) not in str(out)


@pytest.mark.parametrize("gate", k.GATES)
def test_affirmative_needs_commitment(gate):
    b = body(path="transfer_if_authorized")
    b["gates"][gate]["state"] = "owner_declaration"
    with pytest.raises(ValueError):
        exact(b)


@pytest.mark.parametrize("state", ["unknown", "unresolved"])
def test_no_pointer_for_unresolved(state):
    b = body()
    b["gates"]["title"] = {"state": state, "private_evidence_sha256": "f"*64}
    with pytest.raises(ValueError):
        exact(b)


@pytest.mark.parametrize("bad", [True, 12, "approved", ["unknown"], {}])
def test_no_unsupported_state(bad):
    b = body()
    b["gates"]["title"]["state"] = bad
    with pytest.raises(ValueError):
        exact(b)


@pytest.mark.parametrize("field,value", [("mode", "actual_verified"), ("proposed_path", "licensed"),
                                        ("revision", "main"), ("schema", "other"), ("notes", "private data")])
def test_no_scope_or_free_text(field, value):
    b = body()
    b[field] = value
    with pytest.raises(ValueError):
        k.parse(canonical(b), REV)


@pytest.mark.parametrize("path", ["undecided", "defer"])
def test_no_authorize_unselected_scope(path):
    b = body(path=path)
    b["gates"]["owner_decision"] = {"state": "owner_declaration", "private_evidence_sha256": "a"*64}
    with pytest.raises(ValueError):
        exact(b)


@pytest.mark.parametrize("gate,state", [("owner_decision", "external_review_declared"),
                                         ("external_legal_review", "owner_declaration")])
def test_owner_and_legal_distinct(gate, state):
    b = body(path="transfer_if_authorized")
    b["gates"][gate] = {"state": state, "private_evidence_sha256": "a"*64}
    with pytest.raises(ValueError):
        exact(b)


def test_duplicate_json_and_size():
    for bad in (b'{"schema":1,"schema":2}', b"x"*(k.MAX_BYTES+1)):
        with pytest.raises(ValueError):
            k.parse(bad, REV)


def test_root_filename_no_grant():
    out = k.summarize(exact(body()), root(False))
    assert out["review_routes"]["root_license"]["decision_status"] == "evidence_missing_or_issue_unresolved"
    assert_withheld(out)


@pytest.fixture
def repo(tmp_path):
    r = tmp_path/"repo"
    r.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=r, check=True)
    for name in FIXED_DOCS:
        p = r/name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("synthetic placeholder", encoding="utf-8")
    (r/"pyproject.toml").write_text('[project]\nlicense = { text = "MIT" }\n', encoding="utf-8")
    p = r/"apps/web/package.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('{"private":true}', encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=r, check=True)
    subprocess.run(["git", "-c", "user.name=Synthetic Test", "-c", "user.email=test@example.invalid",
                    "commit", "-qm", "generated source"], cwd=r, check=True)
    rev = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=r).decode().strip()
    return r, rev


def test_true_git_exact_roundtrip(repo, tmp_path):
    local, rev = repo
    src = tmp_path/"checklist.json"
    src.write_bytes(canonical(body(rev)))
    pin = k.paths._sha(src.read_bytes())
    a, b = tmp_path/"out-a", tmp_path/"out-b"
    receipt = k.create(a, local, rev, src, pin)
    assert receipt == k.create(b, local, rev, src, pin)
    assert k.verify(a, receipt["private_proof_sha256"], local, rev, src, pin) == receipt
    found = json.loads((a/k.JSON).read_bytes())
    assert found["independently_recomputed_git_facts"]["root_license_filename_status"] == "missing_root_license_file"
    assert found["independently_recomputed_git_facts"]["python_recognized_license_labels"] == ["MIT"]
    assert rev not in str(found) and pin not in str(found)
    with pytest.raises(ValueError):
        k.create(a, local, rev, src, pin)
    (a/k.HTML).write_bytes(b"tampered")
    with pytest.raises(ValueError):
        k.verify(a, receipt["private_proof_sha256"], local, rev, src, pin)
    (b/"extra.txt").write_bytes(b"extra")
    with pytest.raises(ValueError):
        k.verify(b, receipt["private_proof_sha256"], local, rev, src, pin)


def test_git_uncommitted_license_not_counted(repo, tmp_path):
    local, rev = repo
    (local/"LICENSE").write_text("uncommitted placeholder", encoding="utf-8")
    src = tmp_path/"checklist.json"
    src.write_bytes(canonical(body(rev)))
    output = k.compose(local, rev, src, k.paths._sha(src.read_bytes()))
    assert json.loads(output[k.JSON])["independently_recomputed_git_facts"]["root_license_filename_status"] == "missing_root_license_file"


def test_bad_pin_no_output(repo, tmp_path):
    local, rev = repo
    src = tmp_path/"checklist.json"
    src.write_bytes(canonical(body(rev)))
    d = tmp_path/"missing"
    with pytest.raises(ValueError):
        k.create(d, local, rev, src, "0"*64)
    assert not d.exists()
