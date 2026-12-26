"""Private redacted stress review pairing pinned native portfolio and stress receipts.

Aggregate-only mode checks visible exact summary identities, never source authenticity
or per-instrument shock arithmetic. Explicit original-source mode additionally
recomputes both native receipts from independently pinned original file bytes.
"""
from __future__ import annotations

import hashlib
import html
import re
from fractions import Fraction

from quantai.research.commercial_sources import CLASSES
from quantai.research.dossier_v2_receipt_checks import _fraction
from quantai.research.private_project_html_review import _portfolio

from .intake import MAX_BYTES as PORTFOLIO_SOURCE_MAX
from .intake import RECEIPT_SCHEMA as PORTFOLIO_SCHEMA
from .intake import verify_against_source
from .model import MAX_SCENARIOS, canonical, fields, sha, strict_json
from .private_stress import MAX_RECEIPT_BYTES as STRESS_RECEIPT_MAX
from .private_stress import MAX_SCENARIO_BYTES, MONETARY_FIELDS, verify_against_sources
from .private_stress import RECEIPT_SCHEMA as STRESS_SCHEMA
from .replay import MAX_RECEIPT_BYTES as PORTFOLIO_RECEIPT_MAX

REVIEW_SCHEMA = "quantai-private-stress-review-v1"
MAX_REVIEW_BYTES = 128 * 1024
PIN = re.compile(r"[0-9a-f]{64}\Z")
DIRECTION_FIELDS = (
    "currency_price_effect_base_minor",
    "instrument_price_overlay_effect_base_minor",
    "cash_fx_effect_base_minor",
    "opening_position_fx_effect_base_minor",
    "price_fx_interaction_base_minor",
    "total_change_base_minor",
)
DIRECTION_LABELS = (
    "Currency price effect", "Instrument overlay effect", "Cash FX effect",
    "Opening-position FX effect", "Price × FX interaction", "Total change",
)
SCENARIO_DECLARATIONS = {
    "shock_units": "percentage_of_reference",
    "fx_direction": "base_major_per_local_major",
    "local_overlay": "multiplicative_currency_then_instrument",
    "unlisted_shocks": "zero_percent",
}
STRESS_LIMITS = {
    "shock_scope": "Stipulated shocks to local marked positions and resolved base conversion rates, not calibrated probability or market forecast.",
    "overlay": "Currency price multiplier applies first, then individual instrument overlay including their local product.",
    "fx": "FX shock multiplies base major per local major on both cash and positions; existing routes not reselected.",
    "completeness": "Any missing or stale active mark or missing FX path blocks all scenario monetary amounts, including unaffected currencies.",
    "price": "Positive hypothetical prices and FX only; no liquidation proceeds, borrowing, margin, realized P&L or trade instruction.",
    "privacy": "No raw instrument or holding rows exported. Aggregated financial amounts may still be sensitive.",
    "provenance": "User-asserted holdings, marks, clocks, currency metadata, rights and scenario parameters not independently authenticated.",
}
AUTHORIZATION = {
    "commercial_release": False,
    "source_rights": False,
    "data_redistribution": False,
    "valuation_certification": False,
    "stress_probability_or_risk_certification": False,
    "liquidation_or_performance_claim": False,
    "security_clearance": False,
    "actual_orders": False,
}
SOURCE_CLASSES = frozenset(CLASSES | {"unknown-source"})
LIMITATIONS = [
    "Receipt identity and visible aggregate identities do not authenticate holdings, prices, FX, clocks, or shock parameters.",
    "Aggregate-only review bounds the instrument overlay and checks currency arithmetic; it cannot reconstruct instrument-level shocks.",
    "Original-source mode recomputes supplied bytes exactly, not independently observed prices or customer risk.",
    "Attribution directions are redacted deterministic scenario effects, not instructions, probabilities, forecasts, liquidation or realized P&L.",
    "Declared source classes are self-reported routing labels, not checked commercial rights or actual lineage.",
    "A native receipt does not independently authenticate the producer, execution environment or its version history.",
    "No commercial, valuation, risk, security, redistribution, or actual order clearance is granted.",
    "Counts, directions and digest commitments may still be sensitive; the HTML omits the commitments.",
]


def digest(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def _require_pin(raw: bytes, pin: str, *, limit: int) -> str:
    if type(raw) is not bytes or not 0 < len(raw) <= limit or type(pin) is not str or not PIN.fullmatch(pin):
        raise ValueError("bounded local bytes and independent lowercase SHA-256 required")
    if digest(raw) != pin:
        raise ValueError("independently pinned local bytes mismatch")
    return pin


def _integer(value, lower: int, upper: int) -> int:
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError("invalid bounded review integer")
    return value


def _boolean(value) -> bool:
    if type(value) is not bool:
        raise ValueError("explicit boolean review status required")
    return value


def _identity(value, cap: int) -> dict:
    result = fields(value, {"bytes", "sha256"})
    _integer(result["bytes"], 1, cap)
    if type(result["sha256"]) is not str or not PIN.fullmatch(result["sha256"]):
        raise ValueError("invalid declared source identity")
    return result


def _frame(raw: bytes, keys: set[str]) -> tuple[dict, str]:
    """Native stress maximum is larger than the prior general-purpose dossier."""
    root = fields(strict_json(raw), keys | {"content_sha256"})
    stack = [(root, 0)]
    count = 0
    while stack:
        value, depth = stack.pop()
        count += 1
        if count > 22000 or depth > 16:
            raise ValueError("native review receipt structure exceeds bound")
        if type(value) is dict:
            stack.extend((entry, depth+1) for entry in value.values())
        elif type(value) is list:
            stack.extend((entry, depth+1) for entry in value)
        elif type(value) is str and len(value) > 4096:
            raise ValueError("native review text exceeds bound")
        elif type(value) is int and abs(value) > 2**53-1:
            raise ValueError("native review integer exceeds bound")
        elif type(value) is float:
            raise ValueError("rational monetary receipts do not admit binary float fields")
    internal = root["content_sha256"]
    body = {key: value for key, value in root.items() if key != "content_sha256"}
    if (type(internal) is not str or not PIN.fullmatch(internal) or canonical(root)+b"\n" != raw
            or sha(body) != internal):
        raise ValueError("native receipt canonical frame or internal digest mismatch")
    return body, internal


def _baseline(raw: bytes) -> tuple[dict, str, dict[str, tuple[dict, Fraction | None, Fraction | None]]]:
    # Reuse the existing M1273–80 summary-only private portfolio validator.
    internal = _portfolio(raw)
    obj = strict_json(raw)
    _identity(obj["input"], PORTFOLIO_SOURCE_MAX)
    base = obj["declarations"]["base_currency"]
    complete = obj["complete_portfolio"]["nav_complete"]
    values = {}
    total_cash, total_positions = Fraction(0), Fraction(0)
    for row in obj["currency_exposures"]:
        local_cash = _fraction(row["cash_local_minor"], nonnegative=True)
        local_positions = _fraction(row["position_local_minor"], nullable=True, nonnegative=True)
        nav = _fraction(row["native_currency_nav_base_minor"], nullable=True, nonnegative=True)
        n = row["position_count"]
        if ((local_positions is not None and (local_positions > 0) != (n > 0))
                or (nav is not None and (nav > 0) != row["active"])):
            raise ValueError("native baseline cash/position activity mismatch")
        if nav is None:
            cash, positions = None, None
        elif row["active"]:
            local_sum = local_cash + local_positions
            if local_sum <= 0:
                raise ValueError("active resolved baseline must have positive local holdings")
            # This reconstructs only an implied rounded-free aggregate conversion,
            # not a market-observed or as-issued FX rate.
            factor = nav / local_sum
            if row["currency"] == base and factor != 1:
                raise ValueError("base-currency identity conversion mismatch")
            cash, positions = local_cash * factor, local_positions * factor
        else:
            cash, positions = Fraction(0), Fraction(0)
        if complete:
            if cash is None or positions is None:
                raise ValueError("complete baseline missing currency values")
            total_cash += cash
            total_positions += positions
        values[row["currency"]] = (row, cash, positions)
    if complete and (
        total_cash != _fraction(obj["complete_portfolio"]["cash_base_minor"], nonnegative=True)
        or total_positions != _fraction(obj["complete_portfolio"]["position_base_minor"], nonnegative=True)
    ):
        raise ValueError("baseline cash/position base split does not match local currency aggregates")
    return obj, internal, values


def _check_baseline_link(stress: dict, valuation: dict) -> bool:
    inputs = fields(stress["inputs"], {"portfolio", "scenarios"})
    if _identity(inputs["portfolio"], PORTFOLIO_SOURCE_MAX) != valuation["input"]:
        raise ValueError("stress and valuation original portfolio identities differ")
    _identity(inputs["scenarios"], MAX_SCENARIO_BYTES)
    b = fields(stress["baseline"], {
        "valuation_at", "base_currency", "base_minor_digits", "nav_complete", "nav_base_minor",
        "position_count", "active_currency_count", "absent_mark_count", "stale_mark_count",
        "stale_fx_quote_count", "active_missing_fx_currency_count",
    })
    decl, cov, total = valuation["declarations"], valuation["coverage"], valuation["complete_portfolio"]
    if (b["valuation_at"] != decl["valuation_at"] or b["base_currency"] != decl["base_currency"]
            or _boolean(b["nav_complete"]) != total["nav_complete"]
            or _fraction(b["nav_base_minor"], nullable=True, nonnegative=True)
            != _fraction(total["nav_base_minor"], nullable=True, nonnegative=True)):
        raise ValueError("stress baseline snapshot differs from valuation receipt")
    precision = next(row["minor_digits"] for row in valuation["currency_exposures"] if row["currency"] == decl["base_currency"])
    if _integer(b["base_minor_digits"], 0, 4) != precision:
        raise ValueError("stress baseline base units differ")
    for name in ("position_count", "active_currency_count", "absent_mark_count", "stale_mark_count",
                 "stale_fx_quote_count", "active_missing_fx_currency_count"):
        if _integer(b[name], 0, 4096) != cov[name]:
            raise ValueError("stress baseline coverage differs")
    return b["nav_complete"]


def _multiplier(value) -> Fraction:
    f = _fraction(value, nonnegative=True)
    # Original percent strings allow at most 6 decimal places. Converted
    # multiplier increments are exactly 1e-8, domain (0,6].
    if not 0 < f <= 6 or (f*10**8).denominator != 1:
        raise ValueError("invalid stress multiplier grid/domain")
    return f


def _row_expected(cash: Fraction, positions: Fraction, local: Fraction, fx: Fraction,
                  overlay: Fraction, overlay_count: int) -> dict[str, Fraction]:
    """Recheck visible aggregated identities, not unavailable instrument attribution."""
    currency_effect = positions*(local-1)
    currency_only_positions = positions*local
    after_overlay = currency_only_positions + overlay
    if not overlay_count and overlay != 0:
        raise ValueError("instrument overlay effect without declared overlay count")
    if not currency_only_positions:
        if after_overlay != 0:
            raise ValueError("instrument overlay on zero positions")
    elif not currency_only_positions/Fraction(10**8) <= after_overlay <= currency_only_positions*6:
        raise ValueError("aggregate instrument overlay outside possible multiplier bound")
    cash1, positions1 = cash*fx, after_overlay*fx
    cash_fx = cash*(fx-1)
    position_fx = positions*(fx-1)
    interaction = (currency_effect+overlay)*(fx-1)
    delta = cash1+positions1-cash-positions
    residual = delta-currency_effect-overlay-cash_fx-position_fx-interaction
    if residual:
        raise ArithmeticError("stress review exact identity failed")
    return dict(zip(MONETARY_FIELDS, (
        cash, positions, cash+positions, cash1, positions1, cash1+positions1,
        cash1-cash, positions1-positions, currency_effect, overlay, cash_fx, position_fx,
        interaction, delta, residual,
    ), strict=True))


def _direction(value: Fraction | None) -> str:
    return "withheld" if value is None else "increase" if value > 0 else "decrease" if value < 0 else "zero"


def _review_scenario(scenario: dict, ordinal: int, complete: bool, values: dict,
                     base: str) -> dict:
    required = {"scenario_id", "complete", "status", "currency_price_shock_count",
                "instrument_price_shock_count", "fx_shock_count", "native_currency_only_reconciled",
                "total_change_fraction_of_baseline_nav", "currency_contributions"} | set(MONETARY_FIELDS)
    fields(scenario, required)
    if (_integer(scenario["scenario_id"], 1, MAX_SCENARIOS) != ordinal or _boolean(scenario["complete"]) != complete
            or _boolean(scenario["native_currency_only_reconciled"]) != complete
            or scenario["status"] != ("exact_hypothetical_sensitivity" if complete else "withheld_incomplete_baseline")):
        raise ValueError("scenario order or completeness/native claim mismatch")
    eligible_local = sum(row["position_count"] > 0 for row, _, _ in values.values())
    positions_total = sum(row["position_count"] for row, _, _ in values.values())
    eligible_fx = sum(row["active"] and k != base for k, (row, _, _) in values.items())
    local_count = _integer(scenario["currency_price_shock_count"], 0, eligible_local)
    overlay_count = _integer(scenario["instrument_price_shock_count"], 0, positions_total)
    fx_count = _integer(scenario["fx_shock_count"], 0, eligible_fx)
    rows = scenario["currency_contributions"]
    if type(rows) is not list or len(rows) != len(values):
        raise ValueError("scenario currency coverage mismatch")
    totals = dict.fromkeys(MONETARY_FIELDS, Fraction(0))
    actual_local = actual_fx = actual_overlay = 0
    for key, row in zip(values, rows, strict=True):
        fields(row, {"currency", "active", "currency_price_multiplier", "fx_conversion_multiplier",
                     "instrument_overlay_count"} | set(MONETARY_FIELDS))
        valuation, baseline_cash, baseline_positions = values[key]
        if row["currency"] != key or _boolean(row["active"]) != valuation["active"]:
            raise ValueError("scenario currency identity or activity mismatch")
        local = _multiplier(row["currency_price_multiplier"])
        fx = _multiplier(row["fx_conversion_multiplier"])
        count = _integer(row["instrument_overlay_count"], 0, valuation["position_count"])
        if ((not valuation["position_count"] and local != 1)
                or ((key == base or not valuation["active"]) and fx != 1)):
            raise ValueError("shock multiplier on ineligible currency axis")
        actual_local += local != 1
        actual_fx += fx != 1
        actual_overlay += count
        if not complete:
            if any(row[k] is not None for k in MONETARY_FIELDS):
                raise ValueError("incomplete baseline leaked partial scenario currency amount")
            continue
        if baseline_cash is None or baseline_positions is None:
            raise ArithmeticError("complete baseline lost aggregate local value")
        reported = {k: _fraction(row[k]) for k in MONETARY_FIELDS}
        expected = _row_expected(baseline_cash, baseline_positions, local, fx,
                                 reported["instrument_price_overlay_effect_base_minor"], count)
        if reported != expected:
            raise ValueError("scenario currency exact decomposition mismatch")
        for k, amount in expected.items():
            totals[k] += amount
    # Explicit zero-valued entered currency/FX shocks are indistinguishable
    # from omission in source-free aggregates, so counts cannot be inferred exactly.
    if not actual_local <= local_count or not actual_fx <= fx_count or actual_overlay != overlay_count:
        raise ValueError("scenario aggregate shock count infeasible")
    if not complete:
        if scenario["total_change_fraction_of_baseline_nav"] is not None or any(
                scenario[k] is not None for k in MONETARY_FIELDS):
            raise ValueError("incomplete baseline leaked whole-scenario amounts")
        directions = dict.fromkeys(DIRECTION_FIELDS, "withheld")
    else:
        reported = {k:_fraction(scenario[k]) for k in MONETARY_FIELDS}
        if reported != totals or totals["baseline_nav_base_minor"] <= 0 or totals["stressed_nav_base_minor"] <= 0:
            raise ValueError("scenario aggregate totals or positive NAV identity mismatch")
        if _fraction(scenario["total_change_fraction_of_baseline_nav"]) != totals["total_change_base_minor"]/totals["baseline_nav_base_minor"]:
            raise ValueError("scenario change fraction mismatch")
        directions = {k:_direction(totals[k]) for k in DIRECTION_FIELDS}
    return {
        "ordinal": ordinal,
        "status": "complete_descriptive_sensitivity" if complete else "incomplete_withheld",
        "aggregate_identity_reviewed": complete,
        "currency_price_shock_count": local_count,
        "instrument_price_overlay_count": overlay_count,
        "fx_shock_count": fx_count,
        "attribution_directions": directions,
    }


def build_review(portfolio_receipt: bytes, stress_receipt: bytes, *,
                 expected_portfolio_receipt_sha256: str, expected_stress_receipt_sha256: str,
                 portfolio_source_class: str, scenario_source_class: str,
                 originals: tuple[bytes, bytes, str, str] | None = None) -> dict:
    _require_pin(portfolio_receipt, expected_portfolio_receipt_sha256, limit=PORTFOLIO_RECEIPT_MAX)
    _require_pin(stress_receipt, expected_stress_receipt_sha256, limit=STRESS_RECEIPT_MAX)
    if (type(portfolio_source_class) is not str or type(scenario_source_class) is not str
            or portfolio_source_class not in SOURCE_CLASSES or scenario_source_class not in SOURCE_CLASSES):
        raise ValueError("explicit conservative source class declarations required")
    valuation, valuation_internal, values = _baseline(portfolio_receipt)
    stress, stress_internal = _frame(stress_receipt, {
        "schema", "scope", "inputs", "baseline", "scenario_declarations", "scenarios", "limitations",
    })
    if (stress["schema"] != STRESS_SCHEMA or stress["scope"] != "private_hypothetical_fixed_basket_sensitivity_only"
            or stress["scenario_declarations"] != SCENARIO_DECLARATIONS or stress["limitations"] != STRESS_LIMITS):
        raise ValueError("native stress schema, declarations or limitations mismatch")
    complete = _check_baseline_link(stress, valuation)
    scenarios = stress["scenarios"]
    if type(scenarios) is not list or not 1 <= len(scenarios) <= MAX_SCENARIOS:
        raise ValueError("bounded nonempty scenario receipts required")
    reviews = [_review_scenario(scenario, i, complete, values, valuation["declarations"]["base_currency"])
               for i, scenario in enumerate(scenarios, 1)]
    if originals is not None:
        if type(originals) is not tuple or len(originals) != 4:
            raise ValueError("both original bytes and independent original pins required")
        p, s, p_pin, s_pin = originals
        _require_pin(p, p_pin, limit=PORTFOLIO_SOURCE_MAX)
        _require_pin(s, s_pin, limit=MAX_SCENARIO_BYTES)
        verify_against_source(portfolio_receipt, p, expected_sha256=expected_portfolio_receipt_sha256)
        verify_against_sources(stress_receipt, p, s, expected_receipt_sha256=expected_stress_receipt_sha256,
                               expected_portfolio_sha256=p_pin, expected_scenarios_sha256=s_pin)
    coverage = valuation["coverage"]
    body = {
        "schema": REVIEW_SCHEMA,
        "scope": "redacted_private_stress_evidence_review_only",
        "mode": "original_pinned_sources_recomputed" if originals is not None else "aggregate_only_summary_review",
        "declared_lineage": {
            "portfolio": {**stress["inputs"]["portfolio"], "declared_source_class": portfolio_source_class},
            "scenarios": {**stress["inputs"]["scenarios"], "declared_source_class": scenario_source_class},
            "actual_source_rights_verified": False,
        },
        "receipt_commitments": {
            "portfolio": {"schema": PORTFOLIO_SCHEMA, "file_sha256": expected_portfolio_receipt_sha256,
                          "content_sha256": valuation_internal, "bytes": len(portfolio_receipt)},
            "stress": {"schema": STRESS_SCHEMA, "file_sha256": expected_stress_receipt_sha256,
                       "content_sha256": stress_internal, "bytes": len(stress_receipt)},
        },
        "baseline": {"status": "complete_descriptive" if complete else "incomplete_withheld",
                     **{k:coverage[k] for k in ("currency_count", "active_currency_count", "position_count",
                                                "absent_mark_count", "stale_mark_count", "active_missing_fx_currency_count")}},
        "scenario_count": len(reviews),
        "scenario_reviews": reviews,
        "authorization": dict(AUTHORIZATION),
        "limitations": list(LIMITATIONS),
    }
    return {**body, "review_content_sha256": sha(body)}


def _html(report: dict) -> bytes:
    """Render only the already redacted summary; never source digests or input data."""
    esc = lambda x: html.escape(str(x), quote=True)  # noqa: E731
    mode = ("Original pinned sources recomputed"
            if report["mode"] == "original_pinned_sources_recomputed" else "Aggregate-only summary review")
    baseline = report["baseline"]
    cells = []
    for row in report["scenario_reviews"]:
        directions = [row["attribution_directions"][k] for k in DIRECTION_FIELDS]
        status = "Complete descriptive sensitivity" if row["aggregate_identity_reviewed"] else "Incomplete — withheld"
        cells.append("<tr>"+"".join(f"<td>{esc(v)}</td>" for v in (row["ordinal"],status,row["currency_price_shock_count"],row["instrument_price_overlay_count"],row["fx_shock_count"],*directions))+"</tr>")
    headers = "".join(f"<th scope='col'>{esc(v)}</th>" for v in ("Case","Status","Currency shocks","Instrument overlays","FX shocks",*DIRECTION_LABELS))
    coverage = "".join(f"<dt>{esc(label)}</dt><dd>{esc(baseline[key])}</dd>" for key,label in (
        ("currency_count","Declared currency count"),("active_currency_count","Active currency count"),
        ("position_count","Held position count"),("absent_mark_count","Absent marks"),("stale_mark_count","Stale marks"),
        ("active_missing_fx_currency_count","Active currencies missing FX"),
    ))
    lineage = "".join(f"<li>{esc(role)}: {esc(report['declared_lineage'][role]['declared_source_class'])} (unverified)</li>"
                      for role in ("portfolio","scenarios"))
    limitations = "".join(f"<li>{esc(text)}</li>" for text in report["limitations"])
    document = (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>Private stress review</title><style>body{font:16px/1.5 system-ui,sans-serif;color:#17324b;margin:2rem auto;"
        "max-width:72rem;padding:0 1rem}h1,h2{color:#10445b}table{border-collapse:collapse;width:100%;font-size:.92rem}"
        "td,th{padding:.5rem;border:1px solid #b7c9d6;text-align:left}th{background:#e5f0f5}"
        "dl{display:grid;grid-template-columns:2fr 1fr;max-width:34rem}dd{margin:0}.warning{background:#fff2cf;padding:1rem}"
        ".scroll{overflow:auto}@media print{body{margin:0;max-width:none}tr{break-inside:avoid}}</style></head><body>"
        f"<main><h1>Private stress evidence review</h1><p><strong>{esc(mode)}</strong></p>"
        "<p class='warning'>Redacted deterministic scenario review only. No commercial release, valuation, actual source rights, "
        "risk certification or order permission. Amounts, dates, names and digest commitments omitted.</p>"
        f"<h2>Baseline coverage</h2><p>{esc(baseline['status'])}</p><dl>{coverage}</dl>"
        f"<h2>Scenario effect directions</h2><div class='scroll'><table><thead><tr>{headers}</tr></thead>"
        f"<tbody>{''.join(cells)}</tbody></table></div>"
        "<p>Directions show exact deterministic signed arithmetic when complete; they are not expected returns or actions.</p>"
        f"<h2>Declared source classes</h2><ul>{lineage}</ul><h2>Unresolved limits</h2><ul>{limitations}</ul>"
        "</main></body></html>\n"
    ).encode()
    return document


def review_bytes(portfolio_receipt: bytes, stress_receipt: bytes, *, format: str, **kwargs) -> bytes:
    if format not in ("json", "html"):
        raise ValueError("explicit JSON or HTML review required")
    report = build_review(portfolio_receipt, stress_receipt, **kwargs)
    raw = canonical(report)+b"\n" if format == "json" else _html(report)
    if len(raw) > MAX_REVIEW_BYTES:
        raise ValueError("redacted review exceeds byte bound")
    return raw


def verify_review(review: bytes, portfolio_receipt: bytes, stress_receipt: bytes, *,
                  expected_review_sha256: str, format: str, **kwargs) -> dict:
    _require_pin(review, expected_review_sha256, limit=MAX_REVIEW_BYTES)
    if review != review_bytes(portfolio_receipt, stress_receipt, format=format, **kwargs):
        raise ValueError("redacted review differs from exact recomposition")
    return {"verified": True, "review_sha256": expected_review_sha256,
            "scope": "exact_redacted_local_review_recomposition_only", "commercial_release_cleared": False}
