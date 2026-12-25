import {DEFAULTS,RIGS,revenuePerThsDay,kwhPerThsDay,simulate} from "./mine";

export interface Scenario {
  rigId:string;priceUsdPerBtc:number;difficultyTrillions:number;tariffUsdKwh:number;
  uptime:number;auxiliaryPowerFraction:number;fixedCostUsdDay:number;
  subsidyBtc:number;feeShare:number;poolFee:number;
}
type NumericKey=Exclude<keyof Scenario,"rigId">;
export const FIELDS:{key:NumericKey;label:string;min:number;max:number;step:number}[]=[
  {key:"priceUsdPerBtc",label:"BTC price (USD/BTC)",min:1000,max:1000000,step:100},
  {key:"difficultyTrillions",label:"Difficulty (trillions)",min:1,max:1000,step:0.01},
  {key:"tariffUsdKwh",label:"Tariff (USD/kWh)",min:0,max:1,step:0.001},
  {key:"uptime",label:"Uptime fraction",min:0,max:1,step:0.01},
  {key:"auxiliaryPowerFraction",label:"Auxiliary power / active rig power",min:0,max:2,step:0.01},
  {key:"fixedCostUsdDay",label:"Other fixed cost (USD/day)",min:0,max:1000,step:0.01},
  {key:"subsidyBtc",label:"Block subsidy (BTC)",min:0,max:50,step:0.001},
  {key:"feeShare",label:"Transaction fees / subsidy",min:0,max:1,step:0.001},
  {key:"poolFee",label:"Pool fee fraction",min:0,max:1,step:0.001},
];
export const BASELINE:Scenario={rigId:"s21_pro",priceUsdPerBtc:DEFAULTS.price,difficultyTrillions:DEFAULTS.difficulty/1e12,
  tariffUsdKwh:DEFAULTS.tariff,uptime:1,auxiliaryPowerFraction:0,fixedCostUsdDay:0,
  subsidyBtc:DEFAULTS.subsidy,feeShare:DEFAULTS.feeShare,poolFee:DEFAULTS.poolFee};
export const STRESS:Scenario={...BASELINE,tariffUsdKwh:0.09,uptime:0.9,auxiliaryPowerFraction:0.15,fixedCostUsdDay:1};
export type Draft=Record<keyof Scenario,string>;
export function toDraft(s:Scenario):Draft {
  return Object.fromEntries(Object.entries(s).map(([k,v])=>[k,String(v)])) as Draft;
}
export function parseDraft(draft:Draft):Scenario {
  const candidate={rigId:draft.rigId} as Scenario;
  for(const f of FIELDS){
    // Empty, whitespace, partial tokens, Infinity and hexadecimal are not numeric user inputs.
    const v=draft[f.key];
    if(typeof v!=="string" || !/^\d+(?:\.\d*)?$|^\.\d+$/.test(v.trim())) throw new Error(f.label+": enter a decimal number.");
    candidate[f.key]=Number(v);
  }
  return validateScenario(candidate);
}
export function validateScenario(s:Scenario):Scenario {
  if(!RIGS.some(r=>r.id===s.rigId))throw new Error("Select a listed reference rig.");
  for(const f of FIELDS){
    const v=s[f.key];
    if(!Number.isFinite(v)||v<f.min||v>f.max)throw new Error(f.label+` must be between ${f.min} and ${f.max}.`);
  }
  return s;
}
export function operatingCost(s:Scenario) {
  validateScenario(s);
  const rig=RIGS.find(r=>r.id===s.rigId)!;
  const revThs=revenuePerThsDay(s.priceUsdPerBtc,s.difficultyTrillions*1e12,s.subsidyBtc,s.feeShare,s.poolFee);
  const revenue=rig.hashrate_ths*revThs*s.uptime;
  const rigEnergy=rig.hashrate_ths*kwhPerThsDay(rig.efficiency_j_th)*s.uptime;
  const auxiliaryEnergy=rigEnergy*s.auxiliaryPowerFraction;
  const energy=rigEnergy*(1+s.auxiliaryPowerFraction);
  const energyCost=energy*s.tariffUsdKwh;
  const margin=revenue-energyCost-s.fixedCostUsdDay;
  const breakeven=energy>0&&revenue>=s.fixedCostUsdDay?(revenue-s.fixedCostUsdDay)/energy:null;
  const reason=energy===0?"No active energy use; tariff cannot determine break-even.":revenue<s.fixedCostUsdDay
    ?"Fixed cost exceeds revenue even at zero tariff.":null;
  return {rig,revenue_usd_day:revenue,rig_kwh_day:rigEnergy,auxiliary_kwh_day:auxiliaryEnergy,kwh_day:energy,
    power_cost_usd_day:energyCost,fixed_cost_usd_day:s.fixedCostUsdDay,margin_usd_day:margin,
    breakeven_tariff_usd_kwh:breakeven,breakeven_reason:reason};
}
export function reconcile(a:Scenario,b:Scenario) {
  const A=operatingCost(a),B=operatingCost(b);
  const components={revenue:B.revenue_usd_day-A.revenue_usd_day,power_cost:-(B.power_cost_usd_day-A.power_cost_usd_day),
    fixed_cost:-(B.fixed_cost_usd_day-A.fixed_cost_usd_day)};
  const observed=B.margin_usd_day-A.margin_usd_day;
  const sum=components.revenue+components.power_cost+components.fixed_cost;
  return {a:A,b:B,components,observed_delta:observed,reconciled_delta:sum,residual:observed-sum};
}
export function tariffSensitivity(a:Scenario,b:Scenario) {
  validateScenario(a);validateScenario(b);
  const tariffs=[...new Set([...Array.from({length:21},(_,i)=>i/20),a.tariffUsdKwh,b.tariffUsdKwh])].sort((x,y)=>x-y);
  return tariffs.map(t=>({tariff_usd_kwh:t,a_margin_usd_day:operatingCost({...a,tariffUsdKwh:t}).margin_usd_day,
    b_margin_usd_day:operatingCost({...b,tariffUsdKwh:t}).margin_usd_day}));
}
export const BROWSER_MODEL={version:"lagged-difficulty-v2-browser-operating-cost",seed:42,nPaths:600,horizonMonths:24,
  annualVolatility:DEFAULTS.volatility,monthlyDrift:DEFAULTS.drift,monthlyDifficultyLogTrend:DEFAULTS.diffTrend,
  laggedPriceBeta:DEFAULTS.diffPriceBeta,monthlyDifficultyShockVol:DEFAULTS.diffShockVol,initialPriceLogReturn:0,
  halvingMonth:DEFAULTS.halvingMonth,halvingDifficultyFraction:DEFAULTS.halvingDiffDrop,
  randomGenerator:"Mulberry32 + Box-Muller; common browser seed, not NumPy draws"};
function runScenario(s:Scenario) {
  validateScenario(s);const rig=RIGS.find(r=>r.id===s.rigId)!;
  return simulate(s.priceUsdPerBtc,s.difficultyTrillions*1e12,s.tariffUsdKwh,rig,{
    seed:BROWSER_MODEL.seed,nPaths:BROWSER_MODEL.nPaths,horizonMonths:BROWSER_MODEL.horizonMonths,
    halvingMonth:BROWSER_MODEL.halvingMonth,halvingDiffDrop:BROWSER_MODEL.halvingDifficultyFraction,
    volatility:BROWSER_MODEL.annualVolatility,drift:BROWSER_MODEL.monthlyDrift,diffTrend:BROWSER_MODEL.monthlyDifficultyLogTrend,
    diffPriceBeta:BROWSER_MODEL.laggedPriceBeta,diffShockVol:BROWSER_MODEL.monthlyDifficultyShockVol,
    initialPriceLogReturn:BROWSER_MODEL.initialPriceLogReturn,subsidy:s.subsidyBtc,feeShare:s.feeShare,poolFee:s.poolFee,
    uptime:s.uptime,auxiliaryPowerFraction:s.auxiliaryPowerFraction,fixedCostUsdDay:s.fixedCostUsdDay});
}
export function compareScenarios(a:Scenario,b:Scenario) {
  const reconciliation=reconcile(a,b),sensitivity=tariffSensitivity(a,b),simA=runScenario(a),simB=runScenario(b);
  return {schema:"quantai.mine-operating-comparison.v1",purpose:"Hypothetical research only, not investment advice or a forecast.",
    assumptions:{...BROWSER_MODEL,uptime:"Idle rig draws zero power; revenue scales by uptime; fixed costs accrue each day.",
      exclusions:"No capital expense, taxes, depreciation, idle power, site-specific cooling/maintenance or live data. Auxiliary power and fixed daily cost are scenario inputs.",
      historical:"Browser recomputation only; does not rerun or alter stored historical Monte Carlo/H4 snapshots."},
    inputs:{a,b},reconciliation,sensitivity,simulation:{a:simA,b:simB,
      loss_fraction_delta:simB.lossProbability-simA.lossProbability,any_loss_delta:simB.probAnyMonthLoss-simA.probAnyMonthLoss,
      final_median_delta:simB.p50.at(-1)!-simA.p50.at(-1)!}};
}
