import {panelPin} from "./executionRecipe";
import {equalWeightSeries,type ReturnPanel} from "./riskForecast";
import type {RiskSet} from "./data";
export const NESTED_REVISION="be7c159c4d64bb52eb2befd80932388e894fac15";
export const NESTED_SOURCE="https://github.com/Rameshwor34/quantai/blob/"+NESTED_REVISION+"/src/quantai/portfolio/nested_tail_risk.py";
export const RULES=["first_return_nonpositive","first_return_below_prior_median"] as const;
export const MODES=["empirical","equal","tilt_lower_first_return"] as const;
export type Rule=typeof RULES[number];export type Mode=typeof MODES[number];
const sum=(a:number[])=>a.reduce((s,v)=>s+v,0);
export function weightedTail(losses:number[],masses:number[],alphaPercent:number){
 if(!losses.length||losses.length!==masses.length||losses.some(v=>!Number.isFinite(v))||masses.some(v=>!Number.isSafeInteger(v)||v<0)||!Number.isInteger(alphaPercent)||alphaPercent<=0||alphaPercent>=100)throw Error("Invalid loss or exact integer probability mass.");
 const total=sum(masses);
 if(!Number.isSafeInteger(total*100)||total<=0)throw Error("Invalid total mass.");
 const atoms=losses.map((v,i)=>({value:v,mass:masses[i]})).filter(a=>a.mass>0).sort((a,b)=>a.value-b.value);
 let cum=0,rank=0;
 for(let i=0;i<atoms.length;i++){cum+=atoms[i].mass;if(cum*100>=alphaPercent*total){rank=i;break;}}
 const tail=(100-alphaPercent)*total;let remaining=tail,acc=0;
 for(let i=atoms.length-1;i>=0&&remaining>0;i--){const take=Math.min(remaining,atoms[i].mass*100);acc+=take*atoms[i].value;remaining-=take;}
 if(remaining!==0)throw Error("Fractional tail mass not exhausted.");
 return {signed_var:atoms[rank].value,signed_es:acc/tail,positive_probability_atoms:atoms.length,zero_probability_atoms:losses.length-atoms.length,
  exact_cdf_boundary:cum*100===alphaPercent*total};
}
export function scenarioRisk(losses:number[],states:string[],alphaPercent:number,mode:Mode){
 if(losses.length!==states.length||!losses.length||states.some(s=>typeof s!=="string"||!s)||!MODES.includes(mode))throw Error("Invalid scenario labels or mode.");
 const labels=Array.from(new Set(states)),counts=labels.map(l=>states.filter(s=>s===l).length);
 if(mode!=="empirical"&&(labels.length!==2||!labels.includes("lower_first")||!labels.includes("upper_first")))return {mode,status:"unsupported_empty_branch",risk:null} as const;
 const root=counts.map((n,i)=>mode==="empirical"?n:mode==="equal"?1:labels[i]==="lower_first"?3:1);
 const denominator=sum(root),branch=labels.map((state,i)=>{
  const v=losses.filter((_,j)=>states[j]===state),r=weightedTail(v,v.map(()=>1),alphaPercent);
  return {state,n_terminal_atoms:v.length,root_probability:root[i]/denominator,conditional_signed_var:r.signed_var,conditional_signed_es:r.signed_es,conditional_tail_expected_atom_mass:v.length*(100-alphaPercent)/100,exact_cdf_boundary:r.exact_cdf_boundary};
 });
 // Integer units make root/terminal masses mathematically identical. LCM is
 // unnecessary for the two bounded branches; product is safely small.
 const product=counts.reduce((a,b)=>a*b,1);
 if(!Number.isSafeInteger(product*denominator*100))throw Error("Scenario mass too large.");
 const terminal=states.map(s=>{const i=labels.indexOf(s);return root[i]*(product/counts[i]);});
 const nested=weightedTail(branch.map(b=>b.conditional_signed_es),root,alphaPercent),stat=weightedTail(losses,terminal,alphaPercent),mean=sum(branch.map(b=>b.root_probability*b.conditional_signed_es));
 if(nested.signed_es<mean-1e-10||nested.signed_es>Math.max(...branch.map(b=>b.conditional_signed_es))+1e-10||sum(terminal)!==product*denominator)throw Error("Root/terminal probability reconciliation failed.");
 return {mode,status:"computed",risk:{n_terminal_atoms:losses.length,alpha:alphaPercent/100,branches:branch,root_expected_conditional_es:mean,nested_root_var:nested.signed_var,nested_root_es:nested.signed_es,static_terminal_var:stat.signed_var,static_terminal_es:stat.signed_es,nested_minus_static_es:nested.signed_es-stat.signed_es,terminal_probability_sum:sum(terminal)/(product*denominator),nested_exact_cdf_boundary:nested.exact_cdf_boundary,static_exact_cdf_boundary:stat.exact_cdf_boundary}} as const;
}
export function pairedLosses(heldout:number[],threshold:number){
 if(!heldout.length||heldout.length%2||heldout.some(v=>!Number.isFinite(v)||v< -1)||!Number.isFinite(threshold))throw Error("Invalid complete nonoverlapping pair stream.");
 const losses=[],states=[];
 for(let i=0;i<heldout.length;i+=2){losses.push(1-(1+heldout[i])*(1+heldout[i+1]));states.push(heldout[i]<=threshold?"lower_first":"upper_first");}
 if(losses.some(v=>!Number.isFinite(v)))throw Error("Nonfinite terminal losses.");
 return {losses,states};
}
export function nestedOracle(){
 const states=["first","first","second","second"],a=scenarioRisk([10,10,0,0],states,50,"empirical").risk!,b=scenarioRisk([11,0,1,0],states,50,"empirical").risk!;
 return {a,b,statewise_a_no_riskier:a.branches.every((v,i)=>v.conditional_signed_es<=b.branches[i].conditional_signed_es),static_reversal:a.static_terminal_es>b.static_terminal_es,nested_respects:a.nested_root_es<=b.nested_root_es};
}
export function evaluateNestedWitness(panel:ReturnPanel,expected:RiskSet,rule:Rule,alphaPercent:number){
 const series=equalWeightSeries(panel,expected);
 if(panel.n_obs<240||!RULES.includes(rule)||![80,90].includes(alphaPercent))throw Error("Unknown fixed tree settings.");
 const train=series.returns.slice(-240,-120),heldout=series.returns.slice(-120),sorted=[...train].sort((a,b)=>a-b),threshold=rule==="first_return_nonpositive"?0:(sorted[59]+sorted[60])/2;
 const {losses,states}=pairedLosses(heldout,threshold);
 return {schema:"quantai.synthetic-nested-tail.v1",revision:NESTED_REVISION,source:{panel:panelPin(panel.id),train_start:series.dates[panel.n_obs-240],train_end:series.dates[panel.n_obs-121],heldout_start:series.dates[panel.n_obs-120],heldout_end:series.dates[panel.n_obs-1]},settings:{rule,alpha:alphaPercent/100,state_threshold:threshold,allocation:"fixed equal weight before costs",weight_each:1/panel.assets.length,n_nonoverlapping_pairs:losses.length,probability_convention:"exact integer mass; inverse CDF includes exact boundary; Python floating CDF may select adjacent rank",state_observation:"first return only",root_tilt_lower_probability:.75},modes:MODES.map(mode=>scenarioRisk(losses,states,alphaPercent,mode)),oracle:nestedOracle()};
}
export function nestedWitnessText(report:ReturnType<typeof evaluateNestedWitness>,selectedMode:Mode){
 if(!MODES.includes(selectedMode))throw Error("Unknown root mode.");
 return JSON.stringify({...report,selected_mode:selectedMode},(_,v)=>typeof v==="number"&&!Number.isInteger(v)?Number(v.toPrecision(12)):v,2)+"\n";
}
