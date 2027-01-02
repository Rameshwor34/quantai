"""Bounded 2025 annual CFR §23.156 haircut arithmetic, not a compliance engine.

Eligibility, custody, market values and contractual designations are caller
stipulations in a generated single-pool scenario. No actual applicable law,
account access, margin call or real funds movement is established.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from quantai.multicurrency.model import code, symbol

SNAPSHOT = "17-CFR-23.156-2025-04-01"
BANDS = {"lt_1": (50, 100), "one_to_five": (200, 400), "gt_5": (400, 800)}
KINDS = {"cash", "government_debt", "corporate_debt", "sp500_equity", "sp1500_non_sp500_equity", "gold"}
SECURITIES = {"government_debt", "corporate_debt", "sp500_equity", "sp1500_non_sp500_equity"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def tri(value):
    return value is None or type(value) is bool


@dataclass(frozen=True)
class Terms:
    margin_kind: str
    counterparty_type: str
    settlement_currency: str
    covered_rule_applicability: bool | None
    termination_currency: str | None = None
    single_designation_attested: bool | None = None

    def __post_init__(self):
        require(self.margin_kind in ("initial", "variation"), "explicit margin kind")
        require(self.counterparty_type in ("swap_entity", "financial_end_user"),
                "explicit bounded counterparty kind")
        code(self.settlement_currency)
        require(tri(self.covered_rule_applicability) and tri(self.single_designation_attested),
                "explicit tri-state rule and agreement evidence")
        if self.termination_currency is not None:
            code(self.termination_currency)
        require(self.single_designation_attested is not True or self.termination_currency is not None,
                "attested single designation requires exact currency")


@dataclass(frozen=True)
class Collateral:
    id: str
    kind: str
    denomination: str
    settlement_value_minor: int
    eligibility_attested: bool | None
    issuer_prohibition_clear: bool | None = None
    immediately_available_cash: bool | None = None
    major_currency_attested: bool | None = None
    maturity_band: str | None = None

    def __post_init__(self):
        symbol(self.id)
        require(self.kind in KINDS, "explicit reviewed asset class; no unreviewed funds")
        code(self.denomination)
        require(type(self.settlement_value_minor) is int and 0 <= self.settlement_value_minor <= 10**15,
                "bounded explicit already-translated fictional market value")
        require(all(map(tri, (self.eligibility_attested, self.issuer_prohibition_clear,
                             self.immediately_available_cash, self.major_currency_attested))),
                "explicit tri-state eligibility flags")
        if self.kind in ("government_debt", "corporate_debt"):
            require(self.maturity_band in BANDS, "declared residual maturity band required")
        else:
            require(self.maturity_band is None, "no maturity band for this asset class")
        if self.kind != "cash":
            require(self.immediately_available_cash is None and self.major_currency_attested is None,
                    "cash-specific evidence outside cash not permitted")
        if self.kind not in SECURITIES:
            require(self.issuer_prohibition_clear is None, "issuer security exclusion not applicable")


def base_haircut_bps(asset: Collateral) -> int:
    if asset.kind in ("government_debt", "corporate_debt"):
        return BANDS[asset.maturity_band][0 if asset.kind == "government_debt" else 1]
    return {"cash": 0, "sp500_equity": 1500, "sp1500_non_sp500_equity": 2500,
            "gold": 1500}[asset.kind]


def value_asset(terms: Terms, asset: Collateral) -> dict:
    base = {"asset_id": asset.id, "asset_kind": asset.kind,
            "settlement_value_minor": asset.settlement_value_minor,
            "recognized_value_minor_exact": None, "asset_haircut_bps": None,
            "fx_haircut_bps": None, "total_additive_haircut_bps": None,
            "actual_eligibility": None, "actual_margin_call": None}

    def withheld(reason):
        return base | {"status": "withheld_unknown_or_outside_rule", "reason": reason}

    def excluded(reason):
        return base | {"status": "conditionally_ineligible", "reason": reason,
                       "recognized_value_minor_exact": "0"}

    if terms.covered_rule_applicability is not True:
        return withheld("covered_rule_applicability_not_established")
    if terms.margin_kind == "variation" and terms.counterparty_type == "swap_entity" and asset.kind != "cash":
        return excluded("vm_swap_entity_cash_only")
    if asset.eligibility_attested is False or asset.issuer_prohibition_clear is False:
        return excluded("stipulated_ineligible_or_prohibited_issuer")
    if asset.eligibility_attested is None or (asset.kind in SECURITIES and asset.issuer_prohibition_clear is None):
        return withheld("missing_eligibility_or_issuer_evidence")
    same_currency = asset.denomination == terms.settlement_currency
    if asset.kind == "cash":
        if asset.immediately_available_cash is False:
            return excluded("cash_not_immediately_available")
        if asset.immediately_available_cash is None:
            return withheld("cash_availability_unknown")
        if not same_currency and asset.denomination != "USD":
            if asset.major_currency_attested is None:
                return withheld("cash_currency_eligibility_unknown")
            if not asset.major_currency_attested:
                return excluded("cash_currency_outside_declared_eligible_scope")
    cross = 0
    if not same_currency:
        # VM immediately available US/other attested major currency cash
        # has the explicit currency haircut exception. Not an IM exemption.
        if terms.margin_kind == "variation" and asset.kind == "cash":
            cross = 0
        elif terms.margin_kind == "initial" and terms.single_designation_attested is True:
            # This bounded review relies on the final-rule explanation of
            # the noncash termination-currency exception; do not decide a
            # distinct cross-currency IM cash agreement here.
            if asset.kind == "cash" and asset.denomination == terms.termination_currency:
                return withheld("cross_currency_im_cash_termination_exception_outside_review")
            cross = 0 if asset.denomination == terms.termination_currency else 800
        elif terms.margin_kind == "initial" and terms.single_designation_attested is None:
            return withheld("termination_currency_agreement_unresolved")
        else:
            cross = 800
    base_bps = base_haircut_bps(asset)
    total = base_bps + cross
    # Exact, never round a fractional cent or multiply individual haircuts.
    recognized = Fraction(asset.settlement_value_minor * (10000-total), 10000)
    return base | {"status": "conditional_schedule_arithmetic", "reason": "stipulated_eligible",
                   "asset_haircut_bps": base_bps, "fx_haircut_bps": cross,
                   "total_additive_haircut_bps": total, "recognized_value_minor_exact": str(recognized)}


def pool_review(terms: Terms, assets: tuple[Collateral, ...], requirement_minor: int, *, scope_complete: bool) -> dict:
    require(type(assets) is tuple and 0 < len(assets) <= 100 and all(type(a) is Collateral for a in assets),
            "bounded single pool")
    require(len({a.id for a in assets}) == len(assets), "duplicate collateral identity")
    require(type(requirement_minor) is int and 0 <= requirement_minor <= 10**15,
            "bounded stipulated requirement")
    require(type(scope_complete) is bool, "explicit fictional pool coverage declaration")
    rows = [value_asset(terms, a) for a in assets]
    known_subtotal = sum((Fraction(r["recognized_value_minor_exact"]) for r in rows
                          if r["recognized_value_minor_exact"] is not None), Fraction(0))
    complete = scope_complete and all(r["recognized_value_minor_exact"] is not None for r in rows)
    return {"rule_snapshot": SNAPSHOT, "margin_kind": terms.margin_kind,
            "counterparty_type": terms.counterparty_type, "settlement_currency": terms.settlement_currency,
            "stipulated_requirement_minor": requirement_minor, "declared_scope_complete": scope_complete, "rows": rows,
            "known_conditional_recognized_subtotal_minor_exact": str(known_subtotal),
            "complete_recognized_value_minor_exact": str(known_subtotal) if complete else None,
            "conditional_recognized_shortfall_minor_exact": str(max(Fraction(0), requirement_minor-known_subtotal))
            if complete else None, "actual_margin_call": None, "actual_custody_or_agreement": None,
            "actual_fx_marks_or_funding": None, "cross_pool_netting": False,
            "scope": "fictional already-translated asset values; bounded dated schedule only"}
