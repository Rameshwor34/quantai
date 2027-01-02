"""Retrospective issuer distribution/tax media bridge, no tax or trading advice."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from fractions import Fraction

PRIMARY = ("gross_reported", "ordinary", "capital_gain", "nondividend")
SUBSETS = {"qualified": "ordinary", "section199a": "ordinary",
           "section1250": "capital_gain", "section897": "capital_gain"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def amount(value: str) -> Fraction:
    require(type(value) is str and bool(re.fullmatch(r"(?:0|[1-9][0-9]{0,8})(?:\.[0-9]{1,8})?", value)),
            "explicit exact nonnegative USD/share decimal")
    return Fraction(value)


@dataclass(frozen=True)
class TaxAllocation:
    security_id: str
    year: int
    document_day: date
    gross_reported: str
    ordinary: str
    capital_gain: str
    nondividend: str
    qualified: str | None = None
    section199a: str | None = None
    section1250: str | None = None
    section897: str | None = None

    def __post_init__(self):
        require(type(self.security_id) is str and bool(re.fullmatch(r"[A-Z0-9_-]{1,32}", self.security_id)),
                "explicit stable security identity")
        require(type(self.year) is int and 1900 <= self.year <= 2100 and type(self.document_day) is date
                and self.document_day > date(self.year,12,31), "final annual document must follow reporting year")
        raw = {k: amount(getattr(self, k)) for k in PRIMARY}
        require(raw["ordinary"]+raw["capital_gain"]+raw["nondividend"] == raw["gross_reported"],
                "three top-level classifications do not exactly reconcile")
        for sub, parent in SUBSETS.items():
            value = getattr(self, sub)
            if value is not None:
                require(amount(value) <= raw[parent], "subset exceeds parent classification")

    def primary(self):
        return {k: amount(getattr(self,k)) for k in PRIMARY}


def compare_tax_allocations(a: TaxAllocation, b: TaxAllocation) -> dict:
    require((a.security_id, a.year)==(b.security_id, b.year),
            "same security and reporting year required; no merger or share-class splice")
    compared, disagreements, unpaired = {}, {}, []
    for field in (*PRIMARY, *SUBSETS):
        x, y = getattr(a, field), getattr(b, field)
        if x is None or y is None:
            unpaired.append(field)
        else:
            left, right = amount(x), amount(y)
            compared[field] = str(right-left)
            if right != left:
                disagreements[field] = {"first":x, "second":y, "second_minus_first":str(right-left)}
    return {"security_id":a.security_id,"year":a.year,
            "first_document_day":a.document_day.isoformat(),"second_document_day":b.document_day.isoformat(),
            "matched_fields":sum(v=="0" for v in compared.values()),"compared_fields":len(compared),
            "signed_differences":compared,"disagreements":disagreements,"unpaired_fields":unpaired,
            "authoritative_record_selection":None,"actual_historical_receipt":None}


def documented_classification_at(a: TaxAllocation, label: date) -> dict:
    require(type(label) is date, "explicit calendar evaluation label")
    if label < a.document_day:
        status = "document_dated_later_than_evaluation"
    elif label == a.document_day:
        status = "same_day_publication_order_unknown"
    else:
        status = "retrospective_document_precedes_label_not_actual_receipt"
    return {"status":status, "document_day":a.document_day.isoformat(),
            "retrospective_primary_classification":{k:str(v) for k,v in a.primary().items()}
            if label > a.document_day else None,
            "actual_historical_strategy_availability_verified":False,"actual_tax_liability":None}


def distribution_media_review(*, allocation: TaxAllocation, paid_cash_per_share: str,
                              distinct_reported_noncash_value_per_share: str | None,
                              opening_payable_per_share: str | None, closing_payable_per_share: str | None,
                              hypothetical_fixed_units: int) -> dict:
    """Keep annual issuer cash, a noncash tax measure and next-year payable apart."""
    require(type(hypothetical_fixed_units) is int and 0 < hypothetical_fixed_units <= 1000000,
            "explicit hypothetical units")
    cash = amount(paid_cash_per_share)
    gross = allocation.primary()["gross_reported"]
    noncash = None if distinct_reported_noncash_value_per_share is None else amount(
        distinct_reported_noncash_value_per_share)
    opening = None if opening_payable_per_share is None else amount(opening_payable_per_share)
    closing = None if closing_payable_per_share is None else amount(closing_payable_per_share)
    residual = gross-cash
    reconciliation = None if noncash is None else gross-cash-noncash
    # If the cash-vs-noncash bridge is incomplete or disagreeing, no full
    # media classification is admitted. The issuer labels remain visible.
    consistent = reconciliation == 0 if reconciliation is not None else None
    # Payment-based amount is never increased by a future payable.
    accrual = None if opening is None or closing is None else cash+closing-opening
    return {"security_id":allocation.security_id,"year":allocation.year,
            "issuer_paid_cash_per_share":str(cash),"issuer_tax_reported_total_per_share":str(gross),
            "tax_total_minus_cash_per_share":str(residual),
            "distinct_reported_noncash_value_per_share":str(noncash) if noncash is not None else None,
            "media_reconciliation_difference":str(reconciliation) if reconciliation is not None else None,
            "complete_media_partition_matches":consistent,
            "known_opening_payable_per_share":str(opening) if opening is not None else None,
            "known_closing_payable_per_share_not_paid_this_year":str(closing) if closing is not None else None,
            "hypothetical_cash_plus_change_in_payable_not_actual_declarations":str(accrual) if accrual is not None else None,
            "hypothetical_fixed_units":hypothetical_fixed_units,
            "hypothetical_paid_cash":str(cash*hypothetical_fixed_units),
            "hypothetical_reported_tax_measure_not_cash":str(gross*hypothetical_fixed_units),
            "actual_cash_receipt":None,"actual_account_tax_basis":None,"actual_total_return":None,
            "cash_only_tax_split":None}


def compare_noncash_quote_measure(*, ratio: Fraction, issuer_reference_per_child: str,
                                 reported_measure_per_parent: str) -> dict:
    require(type(ratio) is Fraction and 0 < ratio <= 100, "exact positive conditional stock ratio")
    ref, reported = amount(issuer_reference_per_child),amount(reported_measure_per_parent)
    require(ref>0, "positive documentary child reference")
    implied=ratio*ref
    return {"conditional_ratio_times_child_reference":str(implied),
            "issuer_reported_tax_measure_per_parent":str(reported),
            "reported_minus_conditional_reference":str(reported-implied),
            "actual_market_return":None,"actual_fractional_cash":None,"authoritative_reconciliation":None}
