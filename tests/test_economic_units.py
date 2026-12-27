"""Exact typed scale arithmetic and actual public CPI archive preservation."""

from fractions import Fraction as F
from pathlib import Path

import pytest

from quantai.data import economic_units as m
from quantai.research import bls_economic_unit_view as cpi

FIX = Path(__file__).resolve().parents[1] / "scripts/fixtures"
RAW24 = (FIX / "bls_cpi_u_release_2024.public.json").read_bytes()
RAW25 = (FIX / "bls_cpi_u_release_2025.public.json").read_bytes()


@pytest.mark.parametrize(
    "kind,value,unit,target,ctx,expected",
    [
        (
            "cpi_index_change",
            30,
            "change_bp",
            "change_percent",
            {"reference_id": "CPI", "period_months": 1},
            "3/10",
        ),
        (
            "simple_total_return",
            "0.025",
            "return_fraction",
            "return_bp",
            {"currency": "USD", "period_seconds": 86400, "cost_basis": "net"},
            "250",
        ),
        (
            "log_reference_change",
            -35,
            "log_bp",
            "log_fraction",
            {"reference_id": "USD_INDEX", "period_seconds": 86400},
            "-7/2000",
        ),
        (
            "annual_rate_level",
            "-0.25",
            "annual_percent",
            "annual_bp",
            {"reference_id": "RATE", "quote_basis": "published_annual_quote"},
            "-25",
        ),
        (
            "annual_rate_change",
            -25,
            "annual_bp",
            "annual_percent",
            {"reference_id": "RATE", "quote_basis": "simple_annual_quote", "period_seconds": 86400},
            "-1/4",
        ),
        (
            "period_funding_rate",
            1,
            "funding_bp",
            "funding_fraction",
            {"reference_id": "FUNDING", "period_seconds": 28800},
            "1/10000",
        ),
        (
            "probability",
            75,
            "probability_percent",
            "probability_fraction",
            {"event_id": "EVENT", "period_seconds": 86400},
            "3/4",
        ),
        (
            "money_amount",
            1234,
            "currency_minor",
            "currency_major",
            {"currency": "USD", "minor_digits": 2},
            "617/50",
        ),
        (
            "equity_raw_close",
            123456,
            "close_ticks",
            "major_per_share",
            {"currency": "USD", "reference_id": "X", "tick_scale": 10000, "price_basis": "raw_close"},
            "7716/625",
        ),
        (
            "index_level",
            100002,
            "index_ticks",
            "index_points",
            {"reference_id": "INDEX", "base_id": "BASE", "tick_scale": 1000},
            "50001/500",
        ),
        (
            "share_volume",
            0,
            "shares",
            "shares",
            {"reference_id": "X", "period_seconds": 86400, "volume_basis": "native_shares"},
            "0",
        ),
        (
            "fx_quote",
            "1.25",
            "quote_major_per_base_major",
            "quote_major_per_base_major",
            {"base_currency": "EUR", "quote_currency": "USD"},
            "5/4",
        ),
    ],
)
def test_exact_every_kind(kind, value, unit, target, ctx, expected):
    r = m.convert(kind=kind, native_value=value, native_unit=unit, target_unit=target, context=ctx)
    assert r["transformed_value"] == expected and r["native_value"] == str(value)
    assert F(r["canonical_value"]) == F(r["native_value"]) * F(r["native_to_canonical_scale"])
    assert F(r["canonical_value"]) == F(r["transformed_value"]) * F(r["transformed_to_canonical_scale"])
    assert m.compatible(r, r) == (F(r["canonical_value"]),) * 2


def test_no_cross_kind_or_horizon_comparison():
    one = m.convert(
        kind="cpi_index_change",
        native_value=30,
        native_unit="change_bp",
        target_unit="change_percent",
        context={"reference_id": "CPI", "period_months": 1},
    )
    two = m.convert(
        kind="cpi_index_change",
        native_value=30,
        native_unit="change_bp",
        target_unit="change_percent",
        context={"reference_id": "CPI", "period_months": 2},
    )
    rate = m.convert(
        kind="annual_rate_level",
        native_value=30,
        native_unit="annual_bp",
        target_unit="annual_percent",
        context={"reference_id": "CPI", "quote_basis": "published_annual_quote"},
    )
    for other in (two, rate):
        with pytest.raises(ValueError, match="incompatible"):
            m.compatible(one, other)
    one["canonical_value"] = "3"
    with pytest.raises(ValueError, match="recompute"):
        m.compatible(one, one)


@pytest.mark.parametrize("bad", [True, 0.01, "nan", "1e99", "1/0", "0001", "1000000000000001"])
def test_reject_inexact_nonfinite_or_oversized(bad):
    with pytest.raises(ValueError):
        m.convert(
            kind="cpi_index_change",
            native_value=bad,
            native_unit="change_bp",
            target_unit="change_percent",
            context={"reference_id": "CPI", "period_months": 1},
        )


def test_incompatible_units_currency_and_integral_refusal():
    with pytest.raises(ValueError, match="unit"):
        m.convert(
            kind="period_funding_rate",
            native_value=10,
            native_unit="funding_bp",
            target_unit="annual_bp",
            context={"reference_id": "FUND", "period_seconds": 28800},
        )
    with pytest.raises(ValueError, match="integral"):
        m.convert(
            kind="money_amount",
            native_value="1/3",
            native_unit="currency_major",
            target_unit="currency_minor",
            context={"currency": "USD", "minor_digits": 2},
        )
    with pytest.raises(ValueError, match="positive"):
        m.convert(
            kind="equity_raw_close",
            native_value=-100,
            native_unit="close_ticks",
            target_unit="major_per_share",
            context={"currency": "USD", "reference_id": "X", "tick_scale": 10000, "price_basis": "raw_close"},
        )


def test_bls_actual_periods_preserved_and_all_exact():
    r = cpi.audit(RAW24, RAW25)
    assert (r["native_month_count"], r["one_month_count"], r["two_month_count"], r["unavailable_count"]) == (
        24,
        22,
        1,
        1,
    )
    for row in r["rows"]:
        if row["metric"] is None:
            assert row["reference_month"] == "2025-10"
            continue
        x = row["metric"]
        assert F(x["transformed_value"]) == F(x["native_value"]) / 100
        assert F(x["canonical_value"]) == F(x["native_value"]) / 10000
        assert x["context"]["period_months"] == (2 if row["reference_month"] == "2025-11" else 1)
    with pytest.raises(ValueError):
        cpi.audit(RAW24, RAW25 + b" ")


@pytest.mark.parametrize(
    "kind,value,unit,ctx",
    [
        (
            "cpi_index_change",
            "1/999999999999999999",
            "change_bp",
            {"reference_id": "CPI", "period_months": 1},
        ),
        ("cpi_index_change", -100, "change_percent", {"reference_id": "CPI", "period_months": 1}),
        (
            "simple_total_return",
            "-1.01",
            "return_fraction",
            {"currency": "USD", "period_seconds": 86400, "cost_basis": "net"},
        ),
        ("probability", 101, "probability_percent", {"event_id": "EVENT", "period_seconds": 86400}),
        (
            "share_volume",
            "1/2",
            "shares",
            {"reference_id": "X", "period_seconds": 86400, "volume_basis": "native_shares"},
        ),
    ],
)
def test_native_economic_domains(kind, value, unit, ctx):
    with pytest.raises(ValueError):
        m.convert(kind=kind, native_value=value, native_unit=unit, target_unit=unit, context=ctx)


def test_rate_basis_fx_orientation_and_return_cost_basis_differ():
    r = m.convert(
        kind="annual_rate_level",
        native_value=10,
        native_unit="annual_percent",
        target_unit="annual_bp",
        context={"reference_id": "RATE", "quote_basis": "simple_annual_quote"},
    )
    s = m.convert(
        kind="annual_rate_level",
        native_value=10,
        native_unit="annual_percent",
        target_unit="annual_bp",
        context={"reference_id": "RATE", "quote_basis": "effective_annual_quote"},
    )
    with pytest.raises(ValueError, match="incompatible"):
        m.compatible(r, s)
    a = m.convert(
        kind="fx_quote",
        native_value="1.25",
        native_unit="quote_major_per_base_major",
        target_unit="quote_major_per_base_major",
        context={"base_currency": "EUR", "quote_currency": "USD"},
    )
    b = m.convert(
        kind="fx_quote",
        native_value="0.8",
        native_unit="quote_major_per_base_major",
        target_unit="quote_major_per_base_major",
        context={"base_currency": "USD", "quote_currency": "EUR"},
    )
    with pytest.raises(ValueError, match="incompatible"):
        m.compatible(a, b)
    a = m.convert(
        kind="simple_total_return",
        native_value="-1",
        native_unit="return_fraction",
        target_unit="return_bp",
        context={"currency": "USD", "period_seconds": 86400, "cost_basis": "gross"},
    )
    b = m.convert(
        kind="simple_total_return",
        native_value="-1",
        native_unit="return_fraction",
        target_unit="return_bp",
        context={"currency": "USD", "period_seconds": 86400, "cost_basis": "net"},
    )
    assert a["transformed_value"] == "-10000"
    with pytest.raises(ValueError, match="incompatible"):
        m.compatible(a, b)
