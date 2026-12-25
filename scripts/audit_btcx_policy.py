"""Read-only bounded synthetic AML policy witness; prints aggregate JSON only."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--max-nodes-per-step",type=int,default=100)
    ap.add_argument("--budget",type=int,default=10)
    args=ap.parse_args()
    if not 1 <= args.max_nodes_per_step <= 200:
        ap.error("bounded witness allows 1-200 nodes per step")
    # Import calculation dependencies only after successful argument admission.
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    from quantai.btcx.data import load_btcx, node_feature_matrix
    from quantai.btcx.exploratory import bounded_graph
    from quantai.btcx.policy_audit import calibrated_policy_audit
    g=bounded_graph(load_btcx("synthetic"),max_nodes_per_step=args.max_nodes_per_step)
    x=node_feature_matrix(g)
    train=(g.step<=27)&(g.labels!=-1)
    model=make_pipeline(StandardScaler(),LogisticRegression(class_weight="balanced",max_iter=1000,random_state=0))
    model.fit(x[train],g.labels[train])
    downstream=g.step>=28
    p=model.predict_proba(x[downstream])[:,1]
    report=calibrated_policy_audit(g.labels[downstream],p,g.step[downstream],budget=args.budget)
    report["graph"]=g.summary()
    report["fit_window"]=[1,27]
    report["fit_known_n"]=int(train.sum())
    report["data_note"]="Synthetic induced graph; no registered H3 verdict; no raw transaction rows emitted."
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
