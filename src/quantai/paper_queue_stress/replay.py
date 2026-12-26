"""Pinned generated sensitivity study, independent queue and fee-prefix receipts."""
from __future__ import annotations

import hashlib

from quantai.paper.journal import read_bounded
from quantai.paper_microstructure.model import load_fixture
from quantai.paper_microstructure.replay import check_fills, replay
from quantai.paper_microstructure.replay import study as base_study
from quantai.quote_stream.model import canonical, sha, strict_json

from .fees import audit_fees
from .model import load_plan, parse_plan, transform

MAX_RECEIPT=256*1024


def load_inputs(plan_path,plan_pin,fixture_path,fixture_pin,expected_base_receipt):
    plan=load_plan(plan_path,plan_pin)
    if (plan["fixture_file_sha256"],plan["expected_base_receipt_sha256"])!=(fixture_pin,expected_base_receipt):
        raise ValueError("fixed stress plan differs from independent source pins")
    return plan,load_fixture(fixture_path,fixture_pin),fixture_pin,expected_base_receipt


def study(plan,data,fixture_pin,expected_base_receipt):
    parse_plan(plan)
    if (plan["fixture_file_sha256"]!=fixture_pin or plan["expected_base_receipt_sha256"]!=expected_base_receipt
            or hashlib.sha256(canonical(data)+b"\n").hexdigest()!=fixture_pin):
        raise ValueError("source fixture or BASE receipt pin differs")
    original=sha(data)
    baseline=base_study(data)
    if baseline["receipt_sha256"]!=expected_base_receipt:
        raise ValueError("independently rederived M1584 BASE receipt differs")
    cut=data["cutoff_ms"]
    results=[]
    for case in plan["cases"]:
        altered,changes=transform(data,case)
        prefix,full=replay(altered,cut),replay(altered)
        p,f=prefix.summary(),full.summary()
        if prefix.trace!=full.trace[:len(prefix.trace)]:
            raise ArithmeticError("future suffix changed native microstructure prefix")
        pcheck,fcheck=check_fills(altered,prefix),check_fills(altered,full)
        pa,ptrace=audit_fees(altered,prefix,case["fee_cents_per_lot"])
        fa,ftrace=audit_fees(altered,full,case["fee_cents_per_lot"])
        if ptrace!=ftrace[:len(ptrace)]:
            raise ArithmeticError("future suffix changed fee evaluation prefix")
        delta={k:f[k]-p[k] for k in ("filled_lots","buy_principal_cents","sell_principal_cents","queue_proxy_consumed_lots")}
        delta["mechanical_fee_cents"]=fa["mechanical_fee_total_cents"]-pa["mechanical_fee_total_cents"]
        delta["mechanical_cash_change_cents"]=fa["mechanical_cash_if_same_fills_cents"]-pa["mechanical_cash_if_same_fills_cents"]
        if (any(delta[k]<0 for k in delta if k!="mechanical_cash_change_cents")
                or delta["mechanical_cash_change_cents"]!=-delta["buy_principal_cents"]+delta["sell_principal_cents"]-delta["mechanical_fee_cents"]):
            raise ArithmeticError("suffix exact cash conservation discrepancy")
        if case["case_id"]=="BASE" and (p!=baseline["prefix"] or f!=baseline["full"] or not fa["fee_aware_feasible_on_same_trace"]):
            raise ArithmeticError("BASE stress does not equal unchanged M1584 witness")
        results.append({"case":case,"transformed_fixture_sha256":sha(altered),"transformation":changes,
                        "prefix":{"native":p,"independent_fill_audit":pcheck,"fee_overlay":pa},
                        "full":{"native":f,"independent_fill_audit":fcheck,"fee_overlay":fa},
                        "observed_suffix_delta":delta,"native_and_fee_prefix_equal":True})
    if sha(data)!=original:
        raise ArithmeticError("fixed baseline input mutated")
    body={"schema":"quantai.paper-queue-stress.receipt.v1",
          "scope":"Fixed generated queue/liquidity/cost sensitivity only, not calibrated market evidence, real venue fills, actual fees, returns or trade recommendations.",
          "plan_sha256":sha(plan),"fixture_file_sha256":fixture_pin,"m1584_base_receipt_sha256":expected_base_receipt,
          "cutoff_ms":cut,"case_count":len(results),"scenarios":results,
          "fee_overlay_contract":"same zero-fee native hypothetical fill trace; subtract explicit generated fee; independently check fee-aware cash/reservations; null feasible ledger if any breach; never infer alternative fills",
          "selection_or_calibration_performed":False,"actual_execution_implemented":False}
    return {**body,"receipt_sha256":sha(body)}


def receipt_bytes(*inputs):
    raw=canonical(study(*inputs))+b"\n"
    if len(raw)>MAX_RECEIPT:
        raise ValueError("queue stress receipt too large")
    return raw


def verify_receipt(path,expected,*inputs):
    raw=read_bounded(path,MAX_RECEIPT)
    if hashlib.sha256(raw).hexdigest()!=expected or raw!=receipt_bytes(*inputs):
        raise ValueError("receipt pin or exact recomputation mismatch")
    return strict_json(raw,maximum=MAX_RECEIPT)
