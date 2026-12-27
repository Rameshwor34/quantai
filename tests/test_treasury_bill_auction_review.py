from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.data.economic_units import compatible
from quantai.data.treasury_bill_auction_review import (
    auction_row,
    bill_price,
    investment_rate,
    review,
    year_basis,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "scripts/fixtures/treasury_bill_auction_public"


def test_actual_api_pdf_transcript_and_independent_arithmetic():
    r = review(FIXTURE)
    assert r["counts"] == {"api_rows": 11, "pdf_numeric_and_identity_matches": 11,
                           "actual_pdf_bytes_rechecked_this_run": 0, "leap_year_basis": 4, "long_branch": 3}
    n = 0
    with localcontext() as ctx:
        ctx.prec = 60
        for day, c in r["cohorts"].items():
            assert not c["same_valuation_instant_curve_certified"]
            assert len(c["auction_dates"]) == 2
            for row in c["rows"]:
                native = row["native"]
                p, d, expected = map(Decimal, (native["price_per100"], native["high_discnt_rate"], native["high_investment_rate"]))
                days = (date.fromisoformat(native["maturity_date"])-date.fromisoformat(day)).days
                y = Decimal(366 if day == "2024-01-25" else 365)
                assert days == row["days"] and y == row["investment_year_days"]
                assert (100-d*Decimal(days)/360).quantize(Decimal(".000001"), rounding=ROUND_HALF_UP) == p
                r_y = Decimal(days) / y
                if r_y <= Decimal(".5"):
                    oracle = (100-p)/p/r_y
                else:
                    a, b, c0 = r_y/2-Decimal(".25"), r_y, 1-100/p
                    # Independent closed-form quadratic root using Decimal sqrt.
                    oracle = (-b+(b*b-4*a*c0).sqrt())/(2*a)
                assert (oracle*100).quantize(Decimal(".001"), rounding=ROUND_HALF_UP) == expected
                assert Fraction(row["zero_coupon_issue_price_over_redemption"]) == Fraction(p)/100
                assert Fraction(row["contractual_gross_cash_yield_if_held_to_redemption"]) == (100-Fraction(p))/Fraction(p)
                typed = row["typed_rate_receipts"]
                assert Fraction(typed["discount"]["transformed_value"]) == Fraction(d)*100
                assert Fraction(typed["coupon_equiv"]["transformed_value"]) == Fraction(expected)*100
                with pytest.raises(ValueError, match="incompatible"):
                    compatible(typed["discount"], typed["coupon_equiv"])
                for k, rate in (("secured_stipulated", Fraction(4,100)), ("unsecured_stipulated", Fraction(6,100))):
                    f = row["funding_sensitivity_only"][k]
                    principal = Fraction(p)*Fraction(4,5)
                    assert Fraction(f["interest_cash"]) == principal*rate*days/360
                    assert Fraction(f["bill_redemption_less_debt_due"]) == 100-principal*(1+rate*days/360)
                assert row["actual_entity_funding_rate"] is None
                n += 1
    assert n == 11


def test_boundary_and_leap_year_basis():
    assert year_basis(date(2024, 1, 25)) == 366
    assert year_basis(date(2024, 3, 1)) == 365
    assert year_basis(date(2023, 3, 1)) == 366
    p = bill_price(Fraction("4.110"), 183)
    assert investment_rate(p, 183, 365)["branch"] == "compound_more_than_half_year"
    assert investment_rate(p, 183, 366)["branch"] == "simple_not_more_than_half_year"
    assert investment_rate(Fraction(100), 364, 365)["annual_percent"] == "0.000"
    for days in (0, 367):
        with pytest.raises(ValueError):
            bill_price(Fraction(4), days)
    with pytest.raises(ValueError):
        year_basis(date(2024, 2, 29))


@pytest.mark.parametrize("price,days,year", [
    (Fraction(0), 91, 365), (Fraction(101), 91, 365),
    (Fraction(90), 0, 365), (Fraction(90), 367, 365), (Fraction(90), 91, 360),
])
def test_invalid_price_or_tenor_refused(price, days, year):
    with pytest.raises(ValueError):
        investment_rate(price, days, year)


def test_actual_pdf_disagreement_refused():
    cap = json.loads((FIXTURE/"receipt.json").read_bytes())["cohorts"]["2025-05-15"]
    row = json.loads((FIXTURE/"2025-05-15.json").read_bytes())["data"][0]
    pdf = cap["pdfs"][row["pdf_filenm_comp_results"]]["extracted"]
    with pytest.raises(ValueError, match="numeric disagreement"):
        auction_row(row, {**pdf,"price_per100":"99.000000"}, "2025-05-15")
    with pytest.raises(ValueError, match="identity disagreement"):
        auction_row(row, {**pdf,"cusip":"912797XXX"}, "2025-05-15")
    with pytest.raises(ValueError, match="tenor"):
        auction_row(row, {**pdf,"term_days":43}, "2025-05-15")


def test_pin_mutation_and_missing_pdf_bytes(tmp_path):
    p = tmp_path/"fixture"
    shutil.copytree(FIXTURE, p)
    with pytest.raises(ValueError, match="regular local file"):
        review(p, tmp_path)
    f = p/"2025-05-15.json"
    b = f.read_bytes()
    f.write_bytes(b.replace(b"4.245000", b"4.246000"))
    with pytest.raises(ValueError, match="source byte pin"):
        review(p)


def test_isolated_cli_repeat_body_pin(tmp_path):
    cmd = [sys.executable, "-I", "-B", str(ROOT/"scripts/audit_treasury_bill_auctions.py")]
    a = subprocess.check_output(cmd, cwd=tmp_path)
    b = subprocess.check_output(cmd, cwd=tmp_path)
    assert a == b
    body = json.loads(a)
    h = body.pop("body_sha256")
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    assert hashlib.sha256(raw.encode()).hexdigest() == h
