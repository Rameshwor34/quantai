"""Offline paired forecast versus economic evaluation, never an order engine."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

MAX_INPUT_BYTES = 8_000_000
SHA = re.compile(r"[a-f0-9]{64}\Z")
ARMS = ("candidate", "baseline")
POLICIES = ("dollar_neutral", "factor_neutral")
EPS = 1e-10
ASSET = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def keys(x, fields, label):
    require(isinstance(x, dict) and set(x) == set(fields), label + ": exact keys required")


def num(x, lo, hi):
    require(type(x) in (int, float) and np.isfinite(x) and lo <= x <= hi,
            "numeric value outside declared bounds")
    return float(x)


def vector(x, n, lo, hi):
    require(isinstance(x, list) and len(x) == n, "factor vector dimension")
    return np.array([num(v, lo, hi) for v in x], dtype=float)


def utc(x):
    require(isinstance(x, str) and x.endswith("Z"), "UTC timestamp required")
    return datetime.fromisoformat(x[:-1] + "+00:00")


def pin(x):
    return isinstance(x, str) and bool(SHA.fullmatch(x))


def unique_pairs(pairs):
    out = {}
    for k, v in pairs:
        require(k not in out, "duplicate input key")
        out[k] = v
    return out


def read_input(path, expected):
    require(path.is_file() and not path.is_symlink(), "ordinary local input required")
    with path.open("rb") as stream:
        raw = stream.read(MAX_INPUT_BYTES + 1)
    require(len(raw) <= MAX_INPUT_BYTES, "input too large")
    digest = hashlib.sha256(raw).hexdigest()
    require(expected is None or (pin(expected) and expected == digest), "input digest mismatch")
    d = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs,
                   parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))
    require(isinstance(d, dict), "top-level object required")
    return d, digest


def residualize(score, exposures=None):
    """Ex-ante projection, no outcome data. None for unidentified factor model."""
    s = np.asarray(score, dtype=float)
    if exposures is None:
        return s - s.mean()
    x = np.column_stack([np.ones(len(s)), exposures])
    if x.shape[0] <= x.shape[1] or np.linalg.matrix_rank(x) < x.shape[1]:
        return None
    if np.linalg.cond(x) > 1e8:
        return None
    return s - x @ np.linalg.lstsq(x, s, rcond=None)[0]


def rank_ic(scores, actual):
    if len(scores) < 2:
        return None
    x, y = rankdata(scores), rankdata(actual)
    x -= x.mean()
    y -= y.mean()
    denom = float(np.linalg.norm(x) * np.linalg.norm(y))
    return float(x @ y / denom) if denom > EPS else None


def empty_mean(values):
    return float(np.mean(values)) if len(values) else None


def validate_settings(s):
    keys(s, {"capital_usd", "gross_limit", "max_asset_fraction", "max_adv_fraction",
             "confidence_min_bp", "fee_bp", "impact_coeff_bp", "risk_penalty_per_bp",
             "factor_names", "calendar_id", "holding_horizon_sessions"}, "settings")
    for k, lo, hi in (("capital_usd", 100, 1e10), ("gross_limit", .0001, 1),
                       ("max_asset_fraction", .0001, 1), ("max_adv_fraction", .0001, 1),
                       ("confidence_min_bp", 0, 10000), ("fee_bp", 0, 1000),
                       ("impact_coeff_bp", 0, 1000), ("risk_penalty_per_bp", 0, 1)):
        num(s[k], lo, hi)
    names = s["factor_names"]
    require(isinstance(names, list) and 1 <= len(names) <= 5
            and all(isinstance(x, str) and ASSET.fullmatch(x) for x in names)
            and len(set(names)) == len(names), "unique factor names required")
    require(isinstance(s["calendar_id"], str) and ASSET.fullmatch(s["calendar_id"])
            and type(s["holding_horizon_sessions"]) is int and s["holding_horizon_sessions"] == 1,
            "this profile only supports a fixed one-session horizon")
    return s


def validate_session(x, s, cutoff):
    keys(x, {"session_id", "target_session_id", "decision_utc", "entry_utc", "exit_utc",
             "factor_return_bp", "factor_available_utc", "rows"}, "session")
    require(type(x["session_id"]) is int and x["session_id"] >= 0
            and x["target_session_id"] == x["session_id"] + 1
            and type(x["target_session_id"]) is int, "exact next-session target required")
    decision, entry, exit_ = (utc(x[k]) for k in ("decision_utc", "entry_utc", "exit_utc"))
    require(decision <= entry < exit_ <= cutoff, "invalid decision/entry/exit clock")
    nf = len(s["factor_names"])
    if x["factor_return_bp"] is None:
        require(x["factor_available_utc"] is None, "missing factor outcome has a clock")
        f_ret = None
    else:
        f_ret = vector(x["factor_return_bp"], nf, -100000, 100000)
        require(exit_ <= utc(x["factor_available_utc"]) <= cutoff, "factor outcome unavailable")
    rows = x["rows"]
    require(isinstance(rows, list) and 2 <= len(rows) <= 500, "bounded entire declared universe required")
    assets, records = set(), []
    for r in rows:
        keys(r, {"asset", "eligible", "info_utc", "exposures", "adv_usd", "half_spread_bp",
                 "borrow_bp", "forecast", "total_return_bp", "price_return_bp",
                 "label_available_utc"}, "asset row")
        require(isinstance(r["asset"], str) and ASSET.fullmatch(r["asset"])
                and r["asset"] not in assets, "unique asset required")
        assets.add(r["asset"])
        require(type(r["eligible"]) is bool and utc(r["info_utc"]) <= decision,
                "issue-time eligibility/liquidity/factor clock required")
        exp = None if r["exposures"] is None else vector(r["exposures"], nf, -100, 100)
        adv = None if r["adv_usd"] is None else num(r["adv_usd"], 1, 1e15)
        spread = None if r["half_spread_bp"] is None else num(r["half_spread_bp"], 0, 2000)
        borrow = None if r["borrow_bp"] is None else num(r["borrow_bp"], 0, 2000)
        keys(r["forecast"], ARMS, "forecast arms")
        forecasts = {}
        for arm in ARMS:
            f = r["forecast"][arm]
            keys(f, {"return_bp", "confidence_bp", "issued_utc"}, "forecast")
            if f["return_bp"] is None:
                require(f["confidence_bp"] is None and f["issued_utc"] is None,
                        "absent forecast must not claim confidence or issue time")
                forecasts[arm] = None
            else:
                val = num(f["return_bp"], -10000, 10000)
                conf = num(f["confidence_bp"], 0, 10000)
                require(utc(f["issued_utc"]) <= decision, "future-issued forecast")
                forecasts[arm] = (val, conf)
        tr, pr = r["total_return_bp"], r["price_return_bp"]
        if tr is None or pr is None:
            require(tr is None and pr is None and r["label_available_utc"] is None,
                    "return and exit mark must be supplied together or both withheld")
        else:
            tr = num(tr, -10000, 100000)
            pr = num(pr, -10000, 100000)
            require(exit_ <= utc(r["label_available_utc"]) <= cutoff,
                    "outcome not available at review cutoff")
        records.append({"eligible": r["eligible"], "exp": exp, "adv": adv, "spread": spread,
                        "borrow": borrow, "f": forecasts, "tr": tr, "pr": pr})
    return decision, entry, exit_, f_ret, records


def forecast_summary(rows, s, factor_returns):
    universe = [r for r in rows if r["eligible"]]
    common = [r for r in universe if all(r["f"][a] is not None for a in ARMS)
              and r["tr"] is not None]
    both_accepted = [r for r in common if all(r["f"][a][1] >= s["confidence_min_bp"] for a in ARMS)]
    out = {"eligible_rows": len(universe), "common_observed_rows": len(common),
           "both_accepted_observed_rows": len(both_accepted), "arms": {}}
    adjusted = {}
    for arm in ARMS:
        ids = [i for i, r in enumerate(rows) if r["eligible"] and r["f"][arm] is not None and r["exp"] is not None]
        z = residualize(np.array([rows[i]["f"][arm][0] for i in ids]),
                        np.stack([rows[i]["exp"] for i in ids])) if len(ids) else None
        adjusted[arm] = {i: float(v) for i, v in zip(ids, np.round(z, 10))} if z is not None else {}
    common_factor_ids = [i for i, r in enumerate(rows) if r["tr"] is not None
                         and all(i in adjusted[a] for a in ARMS)] if factor_returns is not None else []
    out["common_factor_residual_rows"] = len(common_factor_ids)
    for arm in ARMS:
        present = [r for r in universe if r["f"][arm] is not None]
        accepted = [r for r in present if r["f"][arm][1] >= s["confidence_min_bp"]]
        row = {"issued": len(present), "accepted": len(accepted),
               "accepted_label_missing": sum(r["tr"] is None for r in accepted),
               "accepted_coverage": len(accepted) / len(universe) if universe else None}
        for cohort, subset in (("same_observed_support", common), ("both_accepted_support", both_accepted)):
            a = np.array([r["f"][arm][0] for r in subset])
            y = np.array([r["tr"] for r in subset])
            row[cohort] = {"rank_ic": rank_ic(a, y),
                           "mae_bp": empty_mean(np.abs(a-y)),
                           "sign_agreement": empty_mean(np.sign(a) == np.sign(y))}
        actual_resid = [rows[i]["tr"] - float(rows[i]["exp"] @ factor_returns)
                        for i in common_factor_ids]
        row["same_factor_residual_support"] = {"rank_ic": rank_ic(
            [adjusted[arm][i] for i in common_factor_ids], np.round(actual_resid, 10)),
            "mae_bp": None, "sign_agreement": None}
        out["arms"][arm] = row
    return out


def policy(rows, s, arm, kind, factor_returns):
    # Admission of decisions uses issue-time data/forecast ONLY.
    eligible = [r for r in rows if r["eligible"]]
    accepted = [r for r in eligible if r["f"][arm] is not None
                and r["f"][arm][1] >= s["confidence_min_bp"]]
    admitted = [r for r in accepted if all(r[k] is not None for k in ("exp", "adv", "spread", "borrow"))]
    result = {"accepted": len(accepted), "issue_economic_support": len(admitted),
              "issue_input_withheld": len(accepted) - len(admitted), "status": None,
              "gross_exposure": None, "net_exposure": None, "factor_exposure": None,
              "gross_bp": None, "fee_bp": None, "spread_bp": None, "impact_bp": None,
              "borrow_bp": None, "modeled_total_cost_bp": None, "net_bp": None,
              "net_usd": None, "factor_component_bp": None, "gross_residual_bp": None,
              "exit_capacity_proxy_breaches": None}
    if len(admitted) != len(accepted):
        # Explicitly withhold rather than renormalize around unavailable economics.
        result["status"] = "withheld_issue_economics"
        return result
    if not accepted:
        result.update(status="abstention_no_exposure", gross_exposure=0.0, net_exposure=0.0,
                      factor_exposure=[0.0]*len(s["factor_names"]), gross_bp=0.0,
                      fee_bp=0.0, spread_bp=0.0, impact_bp=0.0, borrow_bp=0.0,
                      modeled_total_cost_bp=0.0, net_bp=0.0, net_usd=0.0,
                      factor_component_bp=0.0, gross_residual_bp=0.0,
                      exit_capacity_proxy_breaches=0)
        return result
    score = np.array([r["f"][arm][0] for r in admitted])
    exp = np.stack([r["exp"] for r in admitted])
    adv = np.array([r["adv"] for r in admitted])
    residual = residualize(score, exp if kind == "factor_neutral" else None)
    if residual is None or len(score) < 2:
        result["status"] = "withheld_unidentified_projection"
        return result
    norm = float(np.abs(residual).sum())
    if norm < EPS:
        result.update(status="no_differentiated_signal", gross_exposure=0.0, net_exposure=0.0,
                      factor_exposure=[0.0]*len(s["factor_names"]), gross_bp=0.0,
                      fee_bp=0.0, spread_bp=0.0, impact_bp=0.0, borrow_bp=0.0,
                      modeled_total_cost_bp=0.0, net_bp=0.0, net_usd=0.0,
                      factor_component_bp=0.0, gross_residual_bp=0.0,
                      exit_capacity_proxy_breaches=0)
        return result
    # Global shrinkage preserves zero-dollar and factor neutrality. Entry cap
    # is a stated proxy; no assumption about actual executable capacity.
    w = residual / norm * s["gross_limit"]
    nonzero = np.abs(w) > EPS
    cap = np.minimum(s["max_asset_fraction"], adv*s["max_adv_fraction"]/s["capital_usd"])
    scale = min(1., float(np.min(cap[nonzero]/np.abs(w[nonzero]))))
    w *= scale
    w[np.abs(w) <= EPS] = 0
    factor_exp = w @ exp
    require(abs(w.sum()) <= 1e-8, "failed dollar-neutrality")
    require(kind != "factor_neutral" or np.max(np.abs(factor_exp)) <= 1e-8,
            "failed factor-neutrality")
    result.update(gross_exposure=float(np.abs(w).sum()), net_exposure=float(w.sum()),
                  factor_exposure=factor_exp.tolist())
    held = np.abs(w) > EPS
    if any(r["tr"] is None for r, h in zip(admitted, held) if h):
        result["status"] = "withheld_held_outcome"
        return result
    tr = np.array([r["tr"] if h else 0. for r, h in zip(admitted, held)])
    pr = np.array([r["pr"] if h else 0. for r, h in zip(admitted, held)])
    start_abs = np.abs(w)
    end_abs = start_abs*(1+pr/1e4)
    breach = end_abs*s["capital_usd"] > adv*s["max_adv_fraction"] + EPS
    result["exit_capacity_proxy_breaches"] = int(breach.sum())
    if breach.any():
        result["status"] = "withheld_exit_capacity_proxy"
        return result
    spread = np.array([r["spread"] for r in admitted])
    borrow = np.array([r["borrow"] for r in admitted])
    fee = float(s["fee_bp"]*(start_abs+end_abs).sum())
    half_spread = float((spread*(start_abs+end_abs)).sum())
    impact = float(s["impact_coeff_bp"]*(
        start_abs*np.sqrt(start_abs*s["capital_usd"]/adv)
        + end_abs*np.sqrt(end_abs*s["capital_usd"]/adv)).sum())
    borrow_cost = float((-np.minimum(w, 0)*borrow).sum())
    gross = float(w @ tr)
    cost = fee+half_spread+impact+borrow_cost
    net = gross-cost
    component = float(factor_exp @ factor_returns) if factor_returns is not None else None
    result.update(status="modeled_roundtrip", gross_bp=gross, fee_bp=fee, spread_bp=half_spread,
                  impact_bp=impact, borrow_bp=borrow_cost, modeled_total_cost_bp=cost,
                  net_bp=net, net_usd=net/1e4*s["capital_usd"], factor_component_bp=component,
                  gross_residual_bp=gross-component if component is not None else None)
    return result


def utility(net, penalty):
    return net-penalty*min(net, 0.)**2


def evaluate(d, pinned=False):
    keys(d, {"schema", "mode", "permissions", "review_cutoff_utc", "settings", "sessions"}, "input")
    require(d["schema"] == "quantai-paired-forecast-economic-v1", "unknown schema")
    require(d["mode"] in {"generated_illustrative", "authorized_local_declaration"},
            "unknown mode")
    p = d["permissions"]
    keys(p, {"source_rights_evidence_sha256", "outcome_access_evidence_sha256",
             "frozen_design_sha256", "calendar_sha256"}, "permissions")
    if d["mode"] == "generated_illustrative":
        require(all(x is None for x in p.values()), "generated mode cannot claim rights/custody")
    else:
        require(pinned and all(pin(x) for x in p.values()),
                "declared local research needs independently retained input and evidence pins")
    s = validate_settings(d["settings"])
    cutoff = utc(d["review_cutoff_utc"])
    require(d["mode"] != "authorized_local_declaration" or cutoff <= datetime.now(UTC),
            "real local review cutoff cannot be future")
    n = d["sessions"]
    require(isinstance(n, list) and 1 <= len(n) <= 1000, "bounded session sequence required")
    daily = []
    prev = None
    prev_id = None
    for sess in n:
        decision, entry, exit_, f_ret, rows = validate_session(sess, s, cutoff)
        sid = sess["session_id"]
        require(prev is None or (decision > prev[0] and entry >= prev[1] and sid == prev_id+1),
                "nonoverlapping chronological one-session evaluations required")
        prev = (decision, exit_)
        prev_id = sid
        daily.append({"session_id": sid, "forecast": forecast_summary(rows, s, f_ret),
                      "policies": {k: {a: policy(rows,s,a,k,f_ret) for a in ARMS} for k in POLICIES}})
    summary = {}
    for kind in POLICIES:
        paired = [r["policies"][kind] for r in daily
                  if all(r["policies"][kind][a]["net_bp"] is not None for a in ARMS)]
        result = {"declared_sessions": len(daily), "paired_modeled_sessions": len(paired),
                  "pair_withheld_sessions": len(daily)-len(paired),
                  "arms": {}, "paired_net_gap_mean_bp": None, "paired_utility_gap_mean_bp": None,
                  "complete_cohort_net_gap_mean_bp": None,
                  "no_inference_claim": True}
        if paired:
            v = {a: np.array([r[a]["net_bp"] for r in paired]) for a in ARMS}
            uu = {a: np.array([utility(z,s["risk_penalty_per_bp"]) for z in v[a]]) for a in ARMS}
            result["paired_net_gap_mean_bp"] = float(np.mean(v["candidate"]-v["baseline"]))
            result["paired_utility_gap_mean_bp"] = float(np.mean(uu["candidate"]-uu["baseline"]))
            if len(paired) == len(daily):
                result["complete_cohort_net_gap_mean_bp"] = result["paired_net_gap_mean_bp"]
            for arm in ARMS:
                x = v[arm]
                result["arms"][arm] = {"paired_net_mean_bp": float(x.mean()),
                                       "paired_net_vol_bp_sample": float(x.std(ddof=1)) if len(x)>1 else None,
                                       "paired_downside_rms_bp": float(np.sqrt(np.mean(np.minimum(x,0.)**2))),
                                       "paired_utility_mean_bp": float(uu[arm].mean()),
                                       "paired_zero_exposure_sessions": sum(
                                           r[arm]["gross_exposure"] == 0 for r in paired)}
        summary[kind] = result
    forecast_aggregate = {}
    for arm in ARMS:
        f = [r["forecast"]["arms"][arm] for r in daily]
        den = sum(r["forecast"]["eligible_rows"] for r in daily)
        a = {"eligible_asset_sessions": den, "accepted_asset_sessions": sum(r["accepted"] for r in f)}
        a["accepted_coverage"] = a["accepted_asset_sessions"]/den if den else None
        for cohort in ("same_observed_support", "both_accepted_support", "same_factor_residual_support"):
            a[cohort] = {}
            for metric in ("rank_ic", "mae_bp", "sign_agreement"):
                vals = [r[cohort][metric] for r in f if r[cohort][metric] is not None]
                a[cohort][metric] = {"date_balanced_mean": empty_mean(vals), "defined_dates": len(vals)}
        forecast_aggregate[arm] = a
    matched_forecast_gaps = {}
    for cohort in ("same_observed_support", "both_accepted_support", "same_factor_residual_support"):
        matched_forecast_gaps[cohort] = {}
        for metric in ("rank_ic", "mae_bp", "sign_agreement"):
            pairs = [(r["forecast"]["arms"]["candidate"][cohort][metric],
                      r["forecast"]["arms"]["baseline"][cohort][metric]) for r in daily]
            diffs = [a-b for a, b in pairs if a is not None and b is not None]
            matched_forecast_gaps[cohort][metric] = {"candidate_minus_baseline": empty_mean(diffs),
                                                     "paired_defined_dates": len(diffs)}
    return {"schema": "quantai-paired-forecast-economic-result-v1", "mode": d["mode"],
            "forecast_metrics_not_pnl": forecast_aggregate,
            "paired_forecast_metric_gaps": matched_forecast_gaps, "policy_metrics": summary,
            "daily": daily, "no_live_trades": True, "commercial_clearance": False,
            "rights_and_custody_authenticated": False, "actual_execution_calibrated": False,
            "basis": "Independent fixed-risk-budget incremental sleeves, no compounding or cash funding return; modeled round trips, not actual execution or investment advice."}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--input-sha256")
    a=p.parse_args()
    try:
        d, digest=read_input(a.input, a.input_sha256)
        output=evaluate(d, pinned=a.input_sha256 is not None)
        print(json.dumps({"input_sha256":digest, **output}, indent=2, allow_nan=False))
    except (ValueError, OSError, TypeError, KeyError, OverflowError, np.linalg.LinAlgError) as exc:
        p.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
