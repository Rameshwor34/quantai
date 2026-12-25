"""Deterministic release-to-release OpenAPI compatibility audit.

This is a conservative static review, not a general JSON Schema subsumption
solver, a behavioral compatibility certificate, or a live deployment test.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from quantai_api.contract import CONTRACT_VERSION, canonical_json, contract_inventory
from quantai_api.offline_client import ClientContractError, _parse_json

SNAPSHOT_VERSION = "quantai-contract-release-v1"
AUDIT_VERSION = "quantai-contract-audit-v1"
MAX_SCHEMA = 256 * 1024
MAX_AUDIT_ENVELOPE = 2 * 1024 * 1024
MAX_ARCHIVE = 16 * 1024 * 1024
_COMMIT = re.compile(r"[0-9a-f]{40}")
_ANNOTATIONS = {"title", "description", "examples", "example", "$comment"}
_SCOPE = ("Conservative static OpenAPI analysis only; runtime validation, dependencies, middleware headers, "
          "authorization, data/evidence vintage, provenance truth, performance and financial outcomes are not certified. "
          "Undeclared response fields and complex schema changes need manual review.")


def _sha(data: dict | bytes) -> str:
    return hashlib.sha256(data if isinstance(data, bytes) else canonical_json(data)).hexdigest()


def parse_audit_input(raw: bytes) -> dict:
    return _parse_json(raw, max_bytes=MAX_AUDIT_ENVELOPE)


def snapshot_from_schema(schema: dict, commit: str, *, source_kind: str = "fixture") -> dict:
    if not isinstance(commit, str) or not _COMMIT.fullmatch(commit) or source_kind not in ("git_archive", "fixture"):
        raise ClientContractError("invalid release source identity")
    try:
        raw = canonical_json(schema)
        checked = _parse_json(raw, max_bytes=MAX_SCHEMA)
        inventory = contract_inventory(checked)
        if (inventory["openapi_version"] != "3.1.0" or inventory["contract_version"] != CONTRACT_VERSION
                or not isinstance(inventory["api_version"], str)):
            raise ClientContractError("unsupported contract version")
        if any(not re.fullmatch(r"[A-Za-z0-9_]{1,128}", row[k])
               for row in inventory["operations"] for k in ("operation_id", "alias_operation_id")):
            raise ClientContractError("invalid operation ID")
    except (ValueError, TypeError, RuntimeError, AttributeError, KeyError, RecursionError):
        raise ClientContractError("invalid canonical OpenAPI schema or alias inventory") from None
    value = {
        "version": SNAPSHOT_VERSION, "source_kind": source_kind, "source_commit": commit,
        "schema": checked, "inventory": inventory,
    }
    return value | {"snapshot_sha256": _sha(value)}


def validate_snapshot(snapshot: dict) -> dict:
    if not isinstance(snapshot, dict) or set(snapshot) != {
        "version", "source_kind", "source_commit", "schema", "inventory", "snapshot_sha256",
    } or snapshot.get("version") != SNAPSHOT_VERSION:
        raise ClientContractError("invalid release snapshot envelope")
    expected = snapshot_from_schema(snapshot["schema"], snapshot["source_commit"], source_kind=snapshot["source_kind"])
    if canonical_json(expected) != canonical_json(snapshot):
        raise ClientContractError("release schema, inventory or snapshot digest mismatch")
    return expected


_WORKER = """
import json, pathlib, sys
root = pathlib.Path(sys.argv[1]).resolve()
sys.path[:0] = [str(root / 'apps/api'), str(root / 'src')]
from quantai_api.main import app
import quantai, quantai_api
for name, module in list(sys.modules.items()):
    if name == 'quantai' or name.startswith('quantai.') or name == 'quantai_api' or name.startswith('quantai_api.'):
        location = getattr(module, '__file__', None)
        expected = root / ('apps/api/quantai_api' if name.startswith('quantai_api') else 'src/quantai')
        if location is None or not pathlib.Path(location).resolve().is_relative_to(expected):
            raise RuntimeError('mixed source package')
sys.stdout.buffer.write(json.dumps(app.openapi(), sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8"))
"""


def capture_release(repository: Path, commit: str) -> dict:
    """Archive only tracked source from a local commit and import in a fresh isolated interpreter.

    This executes trusted local release code, not arbitrary network resources.
    Dependency versions come from the existing interpreter, not historical lockfiles.
    """
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{7,40}", commit):
        raise ClientContractError("commit must be a local hexadecimal Git revision")
    root = repository.resolve()
    try:
        def git(*args):
            return subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True, timeout=60).stdout

        if Path(git("rev-parse", "--show-toplevel").decode().strip()).resolve() != root:
            raise ClientContractError("repository root mismatch")
        full = git("rev-parse", "--verify", commit + "^{commit}").decode().strip()
        if not _COMMIT.fullmatch(full):
            raise ClientContractError("invalid resolved Git commit")
        archive = git("archive", "--format=tar", full, "src/quantai", "apps/api/quantai_api")
        if len(archive) > MAX_ARCHIVE:
            raise ClientContractError("release source archive exceeds bound")
        with tempfile.TemporaryDirectory(prefix="quantai-contract-") as folder:
            target = Path(folder).resolve()
            with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as tf:
                members = tf.getmembers()
                for member in members:
                    path = (target / member.name).resolve()
                    if not path.is_relative_to(target) or not (member.isfile() or member.isdir()):
                        raise ClientContractError("unsupported archive path or entry")
                tf.extractall(target, members=members, filter="data")
            run = subprocess.run([sys.executable, "-I", "-B", "-c", _WORKER, str(target)],
                                 cwd=target, capture_output=True, check=True, timeout=120)
            schema = _parse_json(run.stdout, max_bytes=MAX_SCHEMA)
            if canonical_json(schema) != run.stdout:
                raise ClientContractError("noncanonical release worker output")
        return snapshot_from_schema(schema, full, source_kind="git_archive")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, tarfile.TarError, UnicodeError):
        raise ClientContractError("local release source capture failed") from None


def _resolve(ref: str, root: dict):
    value = root
    for token in ref[2:].split("/"):
        value = value[token.replace("~1", "/").replace("~0", "~")]
    return value


def _normalize(value, root: dict, seen: tuple[str, ...] = (), depth: int = 0, budget: list[int] | None = None):
    budget = [200_000] if budget is None else budget
    budget[0] -= 1
    if depth > 64 or budget[0] < 0:
        raise ClientContractError("schema expansion exceeds depth bound")
    if isinstance(value, list):
        return [_normalize(v, root, seen, depth + 1, budget) for v in value]
    if not isinstance(value, dict):
        return value
    if "$ref" in value:
        ref = value["$ref"]
        if ref in seen:
            return {"recursive_ref": ref}
        resolved = _normalize(_resolve(ref, root), root, (*seen, ref), depth + 1, budget)
        siblings = {k: v for k, v in value.items() if k != "$ref" and k not in _ANNOTATIONS}
        if siblings:
            return {"allOf": [resolved, _normalize(siblings, root, seen, depth + 1, budget)]}
        return resolved
    out = {}
    for key, node in sorted(value.items()):
        if key in _ANNOTATIONS:
            continue
        if key in ("required", "enum") and isinstance(node, list):
            out[key] = sorted(node, key=lambda x: json.dumps(x, sort_keys=True))
        elif key == "properties" and isinstance(node, dict):
            # Property names are data, not schema annotation keywords.
            out[key] = {name: _normalize(v, root, seen, depth + 1, budget) for name, v in sorted(node.items())}
        else:
            out[key] = _normalize(node, root, seen, depth + 1, budget)
    return out


def _types(schema: dict) -> set[str] | None:
    t = schema.get("type")
    if isinstance(t, str):
        t = [t]
    if not isinstance(t, list):
        return None
    result = set(t)
    if "number" in result:
        result.add("integer")
    return result


def _enum(schema: dict) -> set[bytes] | None:
    vals = [schema["const"]] if "const" in schema else schema.get("enum")
    return None if vals is None else {json.dumps(v, sort_keys=True, separators=(",", ":")).encode() for v in vals}


def _bound(schema: dict, minimum: bool):
    inclusive = schema.get("minimum" if minimum else "maximum")
    exclusive = schema.get("exclusiveMinimum" if minimum else "exclusiveMaximum")
    candidates = [(v, int(excl)) for v, excl in ((inclusive, False), (exclusive, True)) if type(v) in (int, float)]
    if not candidates:
        return None
    # Express restriction in ascending order; stronger = larger.
    return max((v if minimum else -v, flag) for v, flag in candidates)


def _direction(a, b) -> str | None:
    if a == b:
        return None
    if a is None:
        return "breaking"
    if b is None:
        return "compatible"
    return "breaking" if b > a else "compatible"


def _schema_diff(old, new, where: str, emit) -> None:
    if old == new:
        return
    if not isinstance(old, dict) or not isinstance(new, dict):
        emit("review", "complex_schema_changed", where)
        return
    if "anyOf" in old or "anyOf" in new:
        left, right = old.get("anyOf"), new.get("anyOf")
        if isinstance(left, list) and isinstance(right, list):
            a = {canonical_json(v): v for v in left}
            b = {canonical_json(v): v for v in right}
            if set(a) < set(b):
                emit("compatible", "union_branch_added", where)
            elif set(b) < set(a):
                emit("breaking", "union_branch_removed", where)
            else:
                def keyed(branches):
                    return {tuple(sorted(_types(v) or ())): v for v in branches if isinstance(v, dict) and _types(v)}
                ak, bk = keyed(left), keyed(right)
                if len(ak) == len(left) and len(bk) == len(right) and set(ak) == set(bk):
                    for key in sorted(ak):
                        _schema_diff(ak[key], bk[key], where + "/anyOf/" + "+".join(key), emit)
                else:
                    emit("review", "complex_union_changed", where)
            _schema_diff({k: v for k, v in old.items() if k != "anyOf"},
                         {k: v for k, v in new.items() if k != "anyOf"}, where, emit)
        else:
            emit("review", "complex_union_changed", where)
        return

    handled = {"type", "enum", "const", "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum",
               "required", "properties", "additionalProperties", "items", "uniqueItems"}
    a, b = _types(old), _types(new)
    if a != b:
        if a is None or b is not None and not a <= b:
            emit("breaking", "request_type_narrowed", where)
        else:
            emit("compatible", "request_type_widened", where)
    a, b = _enum(old), _enum(new)
    if a != b:
        if a is None or b is not None and not a <= b:
            emit("breaking", "enum_values_removed_or_restricted", where)
        else:
            emit("compatible", "enum_values_added_or_unrestricted", where)
    for minimum in (True, False):
        direction = _direction(_bound(old, minimum), _bound(new, minimum))
        if direction:
            emit(direction, "numeric_bound_changed", where + ("/lower" if minimum else "/upper"))
    for unit in ("Length", "Items", "Properties"):
        for prefix in ("min", "max"):
            key = prefix + unit
            handled.add(key)
            a, b = old.get(key, 0 if prefix == "min" else None), new.get(key, 0 if prefix == "min" else None)
            if prefix == "max":
                a, b = (-a if a is not None else None), (-b if b is not None else None)
            direction = _direction(a, b)
            if direction:
                emit(direction, "size_bound_changed", where + "/" + key)
    ar, br = set(old.get("required", [])), set(new.get("required", []))
    for key in sorted(br - ar):
        emit("breaking", "required_field_added", where + "/" + key)
    for key in sorted(ar - br):
        emit("compatible", "required_field_removed", where + "/" + key)
    ap, bp = old.get("properties", {}), new.get("properties", {})
    aa, ba = old.get("additionalProperties", True), new.get("additionalProperties", True)
    for key in sorted(set(bp) - set(ap)):
        if key not in br:
            emit("compatible" if aa is False else "review", "optional_property_added", where + "/" + key)
    for key in sorted(set(ap) - set(bp)):
        emit("breaking" if ba is False else "compatible" if ba is True else "review",
             "property_removed", where + "/" + key)
    for key in sorted(set(ap) & set(bp)):
        _schema_diff(ap[key], bp[key], where + "/" + key, emit)
    if aa != ba:
        if ba is False or aa is True and ba is not True:
            emit("breaking", "additional_properties_restricted", where)
        elif ba is True or aa is False:
            emit("compatible", "additional_properties_relaxed", where)
        else:
            _schema_diff(aa, ba, where + "/additionalProperties", emit)
    if old.get("items") != new.get("items"):
        _schema_diff(old.get("items", {}), new.get("items", {}), where + "/items", emit)
    if bool(old.get("uniqueItems")) != bool(new.get("uniqueItems")):
        emit("breaking" if new.get("uniqueItems") else "compatible", "unique_items_changed", where)
    for key in sorted((set(old) | set(new)) - handled):
        if old.get(key) != new.get(key):
            emit("review", "unsupported_schema_keyword_changed", where + "/" + key)


def _operations(snapshot):
    schema = snapshot["schema"]
    budget = [200_000]
    return {(path, method): _normalize(operation, schema, budget=budget)
            for path, methods in schema["paths"].items() if not path.startswith("/api/")
            for method, operation in methods.items() if method in ("get", "post", "put", "patch", "delete", "head", "options", "trace")}


def _response_metadata(ops: dict) -> dict:
    typed = headers = provenance = success_typed = success_untyped = 0
    names = {"etag", "provenance", "request_id", "canonical_json_sha256", "contract_version",
             "configuration_sha256", "canonical_schema_sha256", "x-quantai-representation-sha256"}
    for op in ops.values():
        for code, response in op.get("responses", {}).items():
            headers += len(response.get("headers", {}))
            for item in response.get("content", {}).values():
                schema = item.get("schema", {})
                typed += bool(schema)
                if code.startswith("2"):
                    success_typed += bool(schema)
                    success_untyped += not bool(schema)
                stack = [schema]
                while stack:
                    node = stack.pop()
                    if isinstance(node, dict):
                        properties = node.get("properties", {})
                        provenance += sum(name.lower() in names or name.lower().endswith("sha256") for name in properties)
                        stack.extend(node.values())
                    elif isinstance(node, list):
                        stack.extend(node)
    return {"typed_response_schema_count": typed, "declared_response_header_count": headers,
            "declared_provenance_property_count": provenance,
            "typed_success_schema_count": success_typed, "untyped_success_schema_count": success_untyped,
            "runtime_metadata_verified": False}


def audit_contracts(prior: dict, current: dict) -> dict:
    a, b = validate_snapshot(prior), validate_snapshot(current)
    old, new = _operations(a), _operations(b)
    findings = []

    def finding(path, method, severity, code, location):
        findings.append({"path": path, "method": method.upper(), "severity": severity, "code": code, "location": location})

    for path, method in sorted(set(old) - set(new)):
        finding(path, method, "breaking", "operation_removed", "")
    for path, method in sorted(set(new) - set(old)):
        finding(path, method, "compatible", "operation_added", "")
    alias_ids = [{(r["path"], r["method"].lower()): r["alias_operation_id"] for r in s["inventory"]["operations"]} for s in (a, b)]
    for path, method in sorted(set(old) & set(new)):
        left, right = old[path, method], new[path, method]

        def emit(severity, code, location, path=path, method=method):
            finding(path, method, severity, code, location)

        if left["operationId"] != right["operationId"] or alias_ids[0][path, method] != alias_ids[1][path, method]:
            emit("breaking", "operation_id_changed", "/operationId")
        lparams = {(p["in"], p["name"]): p for p in left.get("parameters", [])}
        rparams = {(p["in"], p["name"]): p for p in right.get("parameters", [])}
        for key in sorted(lparams.keys() - rparams.keys()):
            emit("breaking", "request_parameter_removed", "/parameters/" + "/".join(key))
        for key in sorted(rparams.keys() - lparams.keys()):
            emit("breaking" if rparams[key].get("required") else "compatible", "request_parameter_added",
                 "/parameters/" + "/".join(key))
        for key in sorted(lparams.keys() & rparams.keys()):
            loc = "/parameters/" + "/".join(key)
            lp, rp = lparams[key], rparams[key]
            if bool(lp.get("required")) != bool(rp.get("required")):
                emit("breaking" if rp.get("required") else "compatible", "parameter_requiredness_changed", loc)
            _schema_diff(lp.get("schema", {}), rp.get("schema", {}), loc, emit)
            if {k:v for k,v in lp.items() if k not in ("schema", "required")} != {k:v for k,v in rp.items() if k not in ("schema", "required")}:
                emit("review", "parameter_serialization_changed", loc)
        lb, rb = left.get("requestBody", {}), right.get("requestBody", {})
        if bool(lb.get("required")) != bool(rb.get("required")):
            emit("breaking" if rb.get("required") else "compatible", "body_requiredness_changed", "/requestBody")
        lc, rc = lb.get("content", {}), rb.get("content", {})
        for key in sorted(lc.keys() - rc.keys()):
            emit("breaking", "request_media_type_removed", "/requestBody/" + key)
        for key in sorted(rc.keys() - lc.keys()):
            emit("compatible", "request_media_type_added", "/requestBody/" + key)
        for key in sorted(lc.keys() & rc.keys()):
            _schema_diff(lc[key].get("schema", {}), rc[key].get("schema", {}), "/requestBody/" + key, emit)
            if {k:v for k,v in lc[key].items() if k != "schema"} != {k:v for k,v in rc[key].items() if k != "schema"}:
                emit("review", "request_media_metadata_changed", "/requestBody/" + key)
        lr, rr = left.get("responses", {}), right.get("responses", {})
        for code in sorted(lr.keys() - rr.keys()):
            emit("breaking", "declared_response_removed", "/responses/" + code)
        for code in sorted(rr.keys() - lr.keys()):
            emit("review", "declared_response_added", "/responses/" + code)
        for code in sorted(lr.keys() & rr.keys()):
            lh = {k.lower(): v for k, v in lr[code].get("headers", {}).items()}
            rh = {k.lower(): v for k, v in rr[code].get("headers", {}).items()}
            for header in sorted(set(lh) - set(rh)):
                emit("breaking", "declared_response_header_removed", f"/responses/{code}/headers/{header}")
            if lh != rh:
                emit("review", "declared_response_metadata_changed", f"/responses/{code}/headers")
            lcontent, rcontent = lr[code].get("content", {}), rr[code].get("content", {})
            for media in sorted(set(lcontent) - set(rcontent)):
                emit("breaking", "declared_response_media_type_removed", f"/responses/{code}/content/{media}")
            if lcontent != rcontent:
                emit("review", "declared_response_schema_or_provenance_changed", f"/responses/{code}/content")
        ignored = {"operationId", "parameters", "requestBody", "responses", "summary"}
        if {k:v for k,v in left.items() if k not in ignored} != {k:v for k,v in right.items() if k not in ignored}:
            emit("review", "operation_metadata_changed", "")
    if a["inventory"]["api_version"] != b["inventory"]["api_version"]:
        finding("", "", "review", "api_version_changed", "/info/version")
    findings.sort(key=lambda f: (f["path"], f["method"], f["location"], f["code"], f["severity"]))
    counts = {kind: sum(row["severity"] == kind for row in findings) for kind in ("breaking", "compatible", "review")}
    result = {
        "version": AUDIT_VERSION, "prior_snapshot_sha256": a["snapshot_sha256"], "current_snapshot_sha256": b["snapshot_sha256"],
        "prior_source_commit": a["source_commit"], "current_source_commit": b["source_commit"],
        "prior_schema_sha256": a["inventory"]["canonical_schema_sha256"], "current_schema_sha256": b["inventory"]["canonical_schema_sha256"],
        "api_versions": [a["inventory"]["api_version"], b["inventory"]["api_version"]],
        "api_version_changed": a["inventory"]["api_version"] != b["inventory"]["api_version"],
        "contract_version": CONTRACT_VERSION, "alias_parity_validated": True,
        "operation_counts": [len(old), len(new)], "normalized_operation_changes": counts, "findings": findings,
        "response_metadata": {"prior": _response_metadata(old), "current": _response_metadata(new)},
        "verdict": "breaking_changes_detected" if counts["breaking"] else "manual_review_required" if counts["review"] else
                   "compatible_in_supported_static_checks" if counts["compatible"] else "no_normalized_operation_changes_detected",
        "scope": _SCOPE,
    }
    return result | {"audit_sha256": _sha(result)}


def verify_audit(prior: dict, current: dict, report: dict) -> dict:
    rebuilt = audit_contracts(prior, current)
    if canonical_json(rebuilt) != canonical_json(report):
        raise ClientContractError("contract audit digest or metadata mismatch")
    return rebuilt
