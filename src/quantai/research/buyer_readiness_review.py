"""Privacy-reduced buyer readiness matrix from independent native evidence pins."""
from __future__ import annotations

from html import escape
from pathlib import Path

from quantai.paper.model import canonical, strict_json
from quantai.research import buyer_evaluation_kit as buyer
from quantai.research import design_partner_acceptance as acceptance
from quantai.research import private_validation_project as paths
from quantai.research.external_strategy_validation import write_receipt

SCHEMA = "quantai-buyer-readiness-review-v1"
MANIFEST = "buyer-readiness.json"
HTML = "buyer-readiness.html"
MAX_OUTPUT = 128 * 1024
AUTHORIZATION = {key: False for key in (
    "external_sharing", "commercial_release", "software_license_grant", "customer_source_rights",
    "production_approval", "real_market_performance", "actual_orders", "actual_customer_adoption",
    "pricing_or_valuation", "customer_benefit",
)}
FIXED_GATES = (
    ("account_linkage", "Cross-workflow account linkage",
     "Independent account identifiers, aligned period and reconciliation across exports; never infer linkage from separate receipts."),
    ("source_rights", "Customer and data rights",
     "Document ownership/permission, source terms, retention and data handling; obtain explicit review before use."),
    ("software_rights", "Software rights and licensing",
     "Resolve copyright ownership and applicable terms, inspect license/notice obligations and obtain explicit permission."),
    ("buyer_fit", "Design-partner workflow fit",
     "Ask an actual authorized buyer to assess compatible formats, missing workflows and documented acceptance criteria."),
    ("independent_validation", "Independent domain validation",
     "Independently verify timestamps, completeness, price/mark evidence, broker snapshots and limitations with authorized data."),
    ("security_privacy", "Security and privacy readiness",
     "Threat model, dependency and code assessment, access and retention controls, data classification, incident workflow and review."),
    ("deployment", "Production engineering readiness",
     "Target environment validation, backup/restore, operational runbook, resource budget, monitoring and failure recovery evidence."),
    ("reliability", "Service reliability evidence",
     "Representative workloads, latency/throughput and repeatability measurements; set agreed service targets only after observation."),
    ("commercial_fit", "Commercial adoption and pricing evidence",
     "Actual authorized customer evaluation, separately observed workflow benefit and agreed procurement terms; no inferred pricing."),
    ("sharing", "External distribution authorization",
     "Check rights, confidentiality and approved audience independently; do not share native receipts or this report by default."),
)
STATUS = {
    "engineering_check_pass": "Engineering check passed",
    "engineering_check_withheld": "Withheld / mismatch",
    "generated_rehearsal_evidenced": "Generated rehearsal evidenced",
    "missing_external_evidence": "Missing separate evidence",
}
SCOPE = [
    "Exact native acceptance recomputation uses original pinned inputs in the current runtime.",
    "Buyer-kit archive and extracted tree are independently reverified against a trusted local commit; historic execution is not independently rerun by this review.",
    "Buyer-kit evidence is generated reference-fixture evidence even when acceptance uses separate local asserted sources; it never clears those sources.",
    "No cross-workflow account linkage, source authenticity, license, customer fit, pricing, external sharing or production approval is established.",
    "No raw identifiers, customer metrics, financial amounts, dates, source paths, or per-scenario amounts are exported.",
    "Digest commitments in this local JSON remain potentially sensitive; HTML omits them. No remote assets, external links or telemetry.",
]


def _row(key, label, status, evidence, next_evidence):
    if status not in STATUS:
        raise ValueError("unknown readiness status")
    return {"criterion": key, "label": label, "status": status,
            "observed_evidence": evidence, "separate_evidence_required": next_evidence}


def _matrix(status):
    rows = [
        _row("native_recompute", "Acceptance source recomputation", "engineering_check_pass",
             "Original pinned source arithmetic recomputed in this local runtime.",
             "Retain the independent source and receipt pins; arithmetic identity does not authenticate data."),
        _row("native_inventory", "Seven-file acceptance inventory", "engineering_check_pass",
             "Exact complete inventory and receipt commitments rechecked.",
             "Keep the original private files under approved local handling."),
    ]
    checks = (
        ("paired_nav", "Paired NAV arithmetic", "validated_local_arithmetic", "blocked_nominal_gap",
         "Contiguous matched NAV returns recomputed; initial anchor and declared flow controls checked.",
         "Nominal gap blocked return validation.",
         "Resolve contiguous paired observation coverage and verify time/flow declarations."),
        ("executed_ledger", "Reported executed-fill reconciliation", "matched_declared_snapshots", "snapshot_mismatch",
         "Exact cash and inventory arithmetic matches declared snapshots.",
         "Computed ledger does not match declared closing snapshots.",
         "Resolve declared fill completeness, cash movement and inventory discrepancies; obtain independent evidence."),
        ("valuation", "Fixed-basket valuation", "complete_descriptive", "incomplete_withheld",
         "Complete long-only marked snapshot arithmetic.",
         "Whole valuation withheld for missing/stale active marks or incomplete FX support.",
         "Confirm price/FX units, freshness, ownership and independently measured marks."),
        ("stress", "Hypothetical stress and attribution", "complete_descriptive_sensitivity", "incomplete_withheld",
         "Stipulated price and FX scenario attribution verified against original pinned inputs.",
         "Whole stress sensitivity withheld with incomplete baseline.",
         "Supply complete baseline and independently justified hypothetical scenario assumptions; no probabilities inferred."),
    )
    for key,label,ok,blocked,pass_text,blocked_text,next_text in checks:
        actual = status[key]
        if actual not in (ok, blocked):
            raise ValueError("unexpected native acceptance status")
        passed = actual == ok
        rows.append(_row(key,label,"engineering_check_pass" if passed else "engineering_check_withheld",
                         pass_text if passed else blocked_text,next_text))
    if status["stress_reviewer"] != "original_pinned_sources_recomputed":
        raise ValueError("source-backed stress review required")
    rows.extend([
        _row("stress_reviewer", "Native original-source review", "engineering_check_pass",
             "Native stress JSON and HTML exact local source recomputation checked.",
             "Review scope and any withheld statuses; keep native monetary receipts local."),
        _row("kit_source_parity", "Generated kit source inventory", "generated_rehearsal_evidenced",
             "Archive and extracted source match independently pinned trusted local Git commit.",
             "Review executable trust and software rights; provenance is not a license."),
        _row("kit_repeat", "Generated extracted repeat proof", "generated_rehearsal_evidenced",
             "Pinned generated rehearsal records two exact seven-file acceptance outputs; tree and commitments reverified.",
             "Repeat on agreed target environment for separately observed operational evidence."),
    ])
    rows.extend(_row(key,label,"missing_external_evidence","Not established by the admitted receipts.",required)
                for key,label,required in FIXED_GATES)
    return rows


def _html(body):
    parts = [
        '<!doctype html><html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">""",
        '<title>QuantAI buyer readiness review</title><style>',
        'body{font:16px/1.5 system-ui,sans-serif;color:#172b3e;background:#f2f5f7;margin:0}main{max-width:1000px;margin:auto;padding:24px}',
        'h1,h2{line-height:1.2}header,section{background:white;border:1px solid #c4d0d9;border-radius:10px;padding:20px;margin:0 0 16px}',
        'table{border-collapse:collapse;width:100%}th,td{text-align:left;vertical-align:top;padding:10px;border-bottom:1px solid #dce2e6}',
        'th{background:#e8eff4}.warning{background:#fff0dc;border-left:5px solid #a86100;padding:12px}',
        'small{color:#41576a}@media(max-width:650px){table{font-size:14px}td,th{padding:6px}}',
        '</style></head><body><main><header><h1>QuantAI buyer readiness review</h1>',
        '<p class="warning"><strong>Internal evaluation only.</strong> External sharing and commercial release are not cleared.</p>',
        '<p>Acceptance source mode: '+escape(body["acceptance_source_mode"])+'</p>',
        '<p>Technical acceptance: '+escape(body["technical_acceptance"])+'</p>',
        '<p>Buyer readiness: <strong>Not established.</strong> No score, pricing, valuation or actual buyer evidence inferred.</p>',
        '</header><section><h2>Engineering evidence and outstanding release gates</h2>',
        '<table><thead><tr><th scope="col">Criterion</th><th scope="col">Status</th><th scope="col">Observed evidence</th>',
        '<th scope="col">Next evidence required</th></tr></thead><tbody>',
    ]
    for row in body["criteria"]:
        vals = [row["label"], STATUS[row["status"]], row["observed_evidence"], row["separate_evidence_required"]]
        parts.append('<tr><th scope="row">'+escape(vals[0])+'</th>'+''.join('<td>'+escape(v)+'</td>' for v in vals[1:])+'</tr>')
    parts.extend(['</tbody></table></section><section><h2>Evidence boundary</h2><ul>'])
    parts.extend('<li>'+escape(s)+'</li>' for s in body["limitations"])
    parts.extend(['</ul></section><footer><small>Local static review. Native aggregate receipts are not included.</small>',
                  '</footer></main></body></html>\n'])
    return ''.join(parts).encode("utf-8")


def compose(
    acceptance_dir: Path, acceptance_pin: str, archive: Path, archive_pin: str,
    repo: Path, revision: str, rehearsal_dir: Path, rehearsal_pin: str,
    *, original_manifest: Path | None = None, original_pin: str | None = None,
):
    if (original_manifest is None) != (original_pin is None):
        raise ValueError("complete original manifest pin pairing required")
    a = acceptance.verify(acceptance_dir, acceptance_pin, original_manifest, original_pin)
    if a.get("verified") is not True or a.get("completion_sha256") != acceptance_pin:
        raise ValueError("acceptance exact source recomputation failed")
    raw = paths._read_pin(acceptance_dir/acceptance.COMPLETE, acceptance_pin, acceptance.MAX_OUTPUT)
    native = strict_json(raw)
    status = native["status"]
    mode = native["mode"]
    expected_mode = "generated_fixture_rehearsal" if original_manifest is None else "local_user_asserted_sources"
    if (mode != expected_mode or native["authorization"] != acceptance.AUTHORIZATION
            or native["same_runtime_source_recomputed"] is not True
            or native["cross_workflow_account_linkage_asserted"] is not False):
        raise ValueError("unexpected acceptance scope")
    proof = buyer.verify_rehearsal(archive, archive_pin, repo, revision, rehearsal_dir, rehearsal_pin)
    if (proof.get("verified") is not True or proof.get("archive_sha256") != archive_pin
            or proof.get("rehearsal_sha256") != rehearsal_pin or proof.get("revision") != revision
            or proof.get("source_commit_provenance_verified") is not True
            or type(proof.get("generated_completion_sha256")) is not str
            or proof.get("repeat_byte_identical") is not True or proof.get("repeat_files") != 7
            or proof.get("commercial_release_cleared") is not False or proof.get("actual_orders") != 0):
        raise ValueError("unexpected generated rehearsal scope")
    paths._pin(proof["generated_completion_sha256"])
    if mode == "generated_fixture_rehearsal" and acceptance_pin != proof["generated_completion_sha256"]:
        raise ValueError("generated acceptance differs from packaged reference")
    # After checking the separately pinned buyer kit, recheck exact acceptance
    # inventory and commitments so a mid-review alteration cannot pass unnoticed.
    files = native["files"]
    names = {"nav-receipt.json", "ledger-receipt.json", "portfolio-receipt.json",
             "stress-receipt.json", "stress-review.json", "stress-review.html"}
    if set(files) != names:
        raise ValueError("unexpected acceptance receipt inventory")
    observed_files = {acceptance.COMPLETE:raw}
    for name,item in files.items():
        blob = paths._read_pin(acceptance_dir/name,item["sha256"],acceptance.MAX_OUTPUT)
        if len(blob) != item["bytes"]:
            raise ValueError("acceptance receipt length mismatch")
        observed_files[name] = blob
    acceptance._check(acceptance_dir,observed_files)
    rows = _matrix(status)
    passed = not any(row["status"] == "engineering_check_withheld" for row in rows)
    gate = "supported_arithmetic_pass" if passed else "withheld_or_mismatch"
    if gate != native["workflow_acceptance"] or gate != a["workflow_acceptance"]:
        raise ValueError("readiness gate disagrees with native acceptance")
    body = {"schema": SCHEMA, "acceptance_source_mode": mode, "technical_acceptance": gate,
            "buyer_readiness": "not_established", "criteria": rows,
            "evidence_commitments": {"acceptance_sha256": acceptance_pin, "archive_sha256": archive_pin,
                                     "rehearsal_sha256": rehearsal_pin, "kit_revision": revision},
            "authorization": dict(AUTHORIZATION), "limitations": SCOPE}
    html = _html(body)
    body["html_sha256"] = buyer.sha(html)
    manifest = canonical({**body, "content_sha256": buyer.sha(canonical(body))})+b"\n"
    if any(not 0 < len(x) <= MAX_OUTPUT for x in (html,manifest)):
        raise ValueError("readiness report bound exceeded")
    return {HTML:html, MANIFEST:manifest}


def _check(directory, files):
    prior = paths._directory(directory)
    paths._inventory(directory,set(files))
    for name,blob in files.items():
        if paths.read_bounded(directory/name,MAX_OUTPUT) != blob:
            raise ValueError("readiness review file mismatch")
    paths._inventory(directory,set(files))
    if not paths.os.path.samestat(prior,paths._directory(directory)):
        raise ValueError("readiness review directory identity changed")


def create(directory: Path, *args, **kwargs) -> dict:
    directory = paths._output_path(directory)
    if directory.exists() or directory.is_symlink():
        raise FileExistsError("fresh readiness output directory required")
    files = compose(*args,**kwargs)
    directory.mkdir()
    write_receipt(directory/HTML,files[HTML])
    _check(directory,{HTML:files[HTML]})
    write_receipt(directory/MANIFEST,files[MANIFEST])
    _check(directory,files)
    return _result(files)


def _result(files):
    return {"verified": True, "review_sha256": buyer.sha(files[MANIFEST]), "html_sha256": buyer.sha(files[HTML]),
            "technical_acceptance": strict_json(files[MANIFEST])["technical_acceptance"],
            "commercial_release_cleared": False, "external_sharing_cleared": False}


def verify(directory: Path, expected: str, *args, **kwargs) -> dict:
    directory = paths._output_path(directory)
    paths._directory(directory)
    observed = paths._read_pin(directory/MANIFEST,expected,MAX_OUTPUT)
    files = compose(*args,**kwargs)
    if observed != files[MANIFEST]:
        raise ValueError("readiness manifest differs from exact recomposition")
    _check(directory,files)
    return _result(files)
