"""Pre-evaluation asset-class comparator selection, not return construction.

A compatible declaration is not data authenticity, economic validity or
execution clearance. Reference forecasts must never masquerade as P&L.
"""
from __future__ import annotations

import hashlib
import json

from quantai.data import private_market_ohlcv as market

SCHEMA="quantai-asset-class-benchmark-plan-v1"
MAX_PLAN=64*1024
COMMON=("source_rights_record","matched_session_calendar","source_row_clock_review",
        "outcome_custody_record","independent_protocol_record","benchmark_definition_record")
ECONOMIC=("net_cost_methodology","capital_and_cash_basis","same_exposure_mandate",
          "settlement_and_funding_basis","benchmark_holdings_or_contract_history",
          "candidate_return_source","benchmark_return_source","cash_no_action_return_source")
REFERENCE=("reference_measure_definition","as_known_vintage_review","paired_reference_outcome_source",
           "prior_only_mean_fit_specification")

PROFILES={
    "equity_long_only":{
        "kind":"costed_portfolio_return","measure":"net_simple_total_return",
        "primary":"dated_point_in_time_buy_hold_total_return_basket",
        "extra_evidence":("issuer_membership_as_known","price_share_basis_and_corporate_actions","distribution_entitlement_and_cash"),
        "formula":"fixed prior opening market weights, complete corporate actions and paid/accrued distributions on declared basis, same currency and costs; no missing constituent renormalization",
    },
    "nominal_bond":{
        "kind":"costed_portfolio_return","measure":"net_simple_total_return",
        "primary":"duration_matched_coupon_bond_total_return",
        "extra_evidence":("dated_investable_duration_match","clean_dirty_and_coupon_schedule","quote_and_roll_marking"),
        "formula":"duration-compatible dated bond basket, dirty opening/closing values, coupon cash and explicit roll/settlement costs; yield changes alone are not total return",
    },
    "fx_carry":{
        "kind":"costed_portfolio_return","measure":"net_simple_total_return",
        "primary":"fixed_rule_matched_forward_carry_reference",
        "extra_evidence":("two_currency_rate_and_forward_basis","matched_executable_forward_quotes","currency_conversion_collateral_and_roll"),
        "formula":"predeclared prior-only carry direction on matched currency pair/tenor, same forward settlement and collateral/funding/cost basis; indicative spot index change is not carry",
    },
    "commodity_futures":{
        "kind":"costed_portfolio_return","measure":"net_simple_total_return",
        "primary":"fixed_roll_collateralized_futures_total_return",
        "extra_evidence":("dated_contract_multiplier_and_roll_calendar","actual_contract_settlement_prices","collateral_and_roll_friction"),
        "formula":"fixed dated contract/roll rule, exact multipliers, variation and collateral income with costs; indicative commodity spot price is not futures total return",
    },
    "market_neutral_equity":{
        "kind":"costed_portfolio_return","measure":"net_simple_total_return",
        "primary":"predeclared_market_neutral_factor_portfolio",
        "extra_evidence":("factor_exposure_and_group_match","short_borrow_and_margin_terms","gross_net_leverage_and_turnover_limits"),
        "formula":"predeclared investable factor comparator under same gross/net, leverage and factor/sector exposure limits, borrow/financing/cost basis; long-only market index is separate context",
    },
    "fx_reference":{
        "kind":"reference_forecast","measure":"reference_index_change_bp",
        "primary":"zero_reference_change",
        "extra_evidence":("quote_orientation_and_currency_pair_or_index",),
        "formula":"zero change plus strictly prior-fit mean on same reference measure and dates; no carry, portfolio or execution interpretation",
    },
    "nominal_yield_reference":{
        "kind":"reference_forecast","measure":"yield_change_bp",
        "primary":"zero_reference_change",
        "extra_evidence":("tenor_and_yield_convention",),
        "formula":"zero yield change plus strictly prior-fit mean of the same tenor/reference yield changes; not bond P&L",
    },
    "commodity_reference":{
        "kind":"reference_forecast","measure":"reference_price_change_fraction",
        "primary":"zero_reference_change",
        "extra_evidence":("commodity_unit_and_reference_grade",),
        "formula":"zero indicative price change plus strictly prior-fit mean on identical reference labels; not a rolling futures return",
    },
    "crypto_reference":{
        "kind":"reference_forecast","measure":"reference_price_change_fraction",
        "primary":"zero_reference_change",
        "extra_evidence":("reference_asset_quote_unit_venue_scope",),
        "formula":"zero reference change plus strictly prior-fit mean for observational research only; no actual trading, mining or executable benchmark",
    },
}


def _need(ok,msg):
    if not ok:
        raise ValueError(msg)


def _keys(x,keys):
    _need(type(x) is dict and set(x)==set(keys),"invalid exact benchmark plan record")
    return x


def _pin_or_none(x):
    _need(x is None or (type(x) is str and market.SHA.fullmatch(x) is not None),"invalid independent evidence pin")
    return x


def review(plan:bytes,expected_sha256:str):
    market._pin(plan,expected_sha256,MAX_PLAN)
    try:
        raw=json.loads(plan.decode("ascii"),object_pairs_hook=market._object,parse_constant=market._bad)
    except (ValueError,UnicodeDecodeError,RecursionError) as exc:
        raise ValueError("invalid bounded benchmark plan") from exc
    doc=_keys(raw,{"schema","scope","profile","selected_primary","secondary_comparator","frozen_at_utc",
                   "first_outcome_access_declared_at_utc","candidate","benchmark","evidence"})
    _need(doc["schema"]==SCHEMA and doc["scope"] in ("generated_only","private_authorized_research_plan")
          and type(doc["profile"]) is str and doc["profile"] in PROFILES,
          "unsupported benchmark profile or scope")
    p=PROFILES[doc["profile"]]
    economic=p["kind"]=="costed_portfolio_return"
    secondary="available_cash_no_action_total_return" if economic else "strictly_prior_fit_mean_reference_change"
    reasons=[]
    if doc["selected_primary"]!=p["primary"] or doc["secondary_comparator"]!=secondary:
        reasons.append("comparator_definition_mismatch")
    frozen=market._stamp(doc["frozen_at_utc"])
    accessed=None if doc["first_outcome_access_declared_at_utc"] is None else market._stamp(doc["first_outcome_access_declared_at_utc"])
    if accessed is not None and accessed<=frozen:
        reasons.append("declared_outcomes_accessed_before_or_at_freeze")
    arms={}
    for arm in ("candidate","benchmark"):
        a=_keys(doc[arm],{"kind","measure","base_currency","horizon_sessions","calendar_pin",
                          "return_or_target_basis_pin","cost_and_funding_basis_pin","exposure_mandate_pin"})
        _need(type(a["base_currency"]) is str and market.CURRENCY.fullmatch(a["base_currency"]) is not None
              and type(a["horizon_sessions"]) is int and 1<=a["horizon_sessions"]<=3660,
              "invalid comparison currency or horizon")
        for key in ("calendar_pin","return_or_target_basis_pin","cost_and_funding_basis_pin","exposure_mandate_pin"):
            _pin_or_none(a[key])
        if a["kind"]!=p["kind"] or a["measure"]!=p["measure"]:
            reasons.append(f"{arm}_measure_or_kind_incompatible")
        required=("calendar_pin","return_or_target_basis_pin")
        if economic:
            required+=("cost_and_funding_basis_pin","exposure_mandate_pin")
        elif a["cost_and_funding_basis_pin"] is not None or a["exposure_mandate_pin"] is not None:
            reasons.append(f"{arm}_reference_cannot_claim_costed_exposure")
        if any(a[k] is None for k in required):
            reasons.append(f"{arm}_matching_basis_unresolved")
        arms[arm]=a
    if arms["candidate"]!=arms["benchmark"]:
        reasons.append("arm_basis_currency_horizon_or_clock_mismatch")
    required_roles=COMMON+(ECONOMIC if economic else REFERENCE)+p["extra_evidence"]
    evidence=_keys(doc["evidence"],required_roles)
    missing=sorted(key for key in required_roles if _pin_or_none(evidence[key]) is None)
    if evidence["matched_session_calendar"] is not None and arms["candidate"]["calendar_pin"]!=evidence["matched_session_calendar"]:
        reasons.append("calendar_evidence_pin_mismatch")
    if economic and evidence["net_cost_methodology"] is not None and (
            arms["candidate"]["cost_and_funding_basis_pin"]!=evidence["net_cost_methodology"]):
        reasons.append("net_cost_methodology_pin_mismatch")
    if economic and evidence["same_exposure_mandate"] is not None and (
            arms["candidate"]["exposure_mandate_pin"]!=evidence["same_exposure_mandate"]):
        reasons.append("exposure_mandate_pin_mismatch")
    status=("incomparable_or_unresolved_basis" if reasons else
            "withheld_missing_evidence" if missing else "declared_ready_for_independent_benchmark_review_only")
    body={"schema":"quantai-private-asset-class-benchmark-plan-review-v1","profile":doc["profile"],
          "scope":doc["scope"],"expected_primary":p["primary"],"expected_secondary":secondary,
          "required_measure":p["measure"],"economic_definition":p["formula"],
          "status":status,"incompatibilities":reasons,"missing_evidence_roles":missing,
          "plan_sha256":expected_sha256,"independent_protocol_timestamp_verified":False,
          "source_rights_or_actual_benchmark_verified":False,"actual_returns_or_metrics_computed":False,
          "prospective_or_economic_result_established":False,"trade_authorized":False}
    return {**body,"body_sha256":hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":")).encode()).hexdigest()}
