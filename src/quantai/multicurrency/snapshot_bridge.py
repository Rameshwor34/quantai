"""Private endpoint-only unchanged-basket bridge between independently pinned snapshots."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from fractions import Fraction

from quantai.multicurrency import intake, table_intake
from quantai.multicurrency.model import clock, rational, strict_json
from quantai.multicurrency.valuation import COMPONENTS, CurrencyValue, _components, value_basket
from quantai.research import external_strategy_validation as local

SCHEMA = "quantai-private-portfolio-snapshot-bridge-v1"
MONETARY = ("prior_nav_base_minor", "current_nav_base_minor", *COMPONENTS)


@dataclass(frozen=True, slots=True)
class PinnedSnapshot:
    inputs: dict[str, bytes]
    config: bytes
    source_format: str
    expected_input_sha256: dict[str, str]
    expected_config_sha256: str

    def adapted(self) -> table_intake.Adapted:
        return table_intake.adapt(self.inputs, self.config, source_format=self.source_format,
                                  expected_input_sha256=self.expected_input_sha256,
                                  expected_config_sha256=self.expected_config_sha256)


def _basket_signature(doc: dict) -> dict:
    """Compare underlying quantity and lot convention, not just native lot count."""
    return {
        "currency_precision": {r["code"]: r["minor_digits"] for r in doc["currencies"]},
        "cash": {r["currency"]: Fraction(r["amount_major"]) for r in doc["cash"]},
        "positions": {r["instrument"]: (r["currency"], Fraction(r["quantity_units"]),
                                        Fraction(r["units_per_lot"]), r["quote_basis"])
                      for r in doc["positions"]},
        "valuation_policy": tuple(doc[k] for k in ("base_currency", "anchor_currency",
                                                   "max_mark_age_seconds", "max_fx_age_seconds")),
    }


def _compatibility(prior: dict, current: dict) -> list[str]:
    a, b = _basket_signature(prior), _basket_signature(current)
    reasons = []
    if a["currency_precision"] != b["currency_precision"]:
        reasons.append("currency_or_precision_changed")
    if a["cash"] != b["cash"]:
        reasons.append("cash_balances_changed_unsupported_flow")
    if a["positions"] != b["positions"]:
        reasons.append("instrument_currency_units_lot_or_quote_basis_changed")
    if a["valuation_policy"] != b["valuation_policy"]:
        reasons.append("base_anchor_or_freshness_policy_changed")
    if clock(prior["valuation_at"]) >= clock(current["valuation_at"]):
        reasons.append("nonincreasing_valuation_clock")
    return reasons


def _independent_parts(a: CurrencyValue, b: CurrencyValue, mark_deltas: int) -> dict[str, Fraction]:
    """Independent exact price/FX bridge, then reconcile native implementation."""
    if a.code != b.code or a.cash_minor != b.cash_minor or a.position_count != b.position_count:
        raise ArithmeticError("incompatible native currency endpoints")
    if not a.active and not b.active:
        zero = dict.fromkeys(COMPONENTS, Fraction(0))
        if mark_deltas != 0 or zero != _components(a, b):
            raise ArithmeticError("inactive currency zero parity failed")
        return dict.fromkeys(MONETARY, Fraction(0))
    if (a.nav_minor is None or b.nav_minor is None or a.factor is None or b.factor is None
            or a.position_minor is None or b.position_minor is None):
        raise ArithmeticError("incomplete endpoints cannot enter attribution")
    if mark_deltas != b.position_minor-a.position_minor:
        raise ArithmeticError("instrument-level local mark delta differs from native subtotal")
    r0, r1 = a.factor, b.factor
    delta_r = r1-r0
    price = mark_deltas*r0
    cash_fx = a.cash_minor*delta_r
    position_fx = a.position_minor*delta_r
    pure_fx = cash_fx+position_fx
    interaction = mark_deltas*delta_r
    delta = b.nav_minor-a.nav_minor
    residual = delta-price-pure_fx-interaction
    if residual != 0:
        raise ArithmeticError("independent price/FX bridge did not reconcile")
    parts = dict(zip(COMPONENTS, (price,cash_fx,position_fx,pure_fx,interaction,delta,residual), strict=True))
    if parts != _components(a,b):
        raise ArithmeticError("independent attribution differs from native fixed-basket implementation")
    return {"prior_nav_base_minor": a.nav_minor, "current_nav_base_minor": b.nav_minor, **parts}


def bridge(prior: PinnedSnapshot, current: PinnedSnapshot) -> dict:
    before, after = prior.adapted(), current.adapted()
    pdoc, cdoc = strict_json(before.normalized), strict_json(after.normalized)
    reasons = _compatibility(pdoc, cdoc)
    complete = (before.receipt["complete_portfolio"]["nav_complete"],
                after.receipt["complete_portfolio"]["nav_complete"])
    if not complete[0]:
        reasons.append("prior_native_valuation_incomplete")
    if not complete[1]:
        reasons.append("current_native_valuation_incomplete")
    results = dict.fromkeys(MONETARY)
    rows = []
    checks = {"native_endpoint_nav_reconciled": False, "instrument_mark_deltas_reconciled": False,
              "native_component_parity": False, "zero_exact_residual": False}
    if not reasons:
        p = intake.admit_intake(before.normalized).fixture
        c = intake.admit_intake(after.normalized).fixture
        a, b = value_basket(p,p.closing_at), value_basket(c,c.closing_at)
        if a.nav_minor is None or b.nav_minor is None:
            raise ArithmeticError("native endpoint admission and valuation inconsistent")
        if (rational(a.nav_minor) != before.receipt["complete_portfolio"]["nav_base_minor"]
                or rational(b.nav_minor) != after.receipt["complete_portfolio"]["nav_base_minor"]):
            raise ArithmeticError("native endpoint aggregate mismatch")
        before_marks = {m.symbol:m for m in p.marks}
        after_marks = {m.symbol:m for m in c.marks}
        later_positions = {x.symbol:x for x in c.positions}
        if set(before_marks) != set(after_marks) or set(before_marks) != set(later_positions):
            raise ArithmeticError("complete endpoints must have exact matching marks")
        deltas = dict.fromkeys((x.code for x in a.values),0)
        for pos in p.positions:
            later = later_positions[pos.symbol]
            old_mark, new_mark = before_marks[pos.symbol], after_marks[pos.symbol]
            if (pos.currency, pos.units) != (later.currency, later.units):
                raise ArithmeticError("native holding signature mismatch")
            deltas[pos.currency] += pos.units*(new_mark.minor_per_unit-old_mark.minor_per_unit)
        totals = dict.fromkeys(MONETARY,Fraction(0))
        for old, new in zip(a.values,b.values,strict=True):
            parts = _independent_parts(old,new,deltas[old.code])
            for k,v in parts.items():
                totals[k] += v
            rows.append({"currency":old.code,"active":old.active,
                         "prior_fx_route":old.conversion.route,"current_fx_route":new.conversion.route,
                         "fx_route_label_changed":old.conversion.route != new.conversion.route,
                         **{k:rational(v) for k,v in parts.items()}})
        if (totals["prior_nav_base_minor"] != a.nav_minor or totals["current_nav_base_minor"] != b.nav_minor
                or totals["total_change_base_minor"] != b.nav_minor-a.nav_minor
                or totals["reconciliation_residual_base_minor"] != 0):
            raise ArithmeticError("aggregate endpoint and residual checks failed")
        results = {k:rational(v) for k,v in totals.items()}
        checks = dict.fromkeys(checks,True)
    body = {
        "schema": SCHEMA,
        "scope": "private_unchanged_endpoint_basket_mark_fx_reconciliation_only",
        "status": "complete_endpoint_bridge" if not reasons else "withheld_incompatible_or_incomplete_endpoints",
        "withheld_reasons": reasons,
        "prior": {"source_format": prior.source_format, "adapter_receipt_sha256": hashlib.sha256(
            table_intake.receipt_bytes(before)).hexdigest(), "normalized": before.receipt["normalized"],
                  "input_pins": before.receipt["inputs"], "config": before.receipt["config"],
                  "native_receipt_sha256": before.receipt["native_receipt_sha256"],
                  "nav_complete": complete[0], "coverage": before.receipt["coverage"]},
        "current": {"source_format": current.source_format, "adapter_receipt_sha256": hashlib.sha256(
            table_intake.receipt_bytes(after)).hexdigest(), "normalized": after.receipt["normalized"],
                    "input_pins": after.receipt["inputs"], "config": after.receipt["config"],
                    "native_receipt_sha256": after.receipt["native_receipt_sha256"],
                    "nav_complete": complete[1], "coverage": after.receipt["coverage"]},
        "declarations": {"prior_valuation_at": pdoc["valuation_at"], "current_valuation_at": cdoc["valuation_at"],
                         "prior_base_currency": pdoc["base_currency"], "current_base_currency": cdoc["base_currency"],
                         "endpoint_comparison": "unchanged_underlying_units_lot_basis_cash_currency_and_policy_only",
                         "amount_units": "rational_declared_base_minor_units",
                         "intra_period_flows_verified": False},
        "attribution": results,
        "currency_attribution": rows,
        "checks": checks,
        "limitations": [
            "equal_endpoint_holdings_do_not_establish_no_intra_period_flows_or_trades",
            "endpoint_mark_fx_arithmetic_not_realized_pnl_return_or_investment_advice",
            "price_at_prior_fx_opening_cash_and_position_fx_then_price_fx_interaction",
            "no_inferred_corporate_actions_rebalancing_external_cash_flows_or_new_prices",
            "native_supplied_quote_routes_may_change_no_arbitrage_or_market_equivalence_claim",
            "incompatible_or_incomplete_endpoints_withhold_all_amounts_including_prior_and_current_nav",
            "private_aggregate_financial_information_source_rights_and_quote_clocks_not_authenticated",
        ],
    }
    body["body_sha256"] = hashlib.sha256(local.canonical_json(body)).hexdigest()
    return body


def receipt_bytes(prior: PinnedSnapshot, current: PinnedSnapshot) -> bytes:
    return local.canonical_json(bridge(prior,current))+b"\n"


def verify_receipt(receipt: bytes, prior: PinnedSnapshot, current: PinnedSnapshot, *,
                   expected_receipt_sha256: str) -> dict:
    table_intake._pin(receipt, expected_receipt_sha256, 65536)
    if receipt != receipt_bytes(prior,current):
        raise ValueError("receipt recomputation mismatch")
    return {"verified": True, "receipt_sha256": expected_receipt_sha256,
            "scope": "byte_identity_and_exact_endpoint_bridge_recomputation"}
