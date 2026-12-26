"""Offline four-workflow design-partner acceptance rehearsal, no live actions."""
from __future__ import annotations

import time
from pathlib import Path

from quantai.multicurrency import intake as portfolio
from quantai.multicurrency import private_stress as stress
from quantai.multicurrency import stress_review as review
from quantai.paper.journal import read_bounded
from quantai.paper.model import canonical, strict_json
from quantai.research import equity_curve_intake as nav
from quantai.research import executed_fill_intake as ledger
from quantai.research import private_validation_project as paths
from quantai.research.external_strategy_validation import write_receipt

ROOT = Path(__file__).absolute().parents[3]
SCHEMA = "quantai-design-partner-acceptance-v1"
INPUT_SCHEMA = "quantai-design-partner-input-v1"
COMPLETE = "acceptance-complete.json"
MAX_INPUT_MANIFEST = 8192
MAX_OUTPUT = 1024 * 1024
DEMO = {
    "nav": ("tests/fixtures/paired_equity_curve_synthetic.json", "73b4909833c6a971e5f7514c1f35065ac6f06a4b2b9997b4d28f329643f1279d"),
    "ledger": ("tests/fixtures/executed_fill_ledger_synthetic.json", "7eaded3cf854d188dfdabd67779f43d729d0c5125afd8a5c50f587dd40a8099e"),
    "portfolio": ("scripts/fixtures/private_portfolio_intake_demo.json", "1675960737a2cc37f5d5556fdd892c676381e7e8c9d78bffc23495c35eea00d7"),
    "scenarios": ("scripts/fixtures/private_portfolio_stress_demo.json", "61d003f4ee3c35a261361835149d4a1c444dd93beaf3d49dd4c01b2212a7175e"),
}
CAPS = {"nav": nav.MAX_SOURCE_BYTES, "ledger": ledger.MAX_SOURCE_BYTES,
        "portfolio": portfolio.MAX_BYTES, "scenarios": stress.MAX_SCENARIO_BYTES}
AUTHORIZATION = {"actual_orders": False, "source_authenticity": False, "commercial_clearance": False,
                 "customer_adoption": False, "measured_customer_benefit": False, "valuation_certification": False,
                 "pricing_validated": False, "market_performance": False}
LIMITS = [
    "The four inputs are separate evidence workflows, not linked accounts, instruments, dates or balances.",
    "Generated fixtures rehearse functionality only; no execution, customer adoption, willingness to pay or savings.",
    "Local source declarations and pins do not establish source authenticity, consent or commercial rights.",
    "A complete run may contain blocked NAV, ledger mismatch or withheld valuation; acceptance status is separate.",
    "Native aggregate receipts contain private financial information. Do not publish or upload them.",
    "No normalized return rows, raw sources or identifiers are copied into the output.",
    "Elapsed runtime is an operational observation returned separately, not deterministic evidence or a service-level guarantee.",
]


def _sha(raw: bytes) -> str:
    return review.digest(raw)


def _inputs(manifest: Path | None, pin: str | None):
    if manifest is None and pin is None:
        rows = {k: (ROOT/name, digest, "synthetic-fixture") for k, (name, digest) in DEMO.items()}
        mode = "generated_fixture_rehearsal"
        manifest_path = None
        manifest_raw = None
    else:
        if manifest is None or pin is None:
            raise ValueError("both local manifest and independent pin are required")
        manifest_path = paths._manifest_path(manifest)
        manifest_raw = paths._read_pin(manifest_path, pin, MAX_INPUT_MANIFEST)
        obj = paths._fields(paths._checked_json(manifest_raw), {"schema", "sources"})
        if obj["schema"] != INPUT_SCHEMA:
            raise ValueError("unknown acceptance input schema")
        sources = paths._fields(obj["sources"], set(CAPS))
        rows = {}
        names = {manifest_path.name.casefold()}
        pins = set()
        for k in CAPS:
            row = paths._fields(sources[k], {"file", "sha256", "source_class"})
            name = paths._filename(row["file"], {"json"})
            digest = paths._pin(row["sha256"])
            cls = row["source_class"]
            if type(cls) is not str or cls not in {"unknown-source", "customer-rights-required", "synthetic-fixture"}:
                raise ValueError("explicit conservative source classification required")
            if name.casefold() in names or digest in pins:
                raise ValueError("duplicate source or manifest alias")
            names.add(name.casefold())
            pins.add(digest)
            rows[k] = (manifest_path.parent/name, digest, cls)
        mode = "local_user_asserted_sources"
    raw = {k: paths._read_pin(path, digest, CAPS[k]) for k, (path, digest, _) in rows.items()}

    def reread():
        for k, (path, digest, _) in rows.items():
            if paths._read_pin(path, digest, CAPS[k]) != raw[k]:
                raise ValueError("source changed")
        if manifest_path is not None and paths._read_pin(manifest_path, pin, MAX_INPUT_MANIFEST) != manifest_raw:
            raise ValueError("manifest changed")
    return raw, rows, mode, reread


def _native(raw, rows):
    n = nav.receipt_bytes(nav.intake(raw["nav"], source_format="json"))
    ledger_receipt = ledger.receipt_bytes(raw["ledger"], expected_source_sha256=rows["ledger"][1])
    p = portfolio.receipt_bytes(raw["portfolio"])
    s = stress.receipt_bytes(raw["portfolio"], raw["scenarios"])
    proofs = [nav.verify_receipt(n, raw["nav"], expected_sha256=_sha(n), source_format="json"),
              ledger.verify_receipt(ledger_receipt, raw["ledger"], expected_source_sha256=rows["ledger"][1],
                                    expected_receipt_sha256=_sha(ledger_receipt)),
              portfolio.verify_against_source(p, raw["portfolio"], expected_sha256=_sha(p)),
              stress.verify_against_sources(s, raw["portfolio"], raw["scenarios"], expected_receipt_sha256=_sha(s),
                                            expected_portfolio_sha256=rows["portfolio"][1],
                                            expected_scenarios_sha256=rows["scenarios"][1])]
    options = dict(expected_portfolio_receipt_sha256=_sha(p), expected_stress_receipt_sha256=_sha(s),
                   portfolio_source_class=rows["portfolio"][2], scenario_source_class=rows["scenarios"][2],
                   originals=(raw["portfolio"], raw["scenarios"], rows["portfolio"][1], rows["scenarios"][1]))
    reports = {}
    for fmt in ("json", "html"):
        report = review.review_bytes(p, s, format=fmt, **options)
        proofs.append(review.verify_review(report, p, s, expected_review_sha256=_sha(report), format=fmt, **options))
        reports["stress-review."+fmt] = report
    if not all(x.get("verified") is True for x in proofs):
        raise ValueError("native proof failed")
    return {"nav-receipt.json": n, "ledger-receipt.json": ledger_receipt, "portfolio-receipt.json": p,
            "stress-receipt.json": s, **reports}


def _status(files):
    n, ledger_receipt, p, s, v = [strict_json(files[name]) for name in (
        "nav-receipt.json", "ledger-receipt.json", "portfolio-receipt.json", "stress-receipt.json", "stress-review.json")]
    a, b = n["status"], ledger_receipt["status"]
    complete = p["complete_portfolio"]["nav_complete"]
    if a not in ("validated_local_arithmetic", "blocked_nominal_gap") or b not in (
        "matched_declared_snapshots", "snapshot_mismatch"
    ) or type(complete) is not bool:
        raise ValueError("unexpected native status")
    ps = "complete_descriptive" if complete else "incomplete_withheld"
    ss = "complete_descriptive_sensitivity" if complete else "incomplete_withheld"
    if v["baseline"]["status"] != ps or v["scenario_count"] != len(s["scenarios"]) or any(
        x["status"] != ss for x in v["scenario_reviews"]
    ):
        raise ValueError("native stress reviewer status disagreement")
    return {"paired_nav": a, "executed_ledger": b, "valuation": ps, "stress": ss,
            "scenario_count": len(s["scenarios"]), "stress_reviewer": v["mode"]}


def compose(manifest: Path | None = None, pin: str | None = None):
    raw, rows, mode, reread = _inputs(manifest, pin)
    files = _native(raw, rows)
    status = _status(files)
    passed = (status["paired_nav"] == "validated_local_arithmetic"
              and status["executed_ledger"] == "matched_declared_snapshots"
              and status["valuation"] == "complete_descriptive"
              and status["stress"] == "complete_descriptive_sensitivity")
    if mode == "generated_fixture_rehearsal" and not passed:
        raise ValueError("generated reference rehearsal no longer passes")
    reread()
    body = {"schema": SCHEMA, "mode": mode, "input_manifest_sha256": pin,
            "status": status, "workflow_acceptance": "supported_arithmetic_pass" if passed else "withheld_or_mismatch",
            "same_runtime_source_recomputed": True, "cross_workflow_account_linkage_asserted": False,
            "inputs": {k: {"sha256": rows[k][1], "bytes": len(raw[k]), "declared_source_class": rows[k][2]} for k in CAPS},
            "files": {k: {"sha256": _sha(v), "bytes": len(v)} for k, v in files.items()},
            "authorization": dict(AUTHORIZATION), "limitations": LIMITS}
    completion = canonical({**body, "content_sha256": _sha(canonical(body))})+b"\n"
    if any(not 0 < len(x) <= MAX_OUTPUT for x in [*files.values(), completion]):
        raise ValueError("output bound exceeded")
    return files, completion


def _check(path, files):
    prior = paths._directory(path)
    paths._inventory(path, set(files))
    for name, expected in files.items():
        if read_bounded(path/name, MAX_OUTPUT) != expected:
            raise ValueError("acceptance receipt readback mismatch")
    paths._inventory(path, set(files))
    if not paths.os.path.samestat(prior, paths._directory(path)):
        raise ValueError("output directory identity changed")


def run(output: Path, manifest: Path | None = None, pin: str | None = None) -> dict:
    start = time.perf_counter()
    output = paths._output_path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError("acceptance directory already exists")
    files, completion = compose(manifest, pin)
    output.mkdir()
    for name, blob in files.items():
        write_receipt(output/name, blob)
    _check(output, files)
    write_receipt(output/COMPLETE, completion)
    _check(output, {**files, COMPLETE: completion})
    return _result(completion, start)


def _result(completion, start):
    return {"verified": True, "completion_sha256": _sha(completion),
            "workflow_acceptance": strict_json(completion)["workflow_acceptance"],
            "commercial_release_cleared": False, "actual_orders": 0,
            "operational_observation_elapsed_seconds": round(time.perf_counter()-start, 6)}


def verify(output: Path, expected: str, manifest: Path | None = None, pin: str | None = None) -> dict:
    start = time.perf_counter()
    output = paths._output_path(output)
    paths._directory(output)
    observed = paths._read_pin(output/COMPLETE, expected, MAX_OUTPUT)
    files, completion = compose(manifest, pin)
    if observed != completion:
        raise ValueError("completion differs from exact recomposition")
    _check(output, {**files, COMPLETE: completion})
    return _result(completion, start)
