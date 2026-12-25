/** Independent finite return-order sensitivity on exact public synthetic panels. */
import {equalWeightSeries,historicalLossTail,type ReturnPanel} from "./riskForecast";
import {panelPin} from "./executionRecipe";
import type {RiskSet} from "./data";
export const ORDER_SOURCE_REVISION="8864f559d0917a9b36efa428c5119e7454697f35";
export const ORDER_SOURCE_URL="https://github.com/Rameshwor34/quantai/blob/"+ORDER_SOURCE_REVISION+"/src/quantai/portfolio/path_order_risk.py";
export const ORDER_REPORT_URL="https://github.com/Rameshwor34/quantai/blob/"+ORDER_SOURCE_REVISION+"/reports/extension_600_milestones.md";
export const WINDOWS=[30,60,120,240] as const;
export type OrderWindow=typeof WINDOWS[number];
export const ORDER_OPTIONS=[
  {value:"reverse",label:"Reverse exact order"},
  {value:"rotate_half",label:"Rotate by half the window"},
  {value:"worst_constructive",label:"All nonlosses first, then all losses"},
] as const;
export type AlternateOrder=typeof ORDER_OPTIONS[number]["value"];
type OrderName="original"|AlternateOrder;
export const TAIL_ALPHA=.95;
const THRESHOLDS=[.1,.2,.4] as const;
const close=(a:number,b:number)=>Math.abs(a-b)<=Math.max(1e-12,1e-10*Math.max(Math.abs(a),Math.abs(b)));
function checkReturns(values:readonly number[]){
  if(!Array.isArray(values)||values.length<1||values.length>240||values.some(v=>!Number.isFinite(v)||v< -1))throw new Error("Use 1–240 finite simple returns, each at least -1.");
}
function orderIndices(values:readonly number[],order:OrderName){
  const indices=values.map((_,i)=>i);
  if(order==="original")return indices;
  if(order==="reverse")return indices.reverse();
  if(order==="rotate_half"){const shift=Math.floor(indices.length/2);return shift===0?indices:[...indices.slice(-shift),...indices.slice(0,indices.length-shift)];}
  if(order==="worst_constructive")return [...indices.filter(i=>values[i]>=0),...indices.filter(i=>values[i]<0)];
  throw new Error("Unknown return order.");
}
export function pathMetrics(values:readonly number[]){
  checkReturns(values);
  let nav=1,peak=1,episodes=0,recovered=0,run=0,longest=0,underwater=0;
  const rows=[{ordinal:0,nav:1,depth:0}];
  const thresholds=THRESHOLDS.map(threshold=>({threshold,first_breach_observation:null as number|null,observations_at_or_beyond_threshold:0}));
  values.forEach((r,i)=>{
    const next=nav*(1+r);
    if(!Number.isFinite(next)||(nav>0&&r>-1&&next===0))throw new Error("Wealth arithmetic overflow or underflow.");
    nav=next;peak=Math.max(peak,nav);
    const depth=1-nav/peak;
    if(depth>0){if(run===0)episodes++;run++;underwater++;longest=Math.max(longest,run);}
    else if(run>0){recovered++;run=0;}
    for(const threshold of thresholds)if(depth>=threshold.threshold){
      if(threshold.first_breach_observation===null)threshold.first_breach_observation=i+1;
      threshold.observations_at_or_beyond_threshold++;
    }
    rows.push({ordinal:i+1,nav,depth});
  });
  const tail=historicalLossTail([...values],TAIL_ALPHA);
  return {rows,summary:{terminal_nav:nav,max_drawdown_depth:Math.max(...rows.map(r=>r.depth)),underwater_observations:underwater,
    longest_underwater_run:longest,episodes,recovered_episodes:recovered,right_censored_underwater_episodes:run>0?1:0,ruined:nav===0,
    threshold_breaches:thresholds.map(t=>({...t,right_censored_no_breach:t.first_breach_observation===null})),signed_one_observation_var:tail.var,signed_one_observation_es:tail.es}};
}
export function evaluateOrderWitness(values:readonly number[]){
  checkReturns(values);
  const orders:OrderName[]=["original",...ORDER_OPTIONS.map(o=>o.value)];
  const sorted=[...values].sort((a,b)=>a-b);
  const cases=Object.fromEntries(orders.map(name=>{
    const indices=orderIndices(values,name);
    if(indices.length!==values.length||new Set(indices).size!==values.length||indices.some(i=>!Number.isSafeInteger(i)||i<0||i>=values.length))throw new Error("Order is not a permutation.");
    const reordered=indices.map(i=>values[i]);
    if(![...reordered].sort((a,b)=>a-b).every((v,i)=>Object.is(v,sorted[i])||v===sorted[i]))throw new Error("Return multiset changed.");
    return [name,pathMetrics(reordered)];
  })) as Record<OrderName,ReturnType<typeof pathMetrics>>;
  const original=cases.original.summary;
  const lossFactors=values.filter(v=>v<0);
  const upper=1-lossFactors.reduce((p,r)=>p*(1+r),1);
  const floor=Math.max(0,-Math.min(...values),1-original.terminal_nav);
  let maxTerminal=0,maxVar=0,maxEs=0;
  for(const name of orders){
    const s=cases[name].summary;
    if(!close(s.terminal_nav,original.terminal_nav)||s.signed_one_observation_var!==original.signed_one_observation_var||s.signed_one_observation_es!==original.signed_one_observation_es)throw new Error("An order altered terminal wealth or marginal tail statistics.");
    if(s.max_drawdown_depth<floor-1e-10||s.max_drawdown_depth>upper+1e-10)throw new Error("An order violated finite drawdown bounds.");
    maxTerminal=Math.max(maxTerminal,Math.abs(s.terminal_nav-original.terminal_nav));
    maxVar=Math.max(maxVar,Math.abs(s.signed_one_observation_var-original.signed_one_observation_var));maxEs=Math.max(maxEs,Math.abs(s.signed_one_observation_es-original.signed_one_observation_es));
  }
  const constructive_error=cases.worst_constructive.summary.max_drawdown_depth-upper;
  if(Math.abs(constructive_error)>1e-10)throw new Error("Worst constructive order did not attain analytic maximum.");
  return {cases,bounds:{exact_maximum_possible_drawdown:upper,universal_lower_floor:floor,lower_floor_attainment_not_claimed:true,n_negative:lossFactors.length},
    invariants:{same_multiset:true,terminal_nav_max_residual:maxTerminal,marginal_var_max_residual:maxVar,marginal_es_max_residual:maxEs,constructive_error},observations:values.length};
}
export function evaluatePanelOrder(panel:ReturnPanel,expected:RiskSet,window:OrderWindow){
  if(!WINDOWS.includes(window))throw new Error("Unknown bounded observation window.");
  const pin=panelPin(expected.id);
  const series=equalWeightSeries(panel,expected);
  if(series.returns.length<window)throw new Error("Panel has insufficient observations.");
  const evaluation=evaluateOrderWitness(series.returns.slice(-window));
  return {source:{panel:pin,first_date:series.dates[series.dates.length-window],last_date:series.dates[series.dates.length-1],assets:expected.assets.length},window,...evaluation};
}
export type PanelOrderResult=ReturnType<typeof evaluatePanelOrder>;
export function orderWitnessText(result:PanelOrderResult,selected:AlternateOrder){
  if(!ORDER_OPTIONS.some(o=>o.value===selected))throw new Error("Unknown alternate order.");
  return JSON.stringify({schema:"quantai-synthetic-return-order-witness-v1",source_revision:ORDER_SOURCE_REVISION,source_method:ORDER_SOURCE_URL,source_prior_study:ORDER_REPORT_URL,
    source:result.source,allocation:"Frictionless equal weight arithmetic mean per observation; no costs. Not the M600 causal allocator net-return replay.",settings:{window:result.window,selected_order:selected,tail_alpha:TAIL_ALPHA,thresholds:THRESHOLDS,initial_nav:1},
    bounds:result.bounds,invariants:result.invariants,scenarios:Object.fromEntries(Object.entries(result.cases).map(([name,c])=>[name,c.summary])),
    scope:"Fixed synthetic return multiset; order scenarios are artificial permutations, not dated alternative execution histories, a forecast, probabilities or market evidence. Export omits return vectors and path rows."},null,2)+"\n";
}
