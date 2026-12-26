"""Customer-controlled local composition of three native validation workflows.

Explicit manifest and independently recorded source pins; no network, shell,
order path or arbitrary module selection. Native output receipts are aggregate
but potentially financially sensitive. The completion manifest omits source
names, dates, monetary amounts and metrics. No evidence clearance is granted.
"""
from __future__ import annotations

import hashlib
import os
import re
import stat
from pathlib import Path

from quantai.multicurrency.intake import MAX_BYTES as PORTFOLIO_MAX_BYTES
from quantai.multicurrency.intake import RECEIPT_SCHEMA as PORTFOLIO_SCHEMA
from quantai.multicurrency.intake import receipt_bytes as portfolio_receipt
from quantai.multicurrency.intake import verify_against_source as portfolio_verify
from quantai.paper.journal import _checked_local_path, read_bounded
from quantai.paper.model import MAX_SAFE_INTEGER, canonical, strict_json
from quantai.research.commercial_sources import POLICY_SHA256, SOURCE_ID, assess_lineage, load_policy
from quantai.research.external_forecast_validation import MAX_BLOCK_LENGTH, MAX_HORIZON_MINUTES, parse_utc
from quantai.research.external_forecast_validation import MAX_BYTES as FORECAST_MAX_BYTES
from quantai.research.external_forecast_validation import SCHEMA as FORECAST_SCHEMA
from quantai.research.external_forecast_validation import receipt_bytes as forecast_receipt
from quantai.research.external_forecast_validation import verify_against_source as forecast_verify
from quantai.research.external_strategy_validation import MAX_BYTES as STRATEGY_MAX_BYTES
from quantai.research.external_strategy_validation import SCHEMA as STRATEGY_SCHEMA
from quantai.research.external_strategy_validation import receipt_bytes as strategy_receipt
from quantai.research.external_strategy_validation import verify_against_source as strategy_verify
from quantai.research.external_strategy_validation import write_receipt

ROOT = Path(__file__).absolute().parents[3]
INPUT_SCHEMA = "quantai-private-validation-project-v1"
OUTPUT_SCHEMA = "quantai-private-validation-project-run-v1"
COMPLETE = "project-run.json"
ROOT_NODE = "project-root"
MAX_MANIFEST_BYTES = 32 * 1024
MAX_OUTPUT_MANIFEST_BYTES = 64 * 1024
MAX_RECEIPT_BYTES = 256 * 1024
MAX_ITEMS = 3
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
FILENAME = re.compile(r"([A-Za-z0-9][A-Za-z0-9_-]{0,95})\.(csv|txt|json)\Z")
DIRECTORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}\Z")
DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])\Z", re.I)
KINDS = {
    "strategy": (STRATEGY_SCHEMA, STRATEGY_MAX_BYTES, {"csv", "txt"}),
    "forecast": (FORECAST_SCHEMA, FORECAST_MAX_BYTES, {"csv", "txt"}),
    "portfolio": (PORTFOLIO_SCHEMA, PORTFOLIO_MAX_BYTES, {"json"}),
}
AUTHORIZATION = {
    "actual_orders": False,
    "commercial_release": False,
    "market_or_model_performance": False,
    "portfolio_valuation_certification": False,
    "data_redistribution": False,
    "security_clearance": False,
    "customer_savings_or_revenue": False,
}
LIMITATIONS = (
    "Source pins establish identity of user-supplied bytes only; data authenticity, licenses, clocks, labels and ownership remain unverified.",
    "Strategy scores are descriptive paired returns; forecast scores are descriptive externally asserted probability/label support; portfolio is an asserted fixed long-only mark snapshot.",
    "The native calculations rerun locally on the exact supplied bytes. This is not independent market/model validation, valuation certification or measured operational performance.",
    "Declared source lineage classes do not establish actual provenance or commercial rights; unknown, noncommercial and conditionally reviewed data remain unresolved.",
    "The completion manifest has counts and digest commitments only, not source paths, names, dates, identifiers, monetary values, or scores. Native aggregate receipts still contain financially sensitive summaries.",
    "Per-kind units are not comparable; no pooled scores, financial advice, credentials, real trades, publication, or measured user savings.",
    "Verification requires original private inputs, their independently recorded pins, original declarations and separately recorded completion-manifest SHA-256 on a compatible local numerical runtime.",
)


def _sha(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def _pin(value) -> str:
    if type(value) is not str or not DIGEST.fullmatch(value):
        raise ValueError("independent lowercase SHA-256 required")
    return value


def _read_pin(path: Path, pin: str, limit: int) -> bytes:
    expected = _pin(pin)
    raw = read_bounded(path, limit)
    if not raw or _sha(raw) != expected:
        raise ValueError("independently pinned local file mismatch")
    return raw


def _fields(value, fields: set[str]) -> dict:
    if type(value) is not dict or set(value) != fields:
        raise ValueError("unexpected manifest fields")
    return value


def _id(value) -> str:
    if type(value) is not str or not SOURCE_ID.fullmatch(value) or value == ROOT_NODE:
        raise ValueError("invalid lineage identifier")
    return value


def _filename(value, allowed: set[str]) -> str:
    match = FILENAME.fullmatch(value) if type(value) is str else None
    if not match or match[2] not in allowed or DEVICE.fullmatch(match[1]):
        raise ValueError("only safe sibling file basenames admitted")
    return value


def _integer(value, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ValueError("bounded integer declaration required")
    return value


def _checked_json(raw: bytes):
    parsed = strict_json(raw)
    stack = [(parsed, 0)]
    count = 0
    while stack:
        node, depth = stack.pop()
        count += 1
        if count > 8192 or depth > 12:
            raise ValueError("manifest structure exceeds bound")
        if type(node) is dict:
            stack.extend((v, depth+1) for v in node.values())
        elif type(node) is list:
            stack.extend((v, depth+1) for v in node)
        elif type(node) is str and len(node) > 1024:
            raise ValueError("manifest text exceeds bound")
        elif type(node) is int and abs(node) > MAX_SAFE_INTEGER:
            raise ValueError("manifest integer exceeds bound")
    return parsed


def _declarations(kind, value):
    if kind == "strategy":
        d = _fields(value, {"basis", "clock"})
        if d["basis"] not in ("gross", "net") or d["clock"] not in ("business_daily", "calendar_daily"):
            raise ValueError("explicit return basis and clock required")
    elif kind == "forecast":
        d = _fields(value, {"horizon_minutes", "as_of_utc", "block_length_issue_clusters"})
        _integer(d["horizon_minutes"], 1, MAX_HORIZON_MINUTES)
        _integer(d["block_length_issue_clusters"], 1, MAX_BLOCK_LENGTH)
        parse_utc(d["as_of_utc"])
    elif kind == "portfolio":
        d = _fields(value, {"mode", "holding_basis"})
        if d != {"mode": "offline-valuation", "holding_basis": "fixed_long_only_no_liabilities"}:
            raise ValueError("explicit offline fixed-basket mode required")
    else:
        raise ValueError("unsupported project kind")
    return d


def _parse_manifest(raw: bytes) -> tuple[list[dict], dict[str, tuple[str, ...]]]:
    m = _fields(_checked_json(raw), {"schema", "items", "lineage"})
    if m["schema"] != INPUT_SCHEMA or type(m["items"]) is not list or not 1 <= len(m["items"]) <= MAX_ITEMS:
        raise ValueError("bounded private project manifest required")
    if type(m["lineage"]) is not dict or not 1 <= len(m["lineage"]) <= 127:
        raise ValueError("bounded declared lineage required")
    kinds, ids, files, pins = set(), set(), set(), set()
    items = []
    for value in m["items"]:
        row = _fields(value, {"id", "kind", "file", "sha256", "declarations"})
        kind = row["kind"]
        if type(kind) is not str or kind not in KINDS:
            raise ValueError("unrecognized project kind")
        node, file, pin = _id(row["id"]), _filename(row["file"], KINDS[kind][2]), _pin(row["sha256"])
        if kind in kinds or node in ids or file.casefold() in files or pin in pins:
            raise ValueError("duplicate kind, identifier, source basename or digest")
        _declarations(kind, row["declarations"])
        kinds.add(kind)
        ids.add(node)
        files.add(file.casefold())
        pins.add(pin)
        items.append(row)
    nodes = {}
    for name, parents in m["lineage"].items():
        if type(parents) is not list or len(parents) > 64:
            raise ValueError("lineage parent list outside bound")
        nodes[_id(name)] = tuple(_id(p) for p in parents)
    if any(node not in nodes or not nodes[node] for node in ids):
        raise ValueError("each item needs nonempty declared lineage")
    # Sort by known workflow kind rather than user's private identifier.
    return sorted(items, key=lambda r: r["kind"]), {**nodes, ROOT_NODE: tuple(sorted(ids))}


def _classes(gate: dict) -> dict:
    out: dict[str, int] = {}
    for row in gate["declared_sources"]:
        cls = row["class"]
        out[cls] = out.get(cls, 0)+1
    return out


def _reachable(nodes, target):
    out = {}
    pending = [target]
    while pending:
        node = pending.pop()
        if node not in out:
            out[node] = nodes[node]
            pending.extend(nodes[node])
    return out


def _manifest_path(path: Path) -> Path:
    path = _checked_local_path(path, exists=True)
    _filename(path.name, {"json"})
    if path.is_relative_to(ROOT):
        rel = path.relative_to(ROOT)
        if len(rel.parts) < 2 or rel.parts[0] not in ("artifacts", "data"):
            raise ValueError("private input within checkout must be in ignored data/artifacts")
    return path


def _native(kind: str, source: bytes, declarations: dict) -> bytes:
    if kind == "strategy":
        return strategy_receipt(source, basis=declarations["basis"], clock=declarations["clock"])
    if kind == "forecast":
        return forecast_receipt(source, horizon_minutes=declarations["horizon_minutes"],
                                as_of=declarations["as_of_utc"],
                                block_length=declarations["block_length_issue_clusters"])
    if kind == "portfolio":
        return portfolio_receipt(source)
    raise ValueError("unsupported native workflow")


def _native_reverify(kind: str, receipt: bytes, source: bytes, declarations: dict) -> None:
    pin = _sha(receipt)
    if kind == "strategy":
        result = strategy_verify(receipt, source, expected_sha256=pin, basis=declarations["basis"],
                                 clock=declarations["clock"])
    elif kind == "forecast":
        result = forecast_verify(receipt, source, expected_sha256=pin,
                                 horizon_minutes=declarations["horizon_minutes"],
                                 as_of=declarations["as_of_utc"],
                                 block_length=declarations["block_length_issue_clusters"])
    elif kind == "portfolio":
        result = portfolio_verify(receipt, source, expected_sha256=pin)
    else:
        raise ValueError("unsupported native verifier")
    if result.get("verified") is not True or result.get("receipt_sha256") != pin:
        raise ValueError("native exact recomputation failed")


def _status(kind: str, receipt: bytes, source: bytes) -> dict:
    if not 0 < len(receipt) <= MAX_RECEIPT_BYTES:
        raise ValueError("native receipt outside bound")
    obj = strict_json(receipt)
    if type(obj) is not dict or obj.get("schema") != KINDS[kind][0]:
        raise ValueError("unexpected native receipt schema")
    inner = _pin(obj.get("content_sha256"))
    body = {k: v for k, v in obj.items() if k != "content_sha256"}
    if canonical(obj)+b"\n" != receipt or _sha(canonical(body)) != inner:
        raise ValueError("native canonical content digest mismatch")
    if obj.get("input") != {"bytes": len(source), "sha256": _sha(source)}:
        raise ValueError("native receipt input commitment mismatch")
    cover = obj["coverage"]
    if kind == "strategy":
        if obj["scope"] != "descriptive_only" or obj["provenance"]["independent_validation"] != "not_established":
            raise ValueError("native strategy scope mismatch")
        n = _integer(cover["observations"], 2, 4096)
        counts = {"count_unit": "paired_return_observations", "count": n,
                  "unobserved_nominal_slots": _integer(cover["unobserved_nominal_slots"], 0, 110000)}
        status = obj["cost_sensitivity"]["status"]
        if status not in ("available", "withheld_reported_net", "withheld_missing_turnover"):
            raise ValueError("strategy cost withholding status invalid")
        details = {"cost_sensitivity": status}
        classification = "user_supplied_descriptive_returns"
    elif kind == "forecast":
        if (obj["scope"] != "descriptive_only" or obj["provenance"]["timing_and_labels"]
                != "externally_asserted_not_independently_verified"):
            raise ValueError("native forecast scope mismatch")
        n = _integer(cover["issued_rows"], 1, 4096)
        eligible = _integer(cover["label_observed_by_cutoff"], 0, n)
        paired = _integer(cover["eligible_label_support"]["joint"], 0, eligible)
        counts = {"count_unit": "issued_forecast_rows", "count": n, "eligible_labels": eligible,
                  "paired_labels": paired, "issue_clusters": _integer(cover["issue_cluster_count"], 1, n)}
        status = obj["uncertainty"]["status"]
        if status not in ("withheld_small_sample", "withheld_insufficient_valid_draws", "descriptive_percentile_only"):
            raise ValueError("forecast uncertainty status invalid")
        details = {"uncertainty": status}
        classification = "user_asserted_descriptive_binary_forecasts"
    elif kind == "portfolio":
        if obj["scope"] != "private_descriptive_fixed_basket_only":
            raise ValueError("native portfolio scope mismatch")
        n = _integer(cover["position_count"], 0, 64)
        counts = {"count_unit": "held_positions", "count": n,
                  "declared_currencies": _integer(cover["currency_count"], 2, 16),
                  "active_currencies": _integer(cover["active_currency_count"], 1, 16),
                  "absent_marks": _integer(cover["absent_mark_count"], 0, n),
                  "stale_marks": _integer(cover["stale_mark_count"], 0, n),
                  "fresh_marks": _integer(cover["fresh_mark_count"], 0, n)}
        if sum(counts[k] for k in ("absent_marks", "stale_marks", "fresh_marks")) != n:
            raise ValueError("portfolio mark count mismatch")
        complete = obj["complete_portfolio"]["nav_complete"]
        if type(complete) is not bool:
            raise ValueError("portfolio completeness status invalid")
        details = {"portfolio_snapshot": "complete_descriptive" if complete else "incomplete_withheld"}
        classification = "user_asserted_fixed_long_only_snapshot"
    else:
        raise ValueError("unsupported native output kind")
    return {
        "classification": classification,
        "receipt_schema": KINDS[kind][0],
        "receipt_file": kind+"-receipt.json",
        "receipt_bytes": len(receipt),
        "receipt_sha256": _sha(receipt),
        "internal_content_sha256": inner,
        "same_runtime_source_recomputed": True,
        "source_authenticity_verified": False,
        "counts": counts,
        "withholding_or_scope_status": details,
    }


def compose_project(manifest: Path, manifest_pin: str) -> tuple[dict[str, bytes], bytes]:
    path = _manifest_path(manifest)
    manifest_raw = _read_pin(path, manifest_pin, MAX_MANIFEST_BYTES)
    items, nodes = _parse_manifest(manifest_raw)
    policy_path = _checked_local_path(ROOT/"reports/commercial_source_policy.json", exists=True)
    _read_pin(policy_path, POLICY_SHA256, 65536)
    policy = load_policy(policy_path, POLICY_SHA256)
    combined = assess_lineage(policy, nodes, ROOT_NODE)
    files = {}
    reports = []
    inputs = []
    for item in items:
        kind = item["kind"]
        if item["file"].casefold() == path.name.casefold():
            raise ValueError("project manifest cannot serve as source")
        source_path = path.parent / item["file"]
        source = _read_pin(source_path, item["sha256"], KINDS[kind][1])
        raw = _native(kind, source, item["declarations"])
        _native_reverify(kind, raw, source, item["declarations"])
        info = _status(kind, raw, source)
        gate = assess_lineage(policy, _reachable(nodes, item["id"]), item["id"])
        reports.append({
            "kind": kind, "source_sha256": item["sha256"], "source_bytes": len(source),
            "declared_options_sha256": _sha(canonical(item["declarations"])),
            **info,
            "declared_source_classes": _classes(gate),
            "declared_synthetic_lineage_only": gate["synthetic_demo_candidate_only"],
            "commercial_release_cleared": False,
        })
        files[info["receipt_file"]] = raw
        inputs.append((source_path, item["sha256"], KINDS[kind][1], source))
    # Explicit second reads detect a source or manifest changed during composition,
    # without ever persisting input bytes in the output directory.
    for source_path, pin, limit, old in inputs:
        if _read_pin(source_path, pin, limit) != old:
            raise ValueError("source changed during project run")
    if _read_pin(path, manifest_pin, MAX_MANIFEST_BYTES) != manifest_raw:
        raise ValueError("manifest changed during project run")
    body = {
        "schema": OUTPUT_SCHEMA,
        "scope": "Local user-supplied native descriptive arithmetic and exact source-byte recomposition only.",
        "input_manifest_sha256": manifest_pin,
        "source_policy_sha256": POLICY_SHA256,
        "item_count": len(reports),
        "items": reports,
        "declared_unique_source_classes": _classes(combined),
        "declared_synthetic_lineage_only": combined["synthetic_demo_candidate_only"],
        "declared_source_rights_verified": False,
        "commercial_clearance": "withheld_pending_separate_rights_and_product_review",
        "authorization": dict(AUTHORIZATION),
        "limitations": list(LIMITATIONS),
    }
    completion = canonical({**body, "project_run_content_sha256": _sha(canonical(body))})+b"\n"
    if len(completion) > MAX_OUTPUT_MANIFEST_BYTES:
        raise ValueError("completion manifest exceeds bound")
    return files, completion


def _output_path(path: Path) -> Path:
    path = _checked_local_path(path, exists=False)
    if not DIRECTORY.fullmatch(path.name) or DEVICE.fullmatch(path.name):
        raise ValueError("invalid private output directory basename")
    if path.is_relative_to(ROOT):
        rel = path.relative_to(ROOT)
        if len(rel.parts) < 2 or rel.parts[0] != "artifacts":
            raise ValueError("private output within checkout must be under ignored artifacts")
    return path


def _directory(path: Path) -> os.stat_result:
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise ValueError("private output directory must not be reparse or symbolic path")
    return info


def _inventory(path: Path, names: set[str]) -> None:
    seen = set()
    with os.scandir(path) as scan:
        for item in scan:
            if len(seen) >= len(names) or item.name not in names or not item.is_file(follow_symlinks=False):
                raise ValueError("unexpected private output inventory")
            seen.add(item.name)
    if seen != names:
        raise ValueError("incomplete private output inventory")


def _readback(path: Path, files: dict[str, bytes], completion: bytes | None = None) -> None:
    info = _directory(path)
    expected = set(files) if completion is None else {*files, COMPLETE}
    _inventory(path, expected)
    for name, data in files.items():
        if read_bounded(path/name, MAX_RECEIPT_BYTES) != data:
            raise ValueError("native aggregate receipt readback mismatch")
    if completion is not None and read_bounded(path/COMPLETE, MAX_OUTPUT_MANIFEST_BYTES) != completion:
        raise ValueError("completion manifest readback mismatch")
    _inventory(path, expected)
    if not os.path.samestat(info, _directory(path)):
        raise ValueError("private output directory identity changed")


def run_project(manifest: Path, manifest_pin: str, output: Path) -> dict:
    """Only create a fresh private directory, write native receipts, manifest last."""
    output = _output_path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError("private project directory already exists")
    files, completion = compose_project(manifest, manifest_pin)
    output.mkdir()
    for name, blob in files.items():
        write_receipt(output/name, blob)
    _readback(output, files)
    write_receipt(output/COMPLETE, completion)
    _readback(output, files, completion)
    return {"verified": True, "project_run_sha256": _sha(completion), "receipt_files": len(files),
            "output_files": len(files)+1, "commercial_release_cleared": False, "actual_orders": 0}


def verify_project(manifest: Path, manifest_pin: str, output: Path, output_pin: str) -> dict:
    """Independently recompute exact receipt files from original private inputs."""
    output = _output_path(output)
    _directory(output)
    observed = _read_pin(output/COMPLETE, output_pin, MAX_OUTPUT_MANIFEST_BYTES)
    files, expected = compose_project(manifest, manifest_pin)
    if observed != expected:
        raise ValueError("private project completion differs from recomposition")
    _readback(output, files, expected)
    return {"verified": True, "project_run_sha256": output_pin, "receipt_files": len(files),
            "commercial_release_cleared": False, "actual_orders": 0}
