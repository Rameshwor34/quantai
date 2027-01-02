"""Bounded local incremental Parquet snapshots, scan and restore safety."""

import hashlib
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from quantai.data import monthly_partition_archive as m
from quantai.research import external_strategy_validation as native


def contract():
    return {
        "scope": "generated_fixture",
        "source_id": "generated_one_region",
        "region": "fictional_region",
        "currency": "USD",
        "schema_version": m.SCHEMA_VERSION,
        "semantic_version": 1,
        "price_basis": "raw_close_ticks",
        "price_scale": 10000,
        "volume_basis": "compatible_native_shares",
        "rights_declaration": "generated_local_only",
        "rights_reference": "generated_fixture",
        "local_export_permitted": True,
        "local_use_expiry_utc": None,
    }


def partition(root, month, *, revision=0, bad=None):
    root.mkdir(exist_ok=True)
    dates = [
        date.fromisoformat(month + "-06"),
        date.fromisoformat(month + "-06"),
        date.fromisoformat(month + "-07"),
        date.fromisoformat(month + "-07"),
    ]
    # caller fixture months must use weekdays in 2025 Jan/Feb/March? Jan6, Feb6,
    # March6 and March7 are all weekdays.
    ids = ["A", "B", "A", "B"]
    prices = [200000, 100000 + revision, 210000, 110000]
    volumes = [200, 100, 0, 120]
    if bad == "duplicate":
        ids[1] = ids[0]
    if bad == "unordered":
        ids[0], ids[1] = ids[1], ids[0]
    if bad == "negative":
        prices[0] = -1
    if bad == "bad_volume":
        volumes[0] = -1
    if bad == "wrong_month":
        dates[0] = date(2024, 12, 31)
    if bad == "null":
        prices[0] = None
    if bad == "bad_id":
        ids[0] = "../X"
    if bad == "weekend":
        dates[0] = date(2025, 1, 5)
    schema = m.SCHEMA if bad != "schema" else m.SCHEMA.with_metadata({b"unverified": b"1"})
    if bad == "null":
        schema = schema.set(2, pa.field("price_ticks", pa.int64(), nullable=True))
    table = pa.Table.from_arrays(
        [
            pa.array(dates, pa.date32()),
            pa.array(ids),
            pa.array(prices, pa.int64()),
            pa.array(volumes, pa.int64()),
        ],
        schema=schema,
    )
    path = root / f"{month}.parquet"
    pq.write_table(table, path)
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


def build(root, updates, parent=None, capture="2025-04-01T00:00:00Z", c=None):
    return m.create_snapshot(
        root,
        contract=contract() if c is None else c,
        captured_utc=capture,
        parent_sha=parent,
        updates=updates,
        generated=True,
    )


@pytest.fixture
def history(tmp_path):
    inp = tmp_path / "input"
    jan = partition(inp, "2025-01")
    feb = partition(inp, "2025-02")
    root = tmp_path / "archive"
    first = build(root, {"2025-01": jan, "2025-02": feb})
    feb2 = partition(inp, "2025-02", revision=50)
    mar = partition(inp, "2025-03")
    later = build(
        root,
        {"2025-01": jan, "2025-02": feb2, "2025-03": mar},
        first["snapshot_sha256"],
        "2025-05-01T00:00:00Z",
    )
    return root, first, later, inp


def test_incremental_dedup_old_version_and_exact_batch_digest(history):
    root, first, later, _ = history
    assert first["objects_added"] == 2 and later["objects_added"] == 2
    assert later["unique_objects"] == 4 and later["version_count"] == 2
    assert later["current_rows"] == 12
    assert later["unique_object_bytes"] < later["full_recapture_comparator_bytes"]
    old = m.read_snapshot(root, first["snapshot_sha256"], generated=True)
    new = m.read_snapshot(root, later["snapshot_sha256"], generated=True)
    assert old["partitions"][0]["object_sha256"] == new["partitions"][0]["object_sha256"]
    assert old["partitions"][1]["object_sha256"] != new["partitions"][1]["object_sha256"]
    args = {
        "start": "2025-02-06",
        "end": "2025-02-07",
        "columns": ["date", "price_ticks"],
        "instrument_ids": ["B"],
        "generated": True,
    }
    a = m.scan(root, first["snapshot_sha256"], **args, batch_size=1)
    b = m.scan(root, later["snapshot_sha256"], **args, batch_size=2)
    assert (
        a["matched_rows"] == b["matched_rows"] == 2
        and a["logical_projection_sha256"] != b["logical_projection_sha256"]
    )
    assert b["selected_month_objects"] == 1 and b["unselected_month_objects"] == 2
    h = hashlib.sha256(native.canonical_json(["date", "price_ticks"]) + b"\n")
    for row in [["2025-02-06", 100050], ["2025-02-07", 110000]]:
        h.update(native.canonical_json(row) + b"\n")
    assert b["logical_projection_sha256"] == h.hexdigest()
    again = m.scan(root, later["snapshot_sha256"], **args, batch_size=1)
    assert again["logical_projection_sha256"] == b["logical_projection_sha256"]
    assert again["max_batch_rows"] <= 1


def test_unavailable_month_report_and_no_market_coverage_claim(history):
    root, _, later, _ = history
    result = m.scan(
        root,
        later["snapshot_sha256"],
        start="2024-12-01",
        end="2025-04-30",
        columns=["share_volume"],
        generated=True,
    )
    assert result["requested_month_count"] == 5
    assert result["unavailable_month_partitions"] == ["2024-12", "2025-04"]
    assert result["matched_rows"] == 12
    assert not result["complete_native_market_coverage_established"]


def test_offline_restore_chain_without_original_inputs(history, tmp_path):
    root, first, later, inp = history
    destination = tmp_path / "independent_restore"
    inp.rename(tmp_path / "disconnected_input")
    r = m.export_history(root, later["snapshot_sha256"], destination, generated=True)
    assert r["offline_export_verified"] and not r["network_used"]
    assert r["unreferenced_object_files"] == 0 and r["unreferenced_snapshot_files"] == 0
    assert m.inspect(destination, first["snapshot_sha256"], generated=True)["current_rows"] == 8
    args = {"start": "2025-01-01", "end": "2025-03-31", "columns": list(m.FIELDS), "generated": True}
    a = m.scan(root, later["snapshot_sha256"], **args)
    b = m.scan(destination, later["snapshot_sha256"], **args)
    assert a == b
    with pytest.raises(ValueError, match="must not exist"):
        m.export_history(root, later["snapshot_sha256"], destination, generated=True)


def test_tamper_old_object_and_selected_scope(history):
    root, first, later, _ = history
    old = m.read_snapshot(root, first["snapshot_sha256"], generated=True)
    old_feb = m._object(root, old["partitions"][1]["object_sha256"])
    old_feb.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="object pin"):
        m.inspect(root, later["snapshot_sha256"], generated=True)
    # Targeted current scan verifies touched objects, not the unused old object.
    r = m.scan(
        root,
        later["snapshot_sha256"],
        start="2025-03-01",
        end="2025-03-31",
        columns=["price_ticks"],
        generated=True,
    )
    assert r["matched_rows"] == 4 and r["unselected_object_integrity_checked"] is False
    with pytest.raises(ValueError, match="object pin"):
        m.scan(
            root,
            first["snapshot_sha256"],
            start="2025-02-01",
            end="2025-02-28",
            columns=["price_ticks"],
            generated=True,
        )


@pytest.mark.parametrize(
    "bad",
    [
        "duplicate",
        "unordered",
        "negative",
        "bad_volume",
        "wrong_month",
        "null",
        "bad_id",
        "weekend",
        "schema",
    ],
)
def test_invalid_partition_rejected(tmp_path, bad):
    source = partition(tmp_path / "input", "2025-01", bad=bad)
    with pytest.raises((ValueError, pa.ArrowException)):
        build(tmp_path / "archive", {"2025-01": source})
    assert not list((tmp_path / "archive" / "snapshots").iterdir())


def test_wrong_pin_wrong_mode_duplicate_plan_and_expiry(tmp_path):
    src = partition(tmp_path / "input", "2025-01")
    with pytest.raises(ValueError, match="pin"):
        build(tmp_path / "archive", {"2025-01": (src[0], "0" * 64)})
    c = contract()
    with pytest.raises(ValueError, match="client-owned"):
        m.contract_check(c, generated=False)
    c.update(
        scope="client_owned_local_input",
        rights_declaration="caller_declared_private_local_use",
        local_use_expiry_utc="2000-01-01T00:00:00Z",
    )
    with pytest.raises(ValueError, match="expiry"):
        m.contract_check(c, generated=False)
    plan = {
        "schema": m.PLAN,
        "contract": contract(),
        "captured_utc": "2025-04-01T00:00:00Z",
        "parent_sha256": None,
        "updates": [{"month": "2025-01", "filename": "../2025-01.parquet", "sha256": src[1]}],
    }
    raw = native.canonical_json(plan)
    with pytest.raises(ValueError, match="filename"):
        m.load_plan(raw, hashlib.sha256(raw).hexdigest(), src[0].parent, generated=True)


def test_orphan_cap_and_no_deletion(tmp_path, monkeypatch):
    inp = tmp_path / "input"
    jan = partition(inp, "2025-01")
    feb = partition(inp, "2025-02")
    root = tmp_path / "archive"
    with pytest.raises(ValueError, match="pin"):
        build(root, {"2025-01": jan, "2025-02": (feb[0], "0" * 64)})
    assert len(list((root / "objects").iterdir())) == 1 and not list((root / "snapshots").iterdir())
    monkeypatch.setattr(m, "MAX_OBJECTS", 1)
    with pytest.raises(ValueError, match="physical archive cap"):
        build(root, {"2025-02": feb})
    assert len(list((root / "objects").iterdir())) == 1
    x = build(root, {"2025-01": jan})
    assert x["objects_added"] == 0


def test_contract_drift_and_chronology(history):
    root, _, later, inp = history
    source = partition(inp, "2025-03", revision=10)
    c = contract()
    c["currency"] = "EUR"
    with pytest.raises(ValueError, match="parent"):
        build(root, {"2025-03": source}, later["snapshot_sha256"], "2025-06-01T00:00:00Z", c)
    with pytest.raises(ValueError, match="parent"):
        build(root, {"2025-03": source}, later["snapshot_sha256"], "2025-05-01T00:00:00Z")


def test_cli_create_scan_inspect_export(tmp_path):
    src = partition(tmp_path / "input", "2025-01")
    plan = {
        "schema": m.PLAN,
        "contract": contract(),
        "captured_utc": "2025-04-01T00:00:00Z",
        "parent_sha256": None,
        "updates": [{"month": "2025-01", "filename": "2025-01.parquet", "sha256": src[1]}],
    }
    raw = native.canonical_json(plan) + b"\n"
    planpath = tmp_path / "plan.json"
    planpath.write_bytes(raw)
    script = Path(__file__).resolve().parents[1] / "scripts/monthly_partition_archive.py"
    cmd = [
        sys.executable,
        "-I",
        "-B",
        str(script),
        "--archive-dir",
        str(tmp_path / "archive"),
        "--generated-test-only",
    ]
    r = json.loads(
        subprocess.check_output(
            cmd
            + [
                "create",
                "--plan",
                str(planpath),
                "--plan-sha256",
                hashlib.sha256(raw).hexdigest(),
                "--input-dir",
                str(src[0].parent),
            ],
            cwd=tmp_path,
        )
    )
    pin = r["snapshot_sha256"]
    x = json.loads(subprocess.check_output(cmd + ["inspect", "--snapshot-sha256", pin], cwd=tmp_path))
    assert x["current_rows"] == 4
    y = json.loads(
        subprocess.check_output(
            cmd
            + [
                "scan",
                "--snapshot-sha256",
                pin,
                "--start",
                "2025-01-06",
                "--end",
                "2025-01-06",
                "--columns",
                "price_ticks",
            ],
            cwd=tmp_path,
        )
    )
    assert y["matched_rows"] == 2
    z = json.loads(
        subprocess.check_output(
            cmd
            + ["export-history", "--snapshot-sha256", pin, "--new-local-directory", str(tmp_path / "copy")],
            cwd=tmp_path,
        )
    )
    assert z["offline_export_verified"]


def test_exact_original_source_bytes_preserved_and_rebuild(tmp_path):
    inp = tmp_path / "input"
    source = partition(inp, "2025-01")
    one = build(tmp_path / "a", {"2025-01": source})
    two = build(tmp_path / "b", {"2025-01": source})
    assert one["snapshot_sha256"] == two["snapshot_sha256"]
    record = m.read_snapshot(tmp_path / "a", one["snapshot_sha256"], generated=True)["partitions"][0]
    assert record["object_sha256"] == record["input_sha256"] == source[1]
    assert m._object(tmp_path / "a", source[1]).read_bytes() == source[0].read_bytes()
    assert m._object(tmp_path / "b", source[1]).read_bytes() == source[0].read_bytes()


def test_explicit_export_permission_and_private_mode(tmp_path):
    src = partition(tmp_path / "input", "2025-01")
    c = contract()
    c.update(
        scope="client_owned_local_input",
        rights_declaration="caller_declared_private_local_use",
        rights_reference="opaque_client_permission",
        local_use_expiry_utc="2099-01-01T00:00:00Z",
        local_export_permitted=False,
    )
    root = tmp_path / "archive"
    r = m.create_snapshot(
        root,
        contract=c,
        captured_utc="2025-04-01T00:00:00Z",
        parent_sha=None,
        updates={"2025-01": src},
        generated=False,
    )
    with pytest.raises(ValueError, match="generated scope"):
        m.inspect(root, r["snapshot_sha256"], generated=True)
    with pytest.raises(ValueError, match="local export"):
        m.export_history(root, r["snapshot_sha256"], tmp_path / "denied", generated=False)
    assert not (tmp_path / "denied").exists()
    assert m.inspect(root, r["snapshot_sha256"], generated=False)["current_rows"] == 4


def test_missing_parent_and_scan_range_cap(history):
    root, first, later, _ = history
    with pytest.raises(ValueError, match="span"):
        m.scan(
            root,
            later["snapshot_sha256"],
            start="2020-01-01",
            end="2025-01-01",
            columns=["date"],
            generated=True,
        )
    m._snapshot(root, first["snapshot_sha256"]).unlink()
    with pytest.raises(OSError):
        m.inspect(root, later["snapshot_sha256"], generated=True)


def test_missing_selected_object_and_symlink_rejected(history, tmp_path):
    root, _, later, _ = history
    entry = m.read_snapshot(root, later["snapshot_sha256"], generated=True)["partitions"][-1]
    path = m._object(root, entry["object_sha256"])
    elsewhere = tmp_path / "outside.parquet"
    path.rename(elsewhere)
    with pytest.raises(OSError):
        m.scan(
            root,
            later["snapshot_sha256"],
            start="2025-03-01",
            end="2025-03-31",
            columns=["date"],
            generated=True,
        )
    try:
        path.symlink_to(elsewhere)
    except OSError:
        pytest.skip("local symlink creation unavailable")
    with pytest.raises(ValueError, match="unsafe"):
        m.scan(
            root,
            later["snapshot_sha256"],
            start="2025-03-01",
            end="2025-03-31",
            columns=["date"],
            generated=True,
        )
