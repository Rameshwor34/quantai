"""Local one-region monthly Parquet snapshots, exact version and restore gates.

A pin establishes byte identity, not source accuracy, original availability or
commercial rights. This lane never fetches data, exports remotely or deletes
an admitted capture. No generic asset-price semantics: daily positive raw
equity close ticks and compatible share volume only.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import UTC, date, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.dataset as ds
import pyarrow.parquet as pq

from quantai.research import external_strategy_validation as native

SCHEMA_VERSION = "monthly-raw-equity-v1"
SNAPSHOT = "quantai-monthly-partition-snapshot-v1"
PLAN = "quantai-monthly-partition-plan-v1"
SCHEMA = pa.schema([
    pa.field("date", pa.date32(), nullable=False),
    pa.field("instrument_id", pa.string(), nullable=False),
    pa.field("price_ticks", pa.int64(), nullable=False),
    pa.field("share_volume", pa.int64(), nullable=False),
])
FIELDS = tuple(SCHEMA.names)
MAX_OBJECT = 8 * 1024**2
MAX_EXPANDED = 32 * 1024**2
MAX_ROWS = 200_000
MAX_MONTHS = 36
MAX_VERSIONS = 24
MAX_OBJECTS = 160
MAX_ARCHIVE_BYTES = 256 * 1024**2
MAX_MANIFEST = 64 * 1024
MAX_BATCH = 4096
SAFE_ID = re.compile(r"[A-Za-z0-9_.-]{1,40}\Z")
SHA = re.compile(r"[0-9a-f]{64}\Z")
MONTH = re.compile(r"[0-9]{4}-[0-9]{2}\Z")
DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")
CONTRACT_KEYS = {"scope", "source_id", "region", "currency", "schema_version", "semantic_version",
                 "price_basis", "price_scale", "volume_basis", "rights_declaration", "rights_reference",
                 "local_export_permitted", "local_use_expiry_utc"}


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _keys(obj, expected):
    _require(type(obj) is dict and set(obj) == set(expected), "unexpected exact object fields")
    return obj


def _unique(items):
    out = {}
    for k, v in items:
        _require(k not in out, "duplicate JSON key")
        out[k] = v
    return out


def _bad(_):
    raise ValueError("nonfinite JSON")


def _json(blob):
    return json.loads(blob.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_bad)


def _sha(value):
    _require(type(value) is str and SHA.fullmatch(value), "invalid SHA-256 pin")
    return value


def _hash(blob):
    return hashlib.sha256(blob).hexdigest()


def _month(value):
    _require(type(value) is str and MONTH.fullmatch(value), "ISO month required")
    d = date.fromisoformat(value + "-01")
    _require(1900 <= d.year <= 2199, "month outside bounded support")
    return value


def _day(value):
    _require(type(value) is str and DAY.fullmatch(value), "ISO native date required")
    d = date.fromisoformat(value)
    _require(1900 <= d.year <= 2199, "date outside bounded support")
    return d


def _stamp(value):
    _require(type(value) is str and STAMP.fullmatch(value), "UTC seconds timestamp required")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _safe_id(value):
    _require(type(value) is str and SAFE_ID.fullmatch(value), "bounded identifier required")
    return value


def contract_check(contract, *, generated, operation_utc=None):
    _keys(contract, CONTRACT_KEYS)
    _safe_id(contract["source_id"])
    _safe_id(contract["region"])
    _safe_id(contract["rights_reference"])
    _require(type(contract["local_export_permitted"]) is bool, "explicit local export permission required")
    _require(type(contract["currency"]) is str and re.fullmatch(r"[A-Z]{3}", contract["currency"])
             and contract["schema_version"] == SCHEMA_VERSION and contract["semantic_version"] == 1
             and type(contract["semantic_version"]) is int and type(contract["price_scale"]) is int
             and contract["price_scale"] == 10_000 and contract["price_basis"] == "raw_close_ticks"
             and contract["volume_basis"] == "compatible_native_shares", "unsupported source schema or economic units")
    if generated:
        _require(contract["scope"] == "generated_fixture" and contract["rights_declaration"] == "generated_local_only"
                 and contract["rights_reference"] == "generated_fixture"
                 and contract["local_use_expiry_utc"] is None, "generated scope must remain explicit")
    else:
        _require(contract["scope"] == "client_owned_local_input"
                 and contract["rights_declaration"] == "caller_declared_private_local_use",
                 "explicit client-owned local-use declaration required")
        expiry = _stamp(contract["local_use_expiry_utc"])
        current = operation_utc or datetime.now(UTC)
        _require(current.tzinfo is not None and current < expiry, "declared local-use expiry reached")
    return contract


def _safe_dir(path):
    p = Path(path).absolute()
    native._safe_parent(p / ".child")
    _require(p.is_dir() and not p.is_symlink(), "safe existing directory required")
    return p


def _archive(root, *, create=False):
    root = Path(root).absolute()
    native._safe_parent(root)
    if create and not root.exists():
        root.mkdir()
    root = _safe_dir(root)
    if create:
        _require(set(p.name for p in root.iterdir()) <= {"objects", "snapshots"},
                 "archive root must contain only its designated directories")
    for name in ("objects", "snapshots"):
        d = root / name
        if create and not d.exists():
            d.mkdir()
        _safe_dir(d)
    return root


def _physical_inventory(root):
    """Single-writer physical cap; unreachable objects never silently discarded."""
    counts = {}
    for name, suffix, limit, cap in (("objects", ".parquet", MAX_OBJECT, MAX_OBJECTS),
                                     ("snapshots", ".json", MAX_MANIFEST, MAX_VERSIONS)):
        total = count = 0
        for f in (root/name).iterdir():
            _require(f.name.endswith(suffix) and SHA.fullmatch(f.name[:-len(suffix)]),
                     "unexpected archive inventory file")
            st = f.lstat()
            _require(native._safe_stat(st) and 0 < st.st_size <= limit, "unsafe archive inventory file")
            count += 1
            total += st.st_size
            _require(count <= cap, "physical archive file count exceeds cap")
        counts[name+"_count"] = count
        counts[name+"_bytes"] = total
    _require(counts["objects_bytes"] <= MAX_ARCHIVE_BYTES, "physical archive bytes exceed cap")
    return counts


def _object(root, sha):
    return root / "objects" / (_sha(sha) + ".parquet")


def _snapshot(root, sha):
    return root / "snapshots" / (_sha(sha) + ".json")


def _stream_hash(path, limit):
    """Bounded streaming pin check, same-path/descriptor verification."""
    native._safe_parent(path)
    before = path.lstat()
    _require(native._safe_stat(before) and 0 < before.st_size <= limit, "unsafe or oversized archive object")
    h = hashlib.sha256()
    consumed = 0
    with path.open("rb") as f:
        opened = os.fstat(f.fileno())
        _require(native._safe_stat(opened) and os.path.samestat(before, opened), "object identity changed")
        while chunk := f.read(1 << 20):
            consumed += len(chunk)
            _require(consumed <= limit, "object exceeds streaming cap")
            h.update(chunk)
        after = os.fstat(f.fileno())
    observed = path.lstat()
    _require(native._safe_stat(observed) and os.path.samestat(after, observed)
             and before.st_size == after.st_size == consumed and before.st_mtime_ns == after.st_mtime_ns,
             "object changed during streaming verification")
    return h.hexdigest(), consumed, after.st_mtime_ns


def _parquet_metadata(pf):
    _require(pf.schema_arrow.equals(SCHEMA, check_metadata=True), "unexpected exact Arrow schema or metadata")
    meta = pf.metadata
    _require(0 < meta.num_rows <= MAX_ROWS and 0 < meta.num_row_groups <= MAX_ROWS,
             "invalid bounded partition row count")
    expanded = sum(meta.row_group(i).total_byte_size for i in range(meta.num_row_groups))
    _require(0 < expanded <= MAX_EXPANDED, "uncompressed partition exceeds cap")
    return meta.num_rows


def _validate_partition(blob, month, capture):
    """Validate one bounded exact original month; never reorder or re-encode its bytes."""
    pf = pq.ParquetFile(pa.BufferReader(blob))
    count = _parquet_metadata(pf)
    t = pf.read(use_threads=False)
    _require(t.num_rows == count and t.nbytes <= MAX_EXPANDED
             and all(c.null_count == 0 for c in t.columns), "missing or oversized required native fields")
    t = t.combine_chunks()
    dates = t.column("date").to_pylist()
    ids = t.column("instrument_id").to_pylist()
    prices = t.column("price_ticks").to_pylist()
    volumes = t.column("share_volume").to_pylist()
    prior = None
    for d, ident, price, volume in zip(dates, ids, prices, volumes, strict=True):
        _safe_id(ident)
        _require(d.isoformat()[:7] == month and d.weekday() < 5 and d <= capture.date(),
                 "native weekday/month/capture label mismatch")
        key = (d, ident)
        _require(prior is None or prior < key, "duplicate or unordered native row identity")
        prior = key
        _require(0 < price <= 10**12 and 0 <= volume <= 10**12, "invalid compatible raw price/share volume")
    return count, dates[0].isoformat(), dates[-1].isoformat()


def _put(root, blob):
    digest = _hash(blob)
    path = _object(root, digest)
    if path.exists() or path.is_symlink():
        got, size, _ = _stream_hash(path, MAX_OBJECT)
        _require(got == digest and size == len(blob), "existing content-addressed object mismatch")
        return digest, False
    native.write_receipt(path, blob)
    _require(_stream_hash(path, MAX_OBJECT)[:2] == (digest, len(blob)), "published object mismatch")
    return digest, True


def _entry(entry, capture):
    _keys(entry, {"month", "object_sha256", "object_bytes", "rows", "min_date", "max_date",
                  "input_sha256", "captured_utc"})
    _month(entry["month"])
    _sha(entry["object_sha256"])
    _require(_sha(entry["input_sha256"]) == entry["object_sha256"], "exact source object pin mismatch")
    _require(type(entry["object_bytes"]) is int and 0 < entry["object_bytes"] <= MAX_OBJECT
             and type(entry["rows"]) is int and 0 < entry["rows"] <= MAX_ROWS, "invalid partition inventory")
    lo, hi = _day(entry["min_date"]), _day(entry["max_date"])
    when = _stamp(entry["captured_utc"])
    _require(lo <= hi <= when.date() and lo.isoformat()[:7] == hi.isoformat()[:7] == entry["month"]
             and when <= capture, "invalid partition clock or native date interval")
    return entry


def read_snapshot(root, pin, *, generated):
    root = _archive(root)
    blob = native.read_local(_snapshot(root, pin), limit=MAX_MANIFEST)
    _require(_hash(blob) == pin, "snapshot pin mismatch")
    doc = _json(blob)
    _keys(doc, {"schema", "parent_sha256", "captured_utc", "contract", "partitions",
                "changed_months", "original_receipt_verified", "commercial_rights_certified"})
    _require(doc["schema"] == SNAPSHOT and doc["original_receipt_verified"] is False
             and doc["commercial_rights_certified"] is False, "invalid snapshot evidence claims")
    if doc["parent_sha256"] is not None:
        _sha(doc["parent_sha256"])
    captured = _stamp(doc["captured_utc"])
    _require(captured <= datetime.now(UTC), "future capture cannot be admitted")
    contract_check(doc["contract"], generated=generated)
    _require(type(doc["partitions"]) is list and 0 < len(doc["partitions"]) <= MAX_MONTHS
             and type(doc["changed_months"]) is list and 0 < len(doc["changed_months"]) <= MAX_MONTHS,
             "bounded snapshot inventory required")
    parts = [_entry(e, captured) for e in doc["partitions"]]
    months = [e["month"] for e in parts]
    changed = [_month(m) for m in doc["changed_months"]]
    _require(months == sorted(set(months)) and changed == sorted(set(changed)) and set(changed) <= set(months),
             "unique ordered partition and change axes required")
    _require(all(e["captured_utc"] == doc["captured_utc"] for e in parts if e["month"] in changed),
             "changed partition requires current capture clock")
    return doc


def _verify_object(root, e):
    p = _object(root, e["object_sha256"])
    observed = _stream_hash(p, MAX_OBJECT)
    _require(observed[:2] == (e["object_sha256"], e["object_bytes"]), "object pin or byte count mismatch")
    pf = pq.ParquetFile(p)
    _require(_parquet_metadata(pf) == e["rows"], "object row count mismatch")
    _require(_stream_hash(p, MAX_OBJECT) == observed, "object changed during metadata verification")
    return observed


def history(root, pin, *, generated, verify_objects=True):
    """Verify explicit immutable parent chain and all distinct referenced objects."""
    root = _archive(root)
    chain, objects, seen = [], {}, set()
    curr = _sha(pin)
    while curr is not None:
        _require(curr not in seen and len(chain) < MAX_VERSIONS, "cycle or version cap")
        seen.add(curr)
        doc = read_snapshot(root, curr, generated=generated)
        chain.append((curr, doc))
        for e in doc["partitions"]:
            digest = e["object_sha256"]
            identity = (e["object_bytes"], e["rows"], e["month"], e["min_date"], e["max_date"])
            if digest in objects:
                prev = objects[digest]
                _require(identity == (prev["object_bytes"], prev["rows"], prev["month"], prev["min_date"], prev["max_date"]),
                         "conflicting content identity across snapshots")
            else:
                objects[digest] = e
        curr = doc["parent_sha256"]
    _require(len(objects) <= MAX_OBJECTS and sum(e["object_bytes"] for e in objects.values()) <= MAX_ARCHIVE_BYTES,
             "unique retained archive exceeds explicit cap")
    for (_, child), (_, parent) in zip(chain[:-1], chain[1:], strict=True):
        _require(child["contract"] == parent["contract"] and _stamp(parent["captured_utc"]) < _stamp(child["captured_utc"]),
                 "source contract or chronology drift")
        a = {e["month"]: e for e in child["partitions"]}
        b = {e["month"]: e for e in parent["partitions"]}
        changed = set(child["changed_months"])
        _require(set(b) <= set(a) and set(a)-set(b) <= changed
                 and all(a[k] == v or k in changed for k, v in b.items()),
                 "silent removal or mutation of unchanged partition")
    _, first = chain[-1]
    _require(first["changed_months"] == [e["month"] for e in first["partitions"]], "root snapshot must declare all partitions")
    if verify_objects:
        for e in objects.values():
            _verify_object(root, e)
    return chain, objects


def _stats(root, chain, objects):
    return {"snapshot_sha256": chain[0][0], "version_count": len(chain),
            "current_partition_count": len(chain[0][1]["partitions"]),
            "current_rows": sum(e["rows"] for e in chain[0][1]["partitions"]),
            "unique_objects": len(objects), "unique_object_bytes": sum(e["object_bytes"] for e in objects.values()),
            "full_recapture_comparator_bytes": sum(e["object_bytes"] for _, d in chain for e in d["partitions"]),
            "manifest_bytes": sum(_snapshot(root, pin).stat().st_size for pin, _ in chain),
            "no_automatic_deletion": True, "original_receipt_verified": False,
            "commercial_rights_certified": False}


def create_snapshot(root, *, contract, captured_utc, parent_sha, updates, generated):
    """Add explicit changed months, preserve all previous versions; no mutable HEAD."""
    capture = _stamp(captured_utc)
    _require(capture <= datetime.now(UTC), "future capture cannot be admitted")
    contract_check(contract, generated=generated)
    root = _archive(root, create=True)
    physical = _physical_inventory(root)
    _require(type(updates) is dict and 0 < len(updates) <= MAX_MONTHS, "explicit nonempty month change set required")
    keys = sorted(_month(m) for m in updates)
    prior_chain, prior_objects, inventory = [], {}, {}
    if parent_sha is not None:
        prior_chain, prior_objects = history(root, _sha(parent_sha), generated=generated)
        parent = prior_chain[0][1]
        _require(len(prior_chain) < MAX_VERSIONS and parent["contract"] == contract
                 and _stamp(parent["captured_utc"]) < capture, "incompatible or nonlater parent")
        inventory = {e["month"]: e for e in parent["partitions"]}
    _require(len(set(inventory) | set(keys)) <= MAX_MONTHS, "month count exceeds cap")
    # Prepare and verify one bounded partition at a time; no historical file rewritten.
    # A failed create can leave only new unreferenced immutable objects, not a new snapshot.
    new_objects = 0
    candidate_objects = dict(prior_objects)
    for month in keys:
        path, expected = updates[month]
        raw = native.read_local(Path(path), limit=MAX_OBJECT)
        _require(_hash(raw) == _sha(expected), "local input pin mismatch")
        rows, lo, hi = _validate_partition(raw, month, capture)
        data = raw
        digest = _hash(data)
        entry = {"month": month, "object_sha256": digest, "object_bytes": len(data), "rows": rows,
                 "min_date": lo, "max_date": hi, "input_sha256": expected, "captured_utc": captured_utc}
        candidate_objects[digest] = entry
        _require(len(candidate_objects) <= MAX_OBJECTS and
                 sum(e["object_bytes"] for e in candidate_objects.values()) <= MAX_ARCHIVE_BYTES,
                 "new snapshot would exceed retained version storage cap")
        if not _object(root, digest).exists():
            _require(physical["objects_count"] < MAX_OBJECTS
                     and physical["objects_bytes"]+len(data) <= MAX_ARCHIVE_BYTES,
                     "physical archive cap includes unreachable objects")
        stored, is_new = _put(root, data)
        if is_new:
            physical["objects_count"] += 1
            physical["objects_bytes"] += len(data)
        _require(stored == digest, "stored digest mismatch")
        new_objects += int(is_new)
        inventory[month] = entry
    doc = {"schema": SNAPSHOT, "parent_sha256": parent_sha, "captured_utc": captured_utc,
           "contract": contract, "partitions": [inventory[m] for m in sorted(inventory)],
           "changed_months": keys, "original_receipt_verified": False, "commercial_rights_certified": False}
    raw = native.canonical_json(doc)+b"\n"
    _require(len(raw) <= MAX_MANIFEST, "snapshot manifest exceeds cap")
    pin = _hash(raw)
    path = _snapshot(root, pin)
    if path.exists() or path.is_symlink():
        _require(native.read_local(path, limit=MAX_MANIFEST) == raw, "existing immutable snapshot mismatch")
    else:
        _require(physical["snapshots_count"] < MAX_VERSIONS, "physical snapshot file cap")
        native.write_receipt(path, raw)
    chain, objects = history(root, pin, generated=generated)
    return {**_stats(root, chain, objects), "objects_added": new_objects,
            "changed_months": len(keys), "parent_sha256": parent_sha}


def inspect(root, pin, *, generated):
    root = _archive(root)
    chain, objects = history(root, pin, generated=generated)
    physical = _physical_inventory(root)
    return {**_stats(root, chain, objects), **physical,
            "unreferenced_object_files": physical["objects_count"]-len(objects),
            "unreferenced_snapshot_files": physical["snapshots_count"]-len(chain)}


def scan(root, pin, *, start, end, columns, instrument_ids=None, batch_size=MAX_BATCH, generated):
    """Hash and lazily predicate/project only selected month objects. Counts/digest only."""
    root = _archive(root)
    first, last = _day(start), _day(end)
    _require(first <= last and type(batch_size) is int and 1 <= batch_size <= MAX_BATCH, "invalid scan bounds")
    _require(type(columns) in (list, tuple) and 0 < len(columns) <= len(FIELDS)
             and len(set(columns)) == len(columns) and set(columns) <= set(FIELDS), "explicit projection required")
    if instrument_ids is not None:
        _require(type(instrument_ids) in (tuple, list) and 0 < len(instrument_ids) <= 256
                 and len(set(instrument_ids)) == len(instrument_ids), "bounded instrument predicate required")
        for value in instrument_ids:
            _safe_id(value)
    requested_months = []
    y, m = first.year, first.month
    while (y, m) <= (last.year, last.month):
        requested_months.append(f"{y:04d}-{m:02d}")
        _require(len(requested_months) <= MAX_MONTHS, "requested month span exceeds scan cap")
        y, m = (y+1, 1) if m == 12 else (y, m+1)
    chain, _ = history(root, pin, generated=generated, verify_objects=False)
    doc = chain[0][1]
    missing_months = sorted(set(requested_months)-{e["month"] for e in doc["partitions"]})
    predicate = (ds.field("date") >= pa.scalar(first, pa.date32())) & (ds.field("date") <= pa.scalar(last, pa.date32()))
    if instrument_ids is not None:
        predicate &= ds.field("instrument_id").isin(list(instrument_ids))
    h = hashlib.sha256()
    h.update(native.canonical_json(list(columns))+b"\n")
    selected, rows, batches, max_batch_rows, bytes_hashed_once = 0, 0, 0, 0, 0
    for e in doc["partitions"]:
        if e["month"] < start[:7] or e["month"] > end[:7]:
            continue
        selected += 1
        path = _object(root, e["object_sha256"])
        pin_before = _verify_object(root, e)
        bytes_hashed_once += e["object_bytes"]
        dataset = ds.dataset(path, format="parquet")
        scanner = dataset.scanner(columns=list(columns), filter=predicate, batch_size=batch_size, use_threads=False,
                                  batch_readahead=1, fragment_readahead=1)
        for batch in scanner.to_batches():
            _require(batch.num_rows <= batch_size, "unexpected oversized scan batch")
            if not batch.num_rows:
                continue
            batches += 1
            max_batch_rows = max(max_batch_rows, batch.num_rows)
            rows += batch.num_rows
            for values in zip(*(c.to_pylist() for c in batch.columns), strict=True):
                encoded = [v.isoformat() if isinstance(v, date) else v for v in values]
                h.update(native.canonical_json(encoded)+b"\n")
        _require(_stream_hash(path, MAX_OBJECT) == pin_before, "selected object changed during scan")
    return {"snapshot_sha256": pin, "requested_month_count": len(requested_months),
            "unavailable_month_partitions": missing_months, "complete_native_market_coverage_established": False,
            "selected_month_objects": selected,
            "unselected_month_objects": len(doc["partitions"])-selected, "matched_rows": rows,
            "projected_columns": list(columns), "logical_projection_sha256": h.hexdigest(),
            "nonempty_batches": batches, "max_batch_rows": max_batch_rows,
            "selected_object_bytes": bytes_hashed_once, "unselected_object_integrity_checked": False,
            "original_receipt_verified": False}


def export_history(root, pin, destination, *, generated):
    """Copy only reachable immutable objects/manifests to a new local archive."""
    root = _archive(root)
    chain, objects = history(root, pin, generated=generated)
    _require(chain[0][1]["contract"]["local_export_permitted"] is True, "local export not declared permitted")
    dest = Path(destination).absolute()
    native._safe_parent(dest)
    _require(not dest.exists() and not dest.is_symlink(), "export destination must not exist")
    dest = _archive(dest, create=True)
    for digest, e in sorted(objects.items()):
        blob = native.read_local(_object(root, digest), limit=MAX_OBJECT)
        _require(_hash(blob) == digest and len(blob) == e["object_bytes"], "source changed during export")
        native.write_receipt(_object(dest, digest), blob)
    for sha, _ in reversed(chain):
        blob = native.read_local(_snapshot(root, sha), limit=MAX_MANIFEST)
        _require(_hash(blob) == sha, "snapshot changed during export")
        native.write_receipt(_snapshot(dest, sha), blob)
    result = inspect(dest, pin, generated=generated)
    expected = _stats(root, chain, objects)
    _require(all(result[k] == v for k, v in expected.items())
             and result["unreferenced_object_files"] == result["unreferenced_snapshot_files"] == 0,
             "offline export verification mismatch")
    return {**result, "offline_export_verified": True, "network_used": False}


def load_plan(raw, expected, input_dir, *, generated):
    _require(type(raw) is bytes and 0 < len(raw) <= MAX_MANIFEST and _hash(raw) == _sha(expected),
             "local plan pin mismatch")
    doc = _json(raw)
    _keys(doc, {"schema", "contract", "captured_utc", "parent_sha256", "updates"})
    _require(doc["schema"] == PLAN and type(doc["updates"]) is list and 0 < len(doc["updates"]) <= MAX_MONTHS,
             "bounded explicit plan required")
    contract_check(doc["contract"], generated=generated)
    root = _safe_dir(input_dir)
    updates = {}
    for e in doc["updates"]:
        _keys(e, {"month", "filename", "sha256"})
        month = _month(e["month"])
        _require(e["filename"] == month+".parquet" and month not in updates, "fixed local month filename required")
        updates[month] = (root/e["filename"], _sha(e["sha256"]))
    return {"contract": doc["contract"], "captured_utc": doc["captured_utc"],
            "parent_sha": doc["parent_sha256"], "updates": updates, "generated": generated}
