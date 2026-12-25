"""Create a bounded aggregate test-verification receipt without publishing raw JUnit."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from xml.etree import ElementTree as ET

from quantai.research.evidence_bundle import REVISION, _strict_json
from quantai.research.release_preflight import _batch_blobs, committed_public_receipt, inspect_tree

MAX_XML = 32*1024*1024


def digest(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def summarize_junit(path: Path) -> dict:
    if not path.is_file() or path.is_symlink() or not 0 < path.stat().st_size <= MAX_XML:
        raise ValueError("missing, unsafe or oversized test XML")
    blob = path.read_bytes()
    if len(blob)>MAX_XML or b"<!DOCTYPE" in blob.upper() or b"<!ENTITY" in blob.upper():
        raise ValueError("unsafe XML document")
    root = ET.fromstring(blob)
    if root.tag not in {"testsuites","testsuite"}:
        raise ValueError("unexpected JUnit root")
    suites = [root] if root.tag == "testsuite" else list(root)
    if not suites or any(s.tag != "testsuite" or s.findall("testsuite") for s in suites):
        raise ValueError("expected flat JUnit suites")
    totals = {"tests":0,"passed":0,"failures":0,"errors":0,"skipped":0}
    durations = []
    for suite in suites:
        cases = suite.findall("testcase")
        counts = {"tests":len(cases),"passed":0,"failures":0,"errors":0,"skipped":0}
        identities = {(case.attrib.get("classname"), case.attrib.get("name")) for case in cases}
        if len(identities)!=len(cases) or any(not item[1] for item in identities):
            raise ValueError("duplicate or unnamed JUnit testcase")
        for case in cases:
            outcome = [tag for tag in ("failure","error","skipped") if case.find(tag) is not None]
            if len(outcome)>1:
                raise ValueError("ambiguous JUnit testcase outcome")
            counts[{"failure":"failures","error":"errors","skipped":"skipped"}[outcome[0]] if outcome else "passed"] += 1
        for key in ("tests","failures","errors","skipped"):
            if key not in suite.attrib or int(suite.attrib[key]) != counts[key]:
                raise ValueError(f"JUnit declared count differs: {key}")
        seconds = float(suite.attrib.get("time","0"))
        if not math.isfinite(seconds) or seconds<0:
            raise ValueError("invalid JUnit duration")
        durations.append(seconds)
        for key in totals:
            totals[key] += counts[key]
    if totals["tests"]<=0:
        raise ValueError("empty JUnit suite")
    # No test names, paths, tracebacks, stdout, stderr, or properties exported.
    return {**totals,"suite_count":len(suites),"duration_seconds":round(sum(durations),6),
            "junit_sha256":digest(blob),"junit_bytes":len(blob)}


def produce_receipt(repo: Path, revision: str, unit: Path, leakage: Path, *, profile: str="targeted-smoke") -> dict:
    if profile not in {"targeted-smoke","full-ci"}:
        raise ValueError("invalid declared test profile")
    tree = inspect_tree(repo, revision)
    evidence = committed_public_receipt(repo, tree)
    lock = _batch_blobs(repo, {"requirements.lock": tree["requirements.lock"]})["requirements.lock"]
    suites = {"unit":summarize_junit(unit),"leakage":summarize_junit(leakage)}
    if any(v["failures"] or v["errors"] for v in suites.values()):
        raise ValueError("failed or errored test suite is not eligible for a passing receipt")
    minimum_leakage = 26 if profile == "full-ci" else 6
    if suites["leakage"]["tests"] < minimum_leakage or suites["leakage"]["skipped"]:
        raise ValueError("mandatory leakage suite incomplete or skipped")
    body = {"schema":"quantai-test-validation-v1","revision":revision,"declared_profile":profile,
            "scope":"aggregate JUnit-reported test evidence, not cryptographic proof of execution or scientific validity",
            "source_lock_blob_sha256":digest(lock),"public_artifact_snapshot_sha256":evidence["snapshot_sha256"],
            "public_artifact_file_count":evidence["file_count"],"suites":suites,
            "total_tests":sum(v["tests"] for v in suites.values()),
            "total_passed":sum(v["passed"] for v in suites.values()),
            "total_skipped":sum(v["skipped"] for v in suites.values()),
            "passing_report":True,
            "note":"JUnit files are not embedded or uploaded by this receipt; durations are from the reported run."}
    body["content_sha256"]=digest(json.dumps(body,sort_keys=True,separators=(",",":"),allow_nan=False).encode())
    return body


def verify_receipt(receipt: Path, *, expected_sha256: str|None=None,
                   unit: Path|None=None,leakage: Path|None=None) -> dict:
    if not receipt.is_file() or receipt.is_symlink() or receipt.stat().st_size>1024*1024:
        raise ValueError("invalid validation receipt file")
    blob=receipt.read_bytes()
    sha=digest(blob)
    if expected_sha256 is not None and sha!=expected_sha256:
        raise ValueError("independently pinned validation receipt mismatch")
    value=_strict_json(blob)
    claimed=value.pop("content_sha256")
    if digest(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode())!=claimed:
        raise ValueError("validation receipt content digest mismatch")
    if (value["schema"]!="quantai-test-validation-v1" or not REVISION.fullmatch(value["revision"])
            or value["declared_profile"] not in {"targeted-smoke","full-ci"} or value["passing_report"] is not True):
        raise ValueError("invalid validation receipt identity")
    suites=value["suites"]
    if set(suites)!={"unit","leakage"}:
        raise ValueError("missing expected test suites")
    for key, row in suites.items():
        counts=[row[n] for n in ("tests","passed","failures","errors","skipped")]
        if (any(type(v) is not int or v<0 for v in counts) or counts[0]!=sum(counts[1:])
                or counts[0]==0 or row["failures"] or row["errors"]):
            raise ValueError("invalid or inconsistent passing receipt counts")
        minimum_leakage = 26 if value["declared_profile"] == "full-ci" else 6
        if key=="leakage" and (row["tests"]<minimum_leakage or row["skipped"]):
            raise ValueError("mandatory leakage suite incomplete")
    for field,key in (("total_tests","tests"),("total_passed","passed"),("total_skipped","skipped")):
        if value[field]!=sum(row[key] for row in suites.values()):
            raise ValueError("validation receipt total mismatch")
    for key, path in (("unit",unit),("leakage",leakage)):
        if path is not None and summarize_junit(path)!=suites[key]:
            raise ValueError(f"JUnit bytes or summary differ: {key}")
    return {"verified":True,"receipt_sha256":sha,"revision":value["revision"],
            "tests":value["total_tests"],"passed":value["total_passed"],"skipped":value["total_skipped"],
            "declared_profile":value["declared_profile"],
            "unit_xml_verified":unit is not None,"leakage_xml_verified":leakage is not None,"scope":value["scope"]}
