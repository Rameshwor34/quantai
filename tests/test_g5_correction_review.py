"""Synthetic algebra and exact native-display/notice boundaries."""
from datetime import date
from fractions import Fraction as F

import pytest

from quantai.research.g5_correction_review import (
    INDEX_KEYS,
    LABELS,
    MISSING,
    aggregate,
    compare_series,
    correction_label,
    kind,
    round4,
    value,
)


@pytest.fixture
def panel():
    return {d:None if d in MISSING else "100.0000" for d in LABELS}


def test_native_vs_inverse_quote_revision(panel):
    old=("99.0000","98.0000","97.0000","96.0000")
    new=("100.0000","98.0000","97.0000","96.0000")
    direct=compare_series(("*TEST","USD"),old,new,panel)
    inverse=compare_series(("TEST","XYZ"),old,new,panel)
    assert direct["november_changed"] and not direct["old_monthly_display_matches_daily_mean"]
    assert direct["corrected_monthly_display_matches_daily_mean"]
    assert direct["native_quote_revision_bp"]==inverse["native_quote_revision_bp"]
    assert F(direct["conditional_fixed_foreign_currency_USD_conversion_revision_bp"])==F(10000,99)
    assert F(inverse["conditional_fixed_foreign_currency_USD_conversion_revision_bp"])==-100
    assert inverse["actual_investment_return"] is None


def test_index_level_not_fx_conversion(panel):
    p=compare_series(("1) BROAD","JAN06=100"),("99.0000","99.0000","99.0000","99.0000"),
                     ("100.0000","99.0000","99.0000","99.0000"),panel)
    assert p["unit"]=="dollar_index_JAN06_100"
    assert p["conditional_fixed_foreign_currency_USD_conversion_revision_bp"] is None


@pytest.mark.parametrize("k",[("1) UNKNOWN","INDEX"),("", "USD"),"USD",("X",None)])
def test_invalid_native_key_refused(k):
    with pytest.raises(ValueError):
        kind(k)


@pytest.mark.parametrize("v",["0.0000","1.00","1.00000","NaN","ND","001.0000",1.0,None])
def test_only_positive_exact_native_displays(v):
    with pytest.raises(ValueError):
        value(v)


@pytest.mark.parametrize(("x","y"),[("1.23445","1.2345"),("1.23444","1.2344"),("0","0"),("1.00005","1.0001")])
def test_exact_decimal_rounding(x,y):
    assert round4(F(x))==F(y)


def test_ND_missing_not_zero_or_interpolation(panel):
    p=compare_series(("X","Y"),("99.0000","98.0000","97.0000","96.0000"),
                     ("100.0000","98.0000","97.0000","96.0000"),panel)
    assert p["corrected_absolute_residual_native"]=="0"
    assert p["corrected_monthly_display_matches_daily_mean"]
    extra=dict(panel)
    extra[next(iter(MISSING))]="0.0000"
    with pytest.raises(ValueError):
        compare_series(("X","Y"),("99.0000",)*4,("100.0000",)*4,extra)
    missing=dict(panel)
    del missing[LABELS[0]]
    with pytest.raises(ValueError):
        compare_series(("X","Y"),("99.0000",)*4,("100.0000",)*4,missing)
    missing2=dict(panel)
    missing2[LABELS[0]]=None
    with pytest.raises(ValueError):
        compare_series(("X","Y"),("99.0000",)*4,("100.0000",)*4,missing2)


def test_entire_26_series_aggregate_and_observed_index_ambiguity(panel):
    keys=set(INDEX_KEYS)|{(f"TEST-{i}","XYZ") for i in range(23)}
    old={k:("100.0000",)*4 if k in INDEX_KEYS else ("99.0000",)*4 for k in keys}
    corrected={k:("100.0000",old[k][1],old[k][2],old[k][3]) for k in keys}
    r=aggregate(old,corrected,{k:panel for k in keys})
    assert r["currencies_changed"]==23
    assert r["indices_changed_in_captured_displays"]==0
    assert r["prior_comparison_columns_changed"]==0
    assert r["native_monthly_displays_matching_daily_mean_old"]==3
    assert r["native_monthly_displays_matching_daily_mean_corrected"]==26
    assert not r["observed_index_display_equality_proves_no_original_error"]
    assert not r["DDP_original_wrong_files_available"]
    assert r["actual_revision_effective_utc"] is None
    with pytest.raises(ValueError):
        aggregate(old,corrected,{})


@pytest.mark.parametrize("channel",["G5_monthly_HTML","H10_DDP_20261130","H10_DDP_20261207","H10_weekly_HTML"])
def test_notice_scope_distinct_from_daily_HTML(channel):
    a=correction_label(channel,date(2026,12,8))
    b=correction_label(channel,date(2026,12,9))
    assert a["channel_specifically_named_in_notice"]==(channel!="H10_weekly_HTML")
    assert a["document_status"]=="before_or_same_correction_notice_label"
    assert b["document_status"]=="later_than_correction_notice_not_actual_receipt"
    assert a["original_DDP_wrong_numeric_values"] is None and b["actual_historical_receipt"] is None


def test_html_implicit_end_cell_and_row():
    from scripts.audit_g5_correction_review import NativeTable
    t=NativeTable()
    t.feed("<table><tr><th>COUNTRY</th><td>VALUE<tr><th>A</th><td>1.0000"
           "<tr><th>B</th><td>2.0000</td></tr></table>")
    assert t.tables==[[["COUNTRY","VALUE"],["A","1.0000"],["B","2.0000"]]]


def test_private_source_pin_required(tmp_path):
    from scripts.audit_g5_correction_review import load_table
    p=tmp_path/"g5-20261201.html"
    p.write_text("<table></table>")
    with pytest.raises(ValueError,match="SHA pin"):
        load_table(p,"December 1, 2026")
