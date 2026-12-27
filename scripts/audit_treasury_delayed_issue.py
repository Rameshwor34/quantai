"""Reconcile local official delayed-original and reopening Treasury auction cohorts."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import date
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from audit_treasury_coupon_auctions import _pin, calc, pdf_check, require  # noqa: E402

from quantai.research.treasury_coupon import round_cash, validate_auction_dates  # noqa: E402

API_SHA = "9043cbccfb982008db460a361a9e80821e12867a154c3c2c24a31e50b566aba2"
PINS = {
    "R_20250211_2.pdf": (57189, "0582a36dd1f8d214378e2665965bab395ce8384bc2298b083dd39fa00b74db86"),
    "R_20250212_2.pdf": (57187, "588e0104a8d44c40f97808c719d87b46330a114bcd0e65316b9d267206e87bc0"),
    "R_20250213_3.pdf": (57177, "e982a75e0b1f48cfa38b1da72dcd1d327f89653f15c822949d2316486ffeeab9"),
    "R_20250219_2.pdf": (57175, "aa763968e988484aac2cc966d9ed3e52f68169443b3bfb0a57e43658254af086"),
    "R_20250311_2.pdf": (57196, "d179387c2a17f82d902378dc5b81adc4bcef3c6d682f1ec4a73b002f2ef93f02"),
    "R_20250312_2.pdf": (57211, "fb327e72a39884532d932eb6aacef311687434b0267ae058858e4ec984a64ba1"),
    "R_20250313_3.pdf": (57192, "5f3974afb7a17e677abae50e32e9bcf45c9b6b733a17781ef8f4b5273e6387b3"),
    "R_20250318_3.pdf": (57197, "1a3d80f48818bd73a73e731ba1918019e84b39a6e14dd92e7ea8e0e52b7d7d40"),
    "R_20250409_2.pdf": (57217, "f671815f047523b23fe0446bfcd50f8356f51f3363da1859025dc21da60248c5"),
    "R_20250410_3.pdf": (57206, "5d1f3c702ba814ef812a86970f7141e353fd5480a23f232e8899a5aa4363c13e"),
    "R_20250416_2.pdf": (57210, "d7e05f7f149e17027e6425525b8cf7307618826efa056e44a788d241a1b49c46"),
}


def cohort_check(rows):
    """Original row must be present before reopening rows; all terms invariant."""
    require(len(rows) in (1, 3) and rows[0]["reopening"] == "No"
            and all(r["reopening"] == "Yes" for r in rows[1:]), "invalid cohort composition")
    origin = rows[0]["issue_date"]
    require(len({(r["cusip"], r["dated_date"], r["maturity_date"], r["int_rate"],
                 r["first_int_payment_date"], r["security_type"]) for r in rows}) == 1,
            "cohort contract terms differ")
    require(all(r["original_issue_date"] == origin for r in rows[1:]), "original issue evidence disagrees")


def compare_origins(row, verified):
    dated, auction, settlement = (date.fromisoformat(row[k]) for k in
                                   ("dated_date", "auction_date", "issue_date"))
    timing = validate_auction_dates(dated=dated, auction=auction, settlement=settlement,
                                    original_issue=(None if row["original_issue_date"] == "null" else
                                                    date.fromisoformat(row["original_issue_date"])),
                                    reopening=row["reopening"] == "Yes")
    initial = timing["preissue_accrued_days"]
    after = timing["postissue_elapsed_days"]
    require(initial > 0 and initial + after == verified["elapsed_days"], "not the delayed-original cohort")
    daily = F(row["int_rate"]) * 5 / verified["period_days"]  # face 1,000
    actual = round_cash(daily * (initial + after), 5)
    wrong = round_cash(daily * after, 5)
    require(actual == F(row["accrued_int_per1000"]) and actual > wrong,
            "omitted original accrual not independently reproduced")
    return {"type": row["security_type"], "reopening": verified["reopening"],
            "auction_to_dated_days": (dated - auction).days,
            "dated_to_original_issue_days": initial, "original_issue_to_settlement_days": after,
            "full_period_days": verified["period_days"], "remaining_coupon_count": verified["cashflow_count"],
            "omitted_accrual_per1000_if_using_original_issue_anchor": str(actual - wrong),
            "clean_price_match": verified["clean_price_match"], "accrued_match": verified["accrued_match"],
            "invoice_uses_stated_accrual_anchor": True,
            "unrounded_accrual_changes_clean_display": verified["unrounded_accrual_changes_clean_display"]}


def review(source):
    data = json.loads(_pin(source / "api.json", 8231, API_SHA))
    require(data["meta"]["total-count"] == data["meta"]["count"] == len(data["data"]) == len(PINS)
            and data["meta"]["total-pages"] == 1 and data["links"]["next"] is None, "incomplete capture")
    seen = set()
    groups = {}
    results = []
    facts = 0
    for row in data["data"]:
        name = row["pdf_filenm_comp_results"]
        require(name in PINS and name not in seen, "unexpected or duplicate source PDF")
        seen.add(name)
        facts += pdf_check(_pin(source / name, *PINS[name]), row)
        results.append(compare_origins(row, calc(row)))
        groups.setdefault(row["cusip"], []).append(row)
    require(sorted(map(len, groups.values())) == [1, 1, 3, 3, 3], "unexpected five-security cohort")
    for rows in groups.values():
        cohort_check(rows)
    return {"status": "verified", "records": len(results), "cohorts": len(groups),
            "official_pdf_facts_checked": facts, "clean_accrued_checks": 2 * len(results),
            "nonzero_original_accrual_originals": sum(not r["reopening"] for r in results),
            "reopenings_with_distinct_original_issue_date": sum(r["reopening"] for r in results),
            "wrong_original_issue_anchor_would_understate_count": len(results),
            "historical_receipt_utc": None, "actual_holding_return": None, "results": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(review(args.source_dir), sort_keys=True, separators=(",", ":"), allow_nan=False))
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as e:
        print(json.dumps({"status": "blocked", "reason": str(e)}))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
