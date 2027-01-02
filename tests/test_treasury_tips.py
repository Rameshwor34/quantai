from datetime import date
from fractions import Fraction as F

import pytest

from quantai.research.treasury_tips import index_round, reference_cpi, tips_auction_invoice


def months():
    # Entirely fictional monthly index. Date labels are not publication times.
    return {date(2020, 1, 1): F(100), date(2020, 2, 1): F(98),
            date(2020, 7, 1): F(110), date(2020, 8, 1): F(112)}


def original(**changes):
    params = dict(base_dated=date(2020, 4, 1), accrual_dated=date(2020, 4, 1),
                  auction=date(2020, 4, 10), settlement=date(2020, 4, 16),
                  maturity=date(2022, 4, 1), first_payment=date(2020, 10, 1),
                  original_issue=None, reopening=False, coupon_percent=F(4),
                  real_yield_percent=F(4), monthly_cpi=months())
    return tips_auction_invoice(**(params | changes))


def later(**changes):
    params = dict(accrual_dated=date(2020, 10, 1), auction=date(2020, 10, 10),
                  settlement=date(2020, 10, 16), first_payment=date(2021, 4, 1),
                  original_issue=date(2020, 4, 16), reopening=True)
    return original(**(params | changes))


def test_reference_month_lag_and_zero_right_weight():
    assert reference_cpi(date(2020, 4, 1), {date(2020, 1, 1): F(100)}) == 100
    assert reference_cpi(date(2020, 4, 16), months()) == 99
    with pytest.raises(ValueError):
        reference_cpi(date(2020, 4, 2), {date(2020, 1, 1): F(100)})


def test_index_rounding_truncation_half_up_and_domain():
    assert index_round(F("0.99999499")) == F("0.99999")
    assert index_round(F("0.999995")) == F(1)
    with pytest.raises(ValueError):
        index_round(F(0))


def test_deflation_not_floored_at_settlement():
    row = original()
    assert row["index_ratio"] == F("0.99")
    assert row["adjusted_clean_per100"] < row["real_clean_per100"]
    assert row["adjusted_accrued_per1000"] < row["real_accrued_per1000"]
    assert row["adjusted_dirty_per100"] == row["adjusted_clean_per100"] + row["adjusted_accrued_per1000"] / 10


def test_second_coupon_uses_frozen_base_not_current_period():
    row = later()
    assert row["base_reference_cpi"] == 100
    assert row["settlement_reference_cpi"] == F("110.96774")
    assert row["index_ratio"] == F("1.10968")
    assert row["current_coupon_period_index"] == 1
    assert len(row["real_invoice"]["flows"]) == 3
    assert row["real_invoice"]["elapsed_days"] == 15
    current_base = reference_cpi(date(2020, 10, 1), months())
    assert index_round(row["settlement_reference_cpi"] / current_base) != row["index_ratio"]


@pytest.mark.parametrize("modify", [
    {"accrual_dated": date(2020, 4, 2)}, {"first_payment": date(2020, 9, 30)},
    {"settlement": date(2020, 10, 1)}, {"maturity": date(2022, 4, 2)},
    {"monthly_cpi": {date(2020, 1, 1): F(100)}},
    {"original_issue": date(2020, 4, 15)}, {"reopening": "No"},
    {"coupon_percent": 4.0},
])
def test_unsupported_original(modify):
    with pytest.raises(ValueError):
        original(**modify)


def test_later_coupon_cannot_reuse_first_accrual_or_shift_original_issue():
    with pytest.raises(ValueError):
        later(accrual_dated=date(2020, 4, 1))
    with pytest.raises(ValueError):
        later(original_issue=date(2020, 10, 1))


def test_standalone_inflation_linker_and_tips_cli(tmp_path):
    import json
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    for script in ("audit_inflation_linked_economics.py", "audit_treasury_tips_auctions.py"):
        result = subprocess.run([sys.executable, "-I", "-B", str(root / "scripts" / script), "--help"],
                                cwd=tmp_path, capture_output=True, text=True, timeout=10)
        assert result.returncode == 0, result.stderr
    fixture = root / "scripts/fixtures/inflation_linked_scenario.json"
    result = subprocess.run([sys.executable, "-I", "-B", str(root / "scripts/audit_inflation_linked_economics.py"),
                             "--input", str(fixture)], cwd=tmp_path, capture_output=True, text=True, timeout=10)
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert abs(data["terminal_nominal_wealth"] - 102.0497799544658) < 1e-10
    assert abs(data["holding_pnl_reconciliation_residual"]) < 1e-10
