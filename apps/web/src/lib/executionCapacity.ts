import type {RiskSet} from "./data";
import {equalWeightSeries,type ReturnPanel} from "./riskForecast";

export interface ExecutionPolicy {
  initial_cash:number;participation_limit:number;turnover_limit:number;fee_bps:number;half_spread_bps:number;impact_kappa:number;
}
export interface ExecutionInput {
  dates:string[];assets:string[];targets:(number[]|null)[];returns:number[][];adv:number[][];sigma:number[][];eligible:boolean[][];
}
export interface CapacitySettings {
  initial_cash:number;assumed_adv_usd:number;assumed_sigma:number;fee_bps:number;half_spread_bps:number;
  impact_kappa:number;turnover_limit:number;allocation:number;rebalance_every:number;participation_a:number;participation_b:number;
}
export const DEFAULT_CAPACITY:CapacitySettings={initial_cash:1e6,assumed_adv_usd:1e6,assumed_sigma:.02,
  fee_bps:1,half_spread_bps:2,impact_kappa:.1,turnover_limit:.5,allocation:.95,rebalance_every:20,participation_a:.01,participation_b:.1};
export const CAPACITY_FIELDS:{key:Exclude<keyof CapacitySettings,"rebalance_every">;label:string;min:number;max:number}[]=[
  {key:"initial_cash",label:"Initial cash (USD)",min:1,max:1e7},
  {key:"assumed_adv_usd",label:"Assumed ADV per asset (USD/observation)",min:0,max:1e8},
  {key:"assumed_sigma",label:"Assumed per-observation volatility (decimal)",min:0,max:1},
  {key:"fee_bps",label:"Fee (basis points)",min:0,max:100},
  {key:"half_spread_bps",label:"Half spread (basis points)",min:0,max:100},
  {key:"impact_kappa",label:"Impact coefficient",min:0,max:1},
  {key:"turnover_limit",label:"Gross turnover cap (fraction of starting NAV)",min:0,max:2},
  {key:"allocation",label:"Total target risky allocation (fraction)",min:0,max:1},
  {key:"participation_a",label:"Scenario A participation cap (fraction of ADV)",min:0,max:1},
  {key:"participation_b",label:"Scenario B participation cap (fraction of ADV)",min:0,max:1},
];
export function validateSettings(settings:CapacitySettings) {
  for(const field of CAPACITY_FIELDS){
    const x=settings[field.key];
    if(!Number.isFinite(x)||x<field.min||x>field.max)throw new Error(field.label+` must be between ${field.min} and ${field.max}.`);
  }
  if(![1,5,20,60].includes(settings.rebalance_every))throw new Error("Choose a listed schedule interval.");
  return settings;
}
export type CapacityDraft=Record<keyof CapacitySettings,string>;
export function capacityDraft(s:CapacitySettings):CapacityDraft{return Object.fromEntries(Object.entries(s).map(([k,v])=>[k,String(v)])) as CapacityDraft;}
export function parseCapacityDraft(d:CapacityDraft):CapacitySettings {
  const cfg={} as CapacitySettings;
  for(const key of [...CAPACITY_FIELDS.map(f=>f.key),"rebalance_every"] as (keyof CapacitySettings)[]){
    const v=d[key];
    if(typeof v!=="string"||!/^\d+(?:\.\d*)?$|^\.\d+$/.test(v.trim()))throw new Error("Enter a decimal value for "+key+".");
    cfg[key]=Number(v);
  }
  return validateSettings(cfg);
}
const sum=(xs:number[])=>xs.reduce((a,b)=>a+b,0);
const absSum=(xs:number[])=>sum(xs.map(Math.abs));
function validPolicy(p:ExecutionPolicy) {
  if(!Object.values(p).every(Number.isFinite)||p.initial_cash<=0||p.participation_limit<0||p.participation_limit>1||
    p.turnover_limit<0||p.turnover_limit>2||Math.min(p.fee_bps,p.half_spread_bps,p.impact_kappa)<0)
    throw new Error("Invalid execution policy.");
}
function validateInput(x:ExecutionInput) {
  const n=x.dates.length,m=x.assets.length;
  if(n<1||n>2000||m<1||m>20||new Set(x.assets).size!==m||
    x.dates.some((v,i)=>typeof v!=="string"||!/^\d{4}-\d{2}-\d{2}$/.test(v)||(i>0&&v<=x.dates[i-1])))
    throw new Error("Bounded, unique and ordered dates and assets required.");
  const matrices=[x.returns,x.adv,x.sigma,x.eligible,x.targets];
  if(matrices.some(v=>!Array.isArray(v)||v.length!==n))throw new Error("Execution inputs must share the same calendar.");
  const numeric=(row:number[],lower:number)=>Array.isArray(row)&&row.length===m&&row.every(v=>Number.isFinite(v)&&v>=lower);
  for(let t=0;t<n;t++){
    if(!numeric(x.returns[t],-1)||!numeric(x.adv[t],0)||!numeric(x.sigma[t],0)||
      !Array.isArray(x.eligible[t])||x.eligible[t].length!==m||x.eligible[t].some(v=>typeof v!=="boolean"))
      throw new Error("Complete finite aligned returns, ADV, sigma and known eligibility required.");
    const w=x.targets[t];
    if(w!==null&&(!numeric(w,0)||sum(w)>1+1e-12))throw new Error("Explicit long-only target weights must sum to at most one.");
  }
}
/** Constant assumed capacity and fixed equal weights. No return observations are used to choose targets. */
export function prepareCapacityPanel(panel:ReturnPanel,expected:RiskSet,s:CapacitySettings):ExecutionInput {
  validateSettings(s);
  equalWeightSeries(panel,expected); // exact metadata, finite individual series and date contract
  const m=panel.assets.length;
  return {dates:[...panel.dates],assets:[...panel.assets],
    targets:panel.dates.map((_,i)=>i%s.rebalance_every===0?Array(m).fill(s.allocation/m):null),
    returns:panel.dates.map((_,i)=>panel.assets.map(a=>panel.returns[a][i])),
    adv:panel.dates.map(()=>Array(m).fill(s.assumed_adv_usd)),
    sigma:panel.dates.map(()=>Array(m).fill(s.assumed_sigma)),
    eligible:panel.dates.map(()=>Array(m).fill(true))};
}
function fees(fill:number[],adv:number[],sigma:number[],p:ExecutionPolicy) {
  const volume=absSum(fill);
  let impact=0;
  for(let i=0;i<fill.length;i++){
    const v=Math.abs(fill[i]);
    if(v>0){if(adv[i]<=0)throw new Error("Fill needs positive causal ADV.");impact+=v*p.impact_kappa*sigma[i]*Math.sqrt(v/adv[i]);}
  }
  return {fees:volume*p.fee_bps/1e4,spread:volume*p.half_spread_bps/1e4,impact};
}
export interface ExecutionRow {
  date:string;decision_date:string|null;start_nav:number;end_nav:number;cash:number;market_pnl:number;
  fees:number;spread:number;impact:number;total_cost:number;requested_notional:number;filled_notional:number;
  unfilled_notional:number;turnover:number;net_return:number;
  participation_bound:boolean;eligibility_bound:boolean;turnover_bound:boolean;cash_bound:boolean;
}
export interface ExecutionResult {ledger:ExecutionRow[];requested_dollars:number[][];filled_dollars:number[][];ending_positions:number[][];}
/** Finite-return subset of Python simulate_execution: one-bar lag, expiring dollar orders and 52-step cash bisection. */
export function simulateExecution(input:ExecutionInput,policy:ExecutionPolicy):ExecutionResult {
  validateInput(input);validPolicy(policy);
  const n=input.dates.length,m=input.assets.length;
  const pos=Array(m).fill(0),ledger:ExecutionRow[]=[],requested_dollars:number[][]=[],filled_dollars:number[][]=[],ending_positions:number[][]=[];
  let cash=policy.initial_cash;
  for(let t=0;t<n;t++){
    const start_nav=cash+sum(pos);
    if(!Number.isFinite(start_nav)||start_nav<=0)throw new Error("Portfolio insolvent.");
    let requested=Array(m).fill(0),fill=Array(m).fill(0),costs={fees:0,spread:0,impact:0};
    let participation_bound=false,eligibility_bound=false,turnover_bound=false,cash_bound=false;
    const target=t>0?input.targets[t-1]:null;
    if(target!==null){
      requested=target.map((w,j)=>w*start_nav-pos[j]);
      const adv=input.adv[t-1],sigma=input.sigma[t-1],eligible=input.eligible[t-1];
      fill=requested.map((v,j)=>{
        const cap=eligible[j]&&adv[j]>0?adv[j]*policy.participation_limit:0;
        if(Math.abs(v)>cap+1e-9){
          if(!eligible[j])eligibility_bound=true;
          else participation_bound=true;
        }
        return Math.max(-cap,Math.min(cap,v));
      });
      const gross=absSum(fill),limit=policy.turnover_limit*start_nav;
      if(gross>limit){turnover_bound=true;fill=fill.map(v=>v*limit/gross);}
      const sell=fill.map(v=>Math.min(v,0)),buy=fill.map(v=>Math.max(v,0));
      const trade=(scale:number)=>sell.map((v,j)=>v+scale*buy[j]);
      const available=(scale:number)=>{
        const ts=trade(scale),c=fees(ts,adv,sigma,policy);
        return cash-sum(ts)-c.fees-c.spread-c.impact;
      };
      if(available(0)<-1e-8)throw new Error("Sales cannot fund execution costs.");
      if(available(1)<0){
        cash_bound=true;let lo=0,hi=1;
        for(let i=0;i<52;i++){const mid=(lo+hi)/2;if(available(mid)>=0)lo=mid;else hi=mid;}
        fill=trade(lo);
      }
      costs=fees(fill,adv,sigma,policy);
    }
    const total_cost=costs.fees+costs.spread+costs.impact;
    for(let j=0;j<m;j++)pos[j]+=fill[j];
    cash-=sum(fill)+total_cost;
    const market_pnl=sum(pos.map((v,j)=>v*input.returns[t][j]));
    for(let j=0;j<m;j++)pos[j]*=1+input.returns[t][j];
    const end_nav=cash+sum(pos);
    if(!Number.isFinite(end_nav)||end_nav<=0||cash< -1e-7||pos.some(v=>v< -1e-7))throw new Error("Cash-funded solvency constraint failed.");
    const filled_notional=absSum(fill);
    ledger.push({date:input.dates[t],decision_date:target!==null?input.dates[t-1]:null,start_nav,end_nav,cash,market_pnl,...costs,total_cost,
      requested_notional:absSum(requested),filled_notional,unfilled_notional:absSum(requested.map((v,j)=>v-fill[j])),
      turnover:filled_notional/start_nav,net_return:end_nav/start_nav-1,participation_bound,eligibility_bound,turnover_bound,cash_bound});
    requested_dollars.push(requested);filled_dollars.push(fill);ending_positions.push([...pos]);
  }
  return {ledger,requested_dollars,filled_dollars,ending_positions};
}
export function reconcileExecution(result:ExecutionResult,tolerance=1e-7) {
  if(!Number.isFinite(tolerance)||tolerance<=0)throw new Error("Positive finite tolerance required.");
  const max={wealth:0,cash_positions:0,cost_components:0,filled_turnover:0,order_accounting:0,positions:0};
  result.ledger.forEach((r,i)=>{
    const values={
      wealth:r.end_nav-r.start_nav-r.market_pnl+r.total_cost,
      cash_positions:r.end_nav-r.cash-sum(result.ending_positions[i]),
      cost_components:r.total_cost-r.fees-r.spread-r.impact,
      filled_turnover:r.filled_notional-r.start_nav*r.turnover,
      order_accounting:r.requested_notional-r.filled_notional-r.unfilled_notional,
      positions:r.filled_notional-absSum(result.filled_dollars[i])};
    for(const k of Object.keys(values) as (keyof typeof max)[])max[k]=Math.max(max[k],Math.abs(values[k]));
  });
  return {max_absolute_residuals:max,tolerance,passes:Object.values(max).every(x=>x<=tolerance)};
}
export function summarizeExecution(result:ExecutionResult) {
  const l=result.ledger,requested=sum(l.map(r=>r.requested_notional)),filled=sum(l.map(r=>r.filled_notional));
  return {terminal_nav:l[l.length-1].end_nav,total_cost:sum(l.map(r=>r.total_cost)),fees:sum(l.map(r=>r.fees)),
    spread:sum(l.map(r=>r.spread)),impact:sum(l.map(r=>r.impact)),market_pnl:sum(l.map(r=>r.market_pnl)),
    requested_notional:requested,filled_notional:filled,unfilled_notional:sum(l.map(r=>r.unfilled_notional)),
    fill_fraction:requested>0?filled/requested:null,minimum_cash:Math.min(...l.map(r=>r.cash)),max_turnover:Math.max(...l.map(r=>r.turnover)),
    decisions:l.filter(r=>r.decision_date!==null).length,participation_binds:l.filter(r=>r.participation_bound).length,
    eligibility_binds:l.filter(r=>r.eligibility_bound).length,turnover_binds:l.filter(r=>r.turnover_bound).length,
    cash_binds:l.filter(r=>r.cash_bound).length,reconciliation:reconcileExecution(result)};
}
export function capacityComparison(panel:ReturnPanel,expected:RiskSet,settings:CapacitySettings) {
  const input=prepareCapacityPanel(panel,expected,settings);
  const policy=(participation_limit:number):ExecutionPolicy=>({initial_cash:settings.initial_cash,participation_limit,
    turnover_limit:settings.turnover_limit,fee_bps:settings.fee_bps,half_spread_bps:settings.half_spread_bps,impact_kappa:settings.impact_kappa});
  const a=simulateExecution(input,policy(settings.participation_a)),b=simulateExecution(input,policy(settings.participation_b));
  return {schema:"quantai.hypothetical-execution-capacity.v1",purpose:"Synthetic scenario research only. Not financial advice or an execution system.",
    source:{id:expected.id,synthetic:true,start:expected.start,end:expected.end,assets:expected.assets,note:expected.note},
    settings,assumptions:{allocation:"Fixed equal weights with specified risky allocation; rest target cash.",
      schedule:"End of every K-th observation starting at first; executes before next observation return, then expires.",
      capacity:"Constant assumed dollar ADV and per-observation sigma for each asset, not observed market liquidity.",
      cost:"Fee and half-spread proportional to gross filled dollars; impact = kappa × sigma × |filled| × sqrt(|filled|/ADV).",
      limitations:"All assets eligible, no missing returns, no order-book, intrabar pricing, market feedback, fees beyond assumptions or broker link."},
    scenarios:{a:{policy:policy(settings.participation_a),summary:summarizeExecution(a),ledger:a.ledger},
      b:{policy:policy(settings.participation_b),summary:summarizeExecution(b),ledger:b.ledger}}};
}
