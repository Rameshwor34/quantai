"""Verify local official 2024 TIPS auction and historical CPI source records."""
from __future__ import annotations

import argparse
import calendar
import json
import re
import subprocess
import sys
from datetime import date, datetime
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from audit_treasury_coupon_auctions import _pin, require  # noqa: E402

from quantai.research.treasury_coupon import round_cash  # noqa: E402
from quantai.research.treasury_tips import index_round, reference_cpi, tips_auction_invoice  # noqa: E402

API_SHA = "b95773c039a320275d76c3ca622ba92ce7609656e93ecea617ed5f4b35e76162"
BLS_SHA = "9e26dcae57a31c89b1e9239a9ff94a29ab7418b6fbe28739b70934a481aa347a"
PINS = {
    "R_20240118_3.pdf": (57462, "1fa12e3bc00cc860b7a6510c0400506c6bb6c92e4ec1834e0252fad590a0e3a0"),
    "R_20240222_3.pdf": (57491, "dc8710f00fb398fef5bb239b3238647e0a90d80d6561598b0d7ebcf83cb46ade"),
    "R_20240321_3.pdf": (57476, "3f23d29fc5eba97aa559af19cf635fa3d25605528c68e35f98ee6291c1b33458"),
    "R_20240418_3.pdf": (57485, "d052250266253cfa5675c24ef77f2f591f8de996cac26355653a34500b2662ff"),
    "R_20240523_3.pdf": (57494, "063a8f37b0c3c0ae54bbddbd683755a71bfe65fa9aee18547d01248d12cdf290"),
    "R_20240620_3.pdf": (57478, "8b5c0c19bb3ec472afc6e70de83659fd4af5c8d899c1dcc0f3d96284fe407672"),
    "R_20240718_3.pdf": (57487, "56e2ac09c45354f6f266778449b4771ec318e10ed0320960c6295ea768cdb5d3"),
    "R_20240822_3.pdf": (57498, "060c35f20094a7a6be36aad4067e8e1df48dcf44302691f0153ade6fba583330"),
}
MONTHS = {date(2023, m, 1) for m in (10, 11, 12)} | {date(2024, m, 1) for m in range(1, 7)}


def bls_months(raw):
    data = json.loads(raw)
    require(data["status"] == "REQUEST_SUCCEEDED" and not data["message"], "BLS source request failed")
    series = data["Results"]["series"]
    require(len(series) == 1 and series[0]["seriesID"] == "CUUR0000SA0", "wrong BLS index")
    months = {}
    for row in series[0]["data"]:
        require(re.fullmatch(r"M(?:0[1-9]|1[0-2])", row["period"]) is not None, "not monthly CPI")
        d = date(int(row["year"]), int(row["period"][1:]), 1)
        if d in MONTHS:
            require(d not in months and row["footnotes"] == [{}], "duplicate or flagged CPI month")
            months[d] = F(row["value"])
    require(set(months) == MONTHS, "missing exact historical CPI months")
    return months


def pdf_check(raw, row):
    txt = subprocess.check_output(["pdftotext", "-layout", "-", "-"], input=raw, timeout=10).decode()

    def field(label):
        matches = re.findall(r"^\s*" + re.escape(label) + r"\s{2,}(.+?)\s*$", txt, re.M)
        require(len(matches) == 1, "unexpected PDF field multiplicity: " + label)
        return matches[0]

    def day(value):
        return datetime.strptime(value, "%B %d, %Y").date().isoformat()

    release = re.search(r"^\s*([A-Z][a-z]+ \d{1,2}, \d{4})\s{2,}", txt, re.M)
    ratio = re.findall(r"Adjusted by an index ratio of ([0-9]+\.[0-9]+)\.", txt)
    require(release is not None and len(ratio) == 1, "PDF clock or index ratio missing")
    coupon = sum(map(F, field("Interest Rate").rstrip("%").split("-")), F(0))
    checks = (
        field("CUSIP Number") == row["cusip"],
        field("Term and Type of Security") == row["security_term"] + " TIPS",
        day(release[1]) == row["auction_date"],
        day(field("Issue Date")) == row["issue_date"],
        day(field("Maturity Date")) == row["maturity_date"],
        day(field("Dated Date")) == row["dated_date"],
        day(field("Original Issue Date")) == (row["issue_date"] if row["original_issue_date"] == "null"
                                             else row["original_issue_date"]),
        coupon == F(row["int_rate"]),
        F(field("High Yield 1").rstrip("%")) == F(row["high_yield"]),
        F(field("Adjusted Price 2")) == F(row["adj_price"]) == F(row["price_per100"]),
        F(field("Unadjusted Price")) == F(row["unadj_price"]),
        F(field("Adjusted Accrued Interest per $1,000 2").removeprefix("$")) == F(row["adj_accrued_int_per1000"]),
        F(field("Unadjusted Accrued Interest per $1,000").removeprefix("$")) == F(row["unadj_accrued_int_per1000"]),
        F(ratio[0]) == F(row["index_ratio_on_issue_date"]),
    )
    require(all(checks), "API/PDF factual disagreement")
    return len(checks)


def decimal_oracle(base, accrual, issue, first, row, months, n):
    """Independent Decimal interpolation and direct PV sum, not Fraction annuity."""
    D = Decimal
    with localcontext() as ctx:
        ctx.prec = 65

        def q(x, decimals, mode=ROUND_HALF_UP):
            return x.quantize(D(10) ** -decimals, rounding=mode)

        def ref(day):
            period = day.year * 12 + day.month - 1
            y, m = divmod(period - 3, 12)
            z, k = divmod(period - 2, 12)
            a, b = [D(months[d].numerator) / D(months[d].denominator)
                    for d in (date(y, m + 1, 1), date(z, k + 1, 1))]
            raw = a + (b - a) * D(day.day - 1) / calendar.monthrange(day.year, day.month)[1]
            return q(q(raw, 6, ROUND_DOWN), 5)

        base_ref, settlement_ref = ref(base), ref(issue)
        ratio = q(q(settlement_ref / base_ref, 6, ROUND_DOWN), 5)
        c = D(row["int_rate"]) / 2
        y = D(row["high_yield"]) / 200
        span, elapsed = (first - accrual).days, (issue - accrual).days
        ai = q(c * elapsed / span * 10, 5)
        pv = sum((c + (100 if k == n - 1 else 0)) /
                 ((1 + y * D(span - elapsed) / span) * (1 + y)**k) for k in range(n))
        clean = q(pv - ai / 10, 6)
        return tuple(map(F, (base_ref, settlement_ref, ratio, clean, ai, q(clean * ratio, 6), q(ai * ratio, 5))))


def calc(row, origin, months):
    require(row["security_type"] in ("Note", "Bond") and row["first_int_period"] == "Normal"
            and row["int_payment_frequency"] == "Semi-Annual"
            and row["inflation_index_security"] == "Yes" and row["floating_rate"] == row["callable"] == "No"
            and row["accrued_int_per1000"] == "null", "unsupported TIPS source convention")
    require(row["reopening"] in ("Yes", "No"), "unknown reopening")
    require(all(row[k] == origin[k] for k in ("cusip", "security_type", "int_rate", "maturity_date")),
            "original contract evidence mismatch")
    if row["reopening"] == "Yes":
        require(row["original_issue_date"] == origin["issue_date"], "reopening original issue mismatch")
    else:
        require(row is origin, "duplicate original issue")
    base = date.fromisoformat(origin["dated_date"])
    accrual, auction, issue, maturity, first = [date.fromisoformat(row[k]) for k in
        ("dated_date", "auction_date", "issue_date", "maturity_date", "first_int_payment_date")]
    invoice = tips_auction_invoice(base_dated=base, accrual_dated=accrual, auction=auction, settlement=issue,
        maturity=maturity, first_payment=first, original_issue=date.fromisoformat(origin["issue_date"]),
        reopening=row["reopening"] == "Yes", coupon_percent=F(row["int_rate"]),
        real_yield_percent=F(row["high_yield"]), monthly_cpi=months)
    keys = ("base_reference_cpi", "settlement_reference_cpi", "index_ratio", "real_clean_per100",
            "real_accrued_per1000", "adjusted_clean_per100", "adjusted_accrued_per1000")
    fields = ("ref_cpi_on_dated_date", "ref_cpi_on_issue_date", "index_ratio_on_issue_date",
              "unadj_price", "unadj_accrued_int_per1000", "adj_price", "adj_accrued_int_per1000")
    observed = tuple(F(row[k]) for k in fields)
    computed = tuple(invoice[k] for k in keys)
    require(computed == observed, "calculated TIPS invoice/index differs from published")
    n = len(invoice["real_invoice"]["flows"])
    require(decimal_oracle(base, accrual, issue, first, row, months, n) == computed,
            "independent Decimal oracle differs")
    # Controlled incorrect-anchor counterfactual, holding real price constant.
    wrong_ratio = index_round(invoice["settlement_reference_cpi"] / reference_cpi(accrual, months))
    wrong_adjusted = round_cash(invoice["real_clean_per100"] * wrong_ratio, 6)
    floor_adjusted = round_cash(invoice["real_clean_per100"] * max(F(1), invoice["index_ratio"]), 6)
    return {"type": row["security_type"], "reopening": row["reopening"] == "Yes",
            "current_coupon_period_index": invoice["current_coupon_period_index"],
            "cashflow_count": n, "index_ratio_below_one": invoice["index_ratio"] < 1,
            "adjusted_minus_real_clean_per100": float(invoice["adjusted_clean_per100"] - invoice["real_clean_per100"]),
            "wrong_moving_base_price_error_per100": float(wrong_adjusted - invoice["adjusted_clean_per100"]),
            "wrong_settlement_floor_error_per100": float(floor_adjusted - invoice["adjusted_clean_per100"]),
            "seven_invoice_and_index_checks_match": True}


def review(source):
    months = bls_months(_pin(source / "bls.json", 2239, BLS_SHA))
    data = json.loads(_pin(source / "api.json", 9248, API_SHA))
    require(data["meta"]["total-count"] == data["meta"]["count"] == len(data["data"]) == len(PINS)
            and data["meta"]["total-pages"] == 1 and data["links"]["next"] is None, "incomplete capture")
    seen, origins, results, facts = set(), {}, [], 0
    for row in data["data"]:
        name, cusip = row["pdf_filenm_comp_results"], row["cusip"]
        require(name in PINS and name not in seen, "unexpected or duplicate PDF")
        seen.add(name)
        facts += pdf_check(_pin(source / name, *PINS[name]), row)
        if row["reopening"] == "No":
            require(cusip not in origins, "duplicate original")
            origins[cusip] = row
        require(cusip in origins, "missing original")
        results.append(calc(row, origins[cusip], months))
    require(len(origins) == 4, "expected four original securities")
    return {"status": "verified", "source_records": len(results), "pdf_facts_checked": facts,
            "cpi_months": len(months), "independent_index_invoice_checks": 7 * len(results),
            "as_issued_bls_vintages_certified": False, "historical_receipt_utc": None,
            "actual_real_holding_return": None, "implied_inflation_expectation": None, "results": results}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-dir", type=Path, required=True)
    args = p.parse_args()
    try:
        print(json.dumps(review(args.source_dir), sort_keys=True, separators=(",", ":"), allow_nan=False))
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        print(json.dumps({"status": "blocked", "reason": str(exc)}))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
