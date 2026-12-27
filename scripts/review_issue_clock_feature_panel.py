"""Joined issue-clock features and frozen development drift; no labels/training."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from bisect import bisect_left
from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd
from evaluate_financial_forecast_economic import keys, pin, read_input, require, utc

from quantai.backtest.models import FEATURE_COLUMNS, compute_features

SCHEMA = "quantai-issue-clock-feature-panel-v1"
FUND = "annual_tagged_asset_turnover"
MACRO = "policy_rate_percentage_points"
FEATURES = (*FEATURE_COLUMNS, FUND, MACRO)
ARMS = {"price_volume": FEATURE_COLUMNS, "fundamental": (*FEATURE_COLUMNS, FUND),
        "macro": (*FEATURE_COLUMNS, MACRO), "full": FEATURES}


def canon(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def integer(x, lo, hi):
    require(type(x) is int and lo <= x <= hi, "bounded integer required")
    return x


def timestamp(x):
    t = utc(x)
    require(t.isoformat(timespec="seconds").replace("+00:00", "Z") == x, "canonical UTC seconds")
    return t


def rational(v):
    require(isinstance(v, list) and len(v) == 2, "exact ratio pair")
    return Fraction(integer(v[0], -10**12, 10**12), integer(v[1], 1, 10**12))


def nullable(v, lo, hi):
    if v is None:
        return np.nan
    require(type(v) in (int, float) and math.isfinite(v) and lo <= v <= hi, "invalid bar operand")
    return float(v)


def validate_sources(source, name):
    keys(source, ("schema", "classification", "records"), name)
    require(source["schema"] == SCHEMA + "-" + name and source["classification"] == "generated_only",
            "only generated evidence supported; do not mix with real archives")
    require(isinstance(source["records"], list) and len(source["records"]) <= 10000, "bounded records")
    result = []
    seen = set()
    for r in source["records"]:
        common = ("period_end_utc", "available_utc", "captured_utc", "source_commitment", "value", "status")
        keys(r, (*common, "issuer", "accession_commitment") if name == "fundamentals" else (*common, "series", "vintage"), name)
        period, available, captured = (timestamp(r[k]) for k in common[:3])
        require(period <= available <= captured, "source chronology")
        require(pin(r["source_commitment"]), "source commitment")
        if name == "fundamentals":
            require(isinstance(r["issuer"], str) and pin(r["accession_commitment"]), "issuer/accession identity")
            ident = r["issuer"], r["accession_commitment"]
            entity = r["issuer"]
        else:
            require(r["series"] == MACRO and isinstance(r["vintage"], str) and bool(r["vintage"]), "macro identity")
            ident = r["series"], r["vintage"]
            entity = r["series"]
        require(ident not in seen, "duplicate source identity")
        seen.add(ident)
        require(r["status"] in ("available", "withheld") and (r["value"] is None) == (r["status"] == "withheld"), "status/value mismatch")
        value = None if r["value"] is None else rational(r["value"])
        require(value is None or (-1000 <= value <= 1000 and (name != "fundamentals" or value >= 0)), "feature value bound")
        result.append((entity, period, available, captured, value, r["source_commitment"], ident[1]))
    return result


def select(records, entity, issue, max_age_days):
    all_rows = [r for r in records if r[0] == entity]
    # Future or not-yet-captured records cannot invalidate prior issue observations.
    eligible = [r for r in all_rows if r[2] < issue and r[3] < issue]
    if not eligible:
        return None, "no_eligible_source", None
    latest = max((r[1], r[2]) for r in eligible)
    matching = [r for r in eligible if (r[1], r[2]) == latest]
    if len(matching) != 1:
        return None, "ambiguous_latest_vintage", None
    row = matching[0]
    ref = {"record_identity": row[6], "source_commitment": row[5], "period_end_utc": row[1].isoformat(),
           "available_utc": row[2].isoformat(), "captured_utc": row[3].isoformat(),
           "exact_value": None if row[4] is None else [row[4].numerator, row[4].denominator]}
    if (issue - row[1]).total_seconds() > max_age_days * 86400:
        return None, "stale_period", ref
    if row[4] is None:
        return None, "latest_source_withheld_no_fallback", ref
    return float(row[4]), "available", ref


def panel(config, funds, macros):
    keys(config, ("schema", "classification", "currency", "assets", "sessions", "development_end_utc",
                  "fundamental_max_age_days", "macro_max_age_days", "min_dev_observations", "fundamental_sha256", "macro_sha256"), "config")
    require(config["schema"] == SCHEMA and config["classification"] == "generated_only", "generation-only boundary")
    require(config["currency"] == "USD", "one currency scope")
    assets = config["assets"]
    require(isinstance(assets, dict) and 1 <= len(assets) <= 20 and all(isinstance(k, str) and isinstance(v, str) for k,v in assets.items()), "explicit asset issuer mapping")
    asset_keys = sorted(assets)
    sessions = config["sessions"]
    require(isinstance(sessions, list) and 253 <= len(sessions) <= 600, "bounded ordered sessions")
    dev_end = timestamp(config["development_end_utc"])
    age_f = integer(config["fundamental_max_age_days"], 1, 730)
    age_m = integer(config["macro_max_age_days"], 1, 365)
    integer(config["min_dev_observations"], 4, 1000)
    normalized = []
    previous = None
    for s in sessions:
        keys(s, ("session_utc", "issue_utc", "evaluate", "bars"), "session")
        close, issue = timestamp(s["session_utc"]), timestamp(s["issue_utc"])
        require(close < issue and (previous is None or previous < close), "chronological close/issue")
        previous = issue
        require(type(s["evaluate"]) is bool and isinstance(s["bars"], dict) and set(s["bars"]) == set(assets), "explicit complete axes")
        bars = {}
        for asset, b in s["bars"].items():
            keys(b, ("available_utc", "raw_close", "return_basis_close", "volume"), "bar")
            available = timestamp(b["available_utc"])
            require(available >= close, "bar available before close")
            v = None if b["volume"] is None else integer(b["volume"], 0, 10**12)
            bars[asset] = (available, nullable(b["return_basis_close"], 1e-9, 1e9), nullable(b["raw_close"], 1e-9, 1e9), np.nan if v is None else float(v))
        normalized.append((close, issue, s["evaluate"], bars))
    rows = []
    for i, (_close, issue, evaluate, _bars) in enumerate(normalized):
        if not evaluate:
            continue
        prefix = normalized[:i+1]
        index = pd.DatetimeIndex([s[0] for s in prefix])
        tables = [pd.DataFrame([[s[3][a][j] if s[3][a][0] < issue else np.nan for a in asset_keys]
                                for s in prefix], index=index, columns=asset_keys) for j in (1,2,3)]
        computed = compute_features(tables[0], tables[2], raw_liquidity_close=tables[1],
                                    liquidity_basis="raw_close_share_volume", liquidity_currency="USD")
        macro = select(macros, MACRO, issue, age_m)
        for asset in asset_keys:
            vals = {}
            states = {}
            refs = {}
            # Require uninterrupted expected price support for each feature's full window,
            # including the long-horizon momentum endpoint pair; stricter than native rolling min_periods.
            window = {"ret_1d":2, "ret_5d":6, "ret_21d":22, "ret_63d":64,
                      "mom_12_1":253, "vol_21d":22, "vol_63d":64, "ma_gap_21":21, "adv_z":63}
            for key in FEATURE_COLUMNS:
                raw_value = computed[key].iloc[-1][asset]
                last = tables[0][asset].tail(window[key])
                support = len(last) == window[key] and last.notna().all()
                if key == "adv_z":
                    # ADV-z requires contemporaneous close/share volume only, not adjusted return prices.
                    support = len(last) == 63 and tables[1][asset].tail(63).notna().all() and tables[2][asset].tail(63).gt(0).all()
                available = bool(support and np.isfinite(raw_value))
                vals[key] = float(raw_value) if available else None
                states[key] = "available" if available else "missing_late_or_insufficient_bar_window"
            fundamental = select(funds, assets[asset], issue, age_f)
            for k, v in ((FUND, fundamental), (MACRO, macro)):
                vals[k], states[k], refs[k] = v
            rows.append({"asset": asset, "issue_utc": issue.isoformat(timespec="seconds").replace("+00:00", "Z"), "partition": "development_reference" if issue <= dev_end else "fictional_later_monitor",
                         "features": vals, "states": states, "source_refs": refs})
    require(rows and any(r["partition"] == "development_reference" for r in rows) and any(r["partition"] == "fictional_later_monitor" for r in rows), "distinct reference and later generated windows")
    return rows


def units(rows, name):
    if name == MACRO:
        # One macro observation per decision issue: no artificial independent asset copies.
        return list({r["issue_utc"]: r["features"][name] for r in rows}.values())
    return [r["features"][name] for r in rows]


def counts(values, cuts):
    cnt = [0] * (len(cuts)+2)
    for v in values:
        cnt[-1 if v is None else bisect_left(cuts,v)] += 1
    return cnt


def drift(rows, min_n):
    dev = [r for r in rows if r["partition"] == "development_reference"]
    later = [r for r in rows if r["partition"] == "fictional_later_monitor"]
    report = {}
    for name in FEATURES:
        d, t = units(dev,name), units(later,name)
        observed = sorted(v for v in d if v is not None)
        record = {"unit": "decision_issue" if name == MACRO else "asset_issue", "dev_n": len(d), "later_n": len(t),
                  "dev_available": len(observed), "later_available": sum(v is not None for v in t)}
        if len(observed) < min_n:
            report[name] = {**record, "status":"insufficient_development_observations"}
            continue
        # Nearest rank quartiles, unique edges; no artificial equal bins under tied values.
        cuts = sorted({observed[math.ceil(len(observed)*q/4)-1] for q in (1,2,3)})
        a,b = counts(d,cuts),counts(t,cuts)
        # Half-count smoothing on fixed support including missing; distinction from KS or significance test.
        p = [(n+0.5)/(len(d)+0.5*len(a)) for n in a]
        q = [(n+0.5)/(len(t)+0.5*len(b)) for n in b]
        psi = sum((y-x)*math.log(y/x) for x,y in zip(p,q,strict=True))
        tv = sum(abs(Fraction(x,len(d))-Fraction(y,len(t))) for x,y in zip(a,b,strict=True))/2
        report[name] = {**record,"status":"descriptive_fixed_bins", "cuts":cuts, "dev_counts":a,"later_counts":b,
                        "missing_bin_index":len(a)-1, "smoothed_psi":psi,"exact_total_variation":[tv.numerator,tv.denominator]}
    # Commit only dev-derived definitions and counts, not later outcomes.
    fp = canon({"development_rows":dev,"min_dev_observations":min_n,"binning":"nearest_rank_quartiles_left_closed_at_upper_edge_missing_separate_half_count",
                "definitions":{n:{k:v for k,v in r.items() if k in ("unit","dev_n","dev_available","status","cuts","dev_counts","missing_bin_index")} for n,r in report.items()}})
    return report, fp


def support(rows):
    out = {}
    for partition in ("development_reference","fictional_later_monitor"):
        part = [r for r in rows if r["partition"] == partition]
        x = {arm:{(r["issue_utc"],r["asset"]) for r in part if all(r["features"][k] is not None for k in cols)} for arm,cols in ARMS.items()}
        out[partition] = {"total_asset_issues":len(part),"eligible":{k:len(v) for k,v in x.items()},
                          "matched_price_volume_vs":{k:len(x["price_volume"]&v) for k,v in x.items()},
                          "all_arm_common_support":sorted([list(row) for row in set.intersection(*x.values())])}
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config",type=Path,required=True)
    p.add_argument("--expected-sha256",required=True)
    p.add_argument("--expected-dev-definition",required=True)
    p.add_argument("--fundamentals",type=Path,required=True)
    p.add_argument("--macro",type=Path,required=True)
    args = p.parse_args()
    config,digest = read_input(args.config,args.expected_sha256)
    f,fsha = read_input(args.fundamentals,config["fundamental_sha256"])
    m,msha = read_input(args.macro,config["macro_sha256"])
    require(pin(config["fundamental_sha256"]) and pin(config["macro_sha256"]), "independent input byte pins required")
    rows = panel(config,validate_sources(f,"fundamentals"),validate_sources(m,"macro"))
    summary, dev_pin = drift(rows,config["min_dev_observations"])
    require(pin(args.expected_dev_definition) and dev_pin == args.expected_dev_definition, "development definition digest mismatch")
    print(json.dumps({"schema":SCHEMA+"-report","classification":"generated_only_no_outcomes", "input_sha256":digest,"fundamental_sha256":fsha,"macro_sha256":msha,
                      "dev_definition_commitment":dev_pin,"feature_sets":ARMS,"rows":rows,"drift":summary,"support":support(rows),"claims":{"training":False,"actual_holdout":False,"data_rights":False,"performance":False}},allow_nan=False,indent=2))


if __name__ == "__main__":
    main()
