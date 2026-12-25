import {panelPin} from "./executionRecipe";
import {equalWeightSeries,type ReturnPanel} from "./riskForecast";
import {weightedTail} from "./nestedTailWitness";
import type {RiskSet} from "./data";
export const TV_REVISION="f6e470cb90f73ebb40be9904e78c19390bcf71e2";
export const TV_SOURCE="https://github.com/Rameshwor34/quantai/blob/"+TV_REVISION+"/src/quantai/portfolio/tv_tail_ambiguity.py";
export const RADII=[0,1,2] as const;
const sum=(x:number[])=>x.reduce((s,v)=>s+v,0);
export function transferMass(losses:number[],masses:number[],budget:number,upper:boolean){
 const total=sum(masses);
 if(!losses.length||losses.length!==masses.length||losses.some(v=>!Number.isFinite(v))||masses.some(v=>!Number.isSafeInteger(v)||v<0)||!Number.isSafeInteger(total*100)||total<=0||!Number.isSafeInteger(budget)||budget<0||budget>total)throw Error("Invalid finite support or integer mass budget.");
 const order=losses.map((_,i)=>i).sort((i,j)=>losses[i]-losses[j]),target=upper?order[order.length-1]:order[0],sources=upper?order:[...order].reverse();
 const q=[...masses];let left=budget;
 for(const i of sources){if(losses[i]===losses[target])break;const take=Math.min(left,q[i]);q[i]-=take;q[target]+=take;left-=take;if(left===0)break;}
 const tvUnits=sum(q.map((v,i)=>Math.abs(v-masses[i])))/2,thresholds=Array.from(new Set(losses)).sort((a,b)=>a-b);
 let error=0;
 for(const x of thresholds){
  const nominal=sum(masses.filter((_,i)=>losses[i]<=x)),actual=sum(q.filter((_,i)=>losses[i]<=x)),desired=upper?(x===thresholds[thresholds.length-1]?total:Math.max(nominal-budget,0)):Math.min(nominal+budget,total);
  error=Math.max(error,Math.abs(actual-desired));
 }
 if(tvUnits>budget||sum(q)!==total||q.some(v=>v<0)||error!==0)throw Error("TV/CDF certificate failed.");
 return {q,certificate:{tv_used:tvUnits/total,cdf_certificate_max_error:error/total,probability_sum:sum(q)/total,mass_transfer:(budget-left)/total}};
}
export function tvBounds(losses:number[],masses:number[],budget:number,alphaPercent:number){
 const lower=transferMass(losses,masses,budget,false),upper=transferMass(losses,masses,budget,true),total=sum(masses);
 const nominal=weightedTail(losses,masses,alphaPercent),lo=weightedTail(losses,lower.q,alphaPercent),hi=weightedTail(losses,upper.q,alphaPercent);
 const tail=(100-alphaPercent)*total,shift=budget*100,saturated=shift>=tail,maximum=Math.max(...losses);
 let remaining=Math.max(0,tail-shift),integral=0;
 for(const i of losses.map((_,j)=>j).sort((a,b)=>losses[b]-losses[a])){const take=Math.min(remaining,masses[i]*100);integral+=take*losses[i];remaining-=take;if(remaining===0)break;}
 if(remaining!==0)throw Error("Tail integral incomplete.");
 const formula=saturated?maximum:(shift*maximum+integral)/tail,formula_error=Math.abs(formula-hi.signed_es);
 if(formula_error>1e-10||lo.signed_es>nominal.signed_es+1e-10||hi.signed_es<nominal.signed_es-1e-10)throw Error("TV risk reconciliation failed.");
 const sorted=[...losses].sort((a,b)=>a-b),thresholds=Array.from(new Set([sorted[0],sorted[Math.floor(sorted.length/2)],maximum]));
 const cdf=thresholds.map(x=>({threshold:x,nominal:sum(masses.filter((_,i)=>losses[i]<=x))/total,lower_loss:sum(lower.q.filter((_,i)=>losses[i]<=x))/total,upper_loss:sum(upper.q.filter((_,i)=>losses[i]<=x))/total}));
 return {alpha:alphaPercent/100,delta:budget/total,nominal_var:nominal.signed_var,nominal_es:nominal.signed_es,signed_var_bounds:[lo.signed_var,hi.signed_var],signed_es_bounds:[lo.signed_es,hi.signed_es],lower_certificate:lower.certificate,upper_certificate:upper.certificate,worst_es_closed_formula:formula,formula_error,saturated,exact_cdf_boundaries:[nominal.exact_cdf_boundary,lo.exact_cdf_boundary,hi.exact_cdf_boundary],cdf};
}
export function tvOracle(){return tvBounds([0,2,10],[5,4,1],1,75);}
export function evaluateTvWitness(panel:ReturnPanel,expected:RiskSet,block:number){
 const series=equalWeightSeries(panel,expected);
 if(panel.n_obs<240||![0,1,2,3].includes(block))throw Error("Unknown fixed TV window.");
 const start=panel.n_obs-240+block*30,train=series.returns.slice(start,start+120).map(v=>-v),held=series.returns.slice(start+120,start+150).map(v=>-v);
 function phase(losses:number[]){return {n:losses.length,support_min:Math.min(...losses),support_max:Math.max(...losses),bounds:RADII.map(d=>tvBounds(losses,losses.map(()=>40),d*losses.length,95))};}
 return {schema:"quantai.synthetic-tv-tail.v1",revision:TV_REVISION,source:{panel:panelPin(panel.id),train_start:series.dates[start],train_end:series.dates[start+119],heldout_start:series.dates[start+120],heldout_end:series.dates[start+149]},settings:{block,alpha:.95,allocation:"fixed equal weight before costs",weight_each:1/panel.assets.length,nominal_mass:"equal integer units per observation",support:"stipulated observed losses only",probability_convention:"exact integer mass; floating source CDF may select adjacent rank at exact boundary"},training:phase(train),heldout_hindsight:phase(held),heldout_loss_above_training_max_count:held.filter(v=>v>Math.max(...train)).length,oracle:tvOracle()};
}
export function tvWitnessText(report:ReturnType<typeof evaluateTvWitness>,phase:"training"|"heldout_hindsight",radius:number){
 if(!RADII.some(d=>d===radius)||!["training","heldout_hindsight"].includes(phase))throw Error("Unknown TV detail.");
 return JSON.stringify({...report,selected_phase:phase,selected_radius:radius/40},(_,v)=>typeof v==="number"&&!Number.isInteger(v)?Number(v.toPrecision(12)):v,2)+"\n";
}
