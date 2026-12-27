"""Bounded behavior comparison of trusted local Git releases; not a production certificate."""
from __future__ import annotations

import hashlib
import io
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from quantai_api.contract import canonical_json
from quantai_api.offline_client import ClientContractError, _parse_json

VERSION = "runtime-release-compatibility-v1"
# Expanded source tree (535 reviewed paths, ~5.24 MB); retain independent
# inventory-byte and 16 MiB source-byte limits and strict regular-blob checks.
MAX_FILES = 768
MAX_SOURCE_BYTES = 16 * 1024 * 1024
MAX_REPORT_BYTES = 128 * 1024
MAX_WITNESS_BYTES = 16 * 1024
_FIXTURES = ("apps/web/public/data/index.json", "apps/web/public/data/runs/cr-ridge-pwf-c05-s42.json")
_CASES = ("catalogue", "lookup", "operating_cost", "invalid_uptime", "conditional_catalogue")
_HEX = re.compile("[0-9a-f]{64}")
_COMMIT = re.compile("[0-9a-f]{40}")
_SCOPE = ("Five fixed read-only local ASGI cases. Same installed dependencies, not historical environments. "
          "Exact committed source and two allowlisted public catalogue artifacts; no raw response bytes retained. "
          "Metadata verification is not proof of execution, arbitrary runtime compatibility, or deployment security.")
_WORKER = """
import hashlib, importlib.metadata as md, pathlib, sys
from fastapi.testclient import TestClient
root = pathlib.Path(sys.argv[1]).resolve()
sys.path[:0] = [str(root/'apps/api'), str(root/'src')]
from quantai_api.main import app
from quantai_api.store import WebStore
from quantai_api.contract import canonical_json, contract_inventory
from quantai_api.consumer_contract import admit_consumer, verify_declared_response
from quantai_api.offline_client import build_recipe, ClientContractError
schema = app.openapi()
inventory = contract_inventory(schema)
consumer = admit_consumer(canonical_json(schema), inventory, expected_sha256=inventory['canonical_schema_sha256'])
app.state.store = WebStore(root/'apps/web/public/data')
def sha(b): return hashlib.sha256(b).hexdigest()
observations = []
def witness(case, recipe, response):
    try:
        headers = dict(response.headers)
        decision = verify_declared_response(consumer, recipe, status=response.status_code,
                                            headers=headers, body=response.content)
        if len(response.content) > 16384:
            raise ClientContractError('witness too large')
        stable = ['content-type','content-length','cache-control','etag','x-content-type-options',
                  'x-quantai-api-version','x-quantai-contract-version','x-quantai-error-code',
                  'x-quantai-representation-sha256','retry-after']
        observations.append({'case':case, 'state':'verified', 'status':response.status_code,
            'body_sha256':sha(response.content), 'body_bytes':len(response.content),
            'stable_metadata_sha256':sha(canonical_json({k:headers[k] for k in stable if k in headers})),
            'evidence_level':decision['evidence_level'], 'etag':headers.get('etag')})
    except (ValueError, TypeError, RuntimeError):
        observations.append({'case':case,'state':'unavailable'})
with TestClient(app) as client:
    cat = build_recipe(consumer.admitted,'GET','/runs',query={'limit':2})
    result = client.get(cat.target)
    witness('catalogue',cat,result)
    lookup = build_recipe(consumer.admitted,'POST','/runs',body={'universe':'crypto','model':'ridge'})
    witness('lookup',lookup,client.post(lookup.target, content=lookup.body, headers={'content-type':'application/json'}))
    operating = build_recipe(consumer.admitted,'POST','/mine/operating-cost',body={'uptime':.8})
    witness('operating_cost',operating,client.post(operating.target, content=operating.body, headers={'content-type':'application/json'}))
    # Intentionally invalid fixed request: valid recipe binds only the route's response rule,
    # not the invalid body. No arbitrary invalid input is accepted from callers.
    witness('invalid_uptime',operating,client.post(operating.target,json={'uptime':2}))
    if observations[0]['state']=='verified' and result.status_code==200 and result.headers.get('etag'):
        conditional = build_recipe(consumer.admitted,'GET','/runs',query={'limit':2},if_none_match=result.headers['etag'])
        witness('conditional_catalogue',conditional,client.get(conditional.target,headers={'if-none-match':result.headers['etag']}))
    else:
        observations.append({'case':'conditional_catalogue','state':'unavailable'})
for name,module in list(sys.modules.items()):
    if name=='quantai' or name.startswith('quantai.') or name=='quantai_api' or name.startswith('quantai_api.'):
        location = getattr(module,'__file__',None)
        expected = root/('apps/api/quantai_api' if name.startswith('quantai_api') else 'src/quantai')
        if location is None or not pathlib.Path(location).resolve().is_relative_to(expected):
            raise RuntimeError('mixed source package')
payload={'schema_sha256':inventory['canonical_schema_sha256'],'observations':observations,
         'python_version':sys.version.split()[0],
         'dependencies':{name:md.version(name) for name in ('fastapi','starlette','pydantic','httpx','numpy','pandas','scipy','mangum')}}
sys.stdout.buffer.write(canonical_json(payload))
"""


def _sha(value):
    return hashlib.sha256(value if isinstance(value, bytes) else canonical_json(value)).hexdigest()


def _extract(repository: Path, commit: str, target: Path) -> dict:
    if not isinstance(commit, str) or not _COMMIT.fullmatch(commit):
        raise ClientContractError("full local commit required")

    def git(*args, input=None):
        return subprocess.run(["git", "-C", str(repository), *args], input=input,
                              capture_output=True, check=True, timeout=60).stdout

    if Path(git("rev-parse", "--show-toplevel").decode().strip()).resolve() != repository:
        raise ClientContractError("repository root mismatch")
    if git("rev-parse", "--verify", commit + "^{commit}").decode().strip() != commit:
        raise ClientContractError("commit identity mismatch")
    records = git("ls-tree", "-rzl", commit, "--", "src/quantai", "apps/api/quantai_api", *_FIXTURES)
    if len(records) > 256 * 1024:
        raise ClientContractError("source inventory exceeds bound")
    rows, total, seen = [], 0, set()
    for record in records.rstrip(b"\0").split(b"\0"):
        meta, name = record.decode("utf-8").split("\t")
        mode, kind, blob, size = meta.split()
        # Strict regular blobs only, safe portable path names, fixed source roots.
        if (mode not in ("100644", "100755") or kind != "blob" or not re.fullmatch("[0-9a-f]{40}", blob)
                or not re.fullmatch(r"[A-Za-z0-9_./-]+", name) or any(part in ("", ".", "..") for part in name.split("/"))
                or name.casefold() in seen
                or not (name in _FIXTURES or name.startswith(("src/quantai/", "apps/api/quantai_api/")))):
            raise ClientContractError("unsupported committed source entry")
        seen.add(name.casefold())
        count = int(size)
        if not 0 <= count <= MAX_SOURCE_BYTES:
            raise ClientContractError("committed blob outside bound")
        total += count
        rows.append((name, blob, count))
    if len(rows) > MAX_FILES or total > MAX_SOURCE_BYTES or not set(_FIXTURES) <= {row[0] for row in rows}:
        raise ClientContractError("committed source inventory outside bounds")
    # Read exact Git blob bytes, not checkout line-ending transformations.
    stream = io.BytesIO(git("cat-file", "--batch", input="".join(blob + "\n" for _, blob, _ in rows).encode("ascii")))
    manifest = []
    for name, blob, count in rows:
        if stream.readline() != f"{blob} blob {count}\n".encode("ascii"):
            raise ClientContractError("Git blob metadata mismatch")
        raw = stream.read(count)
        if len(raw) != count or stream.read(1) != b"\n":
            raise ClientContractError("Git blob framing mismatch")
        path = (target / name).resolve()
        if not path.is_relative_to(target):
            raise ClientContractError("committed entry escapes extraction")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        manifest.append({"path": name, "bytes": count, "sha256": _sha(raw)})
    if stream.read(1):
        raise ClientContractError("unexpected trailing blob bytes")
    fixtures = [row for row in manifest if row["path"] in _FIXTURES]
    fixture_bytes = sum(row["bytes"] for row in fixtures)
    source = [row for row in manifest if row["path"] not in _FIXTURES]
    return {"commit": commit, "source_sha256": _sha(source), "source_file_count": len(source),
            "source_bytes": total-fixture_bytes, "fixture_sha256": _sha(fixtures), "fixture_bytes": fixture_bytes}


def capture_runtime(repository: Path, commit: str) -> dict:
    """Execute only trusted local commit code, not untrusted arbitrary revisions."""
    try:
        with tempfile.TemporaryDirectory(prefix="quantai-runtime-") as folder:
            target = Path(folder).resolve()
            provenance = _extract(repository.resolve(), commit, target)
            run = subprocess.run([sys.executable, "-I", "-B", "-c", _WORKER, str(target)],
                                 cwd=target, capture_output=True, check=True, timeout=90)
            payload = _parse_json(run.stdout, max_bytes=MAX_REPORT_BYTES)
            if canonical_json(payload) != run.stdout:
                raise ClientContractError("noncanonical worker output")
            return _validate_capture(provenance | payload)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, UnicodeError):
        raise ClientContractError("local runtime capture rejected") from None


def _require(test):
    if not test:
        raise ClientContractError("invalid runtime capture or report metadata")


def _validate_capture(value):
    _require(isinstance(value, dict) and set(value) == {
        "commit", "source_sha256", "source_file_count", "source_bytes", "fixture_sha256", "fixture_bytes",
        "schema_sha256", "observations", "python_version", "dependencies",
    })
    _require(isinstance(value["commit"], str) and _COMMIT.fullmatch(value["commit"]))
    for name in ("source_sha256", "fixture_sha256", "schema_sha256"):
        _require(isinstance(value[name], str) and _HEX.fullmatch(value[name]))
    for name, limit in (("source_file_count", MAX_FILES), ("source_bytes", MAX_SOURCE_BYTES),
                        ("fixture_bytes", MAX_SOURCE_BYTES)):
        _require(type(value[name]) is int and 0 < value[name] <= limit)
    deps = value["dependencies"]
    _require(isinstance(deps, dict) and set(deps) == {"fastapi","starlette","pydantic","httpx","numpy","pandas","scipy","mangum"})
    for version in [value["python_version"], *deps.values()]:
        _require(isinstance(version, str) and re.fullmatch(r"[A-Za-z0-9._+-]{1,64}", version))
    observations = value["observations"]
    _require(isinstance(observations, list) and len(observations) == len(_CASES))
    for expected, row in zip(_CASES, observations, strict=True):
        _require(isinstance(row, dict) and row.get("case") == expected)
        if row.get("state") == "unavailable":
            _require(set(row) == {"case","state"})
            continue
        _require(row.get("state") == "verified" and set(row) == {
            "case","state","status","body_sha256","body_bytes","stable_metadata_sha256","evidence_level","etag"})
        _require(type(row["status"]) is int and 200 <= row["status"] <= 599)
        _require(type(row["body_bytes"]) is int and 0 <= row["body_bytes"] <= MAX_WITNESS_BYTES)
        for name in ("body_sha256", "stable_metadata_sha256"):
            _require(isinstance(row[name], str) and _HEX.fullmatch(row[name]))
        _require(row["evidence_level"] in ("typed_known_fields", "no_body", "dynamic_json"))
        tag = row["etag"]
        _require(tag is None or isinstance(tag, str) and re.fullmatch(r'"[0-9a-f]{64}"', tag))
        if row["status"] == 304:
            _require(expected == "conditional_catalogue" and row["body_bytes"] == 0 and row["body_sha256"] == _sha(b"")
                     and row["evidence_level"] == "no_body" and tag is not None and tag == observations[0].get("etag"))
        elif row["status"] == 200 and expected in ("catalogue","conditional_catalogue"):
            _require(tag == '"' + row["body_sha256"] + '"')
    return value


def compare_captures(prior: dict, current: dict) -> dict:
    prior, current = _validate_capture(prior), _validate_capture(current)
    comparable = prior["dependencies"] == current["dependencies"] and prior["python_version"] == current["python_version"]
    pairs = []
    expected_statuses = dict(zip(_CASES, (200, 200, 200, 422, 304), strict=True))
    for p, c in zip(prior["observations"], current["observations"], strict=True):
        if not comparable or p["state"] != "verified" or c["state"] != "verified":
            state, differences = "unavailable", []
        else:
            differences = [key for key in ("status","body_sha256","body_bytes","stable_metadata_sha256","evidence_level","etag")
                           if p[key] != c[key]]
            state = "difference" if differences else "unchanged"
        pairs.append({"case":p["case"], "comparison":state, "changed_fields":differences,
                      "expected_status_met": p.get("status") == c.get("status") == expected_statuses[p["case"]]})
    report = {"version": VERSION, "prior": prior, "current": current, "comparisons": pairs,
              "counts": {state: sum(row["comparison"] == state for row in pairs)
                         for state in ("unchanged","difference","unavailable")},
              "all_expected_statuses_met": all(row["expected_status_met"] for row in pairs),
              "drift": {name: prior[name] != current[name] for name in
                        ("source_sha256","fixture_sha256","schema_sha256","python_version","dependencies")},
              "scope": _SCOPE}
    return report | {"report_sha256": _sha(report)}


def compare_releases(repository: Path, prior: str, current: str) -> dict:
    return compare_captures(capture_runtime(repository, prior), capture_runtime(repository, current))


def verify_runtime_report(report: dict) -> dict:
    if not isinstance(report, dict) or not {"prior","current"} <= set(report):
        raise ClientContractError("invalid runtime report")
    expected = compare_captures(report["prior"], report["current"])
    if canonical_json(expected) != canonical_json(report):
        raise ClientContractError("runtime report digest or comparison mismatch")
    return {"report_sha256": expected["report_sha256"], "metadata_integrity_verified": True,
            "execution_authenticity_verified": False, "raw_response_reverified": False}
