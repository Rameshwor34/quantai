"""Generated one-region daily panel benchmark; Linux fresh-worker measurements.

Explicit new local work directory only. No source acquisition, real data, cleanup
of existing captures or claim about the user's laptop. Artifact retention is
intentional; a repeated run requires a different directory.
"""

from __future__ import annotations

import argparse
import calendar
import hashlib
import json
import platform
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data import monthly_partition_archive as archive  # noqa: E402
from quantai.research import external_strategy_validation as native  # noqa: E402

WORKER = """
import json,resource,runpy,sys,time
script=sys.argv[1]
sys.argv=sys.argv[1:]
begin=time.perf_counter()
status=0
try:
    runpy.run_path(script,run_name="__main__")
except SystemExit as exc:
    status=exc.code or 0
finally:
    print(json.dumps({"wall_seconds":time.perf_counter()-begin,
                      "process_peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}),file=sys.stderr)
raise SystemExit(status)
"""


def contract():
    return {
        "scope": "generated_fixture",
        "source_id": "generated_benchmark_v1",
        "region": "fictional_region",
        "currency": "USD",
        "schema_version": archive.SCHEMA_VERSION,
        "semantic_version": 1,
        "price_basis": "raw_close_ticks",
        "price_scale": 10000,
        "volume_basis": "compatible_native_shares",
        "rights_declaration": "generated_local_only",
        "rights_reference": "generated_fixture",
        "local_export_permitted": True,
        "local_use_expiry_utc": None,
    }


def days(month):
    year, mo = map(int, month.split("-"))
    return [
        d for i in range(1, calendar.monthrange(year, mo)[1] + 1) if (d := date(year, mo, i)).weekday() < 5
    ]


def values(d, i, *, revision):
    ordinal = d.toordinal()
    price = 100000 + (ordinal * 1103515245 + i * 2654435761) % 900000
    volume = (ordinal * 7919 + i * 104729) % 1000000
    if revision and d == date(2024, 6, 3) and i == 0:
        price += 25
    return price, volume


def make_month(root, month, n, *, revision=False):
    dates, ids, prices, volumes = [], [], [], []
    symbols = [f"FIX{i:04}" for i in range(n)]
    for d in days(month):
        for i, symbol in enumerate(symbols):
            p, v = values(d, i, revision=revision)
            dates.append(d)
            ids.append(symbol)
            prices.append(p)
            volumes.append(v)
    t = pa.Table.from_arrays(
        [
            pa.array(dates, pa.date32()),
            pa.array(ids),
            pa.array(prices, pa.int64()),
            pa.array(volumes, pa.int64()),
        ],
        schema=archive.SCHEMA,
    )
    path = root / (month + ".parquet")
    pq.write_table(
        t,
        path,
        compression="zstd",
        compression_level=3,
        row_group_size=4096,
        version="2.6",
        use_dictionary=["instrument_id"],
        data_page_version="1.0",
        write_statistics=True,
    )
    return hashlib.sha256(path.read_bytes()).hexdigest(), t.num_rows, path.stat().st_size


def write_plan(path, mapping, captured, parent):
    doc = {
        "schema": archive.PLAN,
        "contract": contract(),
        "captured_utc": captured,
        "parent_sha256": parent,
        "updates": [
            {"month": month, "filename": month + ".parquet", "sha256": sha}
            for month, sha in sorted(mapping.items())
        ],
    }
    blob = native.canonical_json(doc) + b"\n"
    native.write_receipt(path, blob)
    return hashlib.sha256(blob).hexdigest()


def worker(root, *args, cwd):
    cmd = [
        sys.executable,
        "-I",
        "-B",
        "-c",
        WORKER,
        str(ROOT / "scripts/monthly_partition_archive.py"),
        "--archive-dir",
        str(root),
        "--generated-test-only",
        *map(str, args),
    ]
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False, timeout=120)
    if result.returncode != 0:
        raise ValueError("generated archive worker blocked")
    return json.loads(result.stdout), json.loads(result.stderr.splitlines()[-1])


def expected_query(n, *, revision, columns, month_list, end_ids=None):
    h = hashlib.sha256(native.canonical_json(columns) + b"\n")
    count = 0
    for month in month_list:
        for d in days(month):
            for i in range(n if end_ids is None else end_ids):
                p, v = values(d, i, revision=revision)
                row = {
                    "date": d.isoformat(),
                    "instrument_id": f"FIX{i:04}",
                    "price_ticks": p,
                    "share_volume": v,
                }
                h.update(native.canonical_json([row[k] for k in columns]) + b"\n")
                count += 1
    return count, h.hexdigest()


def disk(root):
    files = [f for folder in ("objects", "snapshots") for f in (root / folder).iterdir()]
    return {
        "apparent_file_bytes": sum(f.stat().st_size for f in files),
        "allocated_file_bytes_excluding_directories": sum(f.stat().st_blocks * 512 for f in files),
        "file_count": len(files),
    }


def _verified(condition):
    if not condition:
        raise ValueError("generated benchmark independent oracle mismatch")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--new-work-dir", type=Path, required=True)
    ap.add_argument("--instruments", type=int, default=2000)
    a = ap.parse_args()
    if sys.platform != "linux" or not 10 <= a.instruments <= 2000:
        ap.error("bounded Linux generated benchmark only")
    work = a.new_work_dir.absolute()
    native._safe_parent(work)
    if work.exists() or work.is_symlink():
        ap.error("new work directory required")
    work.mkdir()
    inp1, inp2, isolated = (work / x for x in ("source_v1", "source_v2", "offline_cwd"))
    for d in (inp1, inp2, isolated):
        d.mkdir()
    months = [f"2024-{i:02}" for i in range(1, 13)]
    mapping1, mapping2 = {}, {}
    rows1 = bytes1 = 0
    for month in months:
        sha, rows, size = make_month(inp1, month, a.instruments)
        mapping1[month] = sha
        rows1 += rows
        bytes1 += size
    # One exact repeat, one corrected month, one new month.
    shutil.copyfile(inp1 / "2024-01.parquet", inp2 / "2024-01.parquet")
    mapping2["2024-01"] = mapping1["2024-01"]
    mapping2["2024-06"], _, _ = make_month(inp2, "2024-06", a.instruments, revision=True)
    mapping2["2025-01"], new_rows, _ = make_month(inp2, "2025-01", a.instruments)
    plan1, plan2 = work / "plan1.json", work / "plan2.json"
    p1 = write_plan(plan1, mapping1, "2025-01-05T00:00:00Z", None)
    root = work / "original"
    first, t1 = worker(
        root, "create", "--plan", plan1, "--plan-sha256", p1, "--input-dir", inp1, cwd=isolated
    )
    p2 = write_plan(plan2, mapping2, "2025-02-05T00:00:00Z", first["snapshot_sha256"])
    later, t2 = worker(
        root, "create", "--plan", plan2, "--plan-sha256", p2, "--input-dir", inp2, cwd=isolated
    )
    pin = later["snapshot_sha256"]
    initial = first["snapshot_sha256"]
    inventory, ti = worker(root, "inspect", "--snapshot-sha256", pin, cwd=isolated)
    # Exact rerun using original local source and same immutable plan pins.
    rebuilt = work / "rebuilt"
    b1, tb1 = worker(
        rebuilt, "create", "--plan", plan1, "--plan-sha256", p1, "--input-dir", inp1, cwd=isolated
    )
    b2, tb2 = worker(
        rebuilt, "create", "--plan", plan2, "--plan-sha256", p2, "--input-dir", inp2, cwd=isolated
    )
    _verified(b1["snapshot_sha256"] == initial and b2["snapshot_sha256"] == pin)
    # Query from a different cwd after original source folders become unavailable
    # by their original path (rename, never deletion).
    inp1.rename(work / "offline_source_v1")
    inp2.rename(work / "offline_source_v2")
    restored = work / "restored"
    exported, te = worker(
        root, "export-history", "--snapshot-sha256", pin, "--new-local-directory", restored, cwd=isolated
    )
    columns = list(archive.FIELDS)
    selector = ["--start", "2024-06-01", "--end", "2024-08-31", "--columns", *columns]
    for i in range(10):
        selector.extend(["--instrument", f"FIX{i:04}"])

    def query(r, p, batch):
        return worker(r, "scan", "--snapshot-sha256", p, *selector, "--batch-size", batch, cwd=isolated)

    old_q, to = query(root, initial, 256)
    new_q, tn = query(root, pin, 256)
    restored_q, tr = query(restored, pin, 1024)
    old_n, old_digest = expected_query(
        a.instruments, revision=False, columns=columns, month_list=months[5:8], end_ids=10
    )
    new_n, new_digest = expected_query(
        a.instruments, revision=True, columns=columns, month_list=months[5:8], end_ids=10
    )
    _verified(old_q["matched_rows"] == old_n and old_q["logical_projection_sha256"] == old_digest)
    _verified(new_q["matched_rows"] == new_n and new_q["logical_projection_sha256"] == new_digest)
    _verified(restored_q["logical_projection_sha256"] == new_digest and old_digest != new_digest)
    all_cols = ["date", "price_ticks"]
    full, tf = worker(
        restored,
        "scan",
        "--snapshot-sha256",
        pin,
        "--start",
        "2024-01-01",
        "--end",
        "2025-01-31",
        "--columns",
        *all_cols,
        "--batch-size",
        4096,
        cwd=isolated,
    )
    full_n, full_digest = expected_query(
        a.instruments, revision=True, columns=all_cols, month_list=months + ["2025-01"]
    )
    _verified(
        full["matched_rows"] == full_n == rows1 + new_rows
        and full["logical_projection_sha256"] == full_digest
    )
    body = {
        "schema": "quantai-monthly-partition-generated-benchmark-v1",
        "generated_only": True,
        "region_count": 1,
        "instrument_count": a.instruments,
        "first_source_months": 12,
        "first_source_rows": rows1,
        "first_source_bytes": bytes1,
        "later_current_rows": rows1 + new_rows,
        "old_plan_sha256": p1,
        "new_plan_sha256": p2,
        "first": first,
        "later": later,
        "inventory": inventory,
        "offline_export": exported,
        "disk_original": disk(root),
        "disk_restored": disk(restored),
        "deterministic_same_runtime_snapshot_rebuild": True,
        "original_input_paths_unavailable_during_restore": True,
        "independent_generated_row_oracles_matched": True,
        "queries": {
            "old": old_q,
            "new": new_q,
            "restored_different_batch": restored_q,
            "full_restored_projection": full,
        },
        "fresh_worker_measurements": {
            "first_create": t1,
            "incremental_create": t2,
            "inspect": ti,
            "rebuild_first": tb1,
            "rebuild_later": tb2,
            "export_history": te,
            "old_filtered": to,
            "new_filtered": tn,
            "restored_filtered": tr,
            "full_restored": tf,
        },
        "environment": {
            "platform": platform.system(),
            "python": platform.python_version(),
            "pyarrow": pa.__version__,
        },
        "laptop_measured": False,
        "global_tick_scalability_established": False,
        "market_coverage_established": False,
        "network_used": False,
    }
    body["body_sha256"] = hashlib.sha256(native.canonical_json(body)).hexdigest()
    print(json.dumps(body, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
