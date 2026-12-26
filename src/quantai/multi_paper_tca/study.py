"""Pinned fixed-grid TCA with exact fill-prefix and upstream stress receipt identities."""
from __future__ import annotations

from quantai.multi_paper.schedule import schedule
from quantai.multi_paper_stress.study import _file_pin, _prefix_proof, prefix_pair, run_study
from quantai.multi_paper_stress.transform import transform
from quantai.quote_stream.model import clock, sha

from .core import FLOW_KEYS, attribute


def run_tca(plan,signals,quotes,signal_pin,quote_pin):
    if not _file_pin(signals.document(),signal_pin) or not _file_pin(quotes.document(),quote_pin):
        raise ValueError("source pair file identity mismatch")
    # Recompute existing fixed-grid stress evidence; do not trust an externally
    # furnished receipt without its original source pair and plan.
    stress=run_study(plan,signals,quotes,signal_pin,quote_pin)
    cut,stamp=clock(plan.cutoff_at)
    cases=[]
    for case,upstream in zip(plan.cases,stress["scenarios"],strict=True):
        s,q,_=transform(signals,quotes,case)
        ps,pq=prefix_pair(s,q,cut)
        pre,full=schedule(ps,pq),schedule(s,q)
        _prefix_proof(pre,full)
        if (pre.receipt["receipt_sha256"]!=upstream["prefix"]["receipt_sha256"]
                or full.receipt["receipt_sha256"]!=upstream["full"]["receipt_sha256"]):
            raise ArithmeticError("upstream stress witness disagreement")
        first,entries=attribute(ps,pq,pre)
        last,all_entries=attribute(s,q,full)
        suffix=all_entries[len(entries):]
        if (all_entries[:len(entries)]!=entries or any(int(v["observed_ns"])<=cut for v in suffix)
                or any(int(v["observed_ns"])>cut for v in entries)):
            raise ArithmeticError("future suffix changed earlier executed attribution")
        held={k:sum(v[k] for v in suffix) for k in FLOW_KEYS}
        if any(held[k]!=last["totals"][k]-first["totals"][k] for k in FLOW_KEYS):
            raise ArithmeticError("incremental fill attribution difference mismatch")
        if len(suffix)!=upstream["observed_holdout"]["fill_events"]:
            raise ArithmeticError("holdout fill count mismatch")
        cases.append({"case":case.document(),"prefix":first,"full":last,
                      "paper_prefix_receipt_sha256":pre.receipt["receipt_sha256"],
                      "paper_full_receipt_sha256":full.receipt["receipt_sha256"],
                      "observed_suffix_executed_costs":held,"observed_suffix_fill_count":len(suffix),
                      "executed_attribution_prefix_equal":True,"cutoff_residual_revalued_not_additive":True})
    body={"schema":"quantai.multi-paper.tca-receipt.v1",
          "scope":"Generated hypothetical fills only; no broker, market prices, real execution-quality claims or ranking.",
          "definition":{"money_cost_unit":"half US cent (two units = one cent)",
                        "sign":"positive is adverse to intended side, negative is favorable",
                        "decision_benchmark":"exact latest comparable applied source quote midpoint strictly before issue",
                        "arrival_benchmark":"same exact source quote reaffirmed before availability",
                        "execution_benchmark":"same source midpoint at simulated fill's later market event",
                        "residual_benchmark":"latest fresh comparable applied observed midpoint at horizon; no imputation",
                        "clock_unit":"quantity-weighted seconds",
                        "population":"accepted native paper orders only; native rejected lots excluded; pre-native refusals separate",
                        "spread":"signed difference of fill side price from execution mid; not empirical market impact",
                        "residual":"opportunity mark of accepted unfilled intention; not actual loss or hypothetical execution"},
          "signal_file_sha256":signal_pin,"quote_file_sha256":quote_pin,"stress_plan_sha256":sha(plan.document()),
          "upstream_stress_receipt_sha256":stress["receipt_sha256"],"cutoff_at":stamp,
          "case_count":len(cases),"selection_performed":False,"cases":cases,
          "scheduler_signal_status_counts":[v["full"]["signal_counts"] for v in stress["scenarios"]]}
    return {**body,"receipt_sha256":sha(body)}
