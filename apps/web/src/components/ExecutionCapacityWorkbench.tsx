"use client";
import {useEffect,useMemo,useState} from "react";
import EChart from "@/components/EChart";
import {Button,Panel,Select,EvidenceTable,ErrorPanel,LoadingBlock,Badge} from "@/components/Ui";
import type {RiskSet} from "@/lib/data";
import ExecutionRecipeControls from "@/components/ExecutionRecipeControls";
import {createRecipe,fetchVerifiedReturnPanel} from "@/lib/executionRecipe";
import type {ReturnPanel} from "@/lib/riskForecast";
import {CAPACITY_FIELDS,DEFAULT_CAPACITY,capacityDraft,parseCapacityDraft,capacityComparison,type CapacityDraft} from "@/lib/executionCapacity";
import {fmtUsd,fmtPct,fmtNum} from "@/lib/format";
import {COLORS,baseGrid,baseLegend,TOOLTIP,xCategory,yValue,axisLabel} from "@/lib/charts";

function same(a:CapacityDraft,b:CapacityDraft){return Object.keys(a).every(k=>a[k as keyof CapacityDraft]===b[k as keyof CapacityDraft]);}
export default function ExecutionCapacityWorkbench({selected}:{selected:RiskSet}){
  const [draft,setDraft]=useState(()=>capacityDraft(DEFAULT_CAPACITY)),[settings,setSettings]=useState(DEFAULT_CAPACITY);
  const [loaded,setLoaded]=useState<{id:string;panel:ReturnPanel}|null>(null),[error,setError]=useState<string|null>(null);
  const [inputError,setInputError]=useState<string|null>(null),[attempt,setAttempt]=useState(0);
  const [resetVersion,setResetVersion]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();let alive=true;
    setLoaded(null);setError(null);
    fetchVerifiedReturnPanel(selected.id,controller.signal)
      .then(p=>{if(alive)setLoaded({id:selected.id,panel:p});}).catch((e:Error)=>{if(alive)setError(e.message);});
    return ()=>{alive=false;controller.abort();};
  },[selected,attempt]);
  const calculated=useMemo(()=>{
    if(!loaded||loaded.id!==selected.id)return null;
    try{return {report:capacityComparison(loaded.panel,selected,settings),failure:null};}
    catch(e){return {report:null,failure:e instanceof Error?e.message:"Simulation failed."};}
  },[loaded,selected,settings]);
  const report=calculated?.report,stale=!same(draft,capacityDraft(settings));
  function apply(){try{const s=parseCapacityDraft(draft);setSettings(s);setDraft(capacityDraft(s));setInputError(null);}
    catch(e){setInputError(e instanceof Error?e.message:"Invalid settings.");}}
  function reset(){setDraft(capacityDraft(DEFAULT_CAPACITY));setSettings(DEFAULT_CAPACITY);setInputError(null);setResetVersion(n=>n+1);}
  function download(){
    if(!report||stale)return;
    const url=URL.createObjectURL(new Blob([JSON.stringify({...report,recipe:createRecipe(selected.id,settings)},null,2)],{type:"application/json"}));
    const link=document.createElement("a");link.href=url;link.download=`quantai-execution-capacity-${selected.id}.json`;link.click();
    window.setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  const a=report?.scenarios.a,b=report?.scenarios.b;
  return <section id="execution-capacity-workbench" className="space-y-4 scroll-mt-24" aria-label="Hypothetical execution capacity workbench">
    <Panel title="Hypothetical execution capacity workbench" right={<Badge tone="amber">synthetic assumptions</Badge>}
      subtitle="Compare two participation caps, holding market returns, fixed allocation, schedule, initial cash and costs identical. No live orders or market liquidity measurements.">
      <p className="text-xs text-muted">{selected.title}. ADV means assumed dollar trading volume per asset per observation. Sigma is assumed per-observation volatility, not estimated from the panel. All assets are assumed eligible. All inputs are hypothetical; no investment advice.</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {CAPACITY_FIELDS.map(f=><label className="block text-xs text-muted" key={f.key}>{f.label}
          <input type="number" inputMode="decimal" min={f.min} max={f.max} step="any" value={draft[f.key]}
            onChange={e=>setDraft(prev=>({...prev,[f.key]:e.target.value}))} className="num mt-1 w-full rounded-md border border-white/10 bg-ink-900 px-2 py-2 text-sm text-mist"/>
          <span className="block text-[10px] text-faint">Range {f.min} to {f.max}</span></label>)}
        <Select label="Rebalance schedule (observations)" value={draft.rebalance_every} options={[1,5,20,60].map(v=>({value:String(v),label:`Every ${v} observation${v===1?"":"s"}`}))}
          onChange={v=>setDraft(prev=>({...prev,rebalance_every:v}))}/>
      </div>
      <div className="mt-3 flex flex-wrap gap-2"><Button onClick={apply}>Run capacity comparison</Button>
        <Button variant="ghost" onClick={reset}>Reset capacity assumptions</Button>
        <Button disabled={!report||stale} onClick={download}>Download capacity JSON</Button></div>
      {inputError?<ErrorPanel message={inputError}/>:null}
      {stale?<p role="status" className="mt-2 text-xs text-money">Edited inputs have not been applied. Last completed results are shown; export disabled.</p>:null}
      {error?<ErrorPanel message={error} onRetry={()=>setAttempt(n=>n+1)}/>:calculated?.failure?<ErrorPanel message={calculated.failure}/>:!report?<LoadingBlock lines={3}/>:null}
      <p className="mt-3 text-xs text-muted">At the end of the first observation and every K thereafter, equal risky target weights are declared. At the next observation, previous-bar targets, ADV, sigma and eligibility determine cash-funded fills before the next return is observed. Unfilled orders expire; the final scheduled target has no execution if no next observation exists. No shorting, leverage, borrowing, order-book or intrabar model. Costs: fee + half spread on filled dollars, and square-root impact on realized fill participation.</p>
    </Panel>
    <ExecutionRecipeControls panelId={selected.id} verified={!!report} settings={settings} stale={stale} resetVersion={resetVersion}
      onApply={next=>{setSettings(next);setDraft(capacityDraft(next));setInputError(null);}}/>
    {report&&a&&b?<><Panel title="Capacity sensitivity: A versus B" subtitle={`Applied participation limits ${fmtPct(settings.participation_a,2)} and ${fmtPct(settings.participation_b,2)}. Different realized cash/position paths; descriptive differences only.`}>
      <EChart label="Hypothetical cash-funded ending NAV for participation scenarios A and B on identical synthetic dates" height={270}
        option={{animation:false,grid:baseGrid({left:75,top:35}),legend:baseLegend(),tooltip:{trigger:"axis",...TOOLTIP,valueFormatter:(v:number)=>fmtUsd(v,2)},
          xAxis:xCategory(a.ledger.map(r=>r.date)),yAxis:yValue({scale:true,axisLabel:axisLabel({formatter:(v:number)=>fmtUsd(v,0)})}),
          series:[{name:"A NAV",type:"line",data:a.ledger.map(r=>r.end_nav),showSymbol:false,itemStyle:{color:COLORS.amber}},
            {name:"B NAV",type:"line",data:b.ledger.map(r=>r.end_nav),showSymbol:false,itemStyle:{color:COLORS.teal}}]}}/>
      <p className="mt-2 text-sm text-mist">Terminal NAV A {fmtUsd(a.summary.terminal_nav,2)} | B {fmtUsd(b.summary.terminal_nav,2)} | B minus A {fmtUsd(b.summary.terminal_nav-a.summary.terminal_nav,2)}</p>
      <EvidenceTable title="side-by-side capacity summary" columns={["Metric","Scenario A","Scenario B","B minus A"]}
        rows={[
          ...(["terminal_nav","total_cost","fees","spread","impact","market_pnl","requested_notional","filled_notional","unfilled_notional","minimum_cash"] as const).map(k=>[k.replace(/_/g," ")+" (USD)",fmtUsd(a.summary[k],2),fmtUsd(b.summary[k],2),fmtUsd(b.summary[k]-a.summary[k],2)]),
          ["Filled / requested",fmtPct(a.summary.fill_fraction,2),fmtPct(b.summary.fill_fraction,2),a.summary.fill_fraction!==null&&b.summary.fill_fraction!==null?fmtNum((b.summary.fill_fraction-a.summary.fill_fraction)*100,2)+" pp":"undefined"],
          ["Maximum gross turnover",fmtPct(a.summary.max_turnover,2),fmtPct(b.summary.max_turnover,2),fmtNum((b.summary.max_turnover-a.summary.max_turnover)*100,2)+" pp"]
        ]}/>
      <p className="mt-2 text-xs text-muted">A larger cap is not necessarily better: costs, market returns and independent cash paths interact. The filled/requested fraction aggregates order dollars across decisions and is not a probability. These are fixed-assumption synthetic comparisons, not validated capacity estimates.</p>
    </Panel>
    <Panel title="Constraint binds and accounting reconciliation" subtitle="Bind counts are per execution observation and can overlap. Accounting residuals are in USD; passing does not establish realistic fills.">
      <p className="text-sm text-mist">Accounting A: {a.summary.reconciliation.passes?"passes":"FAIL"} | B: {b.summary.reconciliation.passes?"passes":"FAIL"} (absolute tolerance {a.summary.reconciliation.tolerance} USD)</p>
      <EvidenceTable title="execution constraint counts" columns={["Constraint","A bars","B bars"]} rows={[
        ["Scheduled decision",a.summary.decisions,b.summary.decisions],["Participation / unavailable ADV",a.summary.participation_binds,b.summary.participation_binds],
        ["Eligibility",a.summary.eligibility_binds,b.summary.eligibility_binds],["Gross turnover",a.summary.turnover_binds,b.summary.turnover_binds],
        ["Cash and costs",a.summary.cash_binds,b.summary.cash_binds]]}/>
      <EvidenceTable title="maximum absolute accounting residuals" columns={["Identity","A USD","B USD"]}
        rows={Object.entries(a.summary.reconciliation.max_absolute_residuals).map(([key,val])=>[key,val,b.summary.reconciliation.max_absolute_residuals[key as keyof typeof b.summary.reconciliation.max_absolute_residuals]])}/>
      <EvidenceTable title="daily aggregate execution ledger A" columns={["Observation","Prior decision","Start NAV","End NAV","Cash","Market P/L","Cost","Requested","Filled","Unfilled","Turnover"]}
        rows={a.ledger.map(r=>[r.date,r.decision_date??"No order",r.start_nav,r.end_nav,r.cash,r.market_pnl,r.total_cost,r.requested_notional,r.filled_notional,r.unfilled_notional,r.turnover])}/>
      <EvidenceTable title="daily aggregate execution ledger B" columns={["Observation","Prior decision","Start NAV","End NAV","Cash","Market P/L","Cost","Requested","Filled","Unfilled","Turnover"]}
        rows={b.ledger.map(r=>[r.date,r.decision_date??"No order",r.start_nav,r.end_nav,r.cash,r.market_pnl,r.total_cost,r.requested_notional,r.filled_notional,r.unfilled_notional,r.turnover])}/>
    </Panel></>:null}
  </section>;
}
