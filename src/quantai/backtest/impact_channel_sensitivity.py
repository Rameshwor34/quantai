"""Conditional price-response channel sensitivity on generated observations only.

The actual causal decomposition of observed market prices is not established.
Fictional isolated event records stipulate their own no-action counterfactual,
so known response/temporary components can be fit and tested separately.
A fixed simulated whole-unit path then reconciles impact channels and marks.
No execution, scheduling, routing, real positions or trading advice.
"""

from __future__ import annotations

import hashlib
import math
import re
from datetime import timedelta
from fractions import Fraction

from quantai.multicurrency.model import array, bounded_int, clock, fields, rational, sha, strict_json, symbol

SCHEMA = "quantai-fictional-impact-channel-sensitivity-v1"
BPS = 10_000
ROOT_SCALE = 1_000_000
MAX_PRICE = 10**8
MAX_QTY = 10**7
MAX_CASH = 10**12
FORMS = ("linear", "sqrt_participation")


def _receipt(v):
    if type(v) is not str or not re.fullmatch(r"[a-f0-9]{64}", v):
        raise ValueError("declared fictional record receipt required")
    return v


def _i(v, name, lo=0, hi=MAX_PRICE):
    return bounded_int(v, name, lo, hi)


def _sign(q):
    return 1 if q > 0 else (-1 if q < 0 else 0)


def _root(x):
    """Nonnegative sqrt rounded half-up to exact rational millionths."""
    if x < 0:
        raise ValueError("nonnegative participation required")
    k = math.isqrt(x.numerator * ROOT_SCALE**2 // x.denominator)
    if 4 * x.numerator * ROOT_SCALE**2 >= x.denominator * (2 * k + 1) ** 2:
        k += 1
    out = Fraction(k, ROOT_SCALE)
    if abs(float(out) - math.sqrt(float(x))) > 0.500000001 / ROOT_SCALE:
        raise ArithmeticError("independent square-root approximation witness differs")
    return out


def _feature(part, form):
    if form == "linear":
        return abs(part)
    if form == "sqrt_participation":
        return _root(abs(part))
    raise ValueError("unsupported temporary response form")


def _parse(d):
    fields(
        d,
        {
            "schema",
            "classification",
            "instrument",
            "base_currency",
            "liquidity_reference",
            "fit_freeze_at",
            "reporting_cutoff",
            "response_window_seconds",
            "observations",
            "expected_fit_ids",
            "expected_evaluation_ids",
            "replay",
        },
    )
    if (
        d["schema"] != SCHEMA
        or d["classification"] != "fictional_isolated_counterfactual_events"
        or d["base_currency"] != "USD"
    ):
        raise ValueError("fictional conditional response evidence only")
    if not symbol(d["instrument"]).startswith("FICT_"):
        raise ValueError("fictional instrument only")
    freeze, cutoff = clock(d["fit_freeze_at"]), clock(d["reporting_cutoff"])
    if freeze >= cutoff:
        raise ValueError("fit freeze must precede report")
    duration = _i(d["response_window_seconds"], "fixed fictional response horizon", 1, 86400)
    liq = fields(
        d["liquidity_reference"],
        {
            "source_at",
            "observed_at",
            "receipt_sha256",
            "reference_scale_minor",
            "adv_units",
            "maximum_participation_bps",
        },
    )
    source, seen = clock(liq["source_at"]), clock(liq["observed_at"])
    if source > seen or seen >= freeze:
        raise ValueError("liquidity reference must be strictly prior")
    _receipt(liq["receipt_sha256"])
    scale = _i(liq["reference_scale_minor"], "positive fixed reference scale", 1)
    adv = _i(liq["adv_units"], "positive stipulated native ADV", 1, MAX_QTY)
    limit = Fraction(_i(liq["maximum_participation_bps"], "participation upper bound", 1, BPS), BPS)
    ids = set()
    receipts = set()
    last_end = None
    fit = []
    evaluation = []
    for row in array(d["observations"], 128, minimum=6):
        fields(
            row,
            {
                "id",
                "cohort",
                "event_at",
                "pre_mid_observed_at",
                "response_at",
                "observed_at",
                "signed_units",
                "pre_mid_minor",
                "execution_price_minor",
                "half_spread_minor",
                "stipulated_no_action_post_mid_minor",
                "observed_post_mid_minor",
                "receipt_sha256",
            },
        )
        ident = symbol(row["id"])
        h = _receipt(row["receipt_sha256"])
        if ident in ids or h in receipts:
            raise ValueError("duplicate fictional observation/evidence")
        ids.add(ident)
        receipts.add(h)
        t, pre, response, obs = (
            clock(row[k]) for k in ("event_at", "pre_mid_observed_at", "response_at", "observed_at")
        )
        if (
            not seen < pre < t
            or response != t + timedelta(seconds=duration)
            or not response <= obs < cutoff
            or (last_end is not None and t <= last_end)
        ):
            raise ValueError("nonoverlapping isolated fictional clock or report coverage differs")
        last_end = response
        q = _i(row["signed_units"], "signed observed fictional size", -MAX_QTY, MAX_QTY)
        if not q or Fraction(abs(q), adv) > limit:
            raise ValueError("isolated evidence outside stipulated participation envelope")
        before = _i(row["pre_mid_minor"], "reference pre mid", 1)
        execution = _i(row["execution_price_minor"], "synthetic execution observation", 1)
        spread = _i(row["half_spread_minor"], "stipulated half spread", 0)
        post = _i(row["observed_post_mid_minor"], "post response midpoint", 1)
        cf = _i(row["stipulated_no_action_post_mid_minor"], "explicit fictional no-action midpoint", 1)
        persistent = post - cf
        temp = _sign(q) * (Fraction(execution - before) - Fraction(persistent, 2)) - spread
        features = {
            "id": ident,
            "cohort": row["cohort"],
            "event_at": row["event_at"],
            "pre_mid_observed_at": row["pre_mid_observed_at"],
            "response_at": row["response_at"],
            "label_observed_at": row["observed_at"],
            "source_receipt_sha256": row["receipt_sha256"],
            "participation": Fraction(q, adv),
            "persistent_response_bps": Fraction(persistent * BPS, scale),
            "temporary_concession_bps": temp * BPS / scale,
        }
        if row["cohort"] == "fit" and t < freeze and obs < freeze:
            fit.append(features)
        elif row["cohort"] == "evaluation" and t >= freeze:
            evaluation.append(features)
        else:
            raise ValueError(
                "fit response must be strictly prior freeze, evaluation issue must follow freeze"
            )
    for name, rows in (("expected_fit_ids", fit), ("expected_evaluation_ids", evaluation)):
        roster = array(d[name], 128, minimum=1)
        for ident in roster:
            symbol(ident)
        if len(set(roster)) != len(roster) or roster != [x["id"] for x in rows]:
            raise ValueError("complete prespecified generated fit/evaluation observation roster required")
    if len(fit) < 4 or len(evaluation) < 2 or {_sign(x["participation"]) for x in fit} != {-1, 1}:
        raise ValueError(
            "fixed separate adequate fit/evaluation and two-sided generated response support required"
        )
    replay = fields(
        d["replay"],
        {
            "opening_at",
            "opening_cash_minor",
            "opening_units",
            "opening_external_mid_minor",
            "steps",
            "expected_step_ids",
        },
    )
    opened = clock(replay["opening_at"])
    if opened < freeze:
        raise ValueError("fixed hypothetical replay must follow prior fit freeze")
    _i(replay["opening_cash_minor"], "opening fictional cash", 0, MAX_CASH)
    _i(replay["opening_units"], "opening fictional nonnegative inventory", 0, MAX_QTY)
    _i(replay["opening_external_mid_minor"], "opening stipulated reference", 1)
    seen_steps = set()
    for i, row in enumerate(array(replay["steps"], 64, minimum=2), 1):
        fields(
            row,
            {
                "id",
                "event_at",
                "external_mid_observed_at",
                "external_mid_minor",
                "signed_units",
                "half_spread_minor",
                "fee_minor",
            },
        )
        k = symbol(row["id"])
        t, obs = clock(row["event_at"]), clock(row["external_mid_observed_at"])
        if (
            k in seen_steps
            or t != opened + timedelta(seconds=i * duration)
            or not opened <= obs < t
            or t >= cutoff
        ):
            raise ValueError("fixed regular replay clocks or complete known reference differ")
        seen_steps.add(k)
        q = _i(row["signed_units"], "stipulated signed replay units", -MAX_QTY, MAX_QTY)
        if Fraction(abs(q), adv) > limit:
            raise ValueError("fixed replay intent outside stipulated participation envelope")
        _i(row["external_mid_minor"], "external fictional reference mid", 1)
        _i(row["half_spread_minor"], "stipulated half spread", 0)
        fee = _i(row["fee_minor"], "separate stipulated fee", 0, MAX_CASH)
        if not q and fee:
            raise ValueError("no fee invented on a no-action model step")
    roster = array(replay["expected_step_ids"], 64, minimum=2)
    for ident in roster:
        symbol(ident)
    if len(set(roster)) != len(roster) or roster != [row["id"] for row in replay["steps"]]:
        raise ValueError("complete prespecified fixed replay step roster required")
    return scale, adv, fit, evaluation, replay


def _fit(xs, ys):
    den = sum((a * a for a in xs), Fraction(0))
    num = sum((a * b for a, b in zip(xs, ys, strict=True)), Fraction(0))
    if den <= 0:
        raise ValueError("nonzero fixed response model support required")
    coefficient = max(Fraction(0), num / den)
    residual = den * coefficient - num
    if residual < 0 or (coefficient and residual):
        raise ArithmeticError("nonnegative exact through-origin KKT check failed")
    return coefficient


def _scores(observed, predicted):
    err = [a - b for a, b in zip(predicted, observed, strict=True)]
    n = len(err)
    return {
        "observations": n,
        "mean_squared_error_bps2": rational(sum((v * v for v in err), Fraction(0)) / n),
        "mean_absolute_error_bps": rational(sum((abs(v) for v in err), Fraction(0)) / n),
        "signed_bias_bps": rational(sum(err, Fraction(0)) / n),
    }


def _fit_and_score(fit, evaluation):
    p = [x["participation"] for x in fit]
    y = [x["persistent_response_bps"] for x in fit]
    permanent = _fit(p, y)
    temp = [x["temporary_concession_bps"] for x in fit]
    coefs = {form: _fit([_feature(x, form) for x in p], temp) for form in FORMS}
    ep = [x["participation"] for x in evaluation]
    actual_p = [x["persistent_response_bps"] for x in evaluation]
    actual_t = [x["temporary_concession_bps"] for x in evaluation]
    scores = {
        "persistent_linear": {
            "coefficient_bps": rational(permanent),
            "fit": _scores(y, [permanent * x for x in p]),
            "evaluation": _scores(actual_p, [permanent * x for x in ep]),
        },
        "persistent_zero_comparator": {
            "coefficient_bps": rational(0),
            "fit": _scores(y, [Fraction(0)] * len(p)),
            "evaluation": _scores(actual_p, [Fraction(0)] * len(ep)),
        },
        "temporary_zero_comparator": {
            "coefficient_bps": rational(0),
            "fit": _scores(temp, [Fraction(0)] * len(p)),
            "evaluation": _scores(actual_t, [Fraction(0)] * len(ep)),
        },
    }
    for form, beta in coefs.items():
        scores["temporary_" + form] = {
            "coefficient_bps": rational(beta),
            "fit": _scores(temp, [beta * _feature(x, form) for x in p]),
            "evaluation": _scores(actual_t, [beta * _feature(x, form) for x in ep]),
        }
    fit_digest = sha(
        [
            {
                **{
                    k: v
                    for k, v in row.items()
                    if k not in ("participation", "persistent_response_bps", "temporary_concession_bps")
                },
                **{
                    k: rational(row[k])
                    for k in ("participation", "persistent_response_bps", "temporary_concession_bps")
                },
            }
            for row in fit
        ]
    )
    details = []
    for row in fit + evaluation:
        part = row["participation"]
        predictions = {
            "persistent_linear": permanent * part,
            "temporary_linear": coefs["linear"] * _feature(part, "linear"),
            "temporary_sqrt_participation": coefs["sqrt_participation"]
            * _feature(part, "sqrt_participation"),
        }
        observed = {
            "persistent_linear": row["persistent_response_bps"],
            "temporary_linear": row["temporary_concession_bps"],
            "temporary_sqrt_participation": row["temporary_concession_bps"],
        }
        details.append(
            {
                **{
                    k: v
                    for k, v in row.items()
                    if k not in ("participation", "persistent_response_bps", "temporary_concession_bps")
                },
                "signed_participation": rational(part),
                "observed_fictional_persistent_response_bps": rational(row["persistent_response_bps"]),
                "observed_fictional_temporary_concession_bps": rational(row["temporary_concession_bps"]),
                "fixed_predictions_bps": {k: rational(v) for k, v in predictions.items()},
                "prediction_minus_observed_bps": {
                    k: rational(v - observed[k]) for k, v in predictions.items()
                },
            }
        )
    return (
        permanent,
        coefs,
        {
            "fit_ids": [v["id"] for v in fit],
            "evaluation_ids": [v["id"] for v in evaluation],
            "fit_response_receipt_sha256": fit_digest,
            "fit_count": len(fit),
            "evaluation_count": len(evaluation),
            "fit_exact_nonnegative_normal_equation_verified": True,
            "negative_observed_temp_fit_count": sum(x < 0 for x in temp),
            "persistent_linear_assumption": "signed participation at one fixed declared response horizon, not identified permanent causal effect",
            "temporary_forms_fixed_no_evaluation_selection": scores,
            "fictional_observation_level_diagnostics": details,
        },
    )


def _replay(replay, scale, adv, form, temp, perm, rho):
    cash = Fraction(replay["opening_cash_minor"])
    units = replay["opening_units"]
    prev_ref = Fraction(replay["opening_external_mid_minor"])
    prev_state = Fraction(0)
    prev_nav = cash + units * prev_ref
    rows = []
    blocker = None
    sums = {
        k: Fraction(0)
        for k in (
            "prior_mid_response_shortfall",
            "self_persistent_shortfall",
            "temporary_shortfall",
            "half_spread_shortfall",
            "fees",
        )
    }
    for step in replay["steps"]:
        q = step["signed_units"]
        sign = _sign(q)
        ref = Fraction(step["external_mid_minor"])
        prior_state = prev_state * rho
        pre_mid = ref + prior_state
        part = Fraction(q, adv)
        permanent = perm * part * scale / BPS
        temporary = temp * _feature(part, form) * scale / BPS
        half = Fraction(step["half_spread_minor"])
        fee = Fraction(step["fee_minor"])
        execution = pre_mid + permanent / 2 + sign * (temporary + half) if q else None
        post_state = prior_state + permanent
        post_mid = ref + post_state
        after_units = units + q
        after_cash = cash - q * execution - fee if q else cash
        if pre_mid <= 0 or post_mid <= 0 or (execution is not None and execution <= 0):
            blocker = {"step": step["id"], "status": "withheld_nonpositive_model_price"}
            break
        if after_units < 0 or after_cash < 0:
            blocker = {"step": step["id"], "status": "withheld_inventory_or_cash_deficit"}
            break
        if after_units > MAX_QTY or after_cash > MAX_CASH:
            blocker = {"step": step["id"], "status": "withheld_bounded_inventory_or_cash_scope"}
            break
        pre_nav = cash + units * pre_mid
        external_pnl = units * (ref - prev_ref)
        carryover_pnl = units * (prior_state - prev_state)
        after_nav = after_cash + after_units * post_mid
        persistent_mark_bridge = (units + Fraction(q, 2)) * permanent
        cash_concession = abs(q) * (temporary + half) + fee
        if (
            pre_nav != prev_nav + external_pnl + carryover_pnl
            or after_nav != pre_nav + persistent_mark_bridge - cash_concession
        ):
            raise ArithmeticError("exact mark/cash/impact replay bridge failed")
        components = {
            "prior_mid_response_shortfall": q * prior_state,
            "self_persistent_shortfall": q * permanent / 2,
            "temporary_shortfall": abs(q) * temporary,
            "half_spread_shortfall": abs(q) * half,
            "fees": fee,
        }
        shortfall = sum(components.values(), Fraction(0))
        if shortfall != (q * (execution - ref) + fee if q else 0):
            raise ArithmeticError("exact execution-reference concession bridge failed")
        for k, v in components.items():
            sums[k] += v
        reference_nav = after_cash + after_units * ref
        if after_nav - reference_nav != after_units * post_state:
            raise ArithmeticError("exact reference-vs-impacted mark bridge failed")
        rows.append(
            {
                "step": step["id"],
                "event_at": step["event_at"],
                "fixed_stipulated_signed_units": q,
                "external_mid_minor": rational(ref),
                "prior_mid_response_minor": rational(prior_state),
                "pre_impact_mid_minor": rational(pre_mid),
                "own_persistent_response_minor": rational(permanent),
                "temporary_concession_minor_per_unit": rational(temporary),
                "modeled_execution_minor_per_unit": rational(execution),
                "post_impact_mid_minor": rational(post_mid),
                "signed_shortfall_vs_external_mid_minor": rational(shortfall),
                "shortfall_components_minor": {k: rational(v) for k, v in components.items()},
                "external_mark_movement_pnl_minor": rational(external_pnl),
                "decay_carryover_mark_pnl_minor": rational(carryover_pnl),
                "within_step_persistent_mark_bridge_minor": rational(persistent_mark_bridge),
                "closing_cash_minor": rational(after_cash),
                "closing_units": after_units,
                "closing_reference_marked_nav_minor": rational(reference_nav),
                "closing_impacted_marked_nav_minor": rational(after_nav),
                "ending_persistent_state_minor": rational(post_state),
            }
        )
        prev_ref, prev_state, cash, units, prev_nav = ref, post_state, after_cash, after_units, after_nav
    return {
        "status": "complete_fixed_fictional_path" if blocker is None else "withheld_unresolved_fixed_path",
        "blocker": blocker,
        "completed_steps": len(rows),
        "rows": rows,
        "temporary_form": form,
        "temporary_coefficient_bps": rational(temp),
        "persistent_coefficient_bps": rational(perm),
        "between_step_persistent_state_retention": rational(rho),
        "component_totals_on_completed_prefix_minor": {k: rational(v) for k, v in sums.items()},
        "full_path_impacted_marked_nav_minor": rational(prev_nav) if blocker is None else None,
        "actual_execution_or_order_generated": False,
    }


def _read_rat(x):
    return Fraction(int(x["numerator"]), int(x["denominator"]))


def audit(raw: bytes):
    d = strict_json(raw)
    scale, adv, fit, evaluation, replay = _parse(d)
    persistent, coefs, calibration = _fit_and_score(fit, evaluation)
    zero = Fraction(0)
    one = Fraction(1)
    profiles = [
        ("ZERO_IMPACT_SAME_FEES_SPREAD", "linear", zero, zero, one),
        ("LINEAR_TEMP_ONLY", "linear", coefs["linear"], zero, one),
        ("ROOT_TEMP_ONLY", "sqrt_participation", coefs["sqrt_participation"], zero, one),
        ("PERSISTENT_ONLY", "linear", zero, persistent, one),
        ("JOINT_LINEAR", "linear", coefs["linear"], persistent, one),
        ("JOINT_ROOT", "sqrt_participation", coefs["sqrt_participation"], persistent, one),
        (
            "JOINT_ROOT_HALF_CARRYOVER_SENSITIVITY",
            "sqrt_participation",
            coefs["sqrt_participation"],
            persistent,
            Fraction(1, 2),
        ),
    ]
    paths = {
        key: _replay(replay, scale, adv, form, temp, perm, rho) for key, form, temp, perm, rho in profiles
    }
    baseline = paths[profiles[0][0]]
    comparative = {}
    for k, path in paths.items():
        common = min(path["completed_steps"], baseline["completed_steps"])
        if any(
            path["rows"][i]["step"] != baseline["rows"][i]["step"]
            or path["rows"][i]["closing_units"] != baseline["rows"][i]["closing_units"]
            for i in range(common)
        ):
            raise ArithmeticError("fixed path comparison does not share identical completed intents")
        prefix = (
            None
            if not common
            else _read_rat(path["rows"][common - 1]["closing_impacted_marked_nav_minor"])
            - _read_rat(baseline["rows"][common - 1]["closing_impacted_marked_nav_minor"])
        )
        both_complete = path["status"] == baseline["status"] == "complete_fixed_fictional_path"
        comparative[k] = {
            "matched_completed_prefix_steps": common,
            "last_matched_prefix_nav_difference_minor": rational(prefix),
            "full_path_nav_difference_vs_zero_impact_minor": rational(prefix) if both_complete else None,
            "full_path_comparison_supported": both_complete,
        }
    body = {
        "schema": SCHEMA + "-report",
        "fixture_file_sha256": hashlib.sha256(raw).hexdigest(),
        "scope": "Generated isolated-event conditional fit and identical fictional path sensitivity; no actual price, causal response, trading or execution evidence.",
        "fixed_liquidity_reference": d["liquidity_reference"],
        "fit_freeze_at": d["fit_freeze_at"],
        "reporting_cutoff": d["reporting_cutoff"],
        "response_window_seconds": d["response_window_seconds"],
        "calibration": calibration,
        "fixed_path_profiles": paths,
        "matched_comparison_vs_zero_impact": comparative,
        "limitations": [
            "Persistent response here is a stipulated measured finite-horizon post-mid minus explicit fictional no-action counterfactual. It is not empirically identified permanent market impact.",
            "Temporary signed concession assumes half the isolated persistent shift contributes within the supplied execution price, subtracts explicit half-spread, and uses nonnegative through-origin fits. No actual counterfactual inferred.",
            "Square root participation rounded nearest millionth half-up in exact rational arithmetic. All model coefficients fit only prior generated responses; no selection on later scores.",
            "Fixed reference price/ADV and regular model steps. Half-carryover is an explicit alternative retention assumption, not fitted decay or an execution strategy.",
            "No actual quotes, orders, liquidity, tax, financing, real fills or causal price response. Cash/inventory infeasibility stops the fictional path; only same completed prefixes compared.",
        ],
        "actual_market_impact_calibrated": False,
        "actual_trade_or_order_performed": False,
    }
    return {**body, "receipt_sha256": sha(body)}
