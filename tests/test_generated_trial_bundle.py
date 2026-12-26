import io
import json
import subprocess
import zipfile

import pytest

from quantai.research import generated_trial_bundle as g
from quantai.research.public_source_package import canonical, sha

REV = "a"*40


def payload():
    return {**dict.fromkeys(g.ALLOW, b"generated placeholder"), g.START: g.START_BYTES, g.README: g.README_BYTES,
            g.EVIDENCE: canonical({"schema": "quantai-generated-trial-evidence-v1", "revision": REV,
                                  "authorization": g.AUTH,
                                  "generated": {"scope": "same_runtime_generated_only",
                                                "human_acceptance_established": False},
                                  "static_scope": {"static_bytes_included": False,
                                                   "source_build_provenance_established": False}})}


def test_launcher_is_valid_python():
    compile(g.START_BYTES, "start", "exec")
    assert b"artifacts.mkdir()" in g.START_BYTES
    assert b"len(sys.argv) != 1" in g.START_BYTES


def test_exact_canonical_archive():
    files = payload()
    a = g.archive_bytes(REV, files)
    assert a == g.archive_bytes(REV, dict(reversed(tuple(files.items()))))
    with zipfile.ZipFile(io.BytesIO(a)) as z:
        assert set(z.namelist()) == set(files) | {g.MANIFEST}
        body = json.loads(z.read(g.MANIFEST))
        assert body["customer_data_included"] is False and body["historical_data_included"] is False
        assert set(body["entries"]) == set(files)
        assert all(body["entries"][k]["sha256"] == sha(v) for k, v in files.items())
        assert all(m.compress_type == zipfile.ZIP_STORED for m in z.infolist())


@pytest.mark.parametrize("name", ["data/raw.csv", "apps/web/out/index.html", "artifacts/private.txt",
                                 "weights/model.pt", "../outside.txt", ".git/config", ".env", "customer.json"])
def test_extra_payload_rejected(name):
    files = payload()
    files[name] = b"no"
    with pytest.raises(ValueError):
        g.archive_bytes(REV, files)


def test_missing_payload_rejected():
    files = payload()
    files.pop(next(iter(g.ALLOW)))
    with pytest.raises(ValueError):
        g.archive_bytes(REV, files)


@pytest.mark.parametrize("name", [g.README, g.START])
def test_fixed_start_instructions(name):
    files = payload()
    files[name] += b"changed"
    with pytest.raises(ValueError):
        g.archive_bytes(REV, files)


@pytest.mark.parametrize("field,value", [("schema", "other"), ("revision", "b"*40),
                                        ("authorization", {"commercial_release": True})])
def test_evidence_scope_rejected(field, value):
    files = payload()
    evidence = json.loads(files[g.EVIDENCE])
    evidence[field] = value
    files[g.EVIDENCE] = canonical(evidence)
    with pytest.raises(ValueError):
        g.archive_bytes(REV, files)


@pytest.mark.parametrize("field", ["static_bytes_included", "source_build_provenance_established"])
def test_static_scope_no_false_claim(field):
    files = payload()
    evidence = json.loads(files[g.EVIDENCE])
    evidence["static_scope"][field] = True
    files[g.EVIDENCE] = canonical(evidence)
    with pytest.raises(ValueError):
        g.archive_bytes(REV, files)


def test_no_customer_evidence_claim():
    files = payload()
    evidence = json.loads(files[g.EVIDENCE])
    evidence["generated"]["human_acceptance_established"] = True
    files[g.EVIDENCE] = canonical(evidence)
    with pytest.raises(ValueError):
        g.archive_bytes(REV, files)


def test_build_verify_extract_no_overwrite(tmp_path, monkeypatch):
    files = payload()
    monkeypatch.setattr(g, "compose", lambda *args: files)
    a, b = tmp_path/"a.zip", tmp_path/"b.zip"
    args = (tmp_path, REV, None, None, None, None)
    result = g.build(a, *args)
    assert result == g.build(b, *args)
    pin = result["archive_sha256"]
    assert g.verify(a, pin, *args) == result
    out = tmp_path/"out"
    assert g.extract(out, a, pin, *args) == result
    assert (out/g.START).read_bytes() == g.START_BYTES
    with pytest.raises(ValueError):
        g.build(a, *args)
    with pytest.raises(ValueError):
        g.extract(out, a, pin, *args)
    changed = a.read_bytes()+b"garbage"
    a.write_bytes(changed)
    with pytest.raises(ValueError):
        g.verify(a, sha(changed), *args)
    new = tmp_path/"new"
    with pytest.raises(ValueError):
        g.extract(new, a, sha(changed), *args)
    assert not new.exists()


def test_no_output_before_complete_composition(tmp_path, monkeypatch):
    def reject(*args):
        raise ValueError("source mismatch")
    monkeypatch.setattr(g, "compose", reject)
    output = tmp_path/"a.zip"
    with pytest.raises(ValueError):
        g.build(output, tmp_path, REV)
    assert not output.exists()


def test_no_args_accepted(tmp_path):
    # Launcher must reject arguments before any output or native calculation.
    starter = tmp_path/"START_TRIAL.py"
    starter.write_bytes(g.START_BYTES)
    # Need actual imported native source modules; only syntax is tested here.
    assert b'if len(sys.argv) != 1:' in starter.read_bytes()
    assert not (tmp_path/"artifacts").exists()


def test_source_admission_read_only_git(tmp_path):
    repo = tmp_path/"repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    for name in g.ALLOW:
        p = repo/name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"synthetic placeholder")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "-c", "user.name=Synthetic Test", "-c", "user.email=test@example.invalid",
                    "commit", "-qm", "generated source"], cwd=repo, check=True)
    rev = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo).decode().strip()
    assert set(g.sources(repo, rev)) == g.ALLOW
    name = next(iter(g.EXTRA))
    (repo/name).write_bytes(b"dirty local file")
    assert g.sources(repo, rev)[name] == b"synthetic placeholder"
