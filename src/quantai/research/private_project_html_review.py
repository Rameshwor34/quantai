"""Static local review of a pinned private validation project.

The source-free path rechecks aggregate native receipt integrity and visible
summary identities; it never claims raw-source replay. Optional original input
pins permit the existing exact source recomputation path. No input names,
paths, identifiers, dates or financial metrics enter the default HTML.
"""
from __future__ import annotations

import hashlib
import html
import math
import os
import re
from fractions import Fraction
from pathlib import Path

from quantai.multicurrency.model import MAX_CURRENCIES, MAX_POSITIONS, clock, code
from quantai.paper.journal import _checked_local_path, read_bounded
from quantai.paper.model import canonical
from quantai.research.commercial_sources import CLASSES, POLICY_SHA256
from quantai.research.dossier_v2_receipt_checks import _fraction, verify_forecast
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.local_evidence_dossier import _checked_json, _verify_frame, verify_external
from quantai.research.private_validation_project import (
    AUTHORIZATION,
    COMPLETE,
    KINDS,
    LIMITATIONS,
    MAX_OUTPUT_MANIFEST_BYTES,
    MAX_RECEIPT_BYTES,
    OUTPUT_SCHEMA,
    ROOT,
    _directory,
    _inventory,
    _output_path,
    _pin,
    _read_pin,
    verify_project,
)

MAX_HTML_BYTES = 256 * 1024
FILE = re.compile(r"([A-Za-z0-9][A-Za-z0-9_-]{0,95})\.html\Z")
DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])\Z", re.I)
SCOPE = "Local user-supplied native descriptive arithmetic and exact source-byte recomposition only."
CLASS_LABELS = {
    "synthetic-fixture": "Declared synthetic fixture",
    "conditional-review": "Conditional review required",
    "research-only": "Research-only restrictions",
    "access-blocked": "Access blocked or unavailable",
    "customer-rights-required": "Customer rights require review",
    "unverified": "Rights unverified",
    "unknown-source": "Unknown source",
}
KIND_LABELS = {
    "strategy": "Returns validation",
    "forecast": "Probability forecast validation",
    "portfolio": "Fixed-basket portfolio snapshot",
}
STATUS_LABELS = {
    "available": "Hypothetical cost sensitivity available",
    "withheld_reported_net": "Cost sensitivity withheld: returns declared net",
    "withheld_missing_turnover": "Cost sensitivity withheld: turnover unavailable",
    "withheld_small_sample": "Descriptive uncertainty withheld: limited paired groups",
    "withheld_insufficient_valid_draws": "Descriptive uncertainty withheld: insufficient resamples",
    "descriptive_percentile_only": "Descriptive percentile sensitivity only",
    "complete_descriptive": "Complete descriptive mark snapshot",
    "incomplete_withheld": "Incomplete snapshot: whole-portfolio value withheld",
}
COUNT_LABELS = {
    "count": "Admitted observations",
    "unobserved_nominal_slots": "Unobserved nominal time slots",
    "eligible_labels": "Labels eligible by asserted cutoff",
    "paired_labels": "Common forecast/label support",
    "issue_clusters": "Asserted issue groups",
    "declared_currencies": "Declared currencies",
    "active_currencies": "Active currencies",
    "absent_marks": "Absent marks",
    "stale_marks": "Stale marks",
    "fresh_marks": "Fresh marks",
}
UNIT_LABELS = {
    "paired_return_observations": "Paired return observations",
    "issued_forecast_rows": "Issued forecast rows",
    "held_positions": "Held positions",
}
AUTH_LABELS = {
    "actual_orders": "Actual order execution",
    "commercial_release": "Commercial release / legal eligibility",
    "market_or_model_performance": "Market or model performance certification",
    "portfolio_valuation_certification": "Portfolio valuation certification",
    "data_redistribution": "Data redistribution permission",
    "security_clearance": "Security clearance",
    "customer_savings_or_revenue": "Customer savings or revenue claims",
}
CSS = """
:root{color-scheme:light;--ink:#13283f;--muted:#42576a;--line:#c8d5e0;--paper:#fff;--bg:#eef3f7;--accent:#164f69;}
*{box-sizing:border-box}
body{margin:0;padding:1rem;color:var(--ink);background:var(--bg);font-family:system-ui,-apple-system,"Segoe UI",sans-serif;line-height:1.55}
main{max-width:72rem;margin:auto}
header,section,footer{background:var(--paper);border:1px solid var(--line);padding:1rem 1.3rem;margin-bottom:1rem;border-radius:.65rem;overflow-wrap:anywhere}
h1,h2,h3{line-height:1.22;margin:.2rem 0 .75rem}
h1{font-size:clamp(1.7rem,4vw,2.3rem)}
h2{font-size:1.35rem;color:var(--accent)}
h3{font-size:1.08rem;margin-top:1rem}
p,ul{margin:.5rem 0 .8rem}
ul{padding-left:1.4rem}
.badge{display:inline-block;border:2px solid var(--accent);padding:.3rem .55rem;border-radius:.35rem;font-weight:700}
.warning{border-left:5px solid #a04a13;padding:.5rem .75rem;background:#fff4e6;color:#4d260a}
table{border-collapse:collapse;width:100%;table-layout:fixed;margin:.6rem 0 1rem}
caption{text-align:left;font-weight:700;margin:.25rem 0;color:var(--muted)}
th,td{padding:.5rem .65rem;border:1px solid var(--line);text-align:left;vertical-align:top;overflow-wrap:anywhere}
thead th{background:#dbeaf2}
tbody th{font-weight:600}
.small{font-size:.92rem;color:var(--muted)}
@media(max-width:36rem){body{padding:.5rem}header,section,footer{padding:.8rem}th,td{padding:.35rem;font-size:.92rem}}
@media print{body{background:#fff;padding:0;color:#000}main{max-width:none}header,section,footer{border:1px solid #bbb;box-shadow:none;break-inside:avoid;margin:.35rem 0;padding:.55rem}h2,h3{break-after:avoid}table{break-inside:auto}tr{break-inside:avoid}thead{display:table-header-group}.warning{color:#000;background:#fff}}
""".strip()


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _fields(value, fields: set[str]) -> dict:
    if type(value) is not dict or set(value) != fields:
        raise ValueError("unexpected private review evidence fields")
    return value


def _int(value, lo: int=0, hi: int=2**53-1) -> int:
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError("invalid review count")
    return value


def _bool(value) -> bool:
    if type(value) is not bool:
        raise ValueError("invalid explicit review status")
    return value


def _classes(value) -> dict:
    if type(value) is not dict or not value or not set(value) <= CLASSES | {"unknown-source"}:
        raise ValueError("unreviewed source class label")
    counts = {k: _int(v, 1, 128) for k, v in value.items()}
    if sum(counts.values()) > 128:
        raise ValueError("declared class count exceeds bound")
    return counts


def _scope_counts(kind: str, obj: dict) -> tuple[dict, dict, str]:
    cover = obj["coverage"]
    if kind == "strategy":
        return (
            {"count_unit": "paired_return_observations", "count": _int(cover["observations"], 2, 4096),
             "unobserved_nominal_slots": _int(cover["unobserved_nominal_slots"], 0, 110000)},
            {"cost_sensitivity": obj["cost_sensitivity"]["status"]},
            "user_supplied_descriptive_returns",
        )
    if kind == "forecast":
        n = _int(cover["issued_rows"], 1, 4096)
        eligible = _int(cover["label_observed_by_cutoff"], 0, n)
        return (
            {"count_unit": "issued_forecast_rows", "count": n, "eligible_labels": eligible,
             "paired_labels": _int(cover["eligible_label_support"]["joint"], 0, eligible),
             "issue_clusters": _int(cover["issue_cluster_count"], 1, n)},
            {"uncertainty": obj["uncertainty"]["status"]}, "user_asserted_descriptive_binary_forecasts",
        )
    if kind == "portfolio":
        n = _int(cover["position_count"], 0, MAX_POSITIONS)
        return (
            {"count_unit": "held_positions", "count": n,
             "declared_currencies": _int(cover["currency_count"], 2, MAX_CURRENCIES),
             "active_currencies": _int(cover["active_currency_count"], 1, MAX_CURRENCIES),
             "absent_marks": _int(cover["absent_mark_count"], 0, n),
             "stale_marks": _int(cover["stale_mark_count"], 0, n),
             "fresh_marks": _int(cover["fresh_mark_count"], 0, n)},
            {"portfolio_snapshot": "complete_descriptive" if _bool(obj["complete_portfolio"]["nav_complete"])
             else "incomplete_withheld"}, "user_asserted_fixed_long_only_snapshot",
        )
    raise ValueError("unsupported review kind")


def _portfolio(raw: bytes) -> str:
    """Validate exact aggregate portfolio summary identities, no source positions."""
    body, internal = _verify_frame(raw, "content_sha256", {
        "schema", "scope", "input", "declarations", "coverage", "complete_portfolio", "currency_exposures", "limitations",
    })
    if body["schema"] != KINDS["portfolio"][0] or body["scope"] != "private_descriptive_fixed_basket_only":
        raise ValueError("native portfolio scope mismatch")
    decl = _fields(body["declarations"], {
        "holdings_at", "valuation_at", "currency_precision", "holding_basis", "base_currency", "anchor_currency",
        "max_mark_age_seconds", "max_fx_age_seconds",
    })
    base, anchor = code(decl["base_currency"]), code(decl["anchor_currency"])
    if (base == anchor or clock(decl["holdings_at"]) != clock(decl["valuation_at"])
            or decl["currency_precision"] != "user_declared_not_iso_verified"
            or decl["holding_basis"] != "fixed_long_only_no_liabilities"):
        raise ValueError("portfolio declarations mismatch")
    _int(decl["max_mark_age_seconds"], 1, 31*86400)
    _int(decl["max_fx_age_seconds"], 1, 31*86400)
    c = _fields(body["coverage"], {
        "currency_count", "active_currency_count", "position_count", "absent_mark_count", "stale_mark_count",
        "fresh_mark_count", "fx_quote_count", "stale_fx_quote_count", "active_missing_fx_currency_count",
    })
    n = _int(c["currency_count"], 2, MAX_CURRENCIES)
    active = _int(c["active_currency_count"], 1, n)
    positions = _int(c["position_count"], 0, MAX_POSITIONS)
    absent = _int(c["absent_mark_count"], 0, positions)
    stale = _int(c["stale_mark_count"], 0, positions)
    if _int(c["fresh_mark_count"], 0, positions) != positions-absent-stale:
        raise ValueError("portfolio mark coverage mismatch")
    quotes = _int(c["fx_quote_count"], 0, MAX_CURRENCIES*(MAX_CURRENCIES-1)//2)
    _int(c["stale_fx_quote_count"], 0, quotes)
    missing_fx = _int(c["active_missing_fx_currency_count"], 0, active)
    complete = _fields(body["complete_portfolio"], {
        "nav_complete", "nav_base_minor", "cash_base_minor", "position_base_minor",
        "nonbase_currency_value_fraction", "currency_value_hhi",
    })
    is_complete = _bool(complete["nav_complete"])
    if is_complete != (absent+stale+missing_fx == 0):
        raise ValueError("portfolio completeness summary mismatch")
    rows = body["currency_exposures"]
    if type(rows) is not list or len(rows) != n:
        raise ValueError("portfolio currency coverage mismatch")
    seen = []
    counts = [0]*5
    values, weights, foreign = [], [], Fraction(0)
    for row in rows:
        q = _fields(row, {
            "currency", "minor_digits", "active", "position_count", "absent_mark_count", "stale_mark_count",
            "cash_local_minor", "position_local_minor", "native_currency_nav_base_minor", "complete_portfolio_weight",
            "fx_route", "fx_uses_reciprocal", "fx_anchor_alternate_disagrees",
        })
        currency = code(q["currency"])
        seen.append(currency)
        _int(q["minor_digits"], 0, 4)
        p = _int(q["position_count"], 0, positions)
        a = _int(q["absent_mark_count"], 0, p)
        s = _int(q["stale_mark_count"], 0, p-a)
        cash = _fraction(q["cash_local_minor"], nonnegative=True)
        pos = _fraction(q["position_local_minor"], nullable=True, nonnegative=True)
        value = _fraction(q["native_currency_nav_base_minor"], nullable=True, nonnegative=True)
        w = _fraction(q["complete_portfolio_weight"], nullable=True, nonnegative=True)
        if cash.denominator != 1 or (pos is not None and pos.denominator != 1) or (pos is None) != (a+s > 0):
            raise ValueError("portfolio currency local-mark identity mismatch")
        is_active = (cash>0 or p>0)
        route = q["fx_route"]
        if (_bool(q["active"]) != is_active or route not in ("inactive-no-conversion-required", "identity",
                "direct", "fixed-anchor", "missing-or-stale")):
            raise ValueError("portfolio currency route or status mismatch")
        if not is_active and route != "inactive-no-conversion-required":
            raise ValueError("inactive currency route mismatch")
        if is_active and route == "inactive-no-conversion-required":
            raise ValueError("active currency route mismatch")
        if is_active and (currency == base) != (route == "identity"):
            raise ValueError("portfolio base identity route mismatch")
        _bool(q["fx_uses_reciprocal"])
        if q["fx_anchor_alternate_disagrees"] is not None:
            _bool(q["fx_anchor_alternate_disagrees"])
        unresolved = is_active and (a+s>0 or route=="missing-or-stale")
        if (value is None) != unresolved or (not is_active and value != 0):
            raise ValueError("portfolio unresolved value mismatch")
        if (w is None) == is_complete or (w is not None and not 0 <= w <= 1):
            raise ValueError("portfolio weight withholding mismatch")
        counts[0] += int(is_active)
        counts[1] += p
        counts[2] += a
        counts[3] += s
        counts[4] += int(is_active and route=="missing-or-stale")
        if is_complete:
            values.append(value)
            weights.append(w)
            if currency != base:
                foreign += value
    if seen != sorted(set(seen)) or base not in seen or anchor not in seen or counts != [active,positions,absent,stale,missing_fx]:
        raise ValueError("portfolio exposure counts mismatch")
    metrics = {k: _fraction(v, nullable=True, nonnegative=True) for k,v in complete.items() if k!="nav_complete"}
    if is_complete:
        nav = metrics["nav_base_minor"]
        if (nav is None or nav<=0 or sum(values, Fraction(0))!=nav
                or any(v is None for v in metrics.values())
                or metrics["cash_base_minor"]+metrics["position_base_minor"]!=nav
                or any(w!=v/nav for w,v in zip(weights,values,strict=True))
                or sum(weights,Fraction(0))!=1
                or metrics["nonbase_currency_value_fraction"]!=foreign/nav
                or metrics["currency_value_hhi"]!=sum((w*w for w in weights),Fraction(0))):
            raise ValueError("portfolio whole-snapshot aggregate arithmetic mismatch")
    elif any(v is not None for v in metrics.values()):
        raise ValueError("incomplete portfolio metrics must be withheld")
    if body["limitations"] != {
        "timing": "User-asserted clocks only; stale/future quotations are not carried forward.",
        "data_rights_and_authenticity": "Externally supplied currency metadata, balances, prices, FX and rights not verified.",
        "incomplete_nav": "Any active missing or stale mark or missing FX path blocks whole-portfolio NAV and all weights.",
        "fx": "Fresh direct or reciprocal rate preferred, otherwise only declared fresh fixed-anchor cross; no arbitrage claim.",
        "concentration": "Currency denomination weights and HHI, not economic FX exposure, VaR or investment risk prediction.",
        "scope": "One fixed-basket mark snapshot; no attribution, flows, leverage, fees, trades, or investment advice.",
        "privacy": "Aggregate-only output can still be financially sensitive; keep receipt local unless deliberately shared.",
    }:
        raise ValueError("native portfolio limitations mismatch")
    return internal


def _native(kind: str, raw: bytes) -> tuple[dict, str]:
    if kind=="strategy":
        inner=verify_external(raw)["internal_sha256"]
    elif kind=="forecast":
        inner=verify_forecast(raw)["internal_sha256"]
    elif kind=="portfolio":
        inner=_portfolio(raw)
    else:
        raise ValueError("unsupported review kind")
    obj=_checked_json(raw)
    if obj["schema"]!=KINDS[kind][0]:
        raise ValueError("review receipt schema mismatch")
    return obj, inner


def _report_data(directory: Path, pin: str) -> tuple[dict,list[dict]]:
    """Read only pinned completion and exact native receipt files."""
    directory = _output_path(directory)
    identity = _directory(directory)
    completion = _read_pin(directory/COMPLETE,pin,MAX_OUTPUT_MANIFEST_BYTES)
    doc = _fields(_checked_json(completion), {
        "schema","scope","input_manifest_sha256","source_policy_sha256","item_count","items",
        "declared_unique_source_classes","declared_synthetic_lineage_only","declared_source_rights_verified",
        "commercial_clearance","authorization","limitations","project_run_content_sha256",
    })
    digest = _pin(doc["project_run_content_sha256"])
    if (canonical(doc)+b"\n" != completion
            or _sha(canonical({k:v for k,v in doc.items() if k!="project_run_content_sha256"})) != digest):
        raise ValueError("project completion frame/internal digest mismatch")
    _pin(doc["input_manifest_sha256"])
    if (doc["schema"] != OUTPUT_SCHEMA or doc["scope"] != SCOPE or doc["source_policy_sha256"] != POLICY_SHA256
            or doc["commercial_clearance"] != "withheld_pending_separate_rights_and_product_review"
            or doc["declared_source_rights_verified"] is not False or doc["limitations"] != list(LIMITATIONS)
            or type(doc["authorization"]) is not dict or set(doc["authorization"]) != set(AUTHORIZATION)
            or any(v is not False for v in doc["authorization"].values())):
        raise ValueError("private project claim or scope mismatch")
    if type(doc["items"]) is not list or not 1 <= len(doc["items"]) <= 3 or _int(doc["item_count"],1,3)!=len(doc["items"]):
        raise ValueError("invalid review item count")
    combined = _classes(doc["declared_unique_source_classes"])
    if _bool(doc["declared_synthetic_lineage_only"]) != (set(combined)=={"synthetic-fixture"}):
        raise ValueError("combined declared source status mismatch")
    items = []
    names = []
    kinds = []
    pins = set()
    for row in doc["items"]:
        r = _fields(row, {
            "kind","source_sha256","source_bytes","declared_options_sha256","classification","receipt_schema",
            "receipt_file","receipt_bytes","receipt_sha256","internal_content_sha256","same_runtime_source_recomputed",
            "source_authenticity_verified","counts","withholding_or_scope_status","declared_source_classes",
            "declared_synthetic_lineage_only","commercial_release_cleared",
        })
        kind=r["kind"]
        if type(kind) is not str or kind not in KINDS or kind in kinds:
            raise ValueError("unsupported or repeated native review kind")
        kinds.append(kind)
        expected_name=kind+"-receipt.json"
        source_pin=_pin(r["source_sha256"])
        if source_pin in pins:
            raise ValueError("duplicate source commitment")
        pins.add(source_pin)
        _pin(r["declared_options_sha256"])
        if (r["receipt_schema"]!=KINDS[kind][0] or r["receipt_file"]!=expected_name
                or r["same_runtime_source_recomputed"] is not True or r["source_authenticity_verified"] is not False
                or r["commercial_release_cleared"] is not False):
            raise ValueError("private review item scope mismatch")
        names.append(expected_name)
        count=_int(r["source_bytes"],1,KINDS[kind][1])
        raw=_read_pin(directory/expected_name,r["receipt_sha256"],MAX_RECEIPT_BYTES)
        if _int(r["receipt_bytes"],1,MAX_RECEIPT_BYTES)!=len(raw):
            raise ValueError("native receipt size mismatch")
        obj, inner=_native(kind,raw)
        if _pin(r["internal_content_sha256"])!=inner or obj["input"]!={"bytes":count,"sha256":source_pin}:
            raise ValueError("native receipt source/internal commitment mismatch")
        counts,status,classification=_scope_counts(kind,obj)
        if (r["counts"]!=counts or r["withholding_or_scope_status"]!=status or r["classification"]!=classification
                or any(name not in COUNT_LABELS|{"count_unit": ""} for name in counts)
                or any(type(v) is not int for k,v in r["counts"].items() if k!="count_unit")
                or any(v not in STATUS_LABELS for v in status.values())):
            raise ValueError("native receipt visible status mismatch")
        classes=_classes(r["declared_source_classes"])
        if _bool(r["declared_synthetic_lineage_only"])!=(set(classes)=={"synthetic-fixture"}):
            raise ValueError("item declared source status mismatch")
        items.append({"kind":kind,"counts":counts,"status":status,"classes":classes,"native":obj})
    if kinds!=sorted(kinds):
        raise ValueError("native item ordering mismatch")
    if set(combined)!={k for item in items for k in item["classes"]}:
        raise ValueError("declared aggregate class partition mismatch")
    for key,n in combined.items():
        per=[item["classes"].get(key,0) for item in items]
        if not max(per)<=n<=sum(per):
            raise ValueError("declared deduplicated class counts infeasible")
    _inventory(directory,{COMPLETE,*names})
    # Read the completion and each pinned receipt again after the inventory check.
    if _read_pin(directory/COMPLETE,pin,MAX_OUTPUT_MANIFEST_BYTES)!=completion:
        raise ValueError("completion changed during report")
    for row in doc["items"]:
        _read_pin(directory/row["receipt_file"],row["receipt_sha256"],MAX_RECEIPT_BYTES)
    if not os.path.samestat(identity,_directory(directory)):
        raise ValueError("private project directory changed")
    return combined,items


def _text(value) -> str:
    return html.escape(str(value),quote=True)


def _table(caption: str, entries: list[tuple[str,object]]) -> str:
    rows = "".join(f'<tr><th scope="row">{_text(k)}</th><td>{_text(v)}</td></tr>' for k,v in entries)
    return (f"<table><caption>{_text(caption)}</caption><thead><tr>"
            '<th scope="col">Item</th><th scope="col">Status or value</th></tr></thead>'
            f"<tbody>{rows}</tbody></table>")


def _decimal(value) -> str:
    if value is None:
        return "Withheld / undefined"
    if type(value) not in (int,float) or not math.isfinite(value):
        raise ValueError("selected metric finite domain mismatch")
    return format(value,".8g")


def _exact_metric(value) -> str:
    r=_fraction(value,nullable=True)
    if r is None:
        return "Withheld / undefined"
    return str(r.numerator) if r.denominator==1 else f"{r.numerator}/{r.denominator}"


def _selected(kind: str,obj: dict) -> list[tuple[str,str]]:
    if kind=="strategy":
        return [("Strategy cumulative simple return (fraction)",_decimal(obj["strategy"]["total_return"])),
                ("Benchmark cumulative simple return (fraction)",_decimal(obj["benchmark"]["total_return"])),
                ("Strategy maximum drawdown (fraction)",_decimal(obj["strategy"]["max_drawdown"]))]
    if kind=="forecast":
        return [("Model Brier score",_decimal(obj["model"]["brier"])),
                ("Baseline Brier score",_decimal(obj["baseline"]["brier"])),
                ("Model minus baseline Brier",_decimal(obj["paired"]["brier_gap_model_minus_baseline"]))]
    if kind=="portfolio":
        p=obj["complete_portfolio"]
        return [("Complete marked NAV (declared base minor units)",_exact_metric(p["nav_base_minor"])),
                ("Currency denomination concentration (HHI)",_exact_metric(p["currency_value_hhi"]))]
    raise ValueError("unsupported selected metrics kind")


def render_review(directory: Path, pin: str, *, original_manifest: Path | None=None,
                  original_pin: str | None=None, include_metrics: bool=False) -> bytes:
    """Return deterministic self-contained HTML; raw sources are opt-in only."""
    if type(include_metrics) is not bool or (original_manifest is None)!=(original_pin is None):
        raise ValueError("explicit report mode and complete optional source pins required")
    combined,items=_report_data(directory,pin)
    source_recomputed=False
    if original_manifest is not None:
        _pin(original_pin)
        verified=verify_project(original_manifest,original_pin,directory,pin)
        if verified.get("verified") is not True or verified.get("project_run_sha256")!=pin:
            raise ValueError("original source recomputation failed")
        source_recomputed=True
    mode="Original pinned sources recomputed" if source_recomputed else "Aggregate-only integrity review"
    intro=("This report separately repeated the native project calculation from the original pinned private inputs."
           if source_recomputed else
           "This report checked the pinned completion manifest, native receipt bytes and visible summary identities; "
           "it did not reread or recompute the original private inputs.")
    parts=[
        '<!doctype html><html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'">',
        '<title>QuantAI private validation review</title><style>'+CSS+'</style></head><body><main>',
        '<header><h1>QuantAI private validation review</h1>',
        '<p class="badge">'+_text(mode)+'</p><p>'+_text(intro)+'</p>',
        '<p class="warning">Private local evidence. No commercial release, source authenticity, real valuation, '
        'model performance, market execution or security clearance is established.</p>',
    ]
    if include_metrics:
        parts.append('<p class="warning">Sensitive metrics included by explicit opt-in. Review before sharing; '
                     'these are native aggregate descriptive values, not customer-value or performance certification.</p>')
    else:
        parts.append('<p class="small">Privacy-reduced view: selected financial metrics, original identifiers, '
                     'paths, dates, source digests and monetary amounts are omitted. Aggregate counts can still be sensitive.</p>')
    parts.append('</header><section><h2>Evidence review status</h2>')
    parts.append(_table("Verification checks",[
        ("Project completion and native receipt pins","Checked"),
        ("Native canonical content hashes and visible summary identities","Checked"),
        ("Source recomputation declared by original project","Recorded in the pinned completion manifest"),
        ("Source recomputation performed by this review","Yes" if source_recomputed else "No"),
        ("Source authenticity, ownership and rights","Not verified"),
        ("Workflows reviewed",len(items)),
    ]))
    parts.append('</section>')
    for item in items:
        kind,counts=item["kind"],item["counts"]
        parts.extend(['<section><h2>'+_text(KIND_LABELS[kind])+'</h2>',
                      '<p>'+_text(STATUS_LABELS[next(iter(item["status"].values()))])+'</p>'])
        count_rows=[(UNIT_LABELS[counts["count_unit"]],counts["count"])]
        count_rows.extend((COUNT_LABELS[k],v) for k,v in counts.items() if k not in ("count","count_unit"))
        parts.append(_table("Descriptive coverage",count_rows))
        parts.append(_table("Declared source classes",[(CLASS_LABELS[k],v) for k,v in sorted(item["classes"].items())]))
        if include_metrics:
            parts.append('<h3>Selected financially sensitive metrics</h3>'+_table("Native aggregate values",_selected(kind,item["native"])))
        parts.append('</section>')
    parts.extend(['<section><h2>Declared lineage and permission boundaries</h2>',
                  '<p>Counts represent declared unique source classes, not authenticated provenance. '
                  'Workflow support units differ and must not be pooled or compared as a combined score.</p>',
                  _table("Declared source classes across the project",[(CLASS_LABELS[k],v) for k,v in sorted(combined.items())]),
                  _table("Clearance and authorization",[(label,"Not established / not authorized") for label in AUTH_LABELS.values()]),
                  '</section><section><h2>Limitations and next steps</h2><ul>',
                  '<li>Compare the original local inputs and independently preserved pins before drawing conclusions. '
                  'The native receipts hold aggregate results and can themselves be financially sensitive.</li>',
                  '<li>For a real prospective review, separately resolve source rights, timestamp provenance, '
                  'accuracy, model evaluation assumptions, and buyer acceptance criteria.</li>',
                  '<li>No actual orders, investment recommendation, public publication or measured customer savings.</li>',
                  '</ul></section><footer><p class="small">Self-contained static HTML, no scripts, remote assets, '
                  'external links, analytics, or network calls. Keep the original receipts private.</p></footer></main></body></html>\n'])
    out="".join(parts).encode("utf-8")
    if len(out)>MAX_HTML_BYTES:
        raise ValueError("review HTML exceeds bound")
    return out


def _html_path(path: Path, directory: Path, *, exists: bool) -> Path:
    path=_checked_local_path(path,exists=exists)
    match=FILE.fullmatch(path.name)
    if not match or DEVICE.fullmatch(match[1]):
        raise ValueError("explicit safe local HTML file required")
    if path.is_relative_to(directory.absolute()):
        raise ValueError("report must be outside exact native receipt directory")
    if path.is_relative_to(ROOT):
        rel=path.relative_to(ROOT)
        if len(rel.parts)<2 or rel.parts[0]!="artifacts":
            raise ValueError("report within checkout must be in ignored artifacts")
    return path


def write_review(path: Path, directory: Path, pin: str, *, original_manifest: Path | None=None,
                 original_pin: str | None=None, include_metrics: bool=False) -> dict:
    path=_html_path(path,directory,exists=False)
    raw=render_review(directory,pin,original_manifest=original_manifest,original_pin=original_pin,
                      include_metrics=include_metrics)
    write_receipt(path,raw)
    if read_bounded(path,MAX_HTML_BYTES)!=raw:
        raise ValueError("review HTML readback mismatch")
    return {"verified":True,"html_sha256":_sha(raw),"bytes":len(raw),"financial_metrics_included":include_metrics,
            "original_sources_recomputed_by_review":original_manifest is not None,"commercial_release_cleared":False}


def verify_review(path: Path, html_pin: str, directory: Path, pin: str, *, original_manifest: Path | None=None,
                  original_pin: str | None=None, include_metrics: bool=False) -> dict:
    path=_html_path(path,directory,exists=True)
    raw=_read_pin(path,html_pin,MAX_HTML_BYTES)
    expected=render_review(directory,pin,original_manifest=original_manifest,original_pin=original_pin,
                           include_metrics=include_metrics)
    if raw!=expected:
        raise ValueError("review HTML differs from exact deterministic render")
    return {"verified":True,"html_sha256":html_pin,"financial_metrics_included":include_metrics,
            "original_sources_recomputed_by_review":original_manifest is not None,"commercial_release_cleared":False}
