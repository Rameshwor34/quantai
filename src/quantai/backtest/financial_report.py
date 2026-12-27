"""Readable private financial-audit report from the validated in-memory result.

No acquisition, recommendations, external report libraries or report upload.
The JSON digest binds the displayed report to the complete numerical record;
Markdown display rounding is not used for accounting or metrics.
"""
from __future__ import annotations

import html
import math
import re

from quantai.backtest.source_admission import content_sha256


def _text(value) -> str:
    # Do not allow caller-controlled source strings to inject raw HTML,
    # Markdown links/images, headings, or additional cells/lines.
    safe=html.escape(" ".join(str(value).split())[:300],quote=False)
    return re.sub(r"([\\`*_{}\[\]()#+.!|~-])",r"\\\1",safe)


def _num(value, kind="ratio") -> str:
    if value is None or not isinstance(value,(int,float)) or isinstance(value,bool) or not math.isfinite(value):
        return "Withheld"
    if kind=="percent":
        return f"{value:.4%}"
    if kind=="count":
        return f"{value:,}"
    if kind=="money":
        return f"{value:,.2f}"
    return f"{value:.6g}"


def _table(header, rows) -> list[str]:
    return ["| "+" | ".join(header)+" |","| "+" | ".join(["---"]*len(header))+" |",
            *["| "+" | ".join(row)+" |" for row in rows], ""]


def financial_markdown(report: dict) -> str:
    """Render a report produced by run_financial_audit.audit, not untrusted claims."""
    if report.get("schema")!="financial-audit-report-v1" or report.get("data_scope_declared_by_caller") not in {"synthetic","locally_authorized_research"}:
        raise ValueError("validated financial audit report required")
    m=report["metrics"]
    s=report["source_admission"]
    if report["rights_verified"] is not False or report["data_lineage_verified"] is not False:
        raise ValueError("report must not claim independent rights or lineage clearance")
    cash_funded=m["profile"]=="financial-audit-cash-funded-v1"
    if not cash_funded and m["profile"]!="financial-audit-v1":
        raise ValueError("unknown financial audit profile")
    columns=[("net","Modeled net"),("zero_friction_net","Zero-friction counterfactual") if cash_funded else ("gross","Modeled gross"),("benchmark","Declared benchmark")]
    net=m["net"]
    synthetic=report["data_scope_declared_by_caller"]=="synthetic"
    out=["# Financial audit — private research report","",
         "**SYNTHETIC EXAMPLE — no actual market evidence.**" if synthetic else "**Caller-declared locally authorized research — rights, lineage and market truth NOT independently verified.**",
         "", "Research/education only. No investment advice, actual orders, financing, commercial clearance or performance guarantee.","",
         "## Evaluation scope","",
         f"- Model: {_text(m['profile'])}",
         f"- Currency: {_text(net['currency'])}; period scaling: {_num(net['periods_per_year'])} per year.",
         f"- Valuation interval: {_text(net['initial_valuation_time'])} to {_text(net['end_time'])}.",
         f"- Sampling: {_text(net['sampling'])}.",
         f"- Strategy and benchmark: declared total-return basis; external benchmark {_text(m['benchmark_source'])}.",
         f"- Matched risk-free period return source: {_text(net['risk_free_source'])}; not automatically portfolio interest.",
         f"- Source consistency: {_text(s['status'])}; no independent rights/lineage certification.",
         f"- Input canonical SHA-256: `{s['input_canonical_sha256']}`.",
         f"- Full numerical JSON canonical SHA-256: `{content_sha256(report)}`.",
         "", "## Performance, risk and support",""]
    rows=[]
    for label,path,kind in [
        ("Admitted return periods",("returns_support","admitted"),"count"),
        ("Expected return periods",("returns_support","expected"),"count"),
        ("Missing return periods",("returns_support","missing"),"count"),
        ("Rejected return periods",("returns_support","rejected"),"count"),
        ("Matched risk-free periods",("risk_free_support","admitted"),"count"),
        ("Total compounded return",("total_return",),"percent"),
        ("Elapsed annualized growth",("cagr_elapsed",),"percent"),
        ("Annualized sample volatility",("annual_volatility",),"percent"),
        ("Maximum drawdown (positive loss magnitude)",("max_drawdown",),"percent"),
        ("Raw Sharpe",("raw_sharpe",),"ratio"),
        ("Matched excess Sharpe",("excess_sharpe",),"ratio"),
        ("HAC excess Sharpe (if admitted)",("hac","excess_sharpe"),"ratio"),
        ("Signed historical VaR per period",("tail_risk","signed_var"),"percent"),
        ("Signed historical ES per period",("tail_risk","signed_es"),"percent"),
        ("Fractional worst-tail observation mass",("tail_risk","fractional_tail_observation_mass"),"ratio"),
        ("Target Sortino (all-period downside)",("downside","target_sortino_annualized"),"ratio"),
        ("Positive return periods",("period_outcome","positive_count"),"count"),
        ("Negative return periods",("period_outcome","negative_count"),"count")]:
        values=[]
        for k,_ in columns:
            v=m[k]
            for key in path:
                v=v[key]
            values.append(_num(v,kind))
        rows.append([label,*values])
    out+=_table(["Metric",*[label for _,label in columns]],rows)
    out += [f"- Benchmark minimum declared eligible-weight coverage: {_num(m['benchmark_min_eligible_weight_coverage'],'percent')}.",
            f"- Tail probability level: {_num(net['tail_risk']['alpha'],'percent')}; signed losses may be negative when the tail is profitable.",
            f"- Downside target per period: {_num(net['downside']['target_period_return'],'percent')}.",
            "- Annualized volatility and Sharpe use the declared observation scaling; elapsed growth uses ACT/365.2425. The sample may be too short for reliable conclusions.",
            "- Cash-flow-free compounding only. Do not interpret as investor money-weighted return; reconcile dated external flows separately.",
            "- Raw Sharpe uses raw simple returns; excess Sharpe uses the matched period cash reference. HAC is descriptive and withheld without regular-period declaration and lag.",
            "", "### Withheld or degenerate metrics",""]
    for key,label in columns:
        reasons=m[key]["withheld"]
        out.append(f"- {label}: "+("; ".join(_text(x) for x in reasons) if reasons else "No explicit withholding reasons; individual undefined metrics remain withheld in the table."))
    if net["elapsed_years_act3652425"]<1:
        out += ["", "**Short sample:** elapsed horizon is less than one year. Annualized figures are mechanical extrapolations, not predictions."]
    benchmark=m["benchmark"]
    if net["total_return"] is not None and benchmark["total_return"] is not None:
        gap=10000*(net["total_return"]-benchmark["total_return"])
        out += ["",f"- Net minus benchmark absolute total-return difference: {_num(gap)} bp over this evaluation interval (not a relative wealth ratio or an alpha test)."]
    if net["period_outcome"]["mean_period_return"] is not None and benchmark["period_outcome"]["mean_period_return"] is not None:
        avg_gap=10000*(net["period_outcome"]["mean_period_return"]-benchmark["period_outcome"]["mean_period_return"])
        out += [f"- Mean matched period net-return difference versus benchmark: {_num(avg_gap)} bp. No statistical or economic threshold is inferred."]
    out.extend(["","## Transaction costs and modeled accounting",""])
    if cash_funded:
        a,b=m["funded_ledger"],m["zero_friction_ledger"]
        bridge=m["funded_minus_zero_friction"]
        out += [f"- Initial modeled cash: {_num(m['initial_cash'],'money')} {_text(net['currency'])}.",
                f"- Caps: participation {_num(m['participation_limit'],'percent')}, gross turnover {_num(m['turnover_limit'],'percent')}.",
                f"- Fee {_num(m['fee_bps'])} bp, half-spread {_num(m['half_spread_bps'])} bp, impact coefficient {_num(m['impact_kappa'])}.",""]
        out+=_table(["Modeled currency amounts","Funded","Zero-friction"],[[label,_num(a.get(key),"money"),_num(b.get(key),"money")] for key,label in [
            ("terminal_nav","Terminal NAV"),("market_pnl","Market P&L"),("cash_interest","Free-cash interest, if modeled"),("fees","Fees"),("spread","Spread"),("impact","Impact"),("total_cost","Total modeled transaction cost"),("requested_notional","Requested gross notional"),("filled_notional","Filled gross notional"),("unfilled_notional","Unfilled gross notional")]])
        out += [f"- Modeled terminal NAV difference: {_num(bridge['nav_delta'],'money')}; market P&L difference: {_num(bridge['market_pnl_delta'],'money')}; transaction cost difference: {_num(bridge['cost_delta'],'money')}.",
                f"- Cash interest difference: {_num(bridge.get('cash_interest_delta'),'money')}; bridge residual: {_num(bridge['bridge_error'])}.",
                f"- Ledger identity checks: {'pass' if a['reconciliation']['passes'] and b['reconciliation']['passes'] else 'fail'}.",
                "- The zero-friction path changes holdings and opportunity costs. NAV differences are not pure fees; all fills and caps are hypothetical, not observed execution."]
    else:
        cost=m["cost_model"]
        out += [f"- Declared cost-model capital: {_num(cost['capital'],'money')} {_text(net['currency'])}.",
                f"- Fee {_num(cost['fee_bps'])} bp, half-spread {_num(cost['half_spread_bps'])} bp, impact coefficient {_num(cost['impact_kappa'])}.",
                f"- Sum modeled per-period cost fractions: {_num(m['cost_fraction_sum'],'percent')} (not a currency total or terminal wealth difference).",
                f"- Mean gross traded weight: {_num(m['gross_traded_weight_mean'],'percent')}.",
                "- Static-weight replay has no separately observed fill or cash ledger; no dollar cost reconciliation is claimed."]
    out.extend(["","## FX and cash conventions",""])
    bridge=report.get("currency_bridge")
    if bridge:
        out += [f"- Unhedged currency translation: {_num(bridge['translated_cells'],'count')} of {_num(bridge['expected_cells'],'count')} cells translated.",
                f"- Missing FX only: {_num(bridge['missing_fx_only_cells'],'count')}; missing local only: {_num(bridge['missing_local_only_cells'],'count')}; missing both: {_num(bridge['missing_both_cells'],'count')}.",
                "- Hedge-adjusted returns and FX execution costs not modeled. Local and unhedged base performance are distinguished in the private JSON."]
    else:
        out.append("- No separate FX bridge; common-currency total returns declared by caller.")
    cash=report.get("cash_accrual")
    out.append(f"- Stipulated free-cash accrual: {_text(cash['day_count'])}, source {_text(cash['source'])}. Not actual account interest." if cash else "- No independently evidenced account cash interest; the matched risk-free series is only a reference.")
    out.extend(["","## Data evidence and release boundary","",
                "- Source rights, historical first availability, independent identity, actual tradability and economic assumptions still require independent evidence.",
                "- No raw asset labels, returns, weights, balances by security or private input paths are printed. Aggregate financial statistics and source descriptions are still private; do not publish without rights review."])
    if s.get("role_support"):
        out += ["", "Source record support (declared contract consistency only):",""]
        out += _table(["Operand","Rows","Publication unknown","Revisions declared","Comparison status"],[
            [_text(role),_num(r["rows"],'count'),_num(r["publication_unknown"],'count'),_num(r["revisions_declared"],'count'),_text(r["comparison_status"])]
            for role,r in sorted(s["role_support"].items())])
    return "\n".join(out)+"\n"
