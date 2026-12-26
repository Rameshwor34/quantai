"""Offline, bounded founder-discovery register: declarations are never customer evidence."""
from __future__ import annotations

import re
from collections import Counter
from html import escape

from quantai.paper.model import canonical
from quantai.research import private_validation_project as paths
from quantai.research.external_strategy_validation import write_receipt

SCHEMA = "quantai-founder-discovery-register-v1"
REPORT = "quantai-founder-discovery-summary-v1"
JSON = "discovery-summary.json"
HTML = "discovery-summary.html"
MAX_BYTES = 128 * 1024
SEGMENTS = {
    "quant_research": "strategy",
    "financial_ml": "forecast",
    "financial_open_source": "ledger",
}
STEPS = ("permission_to_interview", "problem_confirmed", "pilot_scope_agreed",
         "local_trial_completed", "reviewer_acceptance_declared")
GATES = ("source_license_review", "dataset_rights_review", "privacy_agreement",
         "voluntary_observer_consent")
STATE = {"confirmed_declared", "refused_declared", "unknown", "not_applicable_generated"}
MODES = {"generated_hypothetical", "authorized_pseudonymous_declarations"}
LIMITATIONS = (
    "This is a local register of hypothetical cases or unverified declarations, not verified leads, buyers, customers, contracts or revenue.",
    "A public community is only a potential learning channel; membership, posting permission, demand and buyer authority are not established.",
    "Unknown, refused or generated-only gates cannot authorize a human trial. A declared review is not legal or commercial clearance.",
    "No identity, free-text notes, contact details, source metrics, dates, commitments or source fingerprints are included in the redacted summary.",
    "Local observer assertions and register hashes establish neither independent authenticity nor a commercial relationship.",
    "No outreach, purchase, live orders, publication, pricing, valuation or customer adoption claim.",
)


def _must(ok, message):
    if not ok:
        raise ValueError(message)


def parse(raw):
    _must(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES, "bounded register required")
    body = paths._fields(paths._checked_json(raw), {"schema", "mode", "cases"})
    mode = body["mode"]
    _must(body["schema"] == SCHEMA and type(mode) is str and mode in MODES, "invalid register")
    rows = body["cases"]
    _must(type(rows) is list and 0 <= len(rows) <= 64, "bounded case count")
    seen = set()
    for row in rows:
        row = paths._fields(row, {"case", "segment", "workflow", "steps", "gates"})
        case = row["case"]
        _must(type(case) is str and re.fullmatch(r"C[0-9]{4}", case) is not None and case != "C0000",
              "opaque locally assigned case number required")
        _must(case not in seen, "duplicate case")
        seen.add(case)
        segment = row["segment"]
        _must(type(segment) is str and segment in SEGMENTS and row["workflow"] == SEGMENTS[segment],
              "registered segment and workflow required")
        gates = paths._fields(row["gates"], set(GATES))
        steps = paths._fields(row["steps"], set(STEPS))
        for value in (*gates.values(), *steps.values()):
            _must(type(value) is str and value in STATE, "invalid declaration")
        generated = mode == "generated_hypothetical"
        if generated:
            _must(all(v == "not_applicable_generated" for v in gates.values())
                  and all(v != "not_applicable_generated" for v in steps.values()),
                  "generated cases require explicit non-human gates")
        else:
            _must("not_applicable_generated" not in (*gates.values(), *steps.values()),
                  "generated evidence cannot mix with observer declarations")
        previous = True
        for step in STEPS:
            value = steps[step]
            # Unknown or refusal terminates progression; no invented later evidence.
            _must(previous or value == "unknown", "later stage without predecessor")
            previous = previous and value == "confirmed_declared"
        if not generated and steps["pilot_scope_agreed"] == "confirmed_declared":
            _must(all(v == "confirmed_declared" for v in gates.values()),
                  "review/rights/privacy/consent declarations required before claimed pilot")
    return body


def summary(raw):
    body = parse(raw)
    generated = body["mode"] == "generated_hypothetical"
    counts = Counter()
    for row in body["cases"]:
        highest = next((x for x in reversed(STEPS) if row["steps"][x] == "confirmed_declared"), "no_steps_confirmed")
        counts[highest] += 1
    n = len(body["cases"])
    visible = generated or n >= 5
    # No row or segment breakdown; all stage cells withheld together if any nonzero cell is small.
    stages_visible = generated or (visible and all(x >= 5 for x in counts.values()))
    return {"schema": REPORT, "mode": body["mode"],
            "evidence_scope": "hypothetical_only" if generated else "pseudonymous_unverified_declarations",
            "case_count": n if visible else None,
            "highest_stage_counts": ({k: counts[k] for k in ("no_steps_confirmed", *STEPS)}
                                     if stages_visible else None),
            "actual_independently_verified_leads": 0,
            "actual_independently_verified_buyers": 0,
            "actual_independently_verified_customers": 0,
            "authorized_outreach": False, "commercial_clearance": False,
            "limitations": list(LIMITATIONS)}


def render(body):
    out = ['<!doctype html><html lang="en"><meta charset="utf-8"><title>Founder discovery summary</title>',
           '<style>body{font:1rem system-ui;max-width:50rem;margin:2rem auto;padding:1rem;color:#172737}'
           'h1{color:#0d5266}li{margin:.5rem 0}</style><h1>Founder discovery summary</h1>',
           '<p>Local only; no verified commercial traction.</p>',
           '<p>Evidence scope: '+escape(body["evidence_scope"].replace("_", " "))+'</p>',
           '<p>Case count: '+str(body["case_count"] if body["case_count"] is not None else "withheld")+'</p>']
    if body["highest_stage_counts"] is not None:
        out.append("<h2>Unverified stage declarations</h2><ul>")
        out.extend("<li>"+escape(k.replace("_", " "))+": "+str(v)+"</li>"
                   for k, v in body["highest_stage_counts"].items())
        out.append("</ul>")
    out.extend(["<h2>Scope limitations</h2><ul>",
                *("<li>"+escape(x)+"</li>" for x in body["limitations"]), "</ul></html>\n"])
    return "".join(out).encode("utf-8")


def compose(source, pin):
    source = paths._manifest_path(source)
    body = summary(paths._read_pin(source, pin, MAX_BYTES))
    return {JSON: canonical(body)+b"\n", HTML: render(body)}


def _check(directory, files):
    paths._directory(directory)
    paths._inventory(directory, set(files))
    for name, blob in files.items():
        _must(paths.read_bounded(directory/name, MAX_BYTES) == blob, "exact readback mismatch")


def _result(files):
    return {"verified": True, "summary_sha256": paths._sha(files[JSON]),
            "html_sha256": paths._sha(files[HTML]), "actual_verified_customer_count": 0}


def create(directory, source, pin):
    directory = paths._output_path(directory)
    _must(not directory.exists() and not directory.is_symlink(), "fresh output required")
    files = compose(source, pin)
    directory.mkdir()
    write_receipt(directory/HTML, files[HTML])
    _check(directory, {HTML: files[HTML]})
    write_receipt(directory/JSON, files[JSON])
    _check(directory, files)
    return _result(files)


def verify(directory, expected, source, pin):
    directory = paths._output_path(directory)
    paths._directory(directory)
    observed = paths._read_pin(directory/JSON, expected, MAX_BYTES)
    files = compose(source, pin)
    _must(observed == files[JSON], "summary differs from exact recomposition")
    _check(directory, files)
    return _result(files)
