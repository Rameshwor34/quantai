"""Bounded exact test-selection evidence; no test identities or logs are exported."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET

from quantai.research.evidence_bundle import FINGERPRINT, REVISION, _strict_json
from quantai.research.test_validation_receipt import MAX_XML, verify_receipt

PROFILES = {"unit", "leakage"}
MAX_SELECTION = 100_000


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def git(repo,*args):
    return subprocess.run(["git",*args],cwd=repo,capture_output=True,check=True,timeout=20).stdout


def test_identity(nodeid, profile):
    """Convert conventional pytest nodeids to the xunit2 testcase identity.

    Parameters are opaque; never split parameter strings on `::` or infer identity.
    Refuse nonstandard/custom node IDs rather than silently counting them.
    """
    if profile not in PROFILES or not isinstance(nodeid,str) or len(nodeid)>8192 or any(ord(c)<32 for c in nodeid):
        raise ValueError("invalid test selection identity")
    prefix, bracket, params = nodeid.partition("[")
    parts=prefix.split("::")
    path=parts[0]
    if (len(parts)<2 or not path.startswith("tests/") or not path.endswith(".py")
            or any(p in {"", ".", ".."} for p in path.split("/")) or "\\" in path or any(not s for s in parts[1:])):
        raise ValueError("unsupported pytest node identity")
    if (path.startswith("tests/leakage/")) != (profile=="leakage"):
        raise ValueError("test identity outside declared profile")
    if bracket and not params.endswith("]"):
        raise ValueError("malformed pytest parameter identity")
    name=parts[-1]+(bracket+params if bracket else "")
    return (".".join([path[:-3].replace("/","."),*parts[1:-1]]),name)


def identity_summary(identities):
    rows=list(identities)
    if not 0<len(rows)<=MAX_SELECTION or len(set(rows))!=len(rows):
        raise ValueError("empty, duplicate or excessive selected identities")
    if any(not c or not n or len(c)+len(n)>8192 or any(ord(x)<32 for x in c+n) for c,n in rows):
        raise ValueError("invalid JUnit identity")
    return {"count":len(rows),"identity_sha256":digest(sorted(rows))}


def selection_document(repo,revision,profile,nodeids):
    if profile not in PROFILES or not REVISION.fullmatch(revision):
        raise ValueError("invalid selection profile/revision")
    if git(repo,"rev-parse","HEAD").decode().strip()!=revision or git(repo,"status","--porcelain"):
        raise ValueError("selection requires exact clean checkout")
    body={"schema":"quantai-test-selection-v1","revision":revision,"profile":profile,
          **identity_summary(test_identity(n,profile) for n in nodeids)}
    return body|{"content_sha256":digest(body)}


def read_selection(path,revision,profile):
    p=Path(path)
    if not p.is_file() or p.is_symlink() or not 0<p.stat().st_size<=16_384:
        raise ValueError("invalid selection file")
    blob=p.read_bytes()
    if not 0<len(blob)<=16_384:
        raise ValueError("invalid selection bytes")
    value=_strict_json(blob)
    keys={"schema","revision","profile","count","identity_sha256","content_sha256"}
    if not isinstance(value,dict) or set(value)!=keys:
        raise ValueError("unexpected selection fields")
    claim=value.pop("content_sha256")
    if (digest(value)!=claim or value["schema"]!="quantai-test-selection-v1" or value["revision"]!=revision
            or value["profile"]!=profile or type(value["count"]) is not int or not 0<value["count"]<=MAX_SELECTION
            or not isinstance(value["identity_sha256"],str) or not FINGERPRINT.fullmatch(value["identity_sha256"])):
        raise ValueError("selection content or identity mismatch")
    return value,{"selection_file_sha256":hashlib.sha256(blob).hexdigest()}


def junit_identity_summary(path):
    p=Path(path)
    if not p.is_file() or p.is_symlink() or not 0<p.stat().st_size<=MAX_XML:
        raise ValueError("invalid JUnit input")
    blob=p.read_bytes()
    if len(blob)>MAX_XML or b"<!DOCTYPE" in blob.upper() or b"<!ENTITY" in blob.upper():
        raise ValueError("unsafe XML document")
    root=ET.fromstring(blob)
    if root.tag not in {"testsuites","testsuite"}:
        raise ValueError("unexpected JUnit root")
    return identity_summary((c.attrib.get("classname",""),c.attrib.get("name","")) for c in root.iter("testcase"))


def reconcile_selection(validation,unit_selection,leakage_selection,unit_xml,leakage_xml,*,expected_validation_sha256):
    if not isinstance(expected_validation_sha256,str) or not FINGERPRINT.fullmatch(expected_validation_sha256):
        raise ValueError("require independently pinned validation file digest")
    v=verify_receipt(Path(validation),expected_sha256=expected_validation_sha256,unit=Path(unit_xml),leakage=Path(leakage_xml))
    if v["declared_profile"]!="full-ci":
        raise ValueError("selection reconciliation requires full-ci receipt")
    results={}
    for profile,sel,xml in (("unit",unit_selection,unit_xml),("leakage",leakage_selection,leakage_xml)):
        expected,info=read_selection(sel,v["revision"],profile)
        actual=junit_identity_summary(xml)
        if any(expected[k]!=actual[k] for k in ("count","identity_sha256")):
            raise ValueError(f"exact selected versus reported testcase identities differ: {profile}")
        results[profile]=actual|info
    if sum(x["count"] for x in results.values())!=v["tests"]:
        raise ValueError("selection total differs from validation receipt")
    body={"schema":"quantai-selection-reconciliation-v1","revision":v["revision"],
          "validation_receipt_sha256":v["receipt_sha256"],"profiles":results,"total_reported":v["tests"],
          "passed":v["passed"],"skipped":v["skipped"],"selection_matches_junit":True,
          "scope":"exact collected identity set equals JUnit-reported identity set; not cryptographic proof of execution or scientific validity"}
    return body|{"content_sha256":digest(body)}


def pytest_addoption(parser):
    group=parser.getgroup("quantai selection")
    group.addoption("--quantai-selection-output",action="store")
    group.addoption("--quantai-selection-profile",choices=sorted(PROFILES))
    group.addoption("--quantai-selection-revision",action="store")


def pytest_collection_finish(session):
    config=session.config
    output=config.getoption("quantai_selection_output")
    profile=config.getoption("quantai_selection_profile")
    revision=config.getoption("quantai_selection_revision")
    if not any((output,profile,revision)):
        return
    import pytest
    try:
        if not all((output,profile,revision)):
            raise ValueError("selection output, profile and revision are jointly required")
        if any(config.getoption(k,default=False) for k in ("keyword","markexpr","deselect","lf","failedfirst","stepwise","stepwise_skip")):
            raise ValueError("selection filters are forbidden in complete profile")
        # Explicit collection roots; no implicit paths or test substrings.
        root=Path(config.rootpath).resolve()
        args=[Path(a).resolve() for a in config.args]
        expected=root/("tests" if profile=="unit" else "tests/leakage")
        if args!=[expected]:
            raise ValueError("selection root differs from complete profile")
        ignores=[Path(a).resolve() for a in config.getoption("ignore",default=[]) or []]
        required=[root/"tests/leakage"] if profile=="unit" else []
        if ignores!=required or config.getoption("ignore_glob",default=[]):
            raise ValueError("selection exclusion differs from complete profile")
        value=selection_document(root,revision,profile,[item.nodeid for item in session.items])
        with Path(output).open("xb") as out:
            out.write(canonical(value)+b"\n")
    except (ValueError,OSError,subprocess.SubprocessError) as exc:
        raise pytest.UsageError(f"QuantAI test selection: {exc}") from exc
