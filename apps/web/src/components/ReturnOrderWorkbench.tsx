"use client";
import {useEffect,useMemo,useState} from "react";
import EChart from "@/components/EChart";
import {Badge,Button,ErrorPanel,Panel,Select,EvidenceTable} from "@/components/Ui";
import {fetchVerifiedReturnPanel} from "@/lib/executionRecipe";
import type {ReturnPanel} from "@/lib/riskForecast";
import type {RiskSet} from "@/lib/data";
import {evaluatePanelOrder,orderWitnessText,WINDOWS,ORDER_OPTIONS,ORDER_SOURCE_URL,ORDER_REPORT_URL,ORDER_SOURCE_REVISION,type OrderWindow,type AlternateOrder} from "@/lib/returnOrderWitness";
import {COLORS,baseGrid,baseLegend,TOOLTIP,yValue,xCategory} from "@/lib/charts";
import {fmtNum,fmtPct} from "@/lib/format";

export default function ReturnOrderWorkbench({selected}:{selected:RiskSet}){
  const [loaded,setLoaded]=useState<{id:string;panel:ReturnPanel}|null>(null);
  const [failure,setFailure]=useState<string|null>(null);
  const [attempt,setAttempt]=useState(0);
  const [window,setWindow]=useState<OrderWindow>(120);
  const [order,setOrder]=useState<AlternateOrder>("worst_constructive");
  useEffect(()=>{
    const controller=new AbortController();
    setLoaded(null);setFailure(null);
    fetchVerifiedReturnPanel(selected.id,controller.signal).then(panel=>{if(!controller.signal.aborted)setLoaded({id:selected.id,panel});}).catch(e=>{if(!controller.signal.aborted)setFailure(e instanceof Error?e.message:"Panel verification failed.");});
    return()=>controller.abort();
  },[selected.id,attempt]);
  const evaluated=useMemo(()=>{
    if(loaded?.id!==selected.id)return null;
    try{return {report:evaluatePanelOrder(loaded.panel,selected,window),error:null};}
    catch(e){return {report:null,error:e instanceof Error?e.message:"Witness evaluation failed."};}
  },[loaded,selected,window]);
  const report=evaluated?.report;
  function reset(){setWindow(120);setOrder("worst_constructive");}
  function download(){if(!report)return;const url=URL.createObjectURL(new Blob([orderWitnessText(report,order)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="quantai-synthetic-return-order-witness.json";a.click();globalThis.setTimeout(()=>URL.revokeObjectURL(url),1000);}
  const original=report?.cases.original,alternate=report?.cases[order],label=ORDER_OPTIONS.find(o=>o.value===order)?.label;
  return <section id="return-order-workbench" className="space-y-4 scroll-mt-24" aria-label="Synthetic fixed return-order witness">
    <Panel title="Same returns, different drawdown paths" right={<Badge tone={report?"teal":"amber"}>{report?"verified synthetic panel":"synthetic witness"}</Badge>} subtitle="Independent fixed-multiset browser experiment, not a trading model or the M600 causal allocator net-return replay.">
      <p className="text-xs text-muted">{selected.title}. For each observation, take the arithmetic mean of all asset simple returns, equivalent to a hypothetical frictionless equal-weight reset each observation. No costs, execution, prediction or future-optimized weights. Select the final window, then rearrange the same observed synthetic values; no re-sampling.</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-2"><Select label="Final synthetic observations" value={window} options={WINDOWS.map(v=>({value:v,label:String(v)}))} onChange={setWindow}/><Select label="Alternative return order" value={order} options={ORDER_OPTIONS.map(o=>({value:o.value,label:o.label}))} onChange={setOrder}/></div>
      <div className="mt-3 flex flex-wrap gap-2"><Button variant="ghost" onClick={reset}>Reset return-order settings</Button><Button disabled={!report} onClick={download}>Download return-order witness JSON</Button></div>
      {failure?<ErrorPanel message={failure} onRetry={()=>{setLoaded(null);setFailure(null);setAttempt(n=>n+1);}}/>:evaluated?.error?<ErrorPanel message={evaluated.error}/>:!report?<p role="status" className="mt-2 text-xs text-muted">Verifying the exact synthetic panel bytes. No result or export until verified.</p>:null}
      {report?<p role="status" aria-live="polite" className="mt-2 text-xs text-muted">Verified {report.window} observations from {report.source.first_date} to {report.source.last_date}; original source dates only. Panel SHA-256 <span className="num break-all">{report.source.panel.sha256}</span>.</p>:null}
      <p className="mt-3 text-xs text-muted">Pinned methodology revision <span className="num break-all">{ORDER_SOURCE_REVISION}</span>. <a href={ORDER_SOURCE_URL} target="_blank" rel="noopener noreferrer" className="text-money underline">Finite-order bound implementation</a> | <a href={ORDER_REPORT_URL} target="_blank" rel="noopener noreferrer" className="text-money underline">Earlier separate M600 study</a>.</p>
    </Panel>
    {report&&original&&alternate?<Panel title="Order-only comparison" subtitle="Positive drawdown depth; unit initial NAV. All chart coordinates are observation ordinals, not alternate dates.">
      <p className="text-sm text-mist">Exact analytic maximum {fmtPct(report.bounds.exact_maximum_possible_drawdown,4)} | lower floor {fmtPct(report.bounds.universal_lower_floor,4)} (attainment not claimed).</p>
      <p className="mt-2 text-xs text-muted">Upper = 1 − product of all negative-return factors (1+r). Every peak-to-trough subpath contains at most all loss factors, with nonloss factors ≥1. Put all nonlosses before all losses to attain this bound. Floor = max(single loss, terminal loss from unit NAV, 0).</p>
      <div className="mt-3 overflow-x-auto" role="region" aria-label="Return order metric comparison" tabIndex={0}><table className="data"><caption className="sr-only">Chronological and selected alternative synthetic return order metrics</caption><thead><tr><th scope="col">Metric</th><th scope="col">Original</th><th scope="col">{label}</th></tr></thead><tbody>
        {([
          ["Terminal wealth",fmtNum(original.summary.terminal_nav,8),fmtNum(alternate.summary.terminal_nav,8)],
          ["Maximum drawdown depth",fmtPct(original.summary.max_drawdown_depth,4),fmtPct(alternate.summary.max_drawdown_depth,4)],
          ["Signed one-observation VaR 95%",fmtPct(original.summary.signed_one_observation_var,4),fmtPct(alternate.summary.signed_one_observation_var,4)],
          ["Signed one-observation ES 95%",fmtPct(original.summary.signed_one_observation_es,4),fmtPct(alternate.summary.signed_one_observation_es,4)],
          ["Underwater observations",original.summary.underwater_observations,alternate.summary.underwater_observations],
          ["Longest underwater run",original.summary.longest_underwater_run,alternate.summary.longest_underwater_run],
          ["Recovered / started episodes",original.summary.recovered_episodes+" / "+original.summary.episodes,alternate.summary.recovered_episodes+" / "+alternate.summary.episodes],
          ["Right-censored underwater episode",original.summary.right_censored_underwater_episodes,alternate.summary.right_censored_underwater_episodes],
          ["Ruin",original.summary.ruined?"yes":"no",alternate.summary.ruined?"yes":"no"],
        ] as const).map(([key,a,b])=><tr key={key}><th scope="row">{key}</th><td className="num">{a}</td><td className="num">{b}</td></tr>)}
      </tbody></table></div>
      <p className="mt-3 text-xs text-muted">Multiset exact: yes. Maximum terminal residual {report.invariants.terminal_nav_max_residual.toExponential(3)}; VaR/ES residuals {report.invariants.marginal_var_max_residual.toExponential(3)} / {report.invariants.marginal_es_max_residual.toExponential(3)}; constructive equality error {report.invariants.constructive_error.toExponential(3)}. VaR uses inverse empirical CDF and ES fractional upper-tail mass; positive = loss.</p>
      <EChart label="Ordinal wealth paths for original and artificial return orders" height={235} option={{animation:false,grid:baseGrid({top:35}),legend:baseLegend(),tooltip:{trigger:"axis",...TOOLTIP},xAxis:{...xCategory(original.rows.map(r=>String(r.ordinal))),name:"Observation ordinal"},yAxis:yValue({scale:true}),series:[{name:"Original",type:"line",data:original.rows.map(r=>r.nav),showSymbol:false,itemStyle:{color:COLORS.teal}},{name:"Alternative",type:"line",data:alternate.rows.map(r=>r.nav),showSymbol:false,itemStyle:{color:COLORS.amber}}]}}/>
      <EChart label="Ordinal drawdown depth paths for original and artificial return orders" height={235} option={{animation:false,grid:baseGrid({top:35}),legend:baseLegend(),tooltip:{trigger:"axis",...TOOLTIP},xAxis:{...xCategory(original.rows.map(r=>String(r.ordinal))),name:"Observation ordinal"},yAxis:yValue({min:0,max:1}),series:[{name:"Original depth",type:"line",data:original.rows.map(r=>r.depth),showSymbol:false,itemStyle:{color:COLORS.teal}},{name:"Alternative depth",type:"line",data:alternate.rows.map(r=>r.depth),showSymbol:false,itemStyle:{color:COLORS.amber}}]}}/>
      <EvidenceTable title="Drawdown threshold breaches (not probabilities or margin triggers)" columns={["Order","Depth threshold","First breach ordinal","Observations at/beyond","No breach (censored)"]} rows={[["Original",original],["Alternative",alternate]].flatMap(([name,c])=>(c as typeof original).summary.threshold_breaches.map(t=>[String(name),fmtPct(t.threshold,0),t.first_breach_observation===null?"not reached":String(t.first_breach_observation),String(t.observations_at_or_beyond_threshold),t.right_censored_no_breach?"yes":"no"]))}/>
      <p className="mt-3 text-xs text-muted">These alternative orders are artificial permutations, not dated alternative execution histories or probabilities, and no policy is selected. Reordered paths are not forecasts. The downloaded aggregate includes only settings, source identity, summaries and invariant residuals, not return vectors or path rows.</p>
    </Panel>:null}
  </section>;
}
