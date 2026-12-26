"""Source-pinned OSV declared dependency advisory review (not vulnerability certification)."""
from __future__ import annotations

import base64
import binascii
import re
import urllib.error
import urllib.request
from collections import Counter
from datetime import UTC, datetime, timedelta
from html import escape

from quantai.paper.model import canonical, strict_json
from quantai.research import dependency_inventory as inventory
from quantai.research import private_validation_project as paths
from quantai.research.external_strategy_validation import write_receipt

PLAN = "quantai-declared-osv-query-plan-v1"
CAPTURE = "quantai-declared-osv-capture-v1"
REPORT = "quantai-declared-advisory-review-v1"
URL = "https://api.osv.dev/v1/querybatch"
JSON = "advisory-review.json"
HTML = "advisory-review.html"
MAX_BYTES = 4*1024*1024
MAX_RESPONSE = 512*1024
BATCH = 40
MAX_QUERIES = 1000
MAX_AGE_DAYS = 7
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{1,127}\Z")
NAME = re.compile(r"(?:@[a-z0-9._-]+/)?[a-z0-9._-]+\Z")
VERSION = re.compile(r"[0-9][A-Za-z0-9.+!_-]{0,95}\Z")
AUTH = dict.fromkeys(("security_certification", "zero_vulnerability_claim", "installed_runtime_verified",
                      "upgrade_authorized", "commercial_release", "external_sharing"), False)
LIMITS = (
    "Queries cover exact declared dependency names/versions in fixed Python platform profiles and npm lock positions, not installed/runtime or complete transitive graph.",
    "OSV querybatch returns advisory identifiers and modified timestamps only; aliases may refer to the same vulnerability. Counts are package-version/advisory matches, not unique vulnerabilities.",
    "A complete response with no advisory IDs means no matches returned by this source at that captured time, never safe or vulnerability-free.",
    "Pagination, failed responses, missing rows, stale captures and unsupported response shapes withhold current review. No error is converted to a clean match.",
    "Capture timestamps are locally observed or supplied, not independently authenticated service freshness; source records may lag disclosure.",
    "No severity/reachability/fix version is inferred from identifiers. Obtain authoritative detail and review remediation before altering any lock.",
    "Query sends only public declared package ecosystem, name and version; no repository source, commit hash, credentials or private data is transmitted.",
    "Generated captures are tests, never current security evidence. This local review grants no commercial, production or security approval.",
)


def _must(ok, message):
    if not ok:
        raise ValueError(message)


def _utc(value):
    _must(type(value) is str and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,9})?Z",
                                            value) is not None, "canonical UTC timestamp required")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _now():
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _identity(eco, name, version):
    _must(eco in ("PyPI", "npm") and type(name) is str and NAME.fullmatch(name) and ".." not in name
          and (eco == "npm" or "/" not in name) and type(version) is str and VERSION.fullmatch(version),
          "unsupported exact package identity")
    return eco, name, version


def plan_from_bom(bom, revision, bom_pin):
    summary = inventory.validate_inventory(bom)
    _must(summary["revision"] == revision, "inventory revision mismatch")
    paths._pin(bom_pin)
    counts = Counter()
    for row in bom["components"]:
        if row["type"] != "library":
            continue
        ref = row["bom-ref"]
        if ref.startswith("quantai:pypi:"):
            eco, name = "PyPI", row["name"]
        elif ref.startswith("quantai:npm:"):
            eco, name = "npm", (row["group"]+"/" if "group" in row else "")+row["name"]
        else:
            raise ValueError("unsupported library ecosystem")
        counts[_identity(eco, name, row["version"])] += 1
    _must(0 < len(counts) <= MAX_QUERIES, "bounded query count required")
    return {"schema": PLAN, "revision": revision, "inventory_sha256": bom_pin,
            "queries": [{"ecosystem": eco, "name": name, "version": version, "declared_positions": count}
                        for (eco, name, version), count in sorted(counts.items())]}


def source_plan(repo, revision, bom_file, bom_pin):
    raw = paths._read_pin(bom_file, bom_pin, inventory.MAX_BOM)
    bom = inventory.build_inventory(repo, revision)
    _must(raw == inventory.encode(bom), "inventory differs from exact committed source")
    return plan_from_bom(bom, revision, bom_pin)


def _queries(plan):
    _must(plan["schema"] == PLAN, "wrong query plan")
    out = []
    prior = None
    for item in plan["queries"]:
        key = _identity(item["ecosystem"], item["name"], item["version"])
        paths._integer(item["declared_positions"], 1, 10000)
        _must(prior is None or prior < key, "noncanonical query order/duplicate")
        prior = key
        out.append({"package": {"ecosystem": key[0], "name": key[1]}, "version": key[2]})
    _must(0 < len(out) <= MAX_QUERIES, "query count")
    return out


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _query_http(queries):
    # No account, authorization header, repository identifier or custom endpoint.
    request = urllib.request.Request(URL, data=canonical({"queries": queries}),
                                     headers={"Content-Type": "application/json", "Accept": "application/json"},
                                     method="POST")
    # Explicit direct transport, avoiding private proxy credentials from ambient configuration.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(request, timeout=20) as response:
            if response.status != 200:
                return "http_error", None
            raw = response.read(MAX_RESPONSE+1)
            if not 0 < len(raw) <= MAX_RESPONSE:
                return "response_size_unverified", None
            return "http_200", raw
    except urllib.error.HTTPError:
        return "http_error", None
    except (urllib.error.URLError, TimeoutError, OSError):
        return "network_or_transport_unavailable", None


def capture(plan, query=_query_http, now=_now):
    start = now()
    rows = _queries(plan)
    batches = []
    for i in range(0, len(rows), BATCH):
        request = rows[i:i+BATCH]
        status, raw = query(request)
        batches.append({"offset": i, "count": len(request), "status": status,
                        "raw_response_base64": base64.b64encode(raw).decode("ascii") if raw is not None else None,
                        "response_sha256": paths._sha(raw) if raw is not None else None})
    end = now()
    return {"schema": CAPTURE, "mode": "live_public_query_observation",
            "plan_sha256": paths._sha(canonical(plan)+b"\n"), "started_utc": start, "completed_utc": end,
            "batches": batches}


def _decode_response(batch, expected):
    row = paths._fields(batch, {"offset", "count", "status", "raw_response_base64", "response_sha256"})
    status = row["status"]
    _must(status in ("http_200", "http_error", "network_or_transport_unavailable", "response_size_unverified"),
          "unexpected capture status")
    if status != "http_200":
        _must(row["raw_response_base64"] is None and row["response_sha256"] is None,
              "failed response cannot contain admitted bytes")
        return [(status, [])]*expected
    value = row["raw_response_base64"]
    _must(type(value) is str and 0 < len(value) <= 4*((MAX_RESPONSE+2)//3), "bounded response encoding")
    try:
        raw = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ValueError("malformed response encoding") from exc
    _must(base64.b64encode(raw).decode("ascii") == value and 0 < len(raw) <= MAX_RESPONSE
          and paths._sha(raw) == paths._pin(row["response_sha256"]), "response commitment mismatch")
    # A malformed, incomplete or changed API shape is unknown, never a no-match.
    try:
        body = paths._fields(strict_json(raw), {"results"})
        results = body["results"]
        if type(results) is not list or len(results) != expected:
            raise ValueError("response cardinality mismatch")
    except (ValueError, TypeError, RecursionError):
        return [("response_shape_unverified", [])]*expected
    accepted = []
    for result in results:
        try:
            _must(type(result) is dict and set(result) <= {"vulns", "next_page_token"}, "unknown response fields")
            if "next_page_token" in result:
                _must(type(result["next_page_token"]) is str and result["next_page_token"],
                      "invalid pagination token")
                accepted.append(("pagination_incomplete", []))
                continue
            vulns = result.get("vulns", [])
            _must(type(vulns) is list and len(vulns) <= 1000, "bounded advisory list")
            seen = set()
            items = []
            for v in vulns:
                v = paths._fields(v, {"id", "modified"})
                _must(type(v["id"]) is str and ID.fullmatch(v["id"]) and v["id"] not in seen,
                      "invalid or duplicate advisory id")
                _utc(v["modified"])
                seen.add(v["id"])
                items.append(v)
            accepted.append(("matches_returned" if items else "no_matches_returned", sorted(items, key=lambda x:x["id"])))
        except (ValueError, TypeError, RecursionError):
            accepted.append(("response_shape_unverified", []))
    return accepted


def summarize(plan, cap, as_of):
    cap = paths._fields(cap, {"schema", "mode", "plan_sha256", "started_utc", "completed_utc", "batches"})
    _must(cap["schema"] == CAPTURE and cap["mode"] in ("live_public_query_observation", "generated_fixture")
          and cap["plan_sha256"] == paths._sha(canonical(plan)+b"\n"), "capture/plan mismatch")
    start, end, evaluation = map(_utc, (cap["started_utc"], cap["completed_utc"], as_of))
    _must(start <= end <= evaluation and end-start <= timedelta(hours=2), "invalid capture/review chronology")
    fresh = evaluation-end <= timedelta(days=MAX_AGE_DAYS)
    rows = _queries(plan)
    batches = cap["batches"]
    _must(type(batches) is list and len(batches) == (len(rows)+BATCH-1)//BATCH, "batch coverage mismatch")
    statuses = []
    for i, row in enumerate(batches):
        expected = min(BATCH, len(rows)-i*BATCH)
        _must(type(row["offset"]) is int and type(row["count"]) is int and row["offset"] == i*BATCH
              and row["count"] == expected, "batch order/count mismatch")
        statuses.extend(_decode_response(row, expected))
    details = []
    for query, (state, items) in zip(plan["queries"], statuses, strict=True):
        # Modified timestamp beyond capture end is inconsistent; retain unknown rather than infer knowledge.
        if any(_utc(v["modified"]) > end for v in items):
            state, items = "response_time_unverified", []
        details.append({**query, "captured_result": state, "advisories": items,
                        "freshness": "within_declared_window" if fresh else "stale"})
    observed = Counter(row["captured_result"] for row in details)
    complete = sum(observed[k] for k in ("matches_returned", "no_matches_returned"))
    live = cap["mode"] == "live_public_query_observation"
    return {"schema": REPORT, "source": "OSV public querybatch",
            "mode": cap["mode"], "revision": plan["revision"], "inventory_sha256": plan["inventory_sha256"],
            "plan_sha256": cap["plan_sha256"], "capture_sha256": paths._sha(canonical(cap)+b"\n"),
            "capture_completed_utc": cap["completed_utc"], "review_as_of_utc": as_of,
            "freshness": "within_declared_window" if fresh else "stale",
            "max_capture_age_days": MAX_AGE_DAYS, "declared_unique_query_count": len(rows),
            "declared_component_position_count": sum(x["declared_positions"] for x in details),
            "captured_result_counts": dict(sorted(observed.items())), "captured_complete_queries": complete,
            "captured_unknown_queries": len(rows)-complete,
            "current_source_reviewed_query_count": complete if live and fresh else 0,
            "captured_advisory_matches_nonunique": sum(len(x["advisories"]) for x in details),
            "review_state": "all_queries_complete_at_capture_not_security_clearance"
                if live and fresh and complete == len(rows) else "current_source_coverage_incomplete_or_withheld",
            "package_results": details, "authorization": dict(AUTH), "limitations": list(LIMITS)}


def _report_files(plan, cap, as_of, detail_raw=None, roles=None):
    body = summarize(plan, cap, as_of)
    detail_summary = (add_details(body,cap,detail_raw,as_of) if detail_raw is not None else
                      {"detail_capture_sha256":None,"detail_capture_completed_utc":None,
                       "detail_state_counts":{},"detail_freshness":"not_captured"})
    package_rows = body.pop("package_results")
    for row in package_rows:
        key = (row["ecosystem"], row["name"], row["version"])
        row["declared_roles"] = sorted(roles[key]) if roles is not None else []
    body["advisory_details"] = detail_summary
    body["matched_package_versions_by_ecosystem"] = dict(sorted(Counter(
        row["ecosystem"] for row in package_rows if row["advisories"]).items()))
    body["matched_package_roles_nonexclusive"] = dict(sorted(Counter(
        role for row in package_rows if row["advisories"] for role in row["declared_roles"]).items()))
    private = {"schema":"quantai-private-declared-advisory-details-v1","revision":body["revision"],
               "capture_sha256":body["capture_sha256"],"detail_capture_sha256":detail_summary["detail_capture_sha256"],
               "package_results":package_rows,"authorization":dict(AUTH)}
    private_raw = canonical(private)+b"\n"
    body["private_detail_sha256"] = paths._sha(private_raw)
    items = ['<!doctype html><html lang="en"><meta charset="utf-8"><title>Declared advisory review</title>',
             '<h1>Declared dependency advisory review</h1><p>No security certification.</p>',
             '<p>Capture status: '+escape(body["review_state"])+'</p>',
             '<p>Unique queries: '+str(body["declared_unique_query_count"])+'; complete captured: '
             +str(body["captured_complete_queries"])+'; currently reviewed: '
             +str(body["current_source_reviewed_query_count"])+'</p><h2>Aggregate advisory evidence</h2><p>'
             +str(body["captured_advisory_matches_nonunique"])+' package-version/advisory ID matches; '
             'see separately retained private details for names, IDs and reported fixed range events.</p>']
    items.extend(['<h2>Remediation gates</h2><p>Review authoritative details and affected installed/runtime '
                  'version, reachability, fixed versions, compatibility and regression tests before a lock change. '
                  'Unknown or stale query results require another authorized public check; do not assume no matches.</p>',
                  '<h2>Scope</h2><ul>', *('<li>'+escape(x)+'</li>' for x in LIMITS), '</ul></html>\n'])
    return {JSON: canonical(body)+b"\n", HTML: "".join(items).encode(), PRIVATE:private_raw}


def capture_file(output, plan):
    output = paths._checked_local_path(output, exists=False)
    paths._filename(output.name, {"json"})
    _must(not output.exists(), "fresh capture file required")
    raw = canonical(capture(plan))+b"\n"
    _must(len(raw) <= MAX_BYTES, "capture exceeds bound")
    write_receipt(output, raw)
    return {"capture_sha256": paths._sha(raw), "plan_sha256": paths._sha(canonical(plan)+b"\n")}


def compose(plan, capture_path, capture_pin, as_of, detail_path=None, detail_pin=None, roles=None):
    raw = paths._read_pin(capture_path, capture_pin, MAX_BYTES)
    cap = strict_json(raw)
    _must(raw == canonical(cap)+b"\n", "capture must use canonical exact bytes")
    _must((detail_path is None) == (detail_pin is None), "detail file and independent pin must be paired")
    detail = paths._read_pin(detail_path,detail_pin,MAX_BYTES) if detail_path is not None else None
    return _report_files(plan, cap, as_of, detail, roles)


def _check(directory, files):
    paths._directory(directory)
    paths._inventory(directory, set(files))
    for name, raw in files.items():
        _must(paths.read_bounded(directory/name, MAX_BYTES) == raw, "advisory report mismatch")


def _result(files):
    return {"verified": True, "report_sha256": paths._sha(files[JSON]), "security_certification": False}


def create(directory, *args):
    directory = paths._output_path(directory)
    _must(not directory.exists() and not directory.is_symlink(), "fresh report directory required")
    files = compose(*args)
    directory.mkdir()
    for name in (PRIVATE, HTML, JSON):
        write_receipt(directory/name, files[name])
    _check(directory, files)
    return _result(files)


def verify(directory, expected, *args):
    directory = paths._output_path(directory)
    paths._directory(directory)
    seen = paths._read_pin(directory/JSON, expected, MAX_BYTES)
    files = compose(*args)
    _must(seen == files[JSON], "report differs from exact offline recomposition")
    _check(directory, files)
    return _result(files)

DETAIL_CAPTURE = "quantai-osv-advisory-detail-capture-v1"
PRIVATE = "PRIVATE-advisory-details.json"
MAX_DETAILS = 200
FIXED = re.compile(r"[A-Za-z0-9][A-Za-z0-9.+!_-]{0,127}\Z")
VENDOR_URL = re.compile(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/security/advisories/GHSA-[a-z0-9-]+\Z")


def _detail_http(advisory):
    _must(type(advisory) is str and ID.fullmatch(advisory), "invalid advisory identifier")
    request = urllib.request.Request("https://api.osv.dev/v1/vulns/"+advisory, headers={"Accept":"application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(request, timeout=15) as response:
            raw = response.read(MAX_RESPONSE+1)
            if response.status != 200:
                return "http_error", None
            if not 0 < len(raw) <= MAX_RESPONSE:
                return "response_size_unverified", None
            return "http_200", raw
    except urllib.error.HTTPError:
        return "http_error", None
    except (urllib.error.URLError, TimeoutError, OSError):
        return "network_or_transport_unavailable", None


def detail_capture(plan, cap, query=_detail_http, now=_now):
    _must(cap["mode"] == "live_public_query_observation", "no external query for generated fixtures")
    b = summarize(plan, cap, cap["completed_utc"])
    ids = sorted({v["id"] for row in b["package_results"] for v in row["advisories"]})
    _must(len(ids) <= MAX_DETAILS, "bounded detail query count")
    start = now()
    rows = []
    for advisory in ids:
        status, raw = query(advisory)
        rows.append({"id":advisory,"status":status,
                     "raw_response_base64":base64.b64encode(raw).decode() if raw is not None else None,
                     "response_sha256":paths._sha(raw) if raw is not None else None})
    return {"schema":DETAIL_CAPTURE,"query_capture_sha256":paths._sha(canonical(cap)+b"\n"),
            "started_utc":start,"completed_utc":now(),"details":rows}


def _detail_row(row, expected_id):
    row = paths._fields(row,{"id","status","raw_response_base64","response_sha256"})
    _must(row["id"] == expected_id, "advisory detail order or identity mismatch")
    status = row["status"]
    _must(status in ("http_200","http_error","network_or_transport_unavailable","response_size_unverified"),
          "invalid detail status")
    if status != "http_200":
        _must(row["raw_response_base64"] is None and row["response_sha256"] is None,
              "failed detail cannot admit bytes")
        return None, status
    text = row["raw_response_base64"]
    _must(type(text) is str and 0 < len(text) <= 4*((MAX_RESPONSE+2)//3), "detail encoding bound")
    try:
        raw = base64.b64decode(text,validate=True)
    except (ValueError,binascii.Error) as exc:
        raise ValueError("invalid detail encoding") from exc
    _must(base64.b64encode(raw).decode() == text and 0 < len(raw) <= MAX_RESPONSE
          and paths._sha(raw) == paths._pin(row["response_sha256"]), "detail commitment mismatch")
    try:
        record = strict_json(raw)
        _must(type(record) is dict and record["id"] == expected_id, "wrong advisory record identity")
        _utc(record["modified"])
        return record, "detail_returned"
    except (ValueError, TypeError, KeyError, RecursionError):
        return None, "detail_shape_unverified"


def _fixed_events(record, eco, name, query_modified):
    # Do not infer a universal patched dependency version from multiple affected ranges.
    if record.get("withdrawn") is not None:
        return "withdrawn_record_review", [], []
    if _utc(record["modified"]) != _utc(query_modified):
        return "detail_modified_differs_from_query", [], []
    fixed = set()
    matched = False
    for affected in record.get("affected", []):
        package = affected.get("package", {})
        if package.get("ecosystem") != eco or package.get("name") != name:
            continue
        matched = True
        for item in affected.get("ranges", []):
            if item.get("type") not in ("SEMVER","ECOSYSTEM"):
                continue
            for event in item.get("events", []):
                value = event.get("fixed")
                if value is not None:
                    _must(type(value) is str and FIXED.fullmatch(value), "invalid fixed event")
                    fixed.add(value)
    refs = sorted({x["url"] for x in record.get("references",[]) if type(x) is dict
                   and type(x.get("url")) is str and VENDOR_URL.fullmatch(x["url"])})
    if not matched:
        return "affected_package_unverified", [], []
    return "matching_detail_fixed_events" if fixed else "matching_detail_no_fixed_event", sorted(fixed), refs


def add_details(body, cap, raw, as_of):
    detail = paths._fields(strict_json(raw), {"schema","query_capture_sha256","started_utc","completed_utc","details"})
    _must(raw == canonical(detail)+b"\n" and detail["schema"] == DETAIL_CAPTURE
          and detail["query_capture_sha256"] == paths._sha(canonical(cap)+b"\n"), "detail capture mismatch")
    begin,end,evaluation = map(_utc,(detail["started_utc"],detail["completed_utc"],as_of))
    _must(_utc(cap["completed_utc"]) <= begin <= end <= evaluation and end-begin <= timedelta(hours=2),
          "invalid detail chronology")
    ids = sorted({v["id"] for row in body["package_results"] for v in row["advisories"]})
    _must(type(detail["details"]) is list and len(ids) == len(detail["details"]) <= MAX_DETAILS,
          "detail coverage mismatch")
    records = {i:_detail_row(row,i) for i,row in zip(ids,detail["details"],strict=True)}
    counts = Counter()
    for row in body["package_results"]:
        for v in row["advisories"]:
            record,state = records[v["id"]]
            fixed,refs=[],[]
            if record is not None:
                try:
                    if _utc(record["modified"]) > end:
                        state = "detail_time_unverified"
                    else:
                        state,fixed,refs = _fixed_events(record,row["ecosystem"],row["name"],v["modified"])
                except (ValueError,TypeError,AttributeError,KeyError):
                    state,fixed,refs = "detail_shape_unverified",[],[]
            v["detail_status"] = state
            v["reported_fixed_range_events_not_upgrade_recommendation"] = fixed
            v["vendor_advisory_urls_reported_by_osv"] = refs
            v["official_global_advisory_url"] = ("https://github.com/advisories/"+v["id"]
                                                 if v["id"].startswith("GHSA-") else None)
            counts[state] += 1
    return {"detail_capture_sha256":paths._sha(raw),"detail_capture_completed_utc":detail["completed_utc"],
            "detail_state_counts":dict(sorted(counts.items())),
            "detail_freshness":"within_declared_window" if evaluation-end <= timedelta(days=MAX_AGE_DAYS) else "stale"}


def source_roles(repo,revision):
    """Declared role evidence only, not installed/runtime reachability."""
    from quantai.research.npm_lock_audit import git_blob
    bom = inventory.build_inventory(repo,revision)
    package = strict_json(git_blob(repo,revision,"apps/web/package.json"))
    runtime = set(package["dependencies"])
    dev = set(package["devDependencies"])
    root_targets = next(set(x["dependsOn"]) for x in bom["dependencies"] if x["ref"] == inventory.WEB_REF)
    other_targets = {r for x in bom["dependencies"] if x["ref"] != inventory.WEB_REF for r in x["dependsOn"]}
    roles = {}
    for c in bom["components"]:
        if c["type"] != "library":
            continue
        ref = c["bom-ref"]
        prop = inventory.property_dict(c["properties"])
        if ref.startswith("quantai:pypi:"):
            key = ("PyPI",c["name"],c["version"])
            labels = set()
            if prop["quantai:direct_runtime_profiles"]:
                labels.add("python_direct_runtime")
            if prop["quantai:direct_dev_profiles"]:
                labels.add("python_direct_dev")
            if not labels:
                labels.add("python_other_declared_lock_component")
        else:
            name = (c["group"]+"/" if "group" in c else "")+c["name"]
            key = ("npm",name,c["version"])
            labels = set()
            if ref in root_targets and name in runtime:
                labels.add("npm_direct_runtime")
            if ref in root_targets and name in dev:
                labels.add("npm_direct_dev")
            if ref in other_targets:
                labels.add("npm_other_declared_graph_target")
            if not labels:
                labels.add("npm_other_declared_lock_position")
        roles.setdefault(key,set()).update(labels)
    return roles
