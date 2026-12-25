/** Prefix-only monitoring on a fixed generated replicate; independent JS arithmetic. */
import {REPLICATE_ZERO} from "./anytimeFixture";
export const ANYTIME_REVISION="5bc6aad0c30eabfcf41c934a78f47fdb72b794a7";
const root="https://github.com/Rameshwor34/quantai/blob/"+ANYTIME_REVISION+"/";
export const ANYTIME_SOURCE=root+"src/quantai/validate/anytime_monitoring.py";
export const ANYTIME_REPORT=root+"reports/extension_680_milestones.md";
export const HORIZON=400,ALPHA=.05,LOOK_SPACING=25;
export const LOOKS=Object.freeze(Array.from({length:16},(_,i)=>(i+1)*LOOK_SPACING));
export const BETS=[.05,.10,.20,.40] as const;
export const REGIMES=[
  {value:"iid_null",label:"IID p=.50 (conditional null)",valid:true,description:"Each sign has positive probability .50."},
  {value:"iid_alt55",label:"IID p=.55 (alternative)",valid:false,description:"Each sign has positive probability .55; null is false. A crossing is not a false positive."},
  {value:"iid_alt60",label:"IID p=.60 (alternative)",valid:false,description:"Each sign has positive probability .60; null is false. A crossing is not a false positive."},
  {value:"conditional_null",label:"Predictable p≤.50 (conditional null)",valid:true,description:"Positive probability .50 initially or after a negative sign; .35 after a positive sign."},
  {value:"markov_marginal_null_violation",label:"Sticky Markov (marginal zero, conditional null invalid)",valid:false,description:"Stationary marginal mean zero, but p=.80 after positive, .20 after negative; initial .50. Positive conditional mean after positive sign violates the anytime null."},
] as const;
export type Regime=typeof REGIMES[number]["value"];
export const METHODS=[
  {key:"terminal_binomial",label:"Terminal binomial",threshold:ALPHA},
  {key:"naive_repeated_binomial",label:"Naive repeated binomial",threshold:ALPHA},
  {key:"bonferroni_looks",label:"Bonferroni preset looks",threshold:ALPHA/LOOKS.length},
  {key:"mixture_e_process",label:"Fixed-mixture anytime p",threshold:ALPHA},
  {key:"adaptive_e_process",label:"Predictable adaptive anytime p",threshold:ALPHA},
] as const;
type Method=typeof METHODS[number]["key"];
export function regimeFor(id:Regime){
  const regime=REGIMES.find(r=>r.value===id);if(!regime)throw new Error("Unknown fixed synthetic regime.");return regime;
}
/** Numerical upper-tail sum, starting at 2^-n, without subtracting a CDF near one. */
export function exactBinomialTail(n:number,k:number){
  if(!Number.isSafeInteger(n)||n<0||n>HORIZON||!Number.isSafeInteger(k)||k<0||k>n)throw new Error("Invalid bounded binomial counts.");
  if(k===0)return 1;
  let mass=2**(-n),tail=0;
  for(let j=0;j<=n;j++){if(j>=k)tail+=mass;if(j<n)mass*= (n-j)/(j+1);}
  return Math.min(1,tail);
}
function meanLogExp(logs:number[]){
  const max=Math.max(...logs);
  return max+Math.log(logs.reduce((s,v)=>s+Math.exp(v-max),0)/logs.length);
}
type PrefixRow={ordinal:number;positive_count:number;last_sign:number|null;scheduled_look_p:number|null;mixture_log_e:number;adaptive_log_e:number;mixture_anytime_p:number;adaptive_anytime_p:number;adaptive_bet:number};
export function monitorPrefix(signs:readonly number[]){
  if(!Array.isArray(signs)||signs.length>HORIZON||signs.some(v=>v!==1&&v!==-1))throw new Error("Only a bounded prefix of synthetic ±1 signs is permitted.");
  let positives=0,sum=0,adaptiveLog=0,mixMax=0,adaptMax=0,lookMin:number|null=null,lastLook:PrefixRow|null=null;
  const fixedLogs=BETS.map(()=>0);
  const first=Object.fromEntries(METHODS.map(m=>[m.key,null])) as Record<Method,number|null>;
  const rows:PrefixRow[]=[{ordinal:0,positive_count:0,last_sign:null,scheduled_look_p:null,mixture_log_e:0,adaptive_log_e:0,mixture_anytime_p:1,adaptive_anytime_p:1,adaptive_bet:0}];
  for(let i=0;i<signs.length;i++){
    const x=signs[i],ordinal=i+1;
    const bet=i===0?0:Math.min(.5,Math.max(0,sum/i)); // strictly prior sum only
    for(let j=0;j<BETS.length;j++)fixedLogs[j]+=Math.log1p(BETS[j]*x);
    adaptiveLog+=Math.log1p(bet*x);
    sum+=x;if(x>0)positives++;
    const mixtureLog=meanLogExp(fixedLogs);
    mixMax=Math.max(mixMax,mixtureLog);adaptMax=Math.max(adaptMax,adaptiveLog);
    const mixP=Math.exp(-mixMax),adaptP=Math.exp(-adaptMax);
    const look=ordinal%LOOK_SPACING===0?exactBinomialTail(ordinal,positives):null;
    const row:PrefixRow={ordinal,positive_count:positives,last_sign:x,scheduled_look_p:look,mixture_log_e:mixtureLog,adaptive_log_e:adaptiveLog,mixture_anytime_p:mixP,adaptive_anytime_p:adaptP,adaptive_bet:bet};
    if(look!==null){lastLook=row;lookMin=lookMin===null?look:Math.min(lookMin,look);if(first.naive_repeated_binomial===null&&look<=ALPHA)first.naive_repeated_binomial=ordinal;if(first.bonferroni_looks===null&&look<=ALPHA/LOOKS.length)first.bonferroni_looks=ordinal;if(ordinal===HORIZON&&look<=ALPHA)first.terminal_binomial=ordinal;}
    if(first.mixture_e_process===null&&mixP<=ALPHA)first.mixture_e_process=ordinal;
    if(first.adaptive_e_process===null&&adaptP<=ALPHA)first.adaptive_e_process=ordinal;
    rows.push(row);
  }
  const current=rows[rows.length-1];
  return {rows,summary:{prefix:signs.length,positive_count:positives,negative_count:signs.length-positives,last_scheduled_look:lastLook?.ordinal??null,last_scheduled_p:lastLook?.scheduled_look_p??null,
    terminal_binomial_p:signs.length===HORIZON?current.scheduled_look_p:null,min_naive_look_p:lookMin,
    mixture_log_e:current.mixture_log_e,adaptive_log_e:current.adaptive_log_e,mixture_anytime_p:current.mixture_anytime_p,adaptive_anytime_p:current.adaptive_anytime_p,first_crossing:first}};
}
export function prefixWitness(regime:Regime,prefix:number){
  const spec=regimeFor(regime);
  if(!Number.isSafeInteger(prefix)||prefix<0||prefix>HORIZON)throw new Error("Preview prefix must be an integer from 0 to 400.");
  const fixture=REPLICATE_ZERO[regime];
  if(typeof fixture!=="string"||!/^[+-]{400}$/.test(fixture))throw new Error("Invalid fixed source-generated synthetic fixture.");
  // Only the revealed prefix enters monitoring; never compute future crossings.
  const signs=Array.from(fixture.slice(0,prefix),s=>s==="+"?1:-1);
  return {regime:spec,prefix,...monitorPrefix(signs)};
}
export type AnytimeResult=ReturnType<typeof prefixWitness>;
export function anytimeWitnessText(result:AnytimeResult){
  return JSON.stringify({schema:"quantai-synthetic-anytime-prefix-witness-v1",source_revision:ANYTIME_REVISION,source_implementation:ANYTIME_SOURCE,source_study:ANYTIME_REPORT,
    numeric_export_significant_digits:12,fixture:{regime:result.regime.value,replicate:0,base_seed:1647,horizon:HORIZON,conditional_null_valid:result.regime.valid,definition:result.regime.description},
    settings:{alpha:ALPHA,preset_looks:LOOKS,fixed_mixture_bets:BETS,adaptive_cap:.5,adaptive_rule:"positive part of strictly previous mean, capped .5",prefix:result.prefix},
    summary:result.summary,scheduled_looks:result.rows.filter(r=>r.scheduled_look_p!==null).map(r=>({ordinal:r.ordinal,positive_count:r.positive_count,p:r.scheduled_look_p})),
    scope:"One fixed generated path, prefix-only monitoring. E-process guarantee assumes bounded signs and nonpositive conditional mean with predictable stakes. Not valid from marginal zero alone; no market data, false-positive rate inference, registered result, or future signs exported."},(_key,value)=>typeof value==="number"&&!Number.isInteger(value)?Number(value.toPrecision(12)):value,2)+"\n";
}
