"""One-period conditional gross return bounds for missing held equity outcomes."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from quantai.backtest.source_admission import content_sha256
from quantai.data.equity_missingness_bounds import fixed_position_return_bounds
from quantai.multicurrency.model import code


def audit(payload):
    fields={"schema","data_scope","period_start","period_end","currency","position_weights","observed_returns",
            "cash_weight","cash_return","missing_upper_caps","opening_weights_receipt_sha256","returns_receipt_sha256",
            "rights_receipt_sha256","weight_basis"}
    if type(payload) is not dict or set(payload)!=fields or payload["schema"]!="financial-missing-held-v1":
        raise ValueError("exact financial-missing-held-v1 fields required")
    if payload["data_scope"] not in {"synthetic","locally_authorized_research"}:
        raise ValueError("research scope required")
    if payload["weight_basis"]!="opening_nav_held_weights":
        raise ValueError("opening held weights required, not target or end-period portfolio")
    code(payload["currency"])
    for k in ("period_start","period_end"):
        if type(payload[k]) is not str or "T" not in payload[k] or not payload[k].endswith(("Z","+00:00")):
            raise ValueError("explicit UTC valuation timestamps required")
    a,b=(pd.Timestamp(payload[k]) for k in ("period_start","period_end"))
    if not a<b:
        raise ValueError("strictly increasing period valuation timestamps required")
    for k in ("opening_weights_receipt_sha256","returns_receipt_sha256","rights_receipt_sha256"):
        value=payload[k]
        if payload["data_scope"]=="synthetic" and value is None:
            continue
        if type(value) is not str or len(value)!=64 or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("local real diagnostic needs declared source and rights receipt commitments")
    result=fixed_position_return_bounds(payload["position_weights"],payload["observed_returns"],
                                        cash_weight=payload["cash_weight"],cash_return=payload["cash_return"],
                                        missing_upper_caps=payload["missing_upper_caps"])
    return {"data_scope_declared":payload["data_scope"],"currency":payload["currency"],
            "period_start":a.isoformat(),"period_end":b.isoformat(),"input_canonical_sha256":content_sha256(payload),
            "rights_verified":False,"opening_holdings_verified":False,"return_lineage_verified":False,"bounds":result}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True)
    a=p.parse_args(argv)
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:
                raise ValueError("duplicate JSON field")
            out[k]=v
        return out
    def bad_constant(_):
        raise ValueError("nonfinite input")
    try:
        if not a.input.is_file() or a.input.is_symlink() or a.input.stat().st_size>4*1024**2:
            raise ValueError("bounded local input file required")
        payload=json.loads(a.input.read_text(encoding="utf-8"),object_pairs_hook=unique,parse_constant=bad_constant)
        print(json.dumps(audit(payload),indent=2,allow_nan=False))
    except (ValueError,TypeError,OSError,KeyError) as exc:
        p.error(str(exc))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
