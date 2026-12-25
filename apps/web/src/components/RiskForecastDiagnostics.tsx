"use client";

import { useEffect, useMemo, useState } from "react";
import EChart from "@/components/EChart";
import { Badge, Button, EvidenceTable, ErrorPanel, LoadingBlock, Panel, Select, StatTile } from "@/components/Ui";
import { dataUrl, fetchJson } from "@/lib/data";
import type { RiskSet } from "@/lib/data";
import { diagnosticsExport, equalWeightSeries, type ReturnPanel, type ReturnSeries } from "@/lib/riskForecast";
import { COLORS, baseGrid, baseLegend, TOOLTIP, xCategory, yValue } from "@/lib/charts";
import { fmtNum, fmtPct } from "@/lib/format";

const WINDOWS=[60,120,252];
const CONFIDENCES=[0.90,0.95,0.99];
const percentAxis = {axisLabel:{formatter:(v:number)=>fmtPct(v,1)}};
export default function RiskForecastDiagnostics({ selected }: {selected:RiskSet}) {
  const [alpha,setAlpha]=useState(0.95), [windowLength,setWindowLength]=useState(120);
  const [loaded,setLoaded]=useState<{id:string;series:ReturnSeries}|null>(null);
  const [error,setError]=useState<string|null>(null);
  const [attempt,setAttempt]=useState(0);
  useEffect(()=>{
    const controller=new AbortController(); let alive=true;
    setError(null);setLoaded(null);
    fetchJson<ReturnPanel>(dataUrl(`returns/${encodeURIComponent(selected.id)}.json`),{signal:controller.signal})
      .then(panel=>{if(alive)setLoaded({id:selected.id,series:equalWeightSeries(panel,selected)});})
      .catch((e:Error)=>{if(alive)setError(e.message||"Synthetic return panel unavailable.");});
    return ()=>{alive=false;controller.abort();};
  },[selected,attempt]);
  const series=loaded?.id===selected.id?loaded.series:null;
  const result=useMemo(()=>{
    if(!series)return null;
    try{return {data:diagnosticsExport(selected,alpha,windowLength,series),error:null};}
    catch(e){return {data:null,error:e instanceof Error?e.message:"Diagnostics unavailable."};}
  },[selected,series,alpha,windowLength]);
  const report=result?.data;
  const rows=report?.forecasts||[];
  function download(){
    if(!report)return;
    const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:"application/json"}));
    const link=document.createElement("a");link.href=url;link.download=`quantai-risk-forecast-${selected.id}.json`;link.click();
    window.setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  return <section id="risk-forecast-diagnostics" className="space-y-4 scroll-mt-24" aria-label="Exploratory synthetic risk forecast diagnostics">
    <Panel title="Exploratory prior-only risk forecast diagnostics" right={<Badge tone="amber">synthetic only</Badge>}
      subtitle="Independent client-side evaluation on the selected return panel. No fitted allocation, connected API, live market data or investment advice.">
      <p className="text-xs text-muted">{selected.title}. Fixed equal weights of {fmtPct(1/selected.assets.length,2)} across {selected.assets.length} assets, rebalanced each observation before costs; no full-sample optimized portfolio weights. Forecast targets the next available observation, not a fixed calendar day. The selected controls are exploratory, not preregistered statistical tests.</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <Select label="Forecast confidence" value={alpha} onChange={setAlpha} options={CONFIDENCES.map(v=>({value:v,label:fmtPct(v,0)}))}/>
        <Select label="Training window (observations)" value={windowLength} onChange={setWindowLength} options={WINDOWS.map(v=>({value:v,label:String(v)}))}/>
      </div>
      <p className="mt-2 text-xs text-muted">Empirical VaR is the inverse empirical CDF of signed losses (positive = loss). ES averages exactly the upper tail, including fractional boundary mass. Every forecast uses only the previous {windowLength} observations.</p>
      <Button className="mt-3" disabled={!report} onClick={download}>Download diagnostic JSON</Button>
      {error ? <ErrorPanel message={error} onRetry={()=>setAttempt(n=>n+1)}/> : result?.error ? <ErrorPanel message={result.error}/> : !report ? <LoadingBlock lines={3}/> : null}
    </Panel>
    {report ? <>
      <Panel title="One-observation-ahead losses and tail forecasts" subtitle={`${rows.length} forecast observations, ${rows[0].date} to ${rows[rows.length-1].date}. First training end ${rows[0].train_end}; signed loss units.`}>
        <EChart label="Observed signed loss, historical VaR and expected shortfall, with strict exceedance markers" height={270}
          option={{animation:false,grid:baseGrid({top:50}),legend:baseLegend(),tooltip:{trigger:"axis",...TOOLTIP,valueFormatter:(v:number)=>fmtPct(v,3)},
            xAxis:xCategory(rows.map(r=>r.date)),yAxis:yValue(percentAxis),series:[
              {name:"Observed loss",type:"line",data:rows.map(r=>r.loss),showSymbol:false,itemStyle:{color:COLORS.muted},lineStyle:{width:1}},
              {name:"VaR",type:"line",data:rows.map(r=>r.var),showSymbol:false,itemStyle:{color:COLORS.amber}},
              {name:"ES",type:"line",data:rows.map(r=>r.es),showSymbol:false,itemStyle:{color:COLORS.teal}},
              {name:"Strict exceedance",type:"scatter",data:rows.map(r=>r.exceedance?r.loss:null),symbolSize:5,itemStyle:{color:COLORS.red}}
            ]}}/>
        <EvidenceTable title="prior-only forecast observations (decimal loss units)" columns={["Date","Training end","VaR","ES","Loss","Outcome"]}
          rows={rows.map(r=>[r.date,r.train_end,r.var,r.es,r.loss,r.exceedance?"strict hit":r.tie?"tie":"no hit"])}/>
      </Panel>
      <Panel title="Coverage and hit clustering" subtitle="Strict hit: observed loss greater than VaR. Ties contribute only to weak exceedance. Transition rates are descriptive, not independence tests.">
        <div className="grid gap-3 grid-cols-2 sm:grid-cols-4">
          <StatTile label="Nominal hit rate" value={fmtPct(report.coverage.nominal_rate,2)} hint={`Expected IID count ${fmtNum(report.coverage.expected_iid_hits,2)}`}/>
          <StatTile label="Strict hit rate" value={fmtPct(report.coverage.strict_rate,2)} hint={`${report.coverage.strict_hits} of ${report.coverage.n} observations`}/>
          <StatTile label="Weak hit rate" value={fmtPct(report.coverage.weak_rate,2)} hint={`${report.coverage.ties} exact ties`}/>
          <StatTile label="Longest hit cluster" value={report.coverage.longest_hit_run} hint="Consecutive observed strict hits"/>
        </div>
        <EvidenceTable title="first-order hit transitions" columns={["Previous outcome","Next no hit","Next strict hit","Conditional hit rate"]}
          rows={[["No hit",report.coverage.transitions.n00,report.coverage.transitions.n01,fmtPct(report.coverage.rate_after_no_hit,2)],
            ["Strict hit",report.coverage.transitions.n10,report.coverage.transitions.n11,fmtPct(report.coverage.rate_after_hit,2)]]}/>
      </Panel>
      <Panel title="Forecast score diagnostics" subtitle="Use like-for-like observation windows and confidence before comparing scores. Lower pinball is better; ES residual should average zero under correct joint forecasts, but is not a significance test or standalone proper ES score.">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <StatTile label="Mean quantile pinball" value={fmtPct(report.scores.mean_pinball,4)} hint="Signed loss quantile score"/>
          <StatTile label="Mean ES residual" value={fmtPct(report.scores.mean_es_residual,4)} hint="ES - VaR - upper excess / (1 - alpha)"/>
          <StatTile label="Mean upper excess" value={fmtPct(report.scores.mean_upper_excess,4)} hint="max(loss - VaR, 0)"/>
        </div>
      </Panel>
      <Panel title="Drawdown episode ledger" subtitle="Entire selected panel including training, from unit initial NAV. Duration is peak to recovery or last observation; unresolved episodes are right-censored.">
        <p className="text-xs text-muted">{report.drawdown_episodes.length} episodes, {report.drawdown_episodes.filter(e=>!e.recovered).length} right-censored. No assumption of recovery for an open episode.</p>
        {report.drawdown_episodes.length ? <EvidenceTable title="complete drawdown episodes" columns={["Peak","Start","Trough","Recovery","Depth","Duration (observations)","Status"]}
          rows={report.drawdown_episodes.map(e=>[e.peak??"Initial NAV",e.start,e.trough,e.recovery??"Not recovered",fmtPct(e.depth,3),e.duration_observations,e.recovered?"Recovered":"Right-censored"])}/>
          : <p role="status" className="mt-2 text-xs text-muted">No below-peak episode was observed.</p>}
      </Panel>
    </>:null}
  </section>;
}
