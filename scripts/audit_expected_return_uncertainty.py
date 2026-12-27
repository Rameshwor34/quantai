"""Fixed, matched pseudo-OOS mean shrinkage/uncertainty study on pinned synthetic panels."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.backtest.source_admission import content_sha256
from quantai.portfolio.aggregate_benchmark import PANEL_HASHES, load_pinned_panel
from quantai.portfolio.expected_return_robust import (
    MeanPolicy,
    MeanPrior,
    evaluate_expected_return_plan,
    expected_return_plan,
)

PROTOCOL = {
    "first_observations":300,"lookback":120,"rebalance_every":30,"evaluation_start_position":120,
    "bounds":[0.,.4],"risk_aversion":10.,"effective_sample_size":30,"cost_bps":10.,
    "prior":"fixed stipulated zero per-observation mean for all assets; not calibrated",
    "scope":"stipulated common USD model units; fictional observation clock label start + 12h",
    "methods":[
        {"name":"equal_capital","method":"equal_weight","shrinkage":0.,"radius":0.},
        {"name":"minimum_variance","method":"minimum_variance","shrinkage":0.,"radius":0.},
        {"name":"sample_mean","method":"optimized","shrinkage":0.,"radius":0.},
        {"name":"shrunk_mean","method":"optimized","shrinkage":.5,"radius":0.},
        {"name":"shrunk_robust_mean","method":"optimized","shrinkage":.5,"radius":1.},
    ],
}


def _native(v):
    if isinstance(v,pd.DataFrame):
        return {k.isoformat() if isinstance(k,pd.Timestamp) else str(k): val for k,val in v.to_dict(orient="index").items()}
    if isinstance(v,pd.Series):
        return v.to_dict()
    if isinstance(v,pd.Timestamp):
        return v.isoformat()
    if isinstance(v,np.generic):
        return v.item()
    raise TypeError(type(v).__name__)


def synthetic_study(panel_root:Path)->dict:
    panels=[]
    for name in PANEL_HASHES:
        returns,source=load_pinned_panel(panel_root,name)
        x=returns.iloc[:PROTOCOL["first_observations"]].copy()
        if len(x)!=PROTOCOL["first_observations"]:
            raise ValueError("pinned synthetic common evaluation calendar incomplete")
        x.index=x.index.tz_localize("UTC")
        obs=pd.Series(x.index+pd.Timedelta(hours=12),index=x.index)
        desc=PROTOCOL["prior"]
        p_time=x.index[0]-pd.Timedelta(days=1)
        p_values=pd.Series(0.,index=x.columns)
        receipt=content_sha256({"description":desc,"observed_at":p_time.isoformat(),"means":p_values.to_dict()})
        prior=MeanPrior(p_values,p_time,receipt,desc)
        variants=[]
        for config in PROTOCOL["methods"]:
            policy=MeanPolicy(config["shrinkage"],config["radius"],PROTOCOL["risk_aversion"],
                              PROTOCOL["effective_sample_size"],tuple(PROTOCOL["bounds"]),"USD")
            plan=expected_return_plan(x,prior,policy,return_observed_at=obs,expected_return_labels=x.index,
                lookback=PROTOCOL["lookback"],rebalance_every=PROTOCOL["rebalance_every"],
                evaluation_start=x.index[PROTOCOL["evaluation_start_position"]],method=config["method"])
            evaluation=evaluate_expected_return_plan(x,plan,cost_bps=PROTOCOL["cost_bps"])
            variants.append({"configuration":config,"targets":plan.targets,"decision_receipts":plan.audit,
                             "evaluation":evaluation})
        panels.append({"source":source,"prior_receipt":receipt,"prior_observed_at":p_time,"variants":variants})
    body={"schema":"quantai-mean-uncertainty-synthetic-v1","protocol":PROTOCOL,"panels":panels,
          "scope":"existing known synthetic panel common later blocks, not untouched holdout, not actual performance or recommendation",
          "limitations":"All five fixed configurations reported; no winner selection, statistical confidence, live fills or real profitability. Forecast errors are fixed-target means; NAV uses a different drift-aware modeled replay."}
    native=json.loads(json.dumps(body,default=_native,allow_nan=False))
    return native|{"receipt_sha256":content_sha256(native)}


def render_markdown(report):
    lines=["# Mean estimation uncertainty: fixed synthetic evaluation","",report["scope"],"",report["limitations"],
           "",f"Canonical report SHA-256: `{report['receipt_sha256']}`",""]
    for p in report["panels"]:
        lines.extend([f"## {p['source']['panel_id']}",
            "| Fixed policy | Mean absolute block error (bp) | Net modeled total return | Total modeled cost (unit NAV) |",
            "|---|---:|---:|---:|"])
        for variant in p["variants"]:
            r=variant["evaluation"]
            net=r["costed_replay"]
            lines.append(f"| {variant['configuration']['name']} | {10000*r['mean_absolute_block_forecast_error']:.3f} | "
                         f"{100*net['total_return']:.4f}% | {net['total_friction']:.6f} |")
        lines.append("")
    return "\n".join(lines)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--panel-root",type=Path,default=Path("apps/web/public/data/returns"))
    p.add_argument("--format",choices=("json","markdown"),default="json")
    a=p.parse_args(argv)
    try:
        r=synthetic_study(a.panel_root)
        print(render_markdown(r) if a.format=="markdown" else json.dumps(r,indent=2,allow_nan=False))
    except (ValueError,ArithmeticError,TypeError,OSError) as exc:
        p.error(str(exc))


if __name__=="__main__":
    main()
