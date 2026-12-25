/** Fixed synthetic replicate-zero selective prediction; independent JS calibration and evaluation. */
import {SELECTIVE_FIXTURE} from "./selectiveFixture";
export const SELECTIVE_REVISION="b692558ba10231ec07890809937d8a6b88c83cd1";
const root="https://github.com/Rameshwor34/quantai/blob/"+SELECTIVE_REVISION+"/";
export const SELECTIVE_SOURCE=root+"src/quantai/validate/selective_abstention.py";
export const SELECTIVE_REPORT=root+"reports/extension_760_milestones.md";
export const CUTOFFS=[.5,.6,.7,.8,.9] as const;
export const COVERAGES=[.25,.50,.75] as const;
export const RISK_TARGET=.15,ABSTENTION_COST=.15,ALPHA=.05;
export const REGIMES=[
  {value:"stationary",label:"Stationary",description:"Same generated conditional relationship as calibration."},
  {value:"covariate_shift",label:"Covariate shift",description:"Test x shifts +1.2; conditional forecast/true probability relationship unchanged."},
  {value:"concept_ranking_shift",label:"Concept-ranking shift",description:"For test group 1 only, true logit flips sign. Forecast and confidence ranking remain unchanged from stationary."},
] as const;
export type SelectiveRegime=typeof REGIMES[number]["value"];
export const POLICIES=[
  {value:"risk_calibration_control",label:"Calibration risk control (CP + Bonferroni)"},
  {value:"coverage_25",label:"Nominal calibration coverage 25%"},
  {value:"coverage_50",label:"Nominal calibration coverage 50%"},
  {value:"coverage_75",label:"Nominal calibration coverage 75%"},
] as const;
export type SelectivePolicy=typeof POLICIES[number]["value"];
export type Event={q:number;p:number;y:0|1;group:0|1};
export function regimeFor(id:SelectiveRegime){const r=REGIMES.find(x=>x.value===id);if(!r)throw new Error("Unknown fixed synthetic regime.");return r;}
export function policyFor(id:SelectivePolicy){const p=POLICIES.find(x=>x.value===id);if(!p)throw new Error("Unknown frozen policy.");return p;}
function validProbability(v:number){return Number.isFinite(v)&&v>=0&&v<=1;}
function validateEvents(rows:readonly Event[]){
  if(!Array.isArray(rows)||!rows.length||rows.length>1024||rows.some(r=>!validProbability(r.q)||!validProbability(r.p)||(r.y!==0&&r.y!==1)||(r.group!==0&&r.group!==1)))throw new Error("Invalid bounded generated event cohort.");
}
export function decodeFixture(key:"calibration"|SelectiveRegime):Event[]{
  if(key!=="calibration")regimeFor(key);
  const bytes=Uint8Array.from(atob(SELECTIVE_FIXTURE[key]),c=>c.charCodeAt(0));
  const count=key==="calibration"?512:1024;
  if(bytes.length!==count*18)throw new Error("Generated cohort byte length mismatch.");
  const view=new DataView(bytes.buffer);
  const rows=Array.from({length:count},(_,i)=>({q:view.getFloat64(i*18,true),p:view.getFloat64(i*18+8,true),y:view.getUint8(i*18+16) as 0|1,group:view.getUint8(i*18+17) as 0|1}));
  validateEvents(rows);return rows;
}
const logs=[0];for(let n=1;n<=1024;n++)logs.push(logs[n-1]+Math.log(n));
/** Stable binomial lower tail; CP upper solves P_p(X≤errors)=alpha. */
function binomialLower(k:number,n:number,p:number){
  if(p<=0)return 1;if(p>=1)return k===n?1:0;
  const lp=Math.log(p),lq=Math.log1p(-p),terms=Array.from({length:k+1},(_,j)=>logs[n]-logs[j]-logs[n-j]+j*lp+(n-j)*lq),max=Math.max(...terms);
  return Math.min(1,Math.exp(max)*terms.reduce((s,t)=>s+Math.exp(t-max),0));
}
export function cpUpper(errors:number,n:number,alpha:number){
  if(!Number.isSafeInteger(errors)||!Number.isSafeInteger(n)||n<1||n>1024||errors<0||errors>n||!Number.isFinite(alpha)||alpha<=0||alpha>=1)throw new Error("Invalid one-sided binomial bound inputs.");
  if(errors===n)return 1;
  let lo=0,hi=1;
  for(let i=0;i<64;i++){const mid=(lo+hi)/2;if(binomialLower(errors,n,mid)>alpha)lo=mid;else hi=mid;}
  return (lo+hi)/2;
}
const confidence=(q:number)=>Math.max(q,1-q);
export function fitThresholds(calibration:readonly Pick<Event,"q"|"y">[]){
  if(!Array.isArray(calibration)||!calibration.length||calibration.length>1024||calibration.some(r=>!validProbability(r.q)||(r.y!==0&&r.y!==1)))throw new Error("Invalid calibration-only forecast and label cohort.");
  const candidates=CUTOFFS.map(cutoff=>{
    const accepted=calibration.filter(r=>confidence(r.q)>=cutoff);
    const errors=accepted.filter(r=>(r.q>=.5)!==(r.y===1)).length;
    const upper_bound=accepted.length?cpUpper(errors,accepted.length,ALPHA/CUTOFFS.length):null;
    return {cutoff,accepted:accepted.length,errors,upper_bound,qualifies:upper_bound!==null&&upper_bound<=RISK_TARGET};
  });
  const chosen=candidates.filter(c=>c.qualifies).sort((a,b)=>b.accepted-a.accepted||a.cutoff-b.cutoff)[0]??null;
  const sorted=calibration.map(r=>confidence(r.q)).sort((a,b)=>a-b);
  const thresholds:Record<SelectivePolicy,number|null>={risk_calibration_control:chosen?.cutoff??null,coverage_25:sorted[Math.ceil((sorted.length-1)*(1-.25))],coverage_50:sorted[Math.ceil((sorted.length-1)*(1-.50))],coverage_75:sorted[Math.ceil((sorted.length-1)*(1-.75))]};
  return {thresholds,risk_family:candidates,risk_upper_bound:chosen?.upper_bound??null};
}
export function acceptance(forecasts:readonly number[],threshold:number|null){
  if(!Array.isArray(forecasts)||!forecasts.length||forecasts.length>1024||forecasts.some(q=>!validProbability(q)))throw new Error("Invalid bounded forecasts.");
  if(threshold!==null&&(!Number.isFinite(threshold)||threshold<.5||threshold>1))throw new Error("Invalid frozen threshold.");
  return forecasts.map(q=>threshold!==null&&confidence(q)>=threshold);
}
function expectedError(r:Event){return r.q>=.5?1-r.p:r.p;}
export function selectiveMetrics(rows:readonly Event[],mask:readonly boolean[]){
  validateEvents(rows);
  if(!Array.isArray(mask)||mask.length!==rows.length||mask.some(x=>typeof x!=="boolean"))throw new Error("Acceptance mask mismatch.");
  let count=0,errors=0,expected=0;
  rows.forEach((r,i)=>{if(mask[i]){count++;if((r.q>=.5)!==(r.y===1))errors++;expected+=expectedError(r);}});
  const n=rows.length,coverage=count/n,observed_accepted_risk=count?errors/count:null,known_expected_accepted_risk=count?expected/count:null;
  const observed_selective_loss=(errors+ABSTENTION_COST*(n-count))/n,known_expected_selective_loss=(expected+ABSTENTION_COST*(n-count))/n;
  return {observations:n,accepted:count,coverage,observed_accepted_risk,known_expected_accepted_risk,accepted_errors:errors,observed_selective_loss,known_expected_selective_loss,
    expected_loss_identity_error:known_expected_selective_loss-(coverage*(known_expected_accepted_risk??0)+(1-coverage)*ABSTENTION_COST)};
}
function summarize(rows:Event[],mask:boolean[]){
  const overall=selectiveMetrics(rows,mask);
  const subgroups=Object.fromEntries([0,1].map(g=>{
    const indices=rows.map((_,i)=>i).filter(i=>rows[i].group===g);
    return [String(g),selectiveMetrics(indices.map(i=>rows[i]),indices.map(i=>mask[i]))];
  })) as Record<"0"|"1",ReturnType<typeof selectiveMetrics>>;
  if(subgroups["0"].observations+subgroups["1"].observations!==overall.observations||subgroups["0"].accepted+subgroups["1"].accepted!==overall.accepted||subgroups["0"].accepted_errors+subgroups["1"].accepted_errors!==overall.accepted_errors)throw new Error("Subgroup support reconciliation failed.");
  return {overall,subgroups};
}
export function evaluateSelective(regime:SelectiveRegime){
  const spec=regimeFor(regime),cal=decodeFixture("calibration"),test=decodeFixture(regime);
  // Only calibration q and sampled y are passed to the threshold fitter.
  const fit=fitThresholds(cal.map(({q,y})=>({q,y})));
  const policies=Object.fromEntries(POLICIES.map(policy=>{
    const threshold=fit.thresholds[policy.value],mask=acceptance(test.map(r=>r.q),threshold);
    const confidenceResult=summarize(test,mask);
    const ordered=test.map((_,i)=>i).sort((a,b)=>expectedError(test[a])-expectedError(test[b])||a-b);
    const oracleSet=new Set(ordered.slice(0,confidenceResult.overall.accepted));
    const oracle=summarize(test,test.map((_,i)=>oracleSet.has(i)));
    return [policy.value,{threshold,confidence:confidenceResult,oracle_matched_count:oracle}];
  })) as Record<SelectivePolicy,{threshold:number|null;confidence:ReturnType<typeof summarize>;oracle_matched_count:ReturnType<typeof summarize>}>;
  return {regime:spec,fit,policies};
}
export type SelectiveResult=ReturnType<typeof evaluateSelective>;
export function selectiveWitnessText(result:SelectiveResult,policy:SelectivePolicy){
  policyFor(policy);
  return JSON.stringify({schema:"quantai-synthetic-selective-prefix-witness-v1",source_revision:SELECTIVE_REVISION,source_implementation:SELECTIVE_SOURCE,source_study:SELECTIVE_REPORT,numeric_export_significant_digits:12,
    fixture:{regime:result.regime.value,replicate:0,base_seed:1727,n_calibration:512,n_test:1024,definition:result.regime.description},settings:{fixed_confidence_cutoffs:CUTOFFS,coverage_targets:COVERAGES,risk_target:RISK_TARGET,alpha:ALPHA,abstention_cost:ABSTENTION_COST,selected_policy:policy},
    fit:result.fit,policies:result.policies,scope:"Generated known-probability cohort only; calibration-only frozen confidence thresholds, not an operational or market recommendation. CP family control requires iid calibration assumptions; no guarantee under arbitrary shift. Oracle uses synthetic true p, diagnostic same-count only. Observed labels and known expected error are distinct. No event arrays or raw labels exported."},(_key,v)=>typeof v==="number"&&!Number.isInteger(v)?Number(v.toPrecision(12)):v,2)+"\n";
}
