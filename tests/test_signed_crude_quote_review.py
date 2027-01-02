from datetime import date, datetime
from fractions import Fraction

import pytest

from quantai.data.economic_units import compatible, convert
from quantai.research.signed_crude_quote_review import (
    Quote,
    implied_deferred_reference,
    named_contract_mark_change,
    reviewed_april2020_archive_alias,
    same_label_spot_context,
)

D1, D2, D3 = (date(2020, 4, d) for d in (17, 20, 21))
FUTURE = "futures_settlement_quote"
SPOT = "commodity_spot_quote"
SPREAD = "futures_calendar_spread_quote"
MAY = "NYMEX_CL_2020_05"
JUNE = "NYMEX_CL_2020_06"
SPOT_ID = "EIA_WTI_CUSHING_SPOT"


def quote(day=D1, value="18.27", kind=FUTURE, ref=MAY):
    return Quote(day, ref, kind, value)


@pytest.mark.parametrize(("kind", "basis", "unit", "ctx_extra"), [
    (FUTURE, "named_contract_settlement", "settlement_ticks", {"reference_id": MAY}),
    (SPOT, "spot_reference", "spot_quote_cents", {"reference_id": SPOT_ID}),
    (SPREAD, "near_minus_deferred", "spread_ticks", {"near_id": MAY, "deferred_id": JUNE}),
])
@pytest.mark.parametrize(("value", "ticks"), [("-37.63", "-3763"), ("0", "0"), ("10.01", "1001")])
def test_signed_typed_conversion(kind, basis, unit, ctx_extra, value, ticks):
    context = {"currency": "USD", "tick_scale": 100, "price_basis": basis} | ctx_extra
    r = convert(kind=kind, native_value=value, native_unit="major_per_barrel",
                target_unit=unit, context=context)
    assert r["transformed_value"] == ticks
    inverse = convert(kind=kind, native_value=ticks, native_unit=unit,
                      target_unit="major_per_barrel", context=context)
    assert compatible(r, inverse) == (Fraction(value),) * 2


@pytest.mark.parametrize("value", ["-37.631", "0.001", "-0.001", "nan", "1/0", False, -37.63])
def test_quote_exact_cent_precision(value):
    with pytest.raises(ValueError):
        quote(value=value)


@pytest.mark.parametrize("kind,ref", [(FUTURE, JUNE), (SPOT, SPOT_ID)])
def test_distinct_contract_or_quote_kind_incompatible(kind, ref):
    with pytest.raises(ValueError):
        compatible(quote().receipt(), quote(kind=kind, ref=ref).receipt())


def test_spread_pair_orientation_is_not_interchangeable():
    def r(near, deferred):
        return convert(kind=SPREAD, native_value="-58.06", native_unit="major_per_barrel",
                       target_unit="spread_ticks", context={"currency": "USD", "tick_scale": 100,
                       "price_basis": "near_minus_deferred", "near_id": near, "deferred_id": deferred})
    with pytest.raises(ValueError):
        compatible(r(MAY, JUNE), r(JUNE, MAY))
    with pytest.raises(ValueError):
        r(MAY, MAY)


def test_no_spread_as_settlement_or_spot_tick_as_future():
    with pytest.raises(ValueError):
        convert(kind=FUTURE, native_value="-58.06", native_unit="major_per_barrel",
                target_unit="spread_ticks", context={"currency": "USD", "tick_scale": 100,
                "price_basis": "named_contract_settlement", "reference_id": MAY})
    with pytest.raises(ValueError):
        convert(kind=SPOT, native_value=-3698, native_unit="settlement_ticks",
                target_unit="major_per_barrel", context={"currency": "USD", "tick_scale": 100,
                "price_basis": "spot_reference", "reference_id": SPOT_ID})


def test_equity_and_index_positive_domains_retained():
    for kind, basis, unit, ctx in (
        ("equity_raw_close", "raw_close", "major_per_share", {"price_basis": "raw_close"}),
        ("index_level", None, "index_points", {"base_id": "BASE"}),
    ):
        with pytest.raises(ValueError):
            convert(kind=kind, native_value="-37.63", native_unit=unit, target_unit=unit,
                    context={"reference_id": "X", "tick_scale": 100} |
                    ({"currency": "USD"} if basis is not None else {}) | ctx)


def test_spot_display_scale_not_arbitrary():
    with pytest.raises(ValueError):
        convert(kind=SPOT, native_value="18.31", native_unit="major_per_barrel",
                target_unit="spot_quote_cents", context={"currency": "USD", "tick_scale": 10,
                "reference_id": SPOT_ID, "price_basis": "spot_reference"})


@pytest.mark.parametrize(("signed", "expected_first", "expected_second"), [
    (1, -5_590_000, 4_764_000), (-1, 5_590_000, -4_764_000),
    (2, -11_180_000, 9_528_000), (-2, 11_180_000, -9_528_000),
])
def test_actual_documentary_anchors_hypothetical_exposure(signed, expected_first, expected_second):
    a, b, c = quote(), quote(D2, "-37.63"), quote(D3, "10.01")
    first = named_contract_mark_change(a, b, signed, 1000, D3)
    second = named_contract_mark_change(b, c, signed, 1000, D3)
    assert first["hypothetical_mark_cash_pnl_minor"] == expected_first
    assert second["hypothetical_mark_cash_pnl_minor"] == expected_second
    assert first["hypothetical_mark_cash_pnl_minor"] + second["hypothetical_mark_cash_pnl_minor"] == -826000 * signed
    assert not first["at_last_trade_boundary"] and second["at_last_trade_boundary"]
    for row in (first, second):
        for k in ("actual_variation_cash_minor", "actual_holding", "portfolio_return",
                  "positive_quote_relative_not_return", "historical_receipt_utc",
                  "log_return", "actual_delivery_settlement"):
            assert row[k] is None


@pytest.mark.parametrize(("a", "b", "relative"), [
    ("1", "2", "1"), ("2", "1", "-1/2"), ("0", "1", None), ("-1", "-2", None),
    ("1", "0", None), ("-1", "0", None), ("0", "0", None),
])
def test_positive_only_quote_relative_not_funded_return(a, b, relative):
    row = named_contract_mark_change(quote(D1, a), quote(D2, b), 1, 1000, D3)
    assert row["positive_quote_relative_not_return"] == relative
    assert row["portfolio_return"] is row["log_return"] is None


@pytest.mark.parametrize("signed,multiplier", [(True, 1000), (0, 1000), (1, False),
                                                  (1, 0), (10001, 1000)])
def test_invalid_stipulated_exposure(signed, multiplier):
    with pytest.raises(ValueError):
        named_contract_mark_change(quote(), quote(D2), signed, multiplier, D3)


@pytest.mark.parametrize("bad", [quote(D1), quote(D3, ref=JUNE),
                                  quote(D3, kind=SPOT, ref=SPOT_ID), quote(date(2020, 4, 22))])
def test_wrong_date_contract_or_quote_withheld(bad):
    with pytest.raises(ValueError):
        named_contract_mark_change(quote(), bad, 1, 1000, D3)


def test_label_requires_date_not_intraday_claim():
    with pytest.raises(ValueError):
        quote(datetime(2020, 4, 20))


def test_same_label_context_not_arbitrage():
    x = same_label_spot_context(quote(D2, "-37.63"), quote(D2, "-36.98", SPOT, SPOT_ID))
    assert x["future_minus_spot_quote_usd_per_barrel"] == "-13/20"
    assert x["same_instant_verified"] is False and x["arbitrage_profit"] is None
    with pytest.raises(ValueError):
        same_label_spot_context(quote(D2, "-37.63"), quote(D3, "8.91", SPOT, SPOT_ID))


def test_actual_spread_label_implied_not_observed():
    x = implied_deferred_reference(quote(D2, "-37.63"), "-58.06", JUNE)
    assert x["implied_deferred_usd_per_barrel"] == "2043/100"
    assert x["derived_not_observed"] and x["actual_deferred_settlement"] is None
    assert x["actual_roll_execution"] is None
    with pytest.raises(ValueError):
        implied_deferred_reference(quote(), "-6.76", MAY)


def test_float_or_fractional_spread_tick_rejected():
    for value in ("-58.061", -58.06):
        with pytest.raises(ValueError):
            implied_deferred_reference(quote(D2, "-37.63"), value, JUNE)


@pytest.mark.parametrize("day", [D1, D2, D3])
def test_reviewed_aliases_before_expiry(day):
    assert reviewed_april2020_archive_alias(day, 1) == MAY
    assert reviewed_april2020_archive_alias(day, 2) == JUNE


def test_alias_roll_refuses_false_same_contract_move():
    after = date(2020, 4, 22)
    assert reviewed_april2020_archive_alias(after, 1) == JUNE
    assert reviewed_april2020_archive_alias(after, 2) == "NYMEX_CL_2020_07"
    may = quote(D3, "10.01", FUTURE, reviewed_april2020_archive_alias(D3, 1))
    june_old = quote(D3, "11.57", FUTURE, reviewed_april2020_archive_alias(D3, 2))
    june_new = quote(after, "13.78", FUTURE, reviewed_april2020_archive_alias(after, 1))
    with pytest.raises(ValueError):
        compatible(may.receipt(), june_new.receipt())
    a, b = compatible(june_old.receipt(), june_new.receipt())
    assert b - a == Fraction("2.21")
    assert Fraction("13.78") - Fraction("10.01") - (b - a) == Fraction("1.56")


@pytest.mark.parametrize("label", [date(2020, 4, 18), date(2020, 4, 23), date(2024, 4, 6)])
def test_no_unreviewed_alias_inference(label):
    assert reviewed_april2020_archive_alias(label, 1) is None


def test_invalid_slot_rejected():
    with pytest.raises(ValueError):
        reviewed_april2020_archive_alias(D1, True)
