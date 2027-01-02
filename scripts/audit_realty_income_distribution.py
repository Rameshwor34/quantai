"""Isolated public issuer facts, not raw source tables or actual account records."""
from __future__ import annotations

import json
import sys
from datetime import date
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research.reit_reported_distribution_review import (  # noqa: E402
    TaxAllocation,
    compare_noncash_quote_measure,
    compare_tax_allocations,
    distribution_media_review,
    documented_classification_at,
)

REALTY_COMMON="CUSIP-756109104"


def review():
    # Isolated factual annual totals. Primary 2021 release vs same dated
    # final tax allocation table differ at displayed precision; retain both.
    a21=TaxAllocation(REALTY_COMMON,2021,date(2022,1,28),"4.8927123","1.5146899","0.0854609","3.2925615",
                      section1250="0.0649153",section897="0.0854609")
    b21=TaxAllocation(REALTY_COMMON,2021,date(2022,1,28),"4.8927123","1.5146900","0.0854609","3.2925614",
                      qualified="0",section199a="1.5146900",section1250="0.0649155",section897="0.0854609")
    a22=TaxAllocation(REALTY_COMMON,2022,date(2023,1,27),"2.9670000","2.7867654","0.1802346","0",
                      section1250="0.0784152",section897="0.1802346")
    a23=TaxAllocation(REALTY_COMMON,2023,date(2024,1,21),"3.0510000","2.8434500","0","0.2075500",
                      qualified="0",section199a="2.8434500")
    a24=TaxAllocation(REALTY_COMMON,2024,date(2025,1,28),"3.1255000","2.1759803","0","0.9495197",
                      qualified="0",section199a="2.1759803")
    a25=TaxAllocation(REALTY_COMMON,2025,date(2026,1,23),"3.2170000","2.1351154","0","1.0818846",
                      qualified="0",section199a="2.1351154")
    # Fourth 2021 annual report corroborates the special distribution as
    # noncash but gives a conflicting record date and separate VWAP reference.
    media=[]
    for a,c,n,o,cl in ((a21,"2.8330","2.0597123",None,None),
                       (a22,"2.9670",None,None,"0.2485"),
                       (a23,"3.0510",None,"0.2485","0.2565"),
                       (a24,"3.1255",None,"0.2565","0.2640"),
                       (a25,"3.2170",None,"0.2640","0.2700")):
        x=distribution_media_review(allocation=a,paid_cash_per_share=c,distinct_reported_noncash_value_per_share=n,
                                    opening_payable_per_share=o,closing_payable_per_share=cl,hypothetical_fixed_units=100)
        assert Decimal(a.gross_reported)==Decimal(c)+(Decimal(n) if n is not None else 0)
        if o is not None:
            assert Fraction(x["hypothetical_cash_plus_change_in_payable_not_actual_declarations"])==Fraction(
                Decimal(c)+Decimal(cl)-Decimal(o))
        media.append(x)
    discrepancy=compare_tax_allocations(a21,b21)
    assert set(discrepancy["disagreements"])=={"ordinary","nondividend","section1250"}
    vwap=compare_noncash_quote_measure(ratio=Fraction(1,10),issuer_reference_per_child="20.6272",
                                      reported_measure_per_parent="2.0597123")
    assert Fraction(vwap["reported_minus_conditional_reference"])==Fraction(
        Decimal("2.0597123")-Decimal("20.6272")/10)
    # Independently republished annual financial report statements. 2025
    # annual report omits capital gain as a separate displayed line; don't
    # count its inferred zero as an independently displayed value.
    annual_reference=(("4.8927123","1.5146899","0.0854609","3.2925615"),
                      ("2.9670","2.7867654","0.1802346","0"),("3.0510","2.8434500","0","0.2075500"),
                      ("3.1255","2.1759803","0","0.9495197"),("3.2170","2.1351154",None,"1.0818846"))
    matches=0
    for a,row in zip((a21,a22,a23,a24,a25),annual_reference,strict=True):
        for v,other in zip(a.primary().values(),row,strict=True):
            if other is not None:
                assert v==Fraction(other)
                matches+=1
    # 2024 issuer release covers three distinct securities; annual amounts
    # are never combined or transferred to the successor on a unit-for-unit basis.
    spirit=TaxAllocation("CUSIP-84860W300",2024,date(2025,1,28),"0.6696000","0","0","0.6696000")
    preferred=TaxAllocation("CUSIP-756109880",2024,date(2025,1,28),"1.1250000","1.1250000","0","0")
    return {"scope":"retrospective issuer documentary facts plus hypothetical fixed-unit arithmetic",
            "primary_annual_republication_matches":matches,"annual_media":media,
            "same_day_2021_source_disagreements":discrepancy,
            "orion_reference_measure_disagreement":vwap,
            "documented_orion_parent_record_label_contemporary":"2021-11-02",
            "later_2023_annual_report_record_label":"2021-11-12",
            "distribution_effective_label":"2021-11-12","child_first_regular_label":"2021-11-15",
            "parent_tax_table_special_row_security_label":"756109105","parent_common_security_id":"756109104",
            "historical_entitlement_selection":None,
            "subset_2022_section1250_and_897_not_additional_cash":{"section1250":a22.section1250,
                    "section897":a22.section897,"total_capital_gain":a22.capital_gain},
            "documentary_2024_classification_at_year_end":documented_classification_at(a24,date(2024,12,31)),
            "documentary_2024_classification_same_document_day":documented_classification_at(a24,a24.document_day),
            "documentary_2024_classification_later_label":documented_classification_at(a24,date(2025,1,29)),
            "annual_report_2025_separate_capital_gain_line":None,
            "other_security_annual_classifications":[{"security_id":a.security_id,"primary":{k:str(v) for k,v in a.primary().items()}}
                                                     for a in (spirit,preferred)],
            "actual_account_cash":None,"actual_tax_basis":None,"actual_total_return":None}


if __name__=="__main__":
    print(json.dumps(review(),sort_keys=True,separators=(",", ":"),allow_nan=False))
