"""Check local-only, pinned official Treasury auction records; no source upload."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.data.treasury_bill_auction_review import _pin  # noqa: E402
from quantai.research.fixed_income import FixedCouponBond  # noqa: E402
from quantai.research.treasury_coupon import (  # noqa: E402
    regular_auction_invoice,
    reinvest_to_maturity,
    validate_auction_dates,
)

API_SHA = "1c04a995e80a234a134474910b66674251c37b06b2423c6419fad4b1415ae4d8"
PINS = {
    "R_20240207_2.pdf": (57183, "ff177977206f0955b1434e07bac00f43e9c5f63756affcb2037d739cacac5932"),
    "R_20240208_3.pdf": (57173, "1cd965c0b21a5177be2ccd5a718f300b14edfcde5661dde8d9887c5efb772d23"),
    "R_20240312_2.pdf": (57156, "6553f1cecb062977034b2ec36045dd24fc34e8f71ef8e57bf510b6db91d7dbcb"),
    "R_20240313_2.pdf": (57169, "5012ba6fb5dde8b1a74d1cbab10ae5634e99c82874c6d7908064f010540574cc"),
    "R_20240410_2.pdf": (57185, "a85b7561834036f5c7b2d26c64b6851c609c32e306ac6d3051ae49e447d5f6a6"),
    "R_20240411_3.pdf": (57193, "a110633c7339e8c9a6944ba949d04991b369f3537771ae5d18611ea13a3bcb08"),
}


def require(check, message):
    if not check:
        raise ValueError(message)


def pdf_check(raw: bytes, row: dict) -> int:
    txt = subprocess.check_output(["pdftotext", "-layout", "-", "-"], input=raw, timeout=10).decode()

    def field(label):
        matches = re.findall(r"^\s*" + re.escape(label) + r"\s{2,}(.+?)\s*$", txt, re.M)
        require(len(matches) == 1, "unexpected PDF field multiplicity: " + label)
        return matches[0]

    def day(value):
        return datetime.strptime(value, "%B %d, %Y").date().isoformat()

    release = re.search(r"^\s*([A-Z][a-z]+ \d{1,2}, \d{4})\s{2,}", txt, re.M)
    require(release is not None, "missing publication date")
    coupon = field("Interest Rate").rstrip("%").split("-")
    coupon_value = sum(map(F, coupon), F(0))
    accrued = field("Accrued Interest per $1,000")
    checks = [
        field("CUSIP Number") == row["cusip"],
        field("Term and Type of Security") == row["security_term"] + " " + row["security_type"],
        day(release[1]) == row["auction_date"],
        day(field("Issue Date")) == row["issue_date"],
        day(field("Maturity Date")) == row["maturity_date"],
        day(field("Dated Date")) == row["dated_date"],
        day(field("Original Issue Date")) == (row["issue_date"] if row["original_issue_date"] == "null"
                                             else row["original_issue_date"]),
        coupon_value == F(row["int_rate"]),
        F(field("High Yield 1").rstrip("%")) == F(row["high_yield"]),
        F(field("Price")) == F(row["price_per100"]),
        (accrued == "None" if row["accrued_int_per1000"] == "null"
         else F(accrued.removeprefix("$")) == F(row["accrued_int_per1000"])),
    ]
    require(all(checks), "API/PDF record disagreement")
    return len(checks)


def calc(row):
    require(row["security_type"] in ("Note", "Bond") and row["first_int_period"] == "Normal"
            and row["int_payment_frequency"] == "Semi-Annual"
            and all(row[k] == "No" for k in ("floating_rate", "inflation_index_security", "callable")),
            "not a regular fixed principal noncallable coupon bond")
    dated, issue, maturity, first, auction = [date.fromisoformat(row[key]) for key in
                                             ("dated_date", "issue_date", "maturity_date",
                                              "first_int_payment_date", "auction_date")]
    require(auction < issue < maturity, "auction date chronology")
    original = row["original_issue_date"]
    require(row["reopening"] in ("Yes", "No"), "unknown reopening state")
    timing = validate_auction_dates(dated=dated, auction=auction, settlement=issue,
                                    original_issue=None if original == "null" else date.fromisoformat(original),
                                    reopening=row["reopening"] == "Yes")
    invoice = regular_auction_invoice(dated=dated, settlement=issue, maturity=maturity,
                                      first_payment=first, coupon_percent=F(row["int_rate"]),
                                      yield_percent=F(row["high_yield"]))
    require(issue == dated or row["accrued_int_per1000"] != "null",
            "positive accrual period requires explicitly published accrued interest")
    require(invoice["elapsed_days"] == timing["preissue_accrued_days"] + timing["postissue_elapsed_days"],
            "accrual day partition disagreement")
    require((invoice["accrued_per1000"] == 0 if row["accrued_int_per1000"] == "null"
             else invoice["accrued_per1000"] == F(row["accrued_int_per1000"])),
            "declared accrued interest disagreement")
    require(invoice["clean_per100"] == F(row["price_per100"]), "clean-price disagreement")
    model = FixedCouponBond("USD", 100, float(F(row["int_rate"]) * 100), 2,
                            (dated, *(d for d, _, _ in invoice["flows"])))
    require(abs(model.accrued(issue) - float(invoice["accrued_exact_per100"])) < 1e-12,
            "regular ACT/ACT model accrual differs")
    # Independent Decimal direct cash-flow sum; no annuity recurrence.
    with localcontext() as context:
        context.prec = 60
        Dec = Decimal
        coupon = Dec(row["int_rate"]) / 2
        semi = Dec(row["high_yield"]) / 200
        elapsed = Dec((issue - dated).days)
        days = Dec((first - dated).days)
        accrued_exact = coupon * elapsed / days
        accrued = (accrued_exact * 10).quantize(Dec(".00001"), rounding=ROUND_HALF_UP) / 10
        pv = sum((coupon + (100 if index == len(model.flows()) - 1 else 0))
                 / ((1 + semi * (1 - elapsed / days)) * (1 + semi) ** index)
                 for index in range(len(model.flows())))
        clean = (pv - accrued).quantize(Dec(".000001"), rounding=ROUND_HALF_UP)
        unrounded_accrual_price = (pv - accrued_exact).quantize(Dec(".000001"), rounding=ROUND_HALF_UP)
        require(F(clean) == invoice["clean_per100"] and F(accrued) == invoice["accrued_invoice_per100"],
                "independent direct PV disagreement")
    cases = {}
    for rate in (0, 2, 4, 6):
        result = reinvest_to_maturity(invoice, nominal_annual_percent=F(rate))
        # Independent forward coupon account recurrence.
        cash = F(0)
        for _, c, _ in invoice["flows"]:
            cash = cash * (1 + F(rate, 200)) + c
        require(cash + 100 == result["terminal_per100"], "reinvestment recurrence disagreement")
        cases[str(rate)] = round(float(result["terminal_over_dirty_invoice"]), 8)
    return {"type": row["security_type"], "reopening": row["reopening"] == "Yes",
            "elapsed_days": invoice["elapsed_days"], "period_days": invoice["full_days"],
            "cashflow_count": len(invoice["flows"]), "clean_price_match": True,
            "accrued_match": True, "unrounded_accrual_changes_clean_display": F(unrounded_accrual_price) != F(clean),
            "invoice_minus_clean_per100": float(invoice["accrued_invoice_per100"]),
            "terminal_over_dirty_invoice_scenarios": cases}


def review(source: Path) -> dict:
    data = json.loads(_pin(source / "api.json", 5420, API_SHA))
    require(data["meta"]["total-count"] == data["meta"]["count"] == len(data["data"]) == len(PINS)
            and data["meta"]["total-pages"] == 1 and data["links"]["next"] is None, "incomplete source capture")
    seen = set()
    groups = {}
    out = []
    facts = 0
    for row in data["data"]:
        name = row["pdf_filenm_comp_results"]
        require(name in PINS and name not in seen, "unexpected PDF coverage")
        seen.add(name)
        facts += pdf_check(_pin(source / name, *PINS[name]), row)
        group = groups.setdefault(row["cusip"], [])
        group.append(row)
        out.append(calc(row))
    require(len(groups) == 2, "unexpected security cohort")
    for rows in groups.values():
        require(len(rows) == 3 and [r["reopening"] for r in rows] == ["No", "Yes", "Yes"]
                and len({(r["dated_date"], r["maturity_date"], r["int_rate"]) for r in rows}) == 1
                and all(r["original_issue_date"] == rows[0]["issue_date"] for r in rows[1:]),
                "inconsistent original/reopening cohort")
    return {"status": "verified", "scope": "six public dated auction invoices; not actual trades or return series",
            "source_records": len(out), "pdf_facts_checked": facts, "coupon_cohorts": len(groups),
            "price_and_accrual_checks": 2 * len(out), "actual_historical_receipt_utc": None,
            "actual_reinvestment_rate": None, "results": out}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-dir", type=Path, required=True)
    args = p.parse_args()
    try:
        print(json.dumps(review(args.source_dir), sort_keys=True, separators=(",", ":"), allow_nan=False))
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as e:
        print(json.dumps({"status": "blocked", "reason": str(e)}))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
