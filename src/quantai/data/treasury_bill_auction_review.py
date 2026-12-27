"""Exact public auction bill price/yield/cashflow reconciliation, not a trade."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from datetime import date, datetime
from fractions import Fraction as F
from pathlib import Path

from quantai.data.economic_units import convert

RECEIPT_SHA = "6a8b9db1d08a9444f93afb5bc6901902de053197556916e50c44293df92a36f8"
DAYS = ("2024-01-25", "2025-05-15", "2025-07-03")
FIELDS = frozenset(("record_date", "cusip", "security_type", "security_term", "auction_date",
                    "issue_date", "maturity_date", "price_per100", "high_discnt_rate",
                    "high_investment_rate", "reopening", "pdf_filenm_comp_results"))
REGULATION = "https://www.treasurydirect.gov/files/laws-and-regulations/auction-regulations-uoc/31-cfr-part-356.pdf"


def _require(ok, reason: str) -> None:
    if not ok:
        raise ValueError(reason)


def _number(s: str) -> F:
    _require(type(s) is str and re.fullmatch(r"(?:0|[1-9][0-9]{0,2})(?:\.[0-9]{1,6})?", s),
             "exact nonnegative decimal in declared source domain")
    return F(s)


def _d(s: str) -> date:
    d = date.fromisoformat(s)
    _require(d.isoformat() == s, "exact date format required")
    return d


def _pin(path: Path, size: int, digest: str) -> bytes:
    _require(path.is_file() and not path.is_symlink(), "regular local file required")
    _require(0 < size <= 2_000_000 and path.stat().st_size == size, "expected bounded file size")
    with path.open("rb") as fh:
        b = fh.read(size + 1)
    _require(len(b) == size and hashlib.sha256(b).hexdigest() == digest, "source byte pin mismatch")
    return b


def _rounded(x: F, places: int) -> str:
    # Nonnegative values, round half up at the requested decimal count.
    _require(x >= 0 and places in (3, 6), "unsupported rounding domain")
    k = (x * 10**places + F(1, 2)).numerator // (x * 10**places + F(1, 2)).denominator
    whole, part = divmod(k, 10**places)
    return f"{whole}.{part:0{places}d}"


def year_basis(issue: date) -> int:
    _require(not (issue.month == 2 and issue.day == 29), "leap-day issue anniversary outside reviewed policy")
    return (issue.replace(year=issue.year + 1) - issue).days


def bill_price(discount_percent: F, days: int) -> F:
    _require(type(days) is int and 0 < days <= 366 and 0 <= discount_percent < 50,
             "bounded positive tenor and discount-rate domain")
    return F(_rounded(100 - discount_percent * days / 360, 6))


def investment_rate(price: F, days: int, year: int) -> dict:
    """Coupon-equivalent annual rate, explicit short vs long regulatory formula.

    Long-maturity monotone equation is bracketed with exact rational arithmetic,
    not rounded intermediate floating coefficients.
    """
    _require(type(days) is int and type(year) is int and year in (365, 366)
             and 0 < days <= year and 50 < price <= 100, "bounded bill price and year domain")
    if 2 * days <= year:
        rate = (100 - price) / price * year / days * 100
        return {"branch": "simple_not_more_than_half_year", "annual_percent": _rounded(rate, 3),
                "exact_percent": str(rate), "lower_percent": str(rate), "upper_percent": str(rate)}
    # P * (1 + (r/y - 1/2)*i) * (1 + i/2) = 100, where i is a fraction.
    alpha = F(days, year) - F(1, 2)

    def f(i: F) -> F:
        return price * (1 + alpha * i) * (1 + i / 2) - 100

    if price == 100:
        lo = hi = F(0)
    else:
        lo, hi = F(0), F(2)
        _require(f(lo) < 0 < f(hi), "long-maturity root not bracketed")
        for _ in range(100):
            mid = (lo + hi) / 2
            if f(mid) <= 0:
                lo = mid
            else:
                hi = mid
    _require(f(lo) <= 0 <= f(hi), "long-maturity root sign check failed")
    a, b = _rounded(lo * 100, 3), _rounded(hi * 100, 3)
    _require(a == b, "rounded long-maturity result ambiguous")
    return {"branch": "compound_more_than_half_year", "annual_percent": a, "exact_percent": None,
            "lower_percent": str(lo * 100), "upper_percent": str(hi * 100)}


def _pdf_fields(data: bytes) -> dict:
    # Actual PDF checking is optional at replay; pinned files were checked
    # on initial acquisition. Read via stdin, no PDF source writes.
    txt = subprocess.check_output(["pdftotext", "-layout", "-", "-"], input=data, timeout=10).decode()

    def g(label: str) -> str:
        found = re.findall(r"^\s*" + label + r"\s{2,}(.+?)\s*$", txt, re.M)
        _require(len(found) == 1, "unexpected PDF field multiplicity")
        return found[0]

    def dt(s: str) -> str:
        return datetime.strptime(s, "%B %d, %Y").date().isoformat()

    release = re.search(r"^\s*([A-Z][a-z]+ \d{1,2}, \d{4})\s{2,}", txt, re.M)
    _require(release is not None, "PDF date missing")
    return {"cusip": g("CUSIP Number"), "term_days": int(g("Term and Type of Security").split("-")[0]),
            "auction_date": dt(release[1]), "issue_date": dt(g("Issue Date")), "maturity_date": dt(g("Maturity Date")),
            "price_per100": g("Price"), "high_discnt_rate": g("High Rate 1").rstrip("%"),
            "high_investment_rate": g("Investment Rate 2").rstrip("%")}


def auction_row(row: dict, pdf: dict, issue: str) -> dict:
    _require(set(row) == FIELDS and row["security_type"] == "Bill" and row["issue_date"] == issue
             and row["record_date"] == issue and row["reopening"] in ("Yes", "No"), "unexpected auction identity")
    cusip = row["cusip"]
    _require(re.fullmatch(r"[0-9A-Z]{9}", cusip) and row["pdf_filenm_comp_results"].startswith("R_"),
             "invalid auction identifier")
    start, end, auction = map(_d, (issue, row["maturity_date"], row["auction_date"]))
    _require(auction < start < end, "auction/settlement/maturity chronology")
    n = (end - start).days
    y = year_basis(start)
    for key in ("cusip", "auction_date", "issue_date", "maturity_date"):
        _require(pdf[key] == row[key], "API/PDF identity disagreement")
    _require(pdf["term_days"] == n, "PDF tenor and actual calendar days disagree")
    for key in ("price_per100", "high_discnt_rate", "high_investment_rate"):
        _require(_number(pdf[key]) == _number(row[key]), "API/PDF numeric disagreement")
    native_price, native_discount, native_yield = map(_number, (row["price_per100"], row["high_discnt_rate"], row["high_investment_rate"]))
    price = bill_price(native_discount, n)
    _require(price == native_price, "calculated price differs from auction price")
    computed = investment_rate(price, n, y)
    _require(F(computed["annual_percent"]) == native_yield, "calculated coupon-equivalent yield differs")
    # Keep both quotations semantically separate even though both use annual
    # percent/bp scales. Neither is a realized holding-period return.
    typed = {
        key: convert(kind="annual_rate_level", native_value=row[field], native_unit="annual_percent",
                     target_unit="annual_bp",
                     context={"reference_id": f"{cusip}.{issue}.{key}", "quote_basis": "published_annual_quote"})
        for key, field in (("discount", "high_discnt_rate"), ("coupon_equiv", "high_investment_rate"))
    }
    hold = (100 - price) / price
    # Distinct funding assumptions, not source rates. The same 80% of invoice
    # is financed in both arms, and cash interest uses actual days/360.
    principal = price * F(4, 5)
    funding = {}
    for label, rate in (("secured_stipulated", F(4, 100)), ("unsecured_stipulated", F(6, 100))):
        interest = principal * rate * n / 360
        funding[label] = {"simple_annual_fraction": str(rate), "day_count": "ACT/360",
                          "loan_principal_per100_face": str(principal), "interest_cash": str(interest),
                          "debt_due_at_maturity": str(principal + interest),
                          "bill_redemption_less_debt_due": str(100 - principal - interest)}
    return {"native": row, "pdf_witness": pdf, "days": n, "investment_year_days": y,
            "computed_price_per100": _rounded(price, 6), "computed_investment_rate": computed,
            "typed_rate_receipts": typed,
            "zero_coupon_issue_price_over_redemption": str(price / 100),
            "contractual_gross_cash_yield_if_held_to_redemption": str(hold),
            "cashflow_per100_face": {"issue": str(-price), "maturity": "100"},
            "funding_sensitivity_only": funding,
            "actual_entity_funding_rate": None, "actual_historical_receipt_utc": None}


def review(root: Path, pdf_dir: Path | None = None) -> dict:
    p = root / "receipt.json"
    receipt = json.loads(_pin(p, 7979, RECEIPT_SHA))
    _require(tuple(receipt["cohorts"]) == DAYS, "unexpected fixed cohorts")
    out = {}
    for issue in DAYS:
        cap = receipt["cohorts"][issue]
        data = json.loads(_pin(root / f"{issue}.json", cap["bytes"], cap["sha256"]))
        _require(data["meta"]["total-pages"] == 1 and data["meta"]["total-count"] == cap["rows"]
                 and data["meta"]["count"] == len(data["data"]) == cap["rows"]
                 and data["links"]["next"] is None, "incomplete response")
        rows = []
        identifiers = set()
        for row in data["data"]:
            fname = row["pdf_filenm_comp_results"]
            _require(re.fullmatch(r"R_[0-9]{8}_[0-9]+\.pdf", fname) and fname in cap["pdfs"]
                     and row["cusip"] not in identifiers, "unexpected duplicate or missing PDF identity")
            identifiers.add(row["cusip"])
            pdf = cap["pdfs"][fname]
            if pdf_dir is not None:
                b = _pin(pdf_dir / fname, pdf["bytes"], pdf["sha256"])
                _require(_pdf_fields(b) == pdf["extracted"], "current PDF extraction disagrees with receipt")
            rows.append(auction_row(row, pdf["extracted"], issue))
        _require(len(rows) == len(cap["pdfs"]) and [x["days"] for x in rows] == sorted(x["days"] for x in rows),
                 "unexpected PDF coverage or ordering")
        out[issue] = {"auction_dates": sorted({x["native"]["auction_date"] for x in rows}),
                      "rows": rows, "same_valuation_instant_curve_certified": False,
                      "curve_use": "distinct dated issue-price/redemption ratios, not synchronous market zero curve"}
    all_rows = [r for v in out.values() for r in v["rows"]]
    body = {
        "schema": "quantai-public-treasury-bill-auction-v1", "source": receipt["source"], "source_receipt_sha256": RECEIPT_SHA,
        "license_url": receipt["license"], "rule_source": REGULATION,
        "cohorts": out, "counts": {"api_rows": len(all_rows), "pdf_numeric_and_identity_matches": len(all_rows),
                                    "actual_pdf_bytes_rechecked_this_run": len(all_rows) if pdf_dir is not None else 0,
                                    "leap_year_basis": sum(x["investment_year_days"] == 366 for x in all_rows),
                                    "long_branch": sum(x["computed_investment_rate"]["branch"] == "compound_more_than_half_year" for x in all_rows)},
        "limits": {"latest_capture_not_as_issued": True, "no_synchronous_curve": True,
                   "not_a_cmt_or_par_yield": True, "no_funding_market_calibration": True,
                   "stipulated_loan_ignores_haircut_fees_credit_and_opportunity_cost": True,
                   "no_actual_trade_or_investment_return": True},
    }
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return {**body, "body_sha256": hashlib.sha256(raw.encode()).hexdigest()}
