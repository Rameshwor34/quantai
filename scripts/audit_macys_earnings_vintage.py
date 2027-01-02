"""Bounded public issuer press-release facts, not SEC company-concept data."""
from __future__ import annotations

import json
import sys
from datetime import date
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research.issuer_earnings_vintage_review import (  # noqa: E402
    EarningsDisplay,
    available_label,
    catchup_timing_review,
    display_review,
    period_bridge,
    revision_comparison,
)


def snapshot(start,end,weeks,doc,vintage,*values):
    return EarningsDisplay("MACYS-INC",date.fromisoformat(start),date.fromisoformat(end),
                           weeks,date.fromisoformat(doc),vintage,*values)


def audit():
    # Isolated displayed issuer facts (USD millions, diluted EPS USD/share).
    o="original_display"
    r="later_revised_comparative"
    a=snapshot("2023-07-30","2023-10-28",13,"2023-11-16",o,4860,5038,2902,1958,86,46,-3,43,"0.15")
    b=snapshot("2023-07-30","2023-10-28",13,"2024-12-11",r,4860,5038,2905,1955,83,43,-2,41,"0.15")
    c=snapshot("2023-01-29","2023-10-28",39,"2023-11-16",o,14972,15491,9067,5905,453,226,-51,175,"0.63")
    d=snapshot("2023-01-29","2023-10-28",39,"2024-12-11",r,14972,15491,9070,5902,450,223,-50,173,"0.62")
    e=snapshot("2023-10-29","2024-02-03",14,"2024-02-27",o,8120,8375,5076,3044,-72,-103,32,-71,"-0.26")
    f=snapshot("2023-10-29","2024-02-03",14,"2025-03-06",r,8120,8375,5153,2967,-149,-180,52,-128,"-0.47")
    g=snapshot("2023-01-29","2024-02-03",53,"2024-02-27",o,23092,23866,14143,8949,382,124,-19,105,"0.38")
    h=snapshot("2023-01-29","2024-02-03",53,"2025-03-06",r,23092,23866,14224,8868,301,43,2,45,"0.16")
    i=snapshot("2024-08-04","2024-11-02",13,"2024-12-11","current_with_catchup",
               4742,4903,2864,1878,64,35,-7,28,"0.10")
    pairs=[revision_comparison(x,y) for x,y in ((a,b),(c,d),(e,f),(g,h))]
    bridges=[period_bridge(c,e,g),period_bridge(d,f,h)]
    reviews=[display_review(x) for x in (a,b,c,d,e,f,g,h,i)]
    checks=0
    for old,new,result in zip((a,c,e,g),(b,d,f,h),pairs,strict=True):
        delta=result["signed_amount_differences_USD_million"]
        for field,value in delta.items():
            assert Decimal(value)==Decimal(getattr(new,field))-Decimal(getattr(old,field))
            checks+=1
        # Independent high precision decimal comparison at 12-decimal bp precision.
        with localcontext() as ctx:
            ctx.prec=50
            expected=(Decimal(new.gross_margin)/new.net_sales-Decimal(old.gross_margin)/old.net_sales)*10000
            fraction=Fraction(result["gross_margin_rate_difference_bp"])
            got=Decimal(fraction.numerator)/fraction.denominator
            assert abs(expected-got)<Decimal("1e-43")
            checks+=1
    return {"scope":"issuer_documentary_display_comparison_not_SEC_tagged_admission",
            "documentary_pairs":pairs,"period_bridges":bridges,"display_checks":reviews,
            "independent_decimal_checks":checks,
            "catchup_review":catchup_timing_review(i,13,9),
            "same_day_label":available_label(b,b.document_day),
            "actual_as_issued_tagged_feature":None}


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,indent=2))
