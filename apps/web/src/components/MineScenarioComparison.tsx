"use client";
import {useMemo,useState} from "react";
import {Button,Panel,Select,EvidenceTable,ErrorPanel,Badge} from "@/components/Ui";
import EChart from "@/components/EChart";
import MineRecipeControls from "@/components/MineRecipeControls";
import {createMineRecipe} from "@/lib/mineRecipe";
import {COLORS,baseGrid,baseLegend,TOOLTIP,yValue,axisLabel} from "@/lib/charts";
import {fmtUsd,fmtNum,fmtPct} from "@/lib/format";
import {RIGS} from "@/lib/mine";
import {BASELINE,STRESS,FIELDS,toDraft,parseDraft,compareScenarios,type Draft} from "@/lib/mineScenario";

function ScenarioFields({name,draft,onChange}:{name:string;draft:Draft;onChange:(d:Draft)=>void}){
  return <fieldset className="min-w-0 rounded-lg border border-white/10 p-3">
    <legend className="px-1 text-sm text-mist">{name}</legend>
    <Select label={name+" rig"} value={draft.rigId} options={RIGS.map(r=>({value:r.id,label:r.name+" ("+r.hashrate_ths+" TH/s)"}))}
      onChange={v=>onChange({...draft,rigId:v})}/>
    <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">{FIELDS.map(f=><label className="block text-xs text-muted" key={f.key}>
      {name} {f.label}<input type="number" inputMode="decimal" min={f.min} max={f.max} step="any" value={draft[f.key]}
        onChange={e=>onChange({...draft,[f.key]:e.target.value})}
        className="num mt-1 w-full rounded-md border border-white/10 bg-ink-900 px-2 py-2 text-sm text-mist"/>
      <span className="block text-[10px] text-faint">Range {f.min} to {f.max}</span></label>)}</div>
  </fieldset>;
}
function sameDraft(a:Draft,b:Draft){return Object.keys(a).every(k=>a[k as keyof Draft]===b[k as keyof Draft]);}
export default function MineScenarioComparison(){
  const [a,setA]=useState(()=>toDraft(BASELINE)),[b,setB]=useState(()=>toDraft(STRESS));
  const [applied,setApplied]=useState({a:BASELINE,b:STRESS}),[error,setError]=useState<string|null>(null);
  const [resetVersion,setResetVersion]=useState(0);
  const report=useMemo(()=>compareScenarios(applied.a,applied.b),[applied]);
  const stale=!sameDraft(a,toDraft(applied.a))||!sameDraft(b,toDraft(applied.b));
  function apply(){
    try{const next={a:parseDraft(a),b:parseDraft(b)};setApplied(next);setA(toDraft(next.a));setB(toDraft(next.b));setError(null);}
    catch(e){setError(e instanceof Error?e.message:"Invalid scenario.");}
  }
  function reset(){setA(toDraft(BASELINE));setB(toDraft(STRESS));setApplied({a:BASELINE,b:STRESS});setError(null);setResetVersion(n=>n+1);}
  function download(){
    if(stale)return;
    const url=URL.createObjectURL(new Blob([JSON.stringify({...report,recipe:createMineRecipe(applied.a,applied.b)},null,2)],{type:"application/json"}));
    const link=document.createElement("a");link.href=url;link.download="quantai-mine-scenarios.json";link.click();
    window.setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  const {reconciliation:r,simulation:sim}=report;
  const aResult=r.a,bResult=r.b;
  const be=(v:typeof aResult)=>v.breakeven_tariff_usd_kwh===null?"Undefined: "+v.breakeven_reason:fmtUsd(v.breakeven_tariff_usd_kwh,4);
  return <section id="mine-scenario-comparison" aria-label="MineAI operating scenario comparison" className="space-y-4 scroll-mt-24">
    <Panel title="Compare operating-cost scenarios" right={<Badge tone="amber">hypothetical</Badge>}
      subtitle="Editable baseline A and stress B. All calculations use only the stated assumptions, locally in your browser. No prices, quotes or forecasts are fetched.">
      <div className="grid gap-3 lg:grid-cols-2">
        <ScenarioFields name="Scenario A" draft={a} onChange={setA}/>
        <ScenarioFields name="Scenario B" draft={b} onChange={setB}/>
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        <Button onClick={apply}>Compare scenarios</Button><Button variant="ghost" onClick={reset}>Reset comparison</Button>
        <Button variant="ghost" onClick={()=>setB({...a})}>Copy A into B</Button>
        <Button onClick={download} disabled={stale}>Download scenario JSON</Button>
      </div>
      {error?<ErrorPanel message={error}/>:null}
      {stale?<p role="status" className="mt-3 text-xs text-money">Results below are the last applied scenarios. Apply valid edited inputs to refresh or export.</p>:null}
      <p className="mt-3 text-xs text-muted">Price in USD/BTC; difficulty in trillions (converted to network difficulty); tariff in USD/kWh. Active rig energy = hashrate (TH/s) × efficiency (J/TH) × 0.024 × uptime; auxiliary energy scales active rig energy. Idle rig draws zero power. Revenue scales uptime; fixed costs accrue even during downtime. Excludes hardware purchase, taxes, depreciation and idle power; no market or investment claim.</p>
    </Panel>
    <MineRecipeControls applied={applied} stale={stale} resetVersion={resetVersion} onApply={(a,b)=>{setApplied({a,b});setA(toDraft(a));setB(toDraft(b));setError(null);}}/>
    <Panel title="Daily operating reconciliation" subtitle="Amounts for one rig per day, on the applied scenarios. Positive contributions improve B relative to A.">
      <EvidenceTable title="operating component ledger" columns={["Component","A","B"]}
        rows={[
          ["Rig",aResult.rig.name,bResult.rig.name],["Net-of-pool revenue (USD/day)",fmtUsd(aResult.revenue_usd_day,4),fmtUsd(bResult.revenue_usd_day,4)],
          ["Active rig energy (kWh/day)",fmtNum(aResult.rig_kwh_day,4),fmtNum(bResult.rig_kwh_day,4)],
          ["Auxiliary energy (kWh/day)",fmtNum(aResult.auxiliary_kwh_day,4),fmtNum(bResult.auxiliary_kwh_day,4)],
          ["Total energy (kWh/day)",fmtNum(aResult.kwh_day,4),fmtNum(bResult.kwh_day,4)],
          ["Power cost (USD/day)",fmtUsd(aResult.power_cost_usd_day,4),fmtUsd(bResult.power_cost_usd_day,4)],
          ["Fixed cost (USD/day)",fmtUsd(aResult.fixed_cost_usd_day,4),fmtUsd(bResult.fixed_cost_usd_day,4)],
          ["Operating margin (USD/day)",fmtUsd(aResult.margin_usd_day,4),fmtUsd(bResult.margin_usd_day,4)],
          ["Break-even tariff (USD/kWh)",be(aResult),be(bResult)]
        ]}/>
      <p className="mt-3 text-sm text-mist">A {fmtUsd(aResult.margin_usd_day,2)} / day | B {fmtUsd(bResult.margin_usd_day,2)} / day | B minus A {fmtUsd(r.observed_delta,2)} / day</p>
      <p className="mt-2 text-xs text-muted">Break-even A: {be(aResult)} | B: {be(bResult)}. A zero tariff is valid when positive energy use and revenue equals fixed cost; undefined is not zero.</p>
      <EvidenceTable title="signed B minus A margin bridge" columns={["Contribution","USD/day"]} rows={[
        ["Revenue",r.components.revenue],["Power cost",r.components.power_cost],["Fixed cost",r.components.fixed_cost],
        ["Sum",r.reconciled_delta],["Observed margin difference",r.observed_delta],["Numerical residual",r.residual]]}/>
    </Panel>
    <Panel title="Bounded electricity tariff sensitivity" subtitle="Change only tariff across both applied scenarios, from 0 to 1 USD/kWh; all other assumptions remain fixed.">
      <EChart label="Conditional operating margin A and B against electricity tariff in USD per kWh" height={260}
        option={{animation:false,grid:baseGrid({top:32,left:65}),legend:baseLegend(),tooltip:{trigger:"axis",...TOOLTIP},
          xAxis:yValue({min:0,max:1,axisLabel:axisLabel({formatter:(v:number)=>fmtUsd(v,2)})}),
          yAxis:yValue({axisLabel:axisLabel({formatter:(v:number)=>fmtUsd(v,0)})}),
          series:[{name:"Scenario A",type:"line",showSymbol:false,itemStyle:{color:COLORS.amber},data:report.sensitivity.map(p=>[p.tariff_usd_kwh,p.a_margin_usd_day])},
            {name:"Scenario B",type:"line",showSymbol:false,itemStyle:{color:COLORS.teal},data:report.sensitivity.map(p=>[p.tariff_usd_kwh,p.b_margin_usd_day]),
              markLine:{silent:true,symbol:"none",data:[{yAxis:0,label:{formatter:"Zero margin"}}]}}]}}/>
      <EvidenceTable title="tariff sensitivity (USD/kWh, USD/day)" columns={["Tariff","A margin","B margin"]}
        rows={report.sensitivity.map(p=>[p.tariff_usd_kwh,p.a_margin_usd_day,p.b_margin_usd_day])}/>
    </Panel>
    <Panel title="Common-seed browser scenarios" subtitle="Fresh hypothetical paths, not stored snapshots or market probabilities. Two scenarios use the same browser pseudo-random draws; descriptive differences are not uncertainty intervals.">
      <p className="text-xs text-muted">600 paths × 24 monthly observations, seed 42. Price volatility 55% annual, zero monthly drift; log-difficulty trend 1%/month plus 0.35 × previous monthly log-price return and 3% shock. Initial previous return zero. Month 16 subsidy halving and exact 10% difficulty-level reduction. Browser PRNG differs from Python/NumPy; this panel applies each fixed cost model on the simulated daily margins.</p>
      <EChart label="Monthly simulated median daily operating margin from the same seeded path scenarios A and B" height={250}
        option={{animation:false,grid:baseGrid({top:32,left:65}),legend:baseLegend(),tooltip:{trigger:"axis",...TOOLTIP},
          xAxis:{type:"category",data:sim.a.months.map(m=>"M"+m)},yAxis:yValue({axisLabel:axisLabel({formatter:(v:number)=>fmtUsd(v,0)})}),
          series:[{name:"A median",type:"line",showSymbol:false,itemStyle:{color:COLORS.amber},data:sim.a.p50},
            {name:"B median",type:"line",showSymbol:false,itemStyle:{color:COLORS.teal},data:sim.b.p50}]}}/>
      <EvidenceTable title="conditional simulation summaries" columns={["Statistic","A","B","B minus A"]}
        rows={[["Negative-margin path-month share",fmtPct(sim.a.lossProbability,2),fmtPct(sim.b.lossProbability,2),fmtNum(sim.loss_fraction_delta*100,3)+" pp"],
          ["Paths with any negative-margin month",fmtPct(sim.a.probAnyMonthLoss,2),fmtPct(sim.b.probAnyMonthLoss,2),fmtNum(sim.any_loss_delta*100,3)+" pp"],
          ["Final-month median USD/day",fmtUsd(sim.a.p50.at(-1),2),fmtUsd(sim.b.p50.at(-1),2),fmtUsd(sim.final_median_delta,2)]]}/>
      <p className="mt-2 text-xs text-muted">Median difference is B median minus A median, not the median of paired differences. Stored Monte Carlo summaries elsewhere remain historical evidence.</p>
    </Panel>
  </section>;
}
