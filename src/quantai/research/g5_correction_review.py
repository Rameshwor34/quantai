"""Retrospective Board G.5 display corrections and H.10 monthly reconciliation."""
from __future__ import annotations

import re
from datetime import date
from fractions import Fraction as F

OLD_DAY=date(2026,12,1)
CORRECTION_DAY=date(2026,12,8)
LABELS=tuple(date(2026,11,d) for d in range(1,31) if date(2026,11,d).weekday()<5)
MISSING=frozenset({date(2026,11,11),date(2026,11,26)})
INDEX_KEYS=frozenset({("1) BROAD","JAN06=100"),("2) AFE","JAN06=100"),("3) EME","JAN06=100")})


def require(ok,message):
    if not ok:
        raise ValueError(message)


def value(s:str)->F:
    require(type(s) is str and bool(re.fullmatch(r"(?:0|[1-9][0-9]{0,8})\.[0-9]{4}",s)),
            "explicit four-decimal reference display")
    f=F(s)
    require(f>0,"positive reference level")
    return f


def round4(x:F)->F:
    require(type(x) is F and x>=0,"nonnegative exact reference value")
    v=x*10000+F(1,2)
    return F(v.numerator//v.denominator,10000)


def kind(k:tuple[str,str])->str:
    require(type(k) is tuple and len(k)==2 and all(type(x) is str and x for x in k),
            "exact native country/series and currency label")
    if k in INDEX_KEYS:
        return "dollar_index_JAN06_100"
    require(not k[0][0].isdigit(),"unknown index identity")
    return "USD_per_foreign_currency" if k[0].startswith("*") else "foreign_currency_per_USD"


def compare_series(key:tuple[str,str],old:tuple[str,...],corrected:tuple[str,...],
                   daily:dict[date,str|None])->dict:
    unit=kind(key)
    require(type(old) is tuple and type(corrected) is tuple and len(old)==len(corrected)==4,
            "exact four monthly display columns")
    old_values=tuple(map(value,old))
    new_values=tuple(map(value,corrected))
    require(type(daily) is dict and daily.keys()==set(LABELS),"complete explicit November weekday labels")
    require({d for d,x in daily.items() if x is None}==MISSING,"expected documented ND labels; no imputation")
    vals=[value(daily[d]) for d in LABELS if d not in MISSING]
    mean=sum(vals,F(0))/len(vals)
    mean_display=round4(mean)
    a,b=old_values[0],new_values[0]
    # Foreign currency conversion orientation is distinct from native quotation change.
    effect=(b/a-1) if unit=="USD_per_foreign_currency" else (a/b-1) if unit=="foreign_currency_per_USD" else None
    return {"unit":unit,"november_changed":a!=b,"comparable_prior_columns_changed":
            sum(x!=y for x,y in zip(old_values[1:],new_values[1:],strict=True)),
            "old_monthly_display_matches_daily_mean":a==mean_display,
            "corrected_monthly_display_matches_daily_mean":b==mean_display,
            "corrected_absolute_residual_native":str(abs(b-mean)),
            "native_quote_revision_bp":str((b/a-1)*10000),
            "conditional_fixed_foreign_currency_USD_conversion_revision_bp":str(effect*10000)
            if effect is not None else None,
            "actual_as_issued_bytes_verified":False,"actual_DDP_original_file_verified":False,
            "actual_historical_receipt":None,"actual_investment_return":None}


def aggregate(old:dict,corrected:dict,daily:dict)->dict:
    require(type(old) is dict and type(corrected) is dict and type(daily) is dict and
            old.keys()==corrected.keys()==daily.keys() and INDEX_KEYS<=old.keys() and len(old)==26,
            "exact matched 23 currency and three index rows")
    rows={k:compare_series(k,old[k],corrected[k],daily[k]) for k in old}
    fx=[v for k,v in rows.items() if k not in INDEX_KEYS]
    index=[v for k,v in rows.items() if k in INDEX_KEYS]
    # Aggregate only; original/corrected level rows remain in the private source documents.
    native=max(abs(F(v["native_quote_revision_bp"])) for v in fx)
    fx_effect=max(abs(F(v["conditional_fixed_foreign_currency_USD_conversion_revision_bp"])) for v in fx)
    return {"currency_series":len(fx),"index_series":len(index),
            "currencies_changed":sum(v["november_changed"] for v in fx),
            "indices_changed_in_captured_displays":sum(v["november_changed"] for v in index),
            "prior_comparison_columns_changed":sum(v["comparable_prior_columns_changed"] for v in rows.values()),
            "native_monthly_displays_matching_daily_mean_old":sum(v["old_monthly_display_matches_daily_mean"] for v in rows.values()),
            "native_monthly_displays_matching_daily_mean_corrected":sum(v["corrected_monthly_display_matches_daily_mean"] for v in rows.values()),
            "daily_labels_per_series":len(LABELS),"available_daily_labels_per_series":len(LABELS)-len(MISSING),
            "max_abs_corrected_mean_residual_native":str(max(F(v["corrected_absolute_residual_native"]) for v in rows.values())),
            "largest_absolute_native_currency_quote_revision_bp":str(native),
            "largest_absolute_conditional_fx_conversion_revision_bp":str(fx_effect),
            "notice_also_identifies_dollar_indices":True,
            "observed_index_display_equality_proves_no_original_error":False,
            "DDP_original_wrong_files_available":False,"actual_original_publication_receipt":None,
            "actual_revision_effective_utc":None,"actual_investment_return":None}


def correction_label(target_channel:str,evaluation_day:date)->dict:
    require(target_channel in ("G5_monthly_HTML","H10_DDP_20261130","H10_DDP_20261207","H10_weekly_HTML")
            and type(evaluation_day) is date,"explicit publication channel and evaluation label")
    return {"channel":target_channel,"evaluation_label":evaluation_day.isoformat(),
            "document_status":"before_or_same_correction_notice_label" if evaluation_day<=CORRECTION_DAY else
            "later_than_correction_notice_not_actual_receipt",
            "channel_specifically_named_in_notice":target_channel!="H10_weekly_HTML",
            "actual_historical_receipt":None,"original_DDP_wrong_numeric_values":None}
