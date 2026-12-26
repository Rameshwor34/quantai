"""Generated-only local return validation journey using existing native workflows."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

from quantai import sdk_job_archive as archive
from quantai import sdk_local_jobs as jobs
from quantai import sdk_status_exchange as exchange
from quantai.paper.model import canonical, strict_json
from quantai.research import private_validation_project as paths
from quantai.research import return_workflow_parity as parity
from quantai.research import separate_return_integration as direct
from quantai.research import separate_return_onboarding as onboard
from quantai.research.external_strategy_validation import write_receipt

COMPLETE = "PRIVATE-journey-complete.json"
REPORT = "journey.html"
FOLDERS = {"inputs", "direct", "parity", "prepared", "job", "status-input", "status", "restored"}
TOP = {"backup.zip", REPORT}
CAP = 2 * 1024 * 1024
S = b"date,daily_simple_return,turnover\n2026-01-02,0.01,0.1\n2026-01-05,-0.02,0.2\n2026-01-07,0,0\n2026-01-08,0.03,0.15\n"
B = b"date,daily_simple_return\n2026-01-02,0.002\n2026-01-05,0.001\n2026-01-07,-0.005\n2026-01-08,0.01\n"
L = b"date\n2026-01-02\n2026-01-05\n2026-01-07\n2026-01-08\n"
DECISIONS = {
    "schema": parity.SCHEMA, "mode": "generated_fixture", "source_authorization": "generated_only_no_human",
    "basis": "gross", "currency": "USD", "clock": "business_daily",
    "calendar_policy": "caller_declared_weekday_sessions", "fee_basis": "gross_before_reported_costs",
    "external_cash_flows": "none_declared", "date_label_semantics": "utc_date_label_not_observation_timestamp",
    "timezone": "UTC", "return_units": "daily_simple_fraction",
    "turnover": "measured_one_way_notional_fraction_of_start_nav",
}


def must(ok, message):
    if not ok:
        raise ValueError(message)


def fixture():
    return {"strategy.txt": S, "benchmark.txt": B, "ledger.txt": L,
            "decisions.json": canonical(DECISIONS)+b"\n"}


def pinned(raw):
    return parity.sdk.PinnedBytes(raw, paths._sha(raw))


def put(root, files):
    root.mkdir()
    for n, v in sorted(files.items()):
        write_receipt(root/n, v)


def bounded_children(root, limit):
    result = []
    with os.scandir(root) as scan:
        for item in scan:
            must(len(result) < limit, "unexpected journey inventory bound")
            result.append(Path(item.path))
    return result


def inventory(root, complete=False):
    paths._directory(root)
    expected_top = TOP | FOLDERS | ({COMPLETE} if complete else set())
    children = bounded_children(root, len(expected_top))
    must({p.name for p in children} == expected_top, "unexpected journey root inventory")
    result = {}
    for p in sorted(children):
        if p.name in FOLDERS:
            paths._directory(p)
            entries = bounded_children(p, 12)
            must(1 <= len(entries) <= 12, "unexpected folder bound")
            for child in sorted(entries):
                result[child.relative_to(root).as_posix()] = paths.read_bounded(child, CAP)
        elif p.name != COMPLETE:
            result[p.name] = paths.read_bounded(p, CAP)
    must(sum(map(len, result.values())) <= CAP, "total journey bound")
    return result


def pins(root, names, values):
    return tuple(x for n in names for x in (root/n, paths._sha(values[n])))


def report(rows, cost_count):
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>QuantAI local guided trial</title>'
        '<body><h1>Independent return validation: generated exercise</h1>'
        '<p>Four synthetic daily observations; one caller-omitted weekday, not an inferred holiday. '
        'Gross simple fractions, USD declared, no external flows declared, measured turnover declared.</p>'
        '<ol><li>Inspect inputs/decisions.json and the three generated exports.</li>'
        '<li>Open <a href="direct/PRIVATE-native-aggregate.html">the private descriptive metrics</a>; '
        'the direct report folder retains the native receipt.</li>'
        '<li><a href="parity/workflow-parity.html">Inspect shared input and metric agreement.</a></li>'
        '<li>Inspect prepared/ for ledger admission and the redacted-only job manifest.</li>'
        '<li>Inspect job/ for the separately executed and locally reverified native result commitment.</li>'
        '<li>Inspect status/ for the private categorical exchange, not source evidence.</li>'
        '<li>Inspect backup.zip and restored/ for an exact redacted job backup.</li>'
        '<li>Keep the private completion SHA externally to verify the whole exercise.</li></ol>'
        f'<p>{rows} job status row; {cost_count} illustrative cost scenarios.</p>'
        '<p>All synthetic. No customer results, source authenticity, external sharing, rights, '
        'commercial release, execution approval or investment claim. The archive backs up the job, '
        'not the original sources or the complete trial.</p></body></html>\n'
    ).encode()


def create(root):
    root = paths._output_path(root)
    if root.exists() or root.is_symlink():
        raise FileExistsError("fresh generated journey directory required")
    root.mkdir()
    values = fixture()
    on_config, dr_config = parity.mapped_configs(parity.declaration(values["decisions.json"]))
    values.update({"direct-strategy.txt": parity.header_map(S, True),
                   "direct-benchmark.txt": parity.header_map(B, False),
                   "direct-config.json": dr_config, "onboard-config.json": on_config})
    inputs = root/"inputs"
    put(inputs, values)
    common = pins(inputs, ("strategy.txt", "benchmark.txt", "ledger.txt", "decisions.json"), values)
    direct_args = pins(inputs, ("direct-strategy.txt", "direct-benchmark.txt", "direct-config.json"), values)
    dr = direct.create(root/"direct", *direct_args)
    must(direct.verify(root/"direct", dr["private_proof_sha256"], *direct_args) == dr, "direct replay")
    pa = parity.create(root/"parity", *common)
    must(parity.verify(root/"parity", pa["private_proof_sha256"], *common) == pa, "parity replay")
    prepared = root/"prepared"
    args = tuple(pinned(values[n]) for n in ("strategy.txt", "benchmark.txt", "ledger.txt", "onboard-config.json"))
    pr = onboard.prepare(*args, prepared)
    must(onboard.verify(*args, prepared, pr["onboarding_receipt_sha256"])["verified"], "onboarding replay")
    must(pr["native_scoring_dispatched"] is False, "preparation-only boundary")
    job = root/"job"
    manifest = prepared/onboard.MANIFEST
    mp = pr["job_manifest_sha256"]
    jr = jobs.run(manifest, mp, job)
    jp = jr["job_run_sha256"]
    must(jobs.verify(manifest, mp, job, jp)["exact_local_recomputation"], "job replay")
    raw = paths.read_bounded(job/jobs.COMPLETE, CAP)
    row = strict_json(raw)["jobs"][0]
    native = paths.read_bounded(root/"direct"/direct.NATIVE, CAP)
    must(row["status"] == "native_descriptive_receipt_completed"
         and row["native_receipt_sha256"] == paths._sha(native)
         and row["native_dispatch_attempted"] is True, "same native receipt not established")
    status_input = root/"status-input"
    ix = canonical({"schema": exchange.SOURCE_SCHEMA,
                    "runs": [{"file": "run-a.json", "completion_sha256": jp}]})+b"\n"
    put(status_input, {"index.json": ix, "run-a.json": raw})
    index = status_input/"index.json"
    ip = paths._sha(ix)
    status = root/"status"
    ex = exchange.export(index, ip, status)
    cp, xp = ex["csv_sha256"], ex["contract_sha256"]
    er = exchange.verify(index, ip, status/exchange.CSV, cp, status/exchange.CONTRACT, xp)
    must(er["exact_completion_recomposition"] and er["job_count"] == 1
         and not er["source_replayed"] and not er["artifact_bytes_verified"], "status scope")
    ap = archive.pack(job, jp, root/"backup.zip")["archive_sha256"]
    ar = archive.inspect(root/"backup.zip", ap)
    must(ar["completion_sha256"] == jp and not ar["private_native_present"] and not ar["source_replayed"],
         "archive scope")
    restored = root/"restored"
    rr = archive.restore(root/"backup.zip", ap, restored)
    must(rr["exact_restored_inventory_checked"] and
         jobs.verify(manifest, mp, restored, jp)["exact_local_recomputation"], "restored source replay")
    parsed = strict_json(native)
    costs = len(parsed["cost_sensitivity"]["scenarios"])
    must(parsed["coverage"]["observations"] == 4 and parsed["coverage"]["unobserved_nominal_slots"] == 1
         and costs == 5, "generated hand support oracle")
    write_receipt(root/REPORT, report(1, costs))
    files = inventory(root)
    marker = canonical({"schema": "quantai-private-generated-return-journey-v1",
                        "scope": "generated_only_no_actual_buyer",
                        "eight_steps_completed": True, "native_receipt_sha256": paths._sha(native),
                        "job_completion_sha256": jp, "archive_sha256": ap,
                        "files": {n: {"sha256": paths._sha(v), "bytes": len(v)} for n, v in sorted(files.items())},
                        "authorization": dict(parity.AUTH)})+b"\n"
    write_receipt(root/COMPLETE, marker)
    must(inventory(root, True) == files, "journey inventory changed")
    return {"completion_sha256": paths._sha(marker), "files": len(files), "generated_only": True}


def verify(root, expected):
    root = paths._output_path(root)
    marker = paths._read_pin(root/COMPLETE, expected, CAP)
    actual = inventory(root, True)
    with tempfile.TemporaryDirectory(prefix="quantai-generated-journey-") as tmp:
        fresh = Path(tmp)/"replay"
        summary = create(fresh)
        must(paths.read_bounded(fresh/COMPLETE, CAP) == marker and inventory(fresh, True) == actual,
             "journey differs from exact independent generated replay")
    return {**summary, "verified": True}
